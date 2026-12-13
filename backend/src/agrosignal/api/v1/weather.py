"""Météo : prévisions et historique par coordonnées, via adaptateur fournisseur."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from agrosignal.api.deps import get_weather
from agrosignal.config import Settings, get_settings
from agrosignal.db import get_db
from agrosignal.errors import ApiError
from agrosignal.models import User, WeatherRecord
from agrosignal.schemas import (
    Meta,
    WeatherForecastOut,
    WeatherHistoryOut,
    WeatherPointOut,
    WeatherStatusOut,
)
from agrosignal.security import require_reader
from agrosignal.services.weather import WeatherProviderError, WeatherService, location_key

router = APIRouter(prefix="/weather", tags=["Météo"])

MAX_RANGE_DAYS = 92


def _validate_coords(lat: float, lon: float) -> None:
    if not (-90 <= lat <= 90):
        raise ApiError("VALIDATION_ERROR", "La latitude doit être comprise entre -90 et 90.", 422)
    if not (-180 <= lon <= 180):
        raise ApiError("VALIDATION_ERROR", "La longitude doit être comprise entre -180 et 180.", 422)


@router.get(
    "/forecast",
    response_model=WeatherForecastOut,
    summary="Prévisions journalières pour des coordonnées",
    description=(
        "Source, horodatage de récupération, cache et mode dégradé sont systématiquement exposés. "
        "Attribution : Open-Meteo (CC BY 4.0)."
    ),
)
def get_forecast(
    lat: float = Query(..., ge=-90, le=90, description="Latitude WGS84"),
    lon: float = Query(..., ge=-180, le=180, description="Longitude WGS84"),
    days: int = Query(7, ge=1, le=16, description="Nombre de jours de prévision"),
    force_refresh: bool = Query(False),
    db: Session = Depends(get_db),
    _user: User = Depends(require_reader),
    weather: WeatherService = Depends(get_weather),
) -> WeatherForecastOut:
    _validate_coords(lat, lon)
    today = date.today()
    try:
        series = weather.get_series(
            db, lat, lon, today, today + timedelta(days=days - 1), force_refresh=force_refresh
        )
    except WeatherProviderError as exc:
        raise ApiError(
            "WEATHER_UNAVAILABLE",
            "Service météo indisponible et aucune donnée en cache pour cette localisation.",
            503,
        ) from exc
    return WeatherForecastOut(
        location_key=series.location_key,
        latitude=lat,
        longitude=lon,
        meta=Meta(**series.as_meta()),
        daily=[WeatherPointOut(**p) for p in _rows(series)],
    )


@router.get(
    "/history",
    response_model=WeatherHistoryOut,
    summary="Historique météo disponible (cache base + fournisseur)",
)
def get_history(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    start: date | None = Query(None, description="Début (défaut : J-14)"),
    end: date | None = Query(None, description="Fin (défaut : hier)"),
    force_refresh: bool = Query(False),
    db: Session = Depends(get_db),
    _user: User = Depends(require_reader),
    weather: WeatherService = Depends(get_weather),
) -> WeatherHistoryOut:
    _validate_coords(lat, lon)
    today = date.today()
    start = start or today - timedelta(days=14)
    end = end or today - timedelta(days=1)
    if end < start:
        raise ApiError("VALIDATION_ERROR", "La date de fin doit être postérieure à la date de début.", 422)
    if (end - start).days + 1 > MAX_RANGE_DAYS:
        raise ApiError("VALIDATION_ERROR", f"Période limitée à {MAX_RANGE_DAYS} jours.", 422)
    if end >= today:
        raise ApiError(
            "VALIDATION_ERROR",
            "L'historique concerne des jours révolus ; utilisez /weather/forecast pour le futur.",
            422,
        )
    try:
        series = weather.get_series(db, lat, lon, start, end, force_refresh=force_refresh)
    except WeatherProviderError as exc:
        raise ApiError(
            "WEATHER_UNAVAILABLE",
            "Service météo indisponible et aucune donnée en cache pour cette période.",
            503,
        ) from exc
    return WeatherHistoryOut(
        location_key=series.location_key,
        period={"start": start.isoformat(), "end": end.isoformat()},
        meta=Meta(**series.as_meta()),
        daily=[WeatherPointOut(**p) for p in _rows(series)],
    )


@router.get("/status", response_model=WeatherStatusOut, summary="État du service météo")
def weather_status(
    db: Session = Depends(get_db),
    _user: User = Depends(require_reader),
    settings: Settings = Depends(get_settings),
) -> WeatherStatusOut:
    cache_entries = int(db.scalar(select(func.count(WeatherRecord.id))) or 0)
    last_fetch = db.scalar(select(func.max(WeatherRecord.fetched_at)))
    synthetic_plots = int(
        db.scalar(
            select(func.count(func.distinct(WeatherRecord.location_key))).where(
                WeatherRecord.is_synthetic.is_(True)
            )
        )
        or 0
    )
    return WeatherStatusOut(
        provider=settings.weather_provider,
        configured=bool(settings.weather_base_url),
        last_fetch_at=last_fetch,
        cache_entries=cache_entries,
        degraded_plots=synthetic_plots,
    )


def _rows(series) -> list[dict]:
    return [
        {
            "date": p.day,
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


def _now() -> datetime:
    return datetime.now(UTC)


__all__ = ["location_key", "router"]
