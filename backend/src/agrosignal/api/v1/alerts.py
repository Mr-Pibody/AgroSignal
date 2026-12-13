"""Centre d'alertes : liste filtrable, détail explicable, acquittement et clôture."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from agrosignal.api.deps import (
    PageParams,
    accessible_farm_ids,
    get_plot_for_user,
    get_weather,
    page_params,
    paginate,
)
from agrosignal.api.v1.plots import alert_out
from agrosignal.config import Settings, get_settings
from agrosignal.db import get_db
from agrosignal.domain.risk_rules import rule_catalogue
from agrosignal.errors import ApiError, not_found
from agrosignal.models import Alert, AlertSeverity, AlertStatus, Farm, Plot, User
from agrosignal.schemas import (
    AlertOut,
    AlertRefreshResult,
    AlertUpdate,
    Page,
    RuleOut,
)
from agrosignal.security import require_operator, require_reader
from agrosignal.services import plots as plot_service
from agrosignal.services.weather import WeatherService

router = APIRouter(prefix="/alerts", tags=["Alertes"])


def _base_stmt(user: User, db: Session):
    stmt = select(Alert).join(Plot, Plot.id == Alert.plot_id).join(Farm, Farm.id == Plot.farm_id)
    ids = accessible_farm_ids(db, user)
    if ids is not None:
        stmt = stmt.where(Plot.farm_id.in_(ids)) if ids else stmt.where(False)
    return stmt


@router.get("", response_model=Page[AlertOut], summary="Lister les alertes (filtres + pagination)")
def list_alerts(
    params: PageParams = Depends(page_params),
    status_filter: AlertStatus | None = Query(None, alias="status"),
    severity: AlertSeverity | None = Query(None),
    plot_id: uuid.UUID | None = Query(None),
    farm_id: uuid.UUID | None = Query(None),
    rule_code: str | None = Query(None, max_length=60),
    date_from: datetime | None = Query(None),
    date_to: datetime | None = Query(None),
    db: Session = Depends(get_db),
    user: User = Depends(require_reader),
) -> Page[AlertOut]:
    stmt = _base_stmt(user, db)
    if status_filter is not None:
        stmt = stmt.where(Alert.status == status_filter)
    if severity is not None:
        stmt = stmt.where(Alert.severity == severity)
    if plot_id is not None:
        stmt = stmt.where(Alert.plot_id == plot_id)
    if farm_id is not None:
        stmt = stmt.where(Plot.farm_id == farm_id)
    if rule_code:
        stmt = stmt.where(Alert.rule_code == rule_code.strip().upper())
    if date_from is not None:
        stmt = stmt.where(Alert.created_at >= date_from)
    if date_to is not None:
        stmt = stmt.where(Alert.created_at <= date_to)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = list(
        db.scalars(
            stmt.order_by(Alert.created_at.desc()).offset(params.offset).limit(params.page_size)
        ).unique()
    )
    return Page[AlertOut](**paginate(params.page, params.page_size, total, [alert_out(a) for a in rows]))


@router.get("/rules", response_model=list[RuleOut], summary="Catalogue des règles actives")
def get_rules(_user: User = Depends(require_reader)) -> list[RuleOut]:
    return [RuleOut(**rule) for rule in rule_catalogue()]


@router.get("/{alert_id}", response_model=AlertOut, summary="Détail d'une alerte avec explication")
def get_alert(
    alert_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(require_reader),
) -> AlertOut:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise not_found("Alerte")
    ids = accessible_farm_ids(db, user)
    if ids is not None and alert.plot.farm_id not in ids:
        raise not_found("Alerte")
    return alert_out(alert)


@router.patch(
    "/{alert_id}",
    response_model=AlertOut,
    summary="Acquitter ou clôturer une alerte",
    description="Acquittement : horodaté et attribué. Clôture : un commentaire est obligatoire.",
)
def update_alert(
    alert_id: uuid.UUID,
    payload: AlertUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_operator),
) -> AlertOut:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise not_found("Alerte")
    ids = accessible_farm_ids(db, user)
    if ids is not None and alert.plot.farm_id not in ids:
        raise not_found("Alerte")

    now = datetime.now(UTC)
    if payload.status == AlertStatus.OPEN and alert.status != AlertStatus.OPEN:
        raise ApiError(
            "CONFLICT",
            "Une alerte acquittée ou clôturée ne peut pas être réouverte ; attendez le "
            "prochain rafraîchissement de la règle.",
            409,
        )
    if payload.status == AlertStatus.ACKNOWLEDGED:
        if alert.status == AlertStatus.CLOSED:
            raise ApiError("CONFLICT", "Une alerte clôturée ne peut pas être acquittée.", 409)
        alert.status = AlertStatus.ACKNOWLEDGED
        alert.acknowledged_at = now
        alert.acknowledged_by = user.id
    elif payload.status == AlertStatus.CLOSED:
        alert.status = AlertStatus.CLOSED
        alert.closed_at = now
        if alert.acknowledged_at is None:
            alert.acknowledged_at = now
            alert.acknowledged_by = user.id
    if payload.resolution_note is not None:
        alert.resolution_note = payload.resolution_note.strip()
    db.commit()
    db.refresh(alert)
    return alert_out(alert)


@router.post(
    "/plots/{plot_id}/refresh",
    response_model=AlertRefreshResult,
    summary="Réévaluer les règles d'une parcelle (idempotent)",
    description=(
        "Réévalue toutes les règles sur la fenêtre courante. Une alerte déjà existante pour "
        "la même (parcelle, règle, fenêtre) est mise à jour, jamais dupliquée."
    ),
)
def refresh_plot_alerts(
    plot_id: uuid.UUID,
    force_refresh: bool = Query(False),
    db: Session = Depends(get_db),
    user: User = Depends(require_operator),
    settings: Settings = Depends(get_settings),
    weather_service: WeatherService = Depends(get_weather),
) -> AlertRefreshResult:
    plot = get_plot_for_user(db, plot_id, user)
    _analysis, alerts = plot_service.refresh_plot_alerts(
        db, plot, settings, weather_service, force_refresh=force_refresh
    )
    open_count = int(
        db.scalar(
            select(func.count(Alert.id)).where(Alert.plot_id == plot.id, Alert.status == AlertStatus.OPEN)
        )
        or 0
    )
    return AlertRefreshResult(
        plot_id=plot.id,
        evaluated_at=datetime.now(UTC),
        triggered=len(alerts),
        total_open=open_count,
        alerts=[alert_out(a) for a in alerts],
    )


@router.get(
    "/summary/counts",
    response_model=dict,
    summary="Compteurs d'alertes par statut et gravité",
    include_in_schema=True,
)
def alert_counts(
    db: Session = Depends(get_db),
    user: User = Depends(require_reader),
) -> dict:
    stmt = _base_stmt(user, db)
    sub = stmt.subquery()
    rows = db.execute(
        select(sub.c.status, sub.c.severity, func.count()).group_by(sub.c.status, sub.c.severity)
    ).all()
    by_status: dict[str, int] = {}
    by_severity: dict[str, int] = {}
    for st, sev, cnt in rows:
        key = st.value if hasattr(st, "value") else str(st)
        by_status[key] = by_status.get(key, 0) + int(cnt)
        if key != "closed":
            sk = sev.value if hasattr(sev, "value") else str(sev)
            by_severity[sk] = by_severity.get(sk, 0) + int(cnt)
    return {"by_status": by_status, "by_severity_open": by_severity}


__all__ = ["router", "status"]
