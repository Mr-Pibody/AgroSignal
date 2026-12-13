"""Service parcelle : assemblage météo + observations + indicateurs + alertes."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from agrosignal.config import Settings
from agrosignal.domain import risk_rules
from agrosignal.domain.indicators import (
    DailyWeather,
    DateWindow,
    Indicator,
    Thresholds,
    compute_indicators,
)
from agrosignal.domain.risk_rules import AlertCandidate, ObservationSnapshot, RuleContext
from agrosignal.errors import not_found
from agrosignal.models import Alert, AlertStatus, FieldObservation, Plot, WeatherRecord
from agrosignal.services.weather import WeatherSeries, WeatherService, location_key


@dataclass
class PlotAnalysis:
    plot: Plot
    observed_window: DateWindow
    forecast_window: DateWindow
    series: WeatherSeries
    indicators: list[Indicator]
    indicator_map: dict[str, Any]
    thresholds: Thresholds
    observations: list[ObservationSnapshot]


def build_thresholds(settings: Settings) -> Thresholds:
    return risk_rules.thresholds_from_settings(settings)


def get_plot_or_404(db: Session, plot_id) -> Plot:
    plot = db.get(Plot, plot_id)
    if plot is None:
        raise not_found("Parcelle")
    return plot


def observations_as_snapshots(rows: list[FieldObservation]) -> list[ObservationSnapshot]:
    return [
        ObservationSnapshot(
            id=str(o.id),
            observed_at=o.observed_at,
            observation_type=o.observation_type.value,
            value=dict(o.value_json or {}),
            notes=o.notes,
        )
        for o in rows
    ]


def recent_observations(db: Session, plot_id, since: date) -> list[FieldObservation]:
    stmt = (
        select(FieldObservation)
        .where(FieldObservation.plot_id == plot_id)
        .where(FieldObservation.observed_at >= since)
        .order_by(FieldObservation.observed_at.desc())
    )
    return list(db.scalars(stmt))


def analyse_plot(
    db: Session,
    plot: Plot,
    settings: Settings,
    weather_service: WeatherService,
    *,
    window_days: int | None = None,
    today: date | None = None,
    force_refresh: bool = False,
) -> PlotAnalysis:
    today = today or date.today()
    window_days = window_days or settings.indicator_default_window_days
    observed_window = DateWindow(today - timedelta(days=window_days), today - timedelta(days=1))
    forecast_window = DateWindow(today, today + timedelta(days=2))

    series = weather_service.get_series(
        db,
        float(plot.latitude),
        float(plot.longitude),
        observed_window.start,
        forecast_window.end,
        force_refresh=force_refresh,
    )
    thresholds = build_thresholds(settings)
    indicators = compute_indicators(series.points, observed_window, forecast_window, thresholds)
    indicator_map = {i.code: i.value for i in indicators}

    obs_rows = recent_observations(db, plot.id, today - timedelta(days=14))
    return PlotAnalysis(
        plot=plot,
        observed_window=observed_window,
        forecast_window=forecast_window,
        series=series,
        indicators=indicators,
        indicator_map=indicator_map,
        thresholds=thresholds,
        observations=observations_as_snapshots(obs_rows),
    )


def build_rule_context(analysis: PlotAnalysis, today: date | None = None) -> RuleContext:
    plot = analysis.plot
    crop_label = None
    if plot.active_cycle is not None:
        crop_label = plot.active_cycle.crop_code
    return RuleContext(
        plot_name=plot.name,
        crop_label=crop_label,
        today=today or date.today(),
        observed_window=analysis.observed_window,
        forecast_window=analysis.forecast_window,
        points=analysis.series.points,
        indicators=analysis.indicator_map,
        observations=analysis.observations,
        thresholds=analysis.thresholds,
    )


def upsert_alerts(db: Session, plot_id, candidates: list[AlertCandidate]) -> list[Alert]:
    """Persiste les alertes de façon idempotente sur (parcelle, règle, fenêtre)."""
    touched: list[Alert] = []
    for cand in candidates:
        existing = db.scalar(
            select(Alert).where(
                Alert.plot_id == plot_id,
                Alert.rule_code == cand.rule_code,
                Alert.window_start == cand.window_start,
                Alert.window_end == cand.window_end,
            )
        )
        if existing is not None:
            existing.title = cand.title
            existing.explanation = cand.explanation
            existing.evidence_json = cand.evidence
            existing.severity = cand.severity
            existing.rule_version = cand.rule_version
            existing.suggested_checks = cand.suggested_checks
            touched.append(existing)
            continue
        alert = Alert(
            plot_id=plot_id,
            rule_code=cand.rule_code,
            rule_version=cand.rule_version,
            severity=cand.severity,
            status=AlertStatus.OPEN,
            title=cand.title,
            explanation=cand.explanation,
            evidence_json=cand.evidence,
            window_start=cand.window_start,
            window_end=cand.window_end,
            suggested_checks=cand.suggested_checks,
        )
        db.add(alert)
        touched.append(alert)
    db.flush()
    return touched


def refresh_plot_alerts(
    db: Session,
    plot: Plot,
    settings: Settings,
    weather_service: WeatherService,
    *,
    today: date | None = None,
    force_refresh: bool = False,
) -> tuple[PlotAnalysis, list[Alert]]:
    analysis = analyse_plot(db, plot, settings, weather_service, today=today, force_refresh=force_refresh)
    ctx = build_rule_context(analysis, today=today)
    candidates = risk_rules.evaluate_rules(ctx)
    alerts = upsert_alerts(db, plot.id, candidates)
    db.commit()
    return analysis, alerts


def plot_weather_meta(series: WeatherSeries) -> dict[str, Any]:
    return series.as_meta()


def series_rows(series: WeatherSeries) -> list[dict[str, Any]]:
    return [
        {
            "date": p.day.isoformat(),
            "precipitation_mm": p.precipitation_mm,
            "temperature_min": p.temperature_min,
            "temperature_max": p.temperature_max,
            "humidity_pct": p.humidity_pct,
            "wind_speed_kmh": p.wind_speed_kmh,
            "forecast": p.forecast,
            "source": p.source,
            "is_synthetic": p.is_synthetic,
        }
        for p in series.points
    ]


def purge_plot_weather(db: Session, plot: Plot) -> int:
    key = location_key(float(plot.latitude), float(plot.longitude))
    from sqlalchemy import delete

    result = db.execute(delete(WeatherRecord).where(WeatherRecord.location_key == key))
    db.commit()
    return int(result.rowcount or 0)


def points_for_plot(db: Session, plot: Plot, start: date, end: date) -> list[DailyWeather]:
    """Lecture directe du cache météo en base (sans appel réseau)."""
    rows = db.scalars(
        select(WeatherRecord)
        .where(WeatherRecord.location_key == location_key(float(plot.latitude), float(plot.longitude)))
        .where(WeatherRecord.observed_on >= start)
        .where(WeatherRecord.observed_on <= end)
        .order_by(WeatherRecord.observed_on)
    )
    return [
        DailyWeather(
            day=r.observed_on,
            precipitation_mm=None if r.precipitation_mm is None else float(r.precipitation_mm),
            temperature_min=None if r.temperature_min is None else float(r.temperature_min),
            temperature_max=None if r.temperature_max is None else float(r.temperature_max),
            humidity_pct=None if r.humidity_pct is None else float(r.humidity_pct),
            wind_speed_kmh=None if r.wind_speed_kmh is None else float(r.wind_speed_kmh),
            forecast=r.forecast_flag,
            source=r.source.value,
            is_synthetic=r.is_synthetic,
        )
        for r in rows
    ]
