"""Métadonnées : énumérations, statistiques du tableau de bord, options d'interface."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from agrosignal import RULE_SET_VERSION, __version__
from agrosignal.api.deps import accessible_farm_ids
from agrosignal.config import Settings, get_settings
from agrosignal.db import get_db
from agrosignal.domain.risk_rules import rule_catalogue
from agrosignal.models import (
    Alert,
    AlertStatus,
    CropCycle,
    Farm,
    FieldObservation,
    IrrigationType,
    ObservationType,
    Plot,
    User,
)
from agrosignal.schemas import DashboardStats
from agrosignal.security import require_reader
from agrosignal.services.reports import OBSERVATION_LABELS

router = APIRouter(prefix="/meta", tags=["Métadonnées"])


@router.get("/enums", summary="Libellés et énumérations utilisés par l'interface")
def get_enums(_user: User = Depends(require_reader)) -> dict:
    return {
        "observation_types": [
            {"value": t.value, "label": OBSERVATION_LABELS[t.value]} for t in ObservationType
        ],
        "irrigation_types": [
            {
                "value": t.value,
                "label": {
                    "rain_fed": "Pluvial",
                    "drip": "Goutte-à-goutte",
                    "furrow": "Gravitaire",
                    "sprinkler": "Aspersion",
                    "manual": "Manuel",
                }[t.value],
            }
            for t in IrrigationType
        ],
        "alert_statuses": [
            {
                "value": s.value,
                "label": {"open": "Ouverte", "acknowledged": "Acquittée", "closed": "Clôturée"}[s.value],
            }
            for s in AlertStatus
        ],
        "severities": [
            {"value": "low", "label": "Faible"},
            {"value": "medium", "label": "Moyenne"},
            {"value": "high", "label": "Élevée"},
        ],
        "crops": [
            {"code": "maize", "label": "Maïs"},
            {"code": "tomato", "label": "Tomate"},
            {"code": "rice", "label": "Riz"},
            {"code": "pepper", "label": "Piment"},
            {"code": "soybean", "label": "Soja"},
            {"code": "cotton", "label": "Coton"},
        ],
        "regions": [
            "LITTORAL",
            "ZOU",
            "ATACORA",
            "COUFFO",
            "BORGOU",
            "PLATEAU",
            "MONO",
            "ATLANTIQUE",
        ],
        "rules": rule_catalogue(),
        "rule_set_version": RULE_SET_VERSION,
        "app_version": __version__,
    }


@router.get("/dashboard", response_model=DashboardStats, summary="Statistiques du tableau de bord")
def dashboard(
    db: Session = Depends(get_db),
    user: User = Depends(require_reader),
    settings: Settings = Depends(get_settings),
) -> DashboardStats:
    ids = accessible_farm_ids(db, user)

    farm_stmt = select(func.count(Farm.id))
    plot_stmt = select(func.count(Plot.id))
    area_stmt = select(func.coalesce(func.sum(Plot.area_ha), 0))
    if ids is not None:
        farm_stmt = farm_stmt.where(Farm.id.in_(ids))
        plot_stmt = plot_stmt.join(Farm, Farm.id == Plot.farm_id).where(Farm.id.in_(ids))
        area_stmt = area_stmt.join(Farm, Farm.id == Plot.farm_id).where(Farm.id.in_(ids))

    farms = int(db.scalar(farm_stmt) or 0)
    plots = int(db.scalar(plot_stmt) or 0)
    area = float(db.scalar(area_stmt) or 0)

    alert_stmt = (
        select(func.count(Alert.id))
        .join(Plot, Plot.id == Alert.plot_id)
        .join(Farm, Farm.id == Plot.farm_id)
        .where(Alert.status == AlertStatus.OPEN)
    )
    high_stmt = alert_stmt.where(Alert.severity == "high")
    if ids is not None:
        alert_stmt = alert_stmt.where(Farm.id.in_(ids))
        high_stmt = high_stmt.where(Farm.id.in_(ids))

    since = datetime.now(UTC) - timedelta(days=7)
    obs_stmt = (
        select(func.count(FieldObservation.id))
        .join(Plot, Plot.id == FieldObservation.plot_id)
        .join(Farm, Farm.id == Plot.farm_id)
        .where(FieldObservation.observed_at >= since)
    )
    if ids is not None:
        obs_stmt = obs_stmt.where(Farm.id.in_(ids))

    demo = bool(db.scalar(select(func.count(Plot.id)).where(Plot.is_demo.is_(True)).limit(1)) or 0)
    return DashboardStats(
        farms=farms,
        plots=plots,
        area_ha=round(area, 2),
        open_alerts=int(db.scalar(alert_stmt) or 0),
        high_severity_alerts=int(db.scalar(high_stmt) or 0),
        observations_last_7_days=int(db.scalar(obs_stmt) or 0),
        demo_data=demo,
    )


@router.get("/health-details", summary="Détails de configuration sans secret")
def health_details(
    _user: User = Depends(require_reader),
    settings: Settings = Depends(get_settings),
) -> dict:
    return {
        "version": __version__,
        "rule_set_version": RULE_SET_VERSION,
        "environment": settings.app_env,
        "display_timezone": settings.display_timezone,
        "weather_provider": settings.weather_provider,
        "weather_attribution": settings.weather_attribution,
        "demo_fallback_enabled": settings.weather_allow_demo_fallback,
        "indicators_window_days": settings.indicator_default_window_days,
        "today": date.today().isoformat(),
    }


@router.get("/crops-in-use", summary="Cultures et régions présentes dans les données")
def crops_in_use(
    db: Session = Depends(get_db),
    user: User = Depends(require_reader),
) -> dict:
    ids = accessible_farm_ids(db, user)
    stmt = select(CropCycle.crop_code, func.count(CropCycle.id)).join(Plot, Plot.id == CropCycle.plot_id)
    if ids is not None:
        stmt = stmt.join(Farm, Farm.id == Plot.farm_id).where(Farm.id.in_(ids))
    rows = db.execute(stmt.group_by(CropCycle.crop_code).order_by(CropCycle.crop_code)).all()
    reg_stmt = select(Farm.region, func.count(Plot.id)).join(Plot, Plot.farm_id == Farm.id)
    if ids is not None:
        reg_stmt = reg_stmt.where(Farm.id.in_(ids))
    regions = db.execute(reg_stmt.group_by(Farm.region).order_by(Farm.region)).all()
    return {
        "crops": [{"code": c, "count": int(n)} for c, n in rows],
        "regions": [{"region": r, "plot_count": int(n)} for r, n in regions],
    }
