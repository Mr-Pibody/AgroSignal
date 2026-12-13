"""Parcelles : CRUD, cycles culturaux, calendrier, vue d'ensemble, indicateurs, import CSV."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from agrosignal.api.deps import (
    PageParams,
    accessible_farm_ids,
    assert_can_delete,
    get_farm_for_user,
    get_plot_for_user,
    get_weather,
    page_params,
    paginate,
)
from agrosignal.config import Settings, get_settings
from agrosignal.db import get_db
from agrosignal.errors import ApiError, conflict, not_found
from agrosignal.models import (
    Alert,
    AlertStatus,
    CalendarProfile,
    CropCycle,
    CropCycleStatus,
    Farm,
    FieldObservation,
    IrrigationType,
    Plot,
    User,
)
from agrosignal.schemas import (
    AlertOut,
    CalendarProfileOut,
    CropCalendarResponse,
    CropCycleCreate,
    CropCycleOut,
    FarmSummary,
    ImportResult,
    ImportResultRow,
    IndicatorOut,
    IndicatorsResponse,
    Meta,
    Page,
    PlotCreate,
    PlotOut,
    PlotOverviewOut,
    PlotUpdate,
    ThresholdsOut,
    WeatherPointOut,
)
from agrosignal.security import require_admin, require_operator, require_reader
from agrosignal.services import plots as plot_service
from agrosignal.services.reports import OBSERVATION_LABELS  # noqa: F401  (réexport usage front)
from agrosignal.services.weather import WeatherSeries, WeatherService

router = APIRouter(prefix="/plots", tags=["Parcelles"])

MAX_IMPORT_ROWS = 200


# --------------------------------------------------------------------------- #
# Sérialisation
# --------------------------------------------------------------------------- #
def _round(value) -> float:
    return round(float(value), 6)


_UNSET: object = object()


def plot_out(
    db: Session,
    plot: Plot,
    *,
    with_relations: bool = True,
    open_alerts: int | None = None,
    last_observation_at: object = _UNSET,
) -> PlotOut:
    data = PlotOut.model_validate(plot)
    data.area_ha = round(float(plot.area_ha), 4)
    data.latitude = _round(plot.latitude)
    data.longitude = _round(plot.longitude)
    if with_relations:
        data.farm = FarmSummary.model_validate(plot.farm)
        data.active_cycle = CropCycleOut.model_validate(plot.active_cycle) if plot.active_cycle else None
    if open_alerts is None:
        open_alerts = int(
            db.scalar(
                select(func.count(Alert.id)).where(Alert.plot_id == plot.id, Alert.status == AlertStatus.OPEN)
            )
            or 0
        )
    data.open_alert_count = open_alerts
    if last_observation_at is _UNSET:
        last_observation_at = db.scalar(
            select(func.max(FieldObservation.observed_at)).where(FieldObservation.plot_id == plot.id)
        )
    data.last_observation_at = last_observation_at  # type: ignore[assignment]
    return data


def alert_out(alert: Alert) -> AlertOut:
    data = AlertOut.model_validate(alert)
    if alert.plot is not None:
        data.plot_name = alert.plot.name
        data.farm_name = alert.plot.farm.name if alert.plot.farm else None
        data.is_demo = alert.plot.is_demo
    return data


def weather_points(series: WeatherSeries) -> list[WeatherPointOut]:
    return [WeatherPointOut(**row) for row in plot_service.series_rows(series)]


def meta_from(series: WeatherSeries) -> Meta:
    return Meta(**series.as_meta())


def thresholds_out(settings: Settings) -> ThresholdsOut:
    return ThresholdsOut(**plot_service.build_thresholds(settings).as_dict())


# --------------------------------------------------------------------------- #
# Liste / création
# --------------------------------------------------------------------------- #
@router.get("", response_model=Page[PlotOut], summary="Lister les parcelles (filtres + pagination)")
def list_plots(
    params: PageParams = Depends(page_params),
    farm_id: uuid.UUID | None = Query(None, description="Filtrer par exploitation"),
    crop_code: str | None = Query(None, max_length=40, description="Filtrer par culture du cycle actif"),
    region: str | None = Query(None, max_length=120, description="Filtrer par région"),
    irrigation_type: str | None = Query(
        None,
        max_length=20,
        description="Filtrer par type d'irrigation (rain_fed, drip, furrow, sprinkler, manual)",
    ),
    search: str | None = Query(None, max_length=120, description="Recherche sur le nom de parcelle"),
    db: Session = Depends(get_db),
    user: User = Depends(require_reader),
) -> Page[PlotOut]:
    stmt = select(Plot).join(Plot.farm).outerjoin(CropCycle, CropCycle.id == Plot.active_cycle_id)
    ids = accessible_farm_ids(db, user)
    if ids is not None:
        stmt = stmt.where(Plot.farm_id.in_(ids)) if ids else stmt.where(False)
    if farm_id:
        stmt = stmt.where(Plot.farm_id == farm_id)
    if crop_code:
        stmt = stmt.where(CropCycle.crop_code == crop_code.strip().lower())
    if region:
        stmt = stmt.where(func.lower(Farm.region) == region.strip().lower())
    if irrigation_type:
        try:
            value = IrrigationType(irrigation_type.strip().lower())
        except ValueError as exc:
            raise ApiError(
                "VALIDATION_ERROR",
                "Type d'irrigation inconnu.",
                422,
                details=[{"field": "irrigation_type", "message": "valeur non reconnue"}],
            ) from exc
        stmt = stmt.where(Plot.irrigation_type == value)
    if search:
        stmt = stmt.where(func.lower(Plot.name).like(f"%{search.strip().lower()}%"))

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = list(db.scalars(stmt.order_by(Plot.name).offset(params.offset).limit(params.page_size)).unique())
    plot_ids = [p.id for p in rows]
    counts: dict[uuid.UUID, int] = {}
    last_obs: dict[uuid.UUID, datetime] = {}
    if plot_ids:
        for pid, cnt in db.execute(
            select(Alert.plot_id, func.count(Alert.id))
            .where(Alert.plot_id.in_(plot_ids), Alert.status == AlertStatus.OPEN)
            .group_by(Alert.plot_id)
        ):
            counts[pid] = int(cnt)
        for pid, seen in db.execute(
            select(FieldObservation.plot_id, func.max(FieldObservation.observed_at))
            .where(FieldObservation.plot_id.in_(plot_ids))
            .group_by(FieldObservation.plot_id)
        ):
            last_obs[pid] = seen
    items = [
        plot_out(
            db,
            p,
            open_alerts=counts.get(p.id, 0),
            last_observation_at=last_obs.get(p.id),
        )
        for p in rows
    ]
    return Page[PlotOut](**paginate(params.page, params.page_size, total, items))


@router.post("", response_model=PlotOut, status_code=status.HTTP_201_CREATED, summary="Créer une parcelle")
def create_plot(
    payload: PlotCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_operator),
) -> PlotOut:
    farm = get_farm_for_user(db, payload.farm_id, user)
    dup = db.scalar(select(Plot).where(Plot.farm_id == farm.id, Plot.name == payload.name))
    if dup is not None:
        raise conflict("Une parcelle portant ce nom existe déjà dans cette exploitation.")

    plot = Plot(
        farm_id=farm.id,
        name=payload.name.strip(),
        area_ha=Decimal(str(payload.area_ha)),
        latitude=Decimal(str(payload.latitude)),
        longitude=Decimal(str(payload.longitude)),
        soil_type=payload.soil_type,
        irrigation_type=payload.irrigation_type,
        is_demo=False,
    )
    db.add(plot)
    db.flush()

    if payload.cycle is not None:
        cycle = _create_cycle(db, plot, payload.cycle, farm)
        plot.active_cycle_id = cycle.id

    db.commit()
    db.refresh(plot)
    return plot_out(db, plot)


def _create_cycle(db: Session, plot: Plot, spec: CropCycleCreate, farm: Farm) -> CropCycle:
    existing = db.scalar(
        select(CropCycle).where(CropCycle.plot_id == plot.id, CropCycle.status == CropCycleStatus.ACTIVE)
    )
    if existing is not None:
        existing.status = CropCycleStatus.HARVESTED
    profile = db.scalar(
        select(CalendarProfile)
        .where(
            CalendarProfile.crop_code == spec.crop_code.strip().lower(),
            CalendarProfile.region_code == farm.region.upper(),
        )
        .order_by(CalendarProfile.version.desc())
    )
    cycle = CropCycle(
        plot_id=plot.id,
        crop_code=spec.crop_code.strip().lower(),
        variety=spec.variety,
        planting_date=spec.planting_date,
        expected_harvest_date=spec.expected_harvest_date,
        growth_stage=spec.growth_stage,
        status=CropCycleStatus.ACTIVE,
        calendar_profile_id=profile.id if profile else None,
        is_demo=False,
    )
    db.add(cycle)
    db.flush()
    return cycle


# --------------------------------------------------------------------------- #
# Détail
# --------------------------------------------------------------------------- #
@router.get("/{plot_id}", response_model=PlotOut, summary="Détail d'une parcelle")
def get_plot(
    plot_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(require_reader),
) -> PlotOut:
    return plot_out(db, get_plot_for_user(db, plot_id, user))


@router.patch("/{plot_id}", response_model=PlotOut, summary="Modifier une parcelle")
def update_plot(
    plot_id: uuid.UUID,
    payload: PlotUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_operator),
) -> PlotOut:
    plot = get_plot_for_user(db, plot_id, user)
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"] and data["name"] != plot.name:
        dup = db.scalar(
            select(Plot).where(Plot.farm_id == plot.farm_id, Plot.name == data["name"], Plot.id != plot.id)
        )
        if dup is not None:
            raise conflict("Une parcelle portant ce nom existe déjà dans cette exploitation.")
    for key, value in data.items():
        if key in {"area_ha", "latitude", "longitude"} and value is not None:
            setattr(plot, key, Decimal(str(value)))
        else:
            setattr(plot, key, value)
    db.commit()
    db.refresh(plot)
    return plot_out(db, plot)


@router.delete(
    "/{plot_id}",
    response_model=dict,
    summary="Supprimer une parcelle (administrateur)",
)
def delete_plot(
    plot_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> dict:
    assert_can_delete(user)
    plot = db.get(Plot, plot_id)
    if plot is None:
        raise not_found("Parcelle")
    db.delete(plot)
    db.commit()
    return {"message": "Parcelle supprimée."}


@router.post(
    "/{plot_id}/cycles",
    response_model=CropCycleOut,
    status_code=status.HTTP_201_CREATED,
    summary="Créer un cycle cultural (remplace le cycle actif)",
)
def add_cycle(
    plot_id: uuid.UUID,
    payload: CropCycleCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_operator),
) -> CropCycleOut:
    plot = get_plot_for_user(db, plot_id, user)
    cycle = _create_cycle(db, plot, payload, plot.farm)
    plot.active_cycle_id = cycle.id
    db.commit()
    db.refresh(cycle)
    return CropCycleOut.model_validate(cycle)


@router.get(
    "/{plot_id}/calendar",
    response_model=CropCalendarResponse,
    summary="Calendrier cultural indicatif du cycle actif",
)
def get_calendar(
    plot_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(require_reader),
) -> CropCalendarResponse:
    plot = get_plot_for_user(db, plot_id, user)
    cycle = plot.active_cycle
    if cycle is None:
        raise not_found("Cycle cultural actif")
    profile = db.get(CalendarProfile, cycle.calendar_profile_id) if cycle.calendar_profile_id else None
    if profile is None:
        profile = db.scalar(select(CalendarProfile).where(CalendarProfile.crop_code == cycle.crop_code))
    if profile is None:
        raise not_found("Calendrier cultural pour cette culture")

    today = date.today()
    day_of_cycle = (today - cycle.planting_date).days
    stages = []
    current = None
    for stage in profile.stages_json:
        start = cycle.planting_date + timedelta(days=int(stage["start_day"]))
        end = cycle.planting_date + timedelta(days=int(stage["end_day"]))
        entry = {
            **stage,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "is_current": int(stage["start_day"]) <= day_of_cycle <= int(stage["end_day"]),
            "is_past": day_of_cycle > int(stage["end_day"]),
        }
        if entry["is_current"] and current is None:
            current = entry
        stages.append(entry)

    warnings = [
        "Calendrier indicatif : les durées et fenêtres sont des paramètres de démonstration — "
        "à valider localement par un professionnel avant toute décision.",
        "AgroSignal ne fournit pas de recommandation agronomique universelle.",
    ]
    if cycle.expected_harvest_date and cycle.expected_harvest_date < today:
        warnings.append("La date de récolte prévisionnelle est dépassée : vérifier le cycle cultural.")
    return CropCalendarResponse(
        profile=CalendarProfileOut.model_validate(profile),
        planting_date=cycle.planting_date,
        current_stage=current,
        day_of_cycle=day_of_cycle,
        stages_with_dates=stages,
        warnings=warnings,
    )


# --------------------------------------------------------------------------- #
# Vue d'ensemble, indicateurs, import CSV
# --------------------------------------------------------------------------- #
@router.get(
    "/{plot_id}/overview",
    response_model=PlotOverviewOut,
    summary="Vue d'ensemble : parcelle, cycle, calendrier, météo, indicateurs, alertes",
)
def get_overview(
    plot_id: uuid.UUID,
    window_days: int = Query(14, ge=3, le=60, description="Fenêtre d'observation en jours"),
    force_refresh: bool = Query(False, description="Ignorer le cache météo"),
    db: Session = Depends(get_db),
    user: User = Depends(require_reader),
    settings: Settings = Depends(get_settings),
    weather_service: WeatherService = Depends(get_weather),
) -> PlotOverviewOut:
    plot = get_plot_for_user(db, plot_id, user)
    analysis, _alerts = plot_service.refresh_plot_alerts(
        db,
        plot,
        settings,
        weather_service,
        force_refresh=force_refresh,
    )
    if window_days != settings.indicator_default_window_days:
        analysis = plot_service.analyse_plot(db, plot, settings, weather_service, window_days=window_days)

    alerts = list(
        db.scalars(select(Alert).where(Alert.plot_id == plot.id).order_by(Alert.created_at.desc()).limit(50))
    )
    obs_count = int(
        db.scalar(select(func.count(FieldObservation.id)).where(FieldObservation.plot_id == plot.id)) or 0
    )
    last_obs = db.scalar(
        select(func.max(FieldObservation.observed_at)).where(FieldObservation.plot_id == plot.id)
    )

    calendar = None
    try:
        calendar = get_calendar(plot_id=plot.id, db=db, user=user)
    except ApiError:
        calendar = None

    db.refresh(plot)
    return PlotOverviewOut(
        plot=plot_out(db, plot),
        cycle=CropCycleOut.model_validate(plot.active_cycle) if plot.active_cycle else None,
        calendar=calendar,
        weather_meta=meta_from(analysis.series),
        weather_daily=weather_points(analysis.series),
        indicators=[IndicatorOut(**ind.as_dict()) for ind in analysis.indicators],
        thresholds=thresholds_out(settings),
        alerts=[alert_out(a) for a in alerts],
        observation_count=obs_count,
        last_observation_at=last_obs,
    )


@router.get(
    "/{plot_id}/indicators",
    response_model=IndicatorsResponse,
    summary="Indicateurs agro-météorologiques calculés, avec formule et provenance",
)
def get_indicators(
    plot_id: uuid.UUID,
    window_days: int = Query(14, ge=3, le=60),
    force_refresh: bool = Query(False),
    db: Session = Depends(get_db),
    user: User = Depends(require_reader),
    settings: Settings = Depends(get_settings),
    weather_service: WeatherService = Depends(get_weather),
) -> IndicatorsResponse:
    plot = get_plot_for_user(db, plot_id, user)
    analysis = plot_service.analyse_plot(
        db,
        plot,
        settings,
        weather_service,
        window_days=window_days,
        force_refresh=force_refresh,
    )
    return IndicatorsResponse(
        plot_id=plot.id,
        period=analysis.observed_window.as_dict(),
        forecast_period=analysis.forecast_window.as_dict(),
        meta=meta_from(analysis.series),
        thresholds=thresholds_out(settings),
        indicators=[IndicatorOut(**ind.as_dict()) for ind in analysis.indicators],
    )


# --------------------------------------------------------------------------- #
# Import CSV
# --------------------------------------------------------------------------- #
IMPORT_COLUMNS = [
    "farm_name",
    "plot_name",
    "area_ha",
    "latitude",
    "longitude",
    "soil_type",
    "irrigation_type",
    "crop_code",
    "variety",
    "planting_date",
    "expected_harvest_date",
    "growth_stage",
]


@router.post(
    "/import",
    response_model=ImportResult,
    summary="Importer des parcelles depuis un fichier CSV",
    description=(
        "Colonnes attendues : " + ", ".join(IMPORT_COLUMNS) + ". "
        "Taille maximale 2 Mo, 200 lignes. Les exploitations sont créées si elles n'existent pas."
    ),
)
async def import_plots(
    file: UploadFile = File(..., description="Fichier CSV UTF-8"),
    db: Session = Depends(get_db),
    user: User = Depends(require_operator),
    settings: Settings = Depends(get_settings),
) -> ImportResult:
    raw = await file.read()
    if len(raw) > settings.max_upload_bytes:
        raise ApiError("PAYLOAD_TOO_LARGE", "Fichier trop volumineux (max 2 Mo).", 413)
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise ApiError("UNSUPPORTED_MEDIA_TYPE", "Seuls les fichiers .csv sont acceptés.", 415)
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ApiError("BAD_REQUEST", "Le fichier doit être encodé en UTF-8.", 400) from exc

    reader = csv.DictReader(io.StringIO(text), delimiter=";")
    if reader.fieldnames is None:
        raise ApiError("VALIDATION_ERROR", "En-tête CSV absent.", 422)
    missing = [
        c
        for c in ("farm_name", "plot_name", "area_ha", "latitude", "longitude")
        if c not in [f.strip() for f in reader.fieldnames]
    ]
    if missing:
        raise ApiError(
            "VALIDATION_ERROR",
            "Colonnes obligatoires manquantes : " + ", ".join(missing),
            422,
            details=[{"field": m, "message": "colonne requise"} for m in missing],
        )

    results: list[ImportResultRow] = []
    created = 0
    errors = 0
    for line_no, row in enumerate(reader, start=2):
        if line_no - 1 > MAX_IMPORT_ROWS:
            errors += 1
            results.append(
                ImportResultRow(
                    line=line_no,
                    status="error",
                    message=f"Limite de {MAX_IMPORT_ROWS} lignes dépassée.",
                )
            )
            break
        try:
            plot = _import_row(db, row, user)
            db.commit()
            created += 1
            results.append(ImportResultRow(line=line_no, status="created", plot_id=plot.id))
        except (ApiError, ValueError, InvalidOperation) as exc:
            db.rollback()
            errors += 1
            message = exc.message if isinstance(exc, ApiError) else str(exc)
            results.append(ImportResultRow(line=line_no, status="error", message=message[:300]))
        except Exception:
            db.rollback()
            errors += 1
            results.append(ImportResultRow(line=line_no, status="error", message="Ligne invalide."))

    return ImportResult(total_lines=len(results), created=created, errors=errors, rows=results)


def _import_row(db: Session, row: dict[str, str], user: User) -> Plot:
    from agrosignal.schemas import CropCycleCreate, PlotCreate

    farm_name = (row.get("farm_name") or "").strip()
    if not farm_name:
        raise ValueError("farm_name est requis")
    farm = db.scalar(select(Farm).where(Farm.owner_id == user.id, Farm.name == farm_name))
    if farm is None:
        raise ValueError(f"Exploitation « {farm_name} » introuvable pour votre compte — créez-la d'abord.")

    payload = PlotCreate(
        farm_id=farm.id,
        name=(row.get("plot_name") or "").strip(),
        area_ha=float(row.get("area_ha") or 0),
        latitude=float(row.get("latitude") or 0),
        longitude=float(row.get("longitude") or 0),
        soil_type=(row.get("soil_type") or "").strip() or None,
        irrigation_type=(row.get("irrigation_type") or "").strip().lower() or None,
        cycle=(
            CropCycleCreate(
                crop_code=(row.get("crop_code") or "").strip().lower(),
                variety=(row.get("variety") or "").strip() or None,
                planting_date=date.fromisoformat((row.get("planting_date") or "").strip()),
                expected_harvest_date=(
                    date.fromisoformat(row["expected_harvest_date"].strip())
                    if (row.get("expected_harvest_date") or "").strip()
                    else None
                ),
                growth_stage=(row.get("growth_stage") or "").strip() or None,
            )
            if (row.get("crop_code") or "").strip()
            else None
        ),
    )
    plot = Plot(
        farm_id=farm.id,
        name=payload.name,
        area_ha=Decimal(str(payload.area_ha)),
        latitude=Decimal(str(payload.latitude)),
        longitude=Decimal(str(payload.longitude)),
        soil_type=payload.soil_type,
        irrigation_type=payload.irrigation_type,
        is_demo=False,
    )
    db.add(plot)
    db.flush()
    if payload.cycle:
        cycle = _create_cycle(db, plot, payload.cycle, farm)
        plot.active_cycle_id = cycle.id
    db.flush()
    return plot
