"""Exports : journal CSV et rapport PDF par parcelle."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from agrosignal.api.deps import get_plot_for_user, get_weather
from agrosignal.config import Settings, get_settings
from agrosignal.db import get_db
from agrosignal.errors import ApiError
from agrosignal.models import Alert, FieldObservation, User
from agrosignal.schemas import Meta
from agrosignal.security import require_reader
from agrosignal.services import plots as plot_service
from agrosignal.services.reports import (
    build_pdf_report,
    csv_filename,
    observations_csv,
    pdf_filename,
)
from agrosignal.services.weather import WeatherService

router = APIRouter(prefix="/reports", tags=["Rapports"])


@router.get(
    "/plots/{plot_id}",
    summary="Exporter le journal d'une parcelle (CSV) ou un rapport lisible (PDF)",
    response_class=Response,
    responses={
        200: {
            "content": {"text/csv": {}, "application/pdf": {}},
            "description": "Fichier CSV (journal + alertes) ou PDF (rapport de parcelle).",
        }
    },
)
def export_plot_report(
    plot_id: uuid.UUID,
    format: str = Query("csv", pattern="^(csv|pdf)$", description="csv ou pdf"),
    delimiter: str = Query(";", max_length=1, description="Séparateur CSV (défaut « ; »)"),
    include_closed_alerts: bool = Query(True),
    db: Session = Depends(get_db),
    user: User = Depends(require_reader),
    settings: Settings = Depends(get_settings),
    weather_service: WeatherService = Depends(get_weather),
) -> Response:
    plot = get_plot_for_user(db, plot_id, user)

    obs_stmt = (
        select(FieldObservation)
        .where(FieldObservation.plot_id == plot.id)
        .order_by(FieldObservation.observed_at.desc())
        .limit(settings.max_csv_rows)
    )
    observations = list(db.scalars(obs_stmt))

    alert_stmt = select(Alert).where(Alert.plot_id == plot.id).order_by(Alert.created_at.desc())
    if not include_closed_alerts:
        alert_stmt = alert_stmt.where(Alert.status != "closed")
    alerts = list(db.scalars(alert_stmt))

    if format == "csv":
        content = observations_csv(
            plot,
            observations,
            alerts,
            delimiter=delimiter,
            timezone_label=settings.display_timezone,
        )
        return Response(
            content=content,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{csv_filename(plot)}"',
                "X-Data-Synthetic": "true" if plot.is_demo else "false",
            },
        )

    analysis = plot_service.analyse_plot(db, plot, settings, weather_service)
    content = build_pdf_report(
        plot=plot,
        cycle=plot.active_cycle,
        indicators=analysis.indicators,
        alerts=alerts,
        observations=observations,
        weather_meta=Meta(**analysis.series.as_meta()).model_dump(mode="json"),
        generated_at=datetime.now(UTC),
    )
    return Response(
        content=content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{pdf_filename(plot)}"',
            "X-Data-Synthetic": "true" if plot.is_demo else "false",
        },
    )


@router.get(
    "/alerts",
    summary="Exporter les alertes filtrées (CSV)",
    response_class=Response,
)
def export_alerts(
    status_filter: str | None = Query(None, alias="status", pattern="^(open|acknowledged|closed)$"),
    db: Session = Depends(get_db),
    user: User = Depends(require_reader),
    settings: Settings = Depends(get_settings),
) -> Response:
    from agrosignal.api.v1.alerts import _base_stmt

    stmt = _base_stmt(user, db)
    if status_filter:
        stmt = stmt.where(Alert.status == status_filter)
    rows = list(db.scalars(stmt.order_by(Alert.created_at.desc()).limit(settings.max_csv_rows)))

    import csv as _csv
    import io

    buf = io.StringIO()
    writer = _csv.writer(buf, delimiter=";", lineterminator="\r\n")
    writer.writerow(["# AgroSignal — export des alertes"])
    writer.writerow(
        [
            "alerte_id",
            "parcelle",
            "exploitation",
            "code_regle",
            "version",
            "gravite",
            "statut",
            "titre",
            "fenetre_debut",
            "fenetre_fin",
            "creee_le_utc",
            "note_resolution",
        ]
    )
    for a in rows:
        writer.writerow(
            [
                str(a.id),
                a.plot.name if a.plot else "",
                a.plot.farm.name if a.plot and a.plot.farm else "",
                a.rule_code,
                a.rule_version,
                a.severity,
                a.status.value,
                a.title,
                a.window_start.isoformat(),
                a.window_end.isoformat(),
                a.created_at.strftime("%Y-%m-%d %H:%M UTC"),
                (a.resolution_note or "").replace("\n", " "),
            ]
        )
    payload = ("\ufeff" + buf.getvalue()).encode("utf-8")
    filename = f"agrosignal-alertes-{date.today().isoformat()}.csv"
    return Response(
        content=payload,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


__all__ = ["ApiError", "router"]
