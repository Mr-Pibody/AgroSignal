"""Service météo : adaptateur fournisseur, cache, persistance et mode dégradé.

Chaîne de résolution (documentée dans docs/ARCHITECTURE.md) :
1. cache mémoire court (TTL configurable) ;
2. cache base (``weather_records``) si la série demandée est déjà complète et assez récente ;
3. fournisseur Open-Meteo (timeout, 1 retry, quota/minute) ;
4. repli sur le cache base partiel (« dégradé »), puis sur le jeu de démonstration
   explicitement marqué synthétique.

Chaque retour porte : source, horodatage de récupération, indicateur prévision/observation,
attribution du fournisseur et drapeau ``is_synthetic``.
"""

from __future__ import annotations

import json
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol

import httpx
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from agrosignal.config import Settings
from agrosignal.domain.indicators import DailyWeather
from agrosignal.models import WeatherRecord, WeatherSource
from agrosignal.observability import logger

MAX_PAST_DAYS_FORECAST_API = 92
MAX_FORECAST_DAYS = 16


class WeatherProviderError(RuntimeError):
    """Le fournisseur est indisponible, lent ou a renvoyé une charge inutilisable."""


class WeatherQuotaError(WeatherProviderError):
    """Le quota local d'appels par minute est atteint."""


def location_key(lat: float, lon: float) -> str:
    """Clé de localisation stable à ~110 m près (3 décimales)."""
    return f"{float(lat):.3f},{float(lon):.3f}"


@dataclass
class ProviderSeries:
    points: list[DailyWeather]
    source: str
    attribution: str
    fetched_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    is_synthetic: bool = False


@dataclass
class WeatherSeries:
    """Résultat enrichi renvoyé aux endpoints météo."""

    points: list[DailyWeather]
    location_key: str
    source: str
    fetched_at: datetime
    cached: bool
    degraded: bool
    degraded_reason: str | None
    is_synthetic: bool
    attribution: str

    def as_meta(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "fetched_at": self.fetched_at.isoformat(),
            "cached": self.cached,
            "degraded": self.degraded,
            "degraded_reason": self.degraded_reason,
            "is_synthetic": self.is_synthetic,
            "attribution": self.attribution,
            "synthetic_warning": (
                "Données de démonstration synthétiques — ne pas interpréter comme des relevés réels."
                if self.is_synthetic
                else None
            ),
        }


class WeatherProvider(Protocol):
    name: str
    attribution: str

    def fetch_daily(self, lat: float, lon: float, start: date, end: date) -> ProviderSeries: ...


class OpenMeteoProvider:
    """Adaptateur Open-Meteo (prévisions + archive), sans clé API."""

    name = "open_meteo"

    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self.settings = settings
        self.attribution = settings.weather_attribution
        self._client = client
        self._calls: deque[float] = deque()
        self._cache: dict[str, tuple[float, ProviderSeries]] = {}

    # -- quota -------------------------------------------------------------
    def _guard_quota(self) -> None:
        now = time.monotonic()
        while self._calls and now - self._calls[0] > 60:
            self._calls.popleft()
        if len(self._calls) >= self.settings.weather_max_calls_per_minute:
            raise WeatherQuotaError("Quota local d'appels météo atteint (limite par minute).")
        self._calls.append(now)

    # -- http --------------------------------------------------------------
    def _get(self, url: str, params: dict[str, Any]) -> dict[str, Any]:
        attempts = 1 + max(0, self.settings.weather_max_retries)
        last_error: Exception | None = None
        for attempt in range(attempts):
            try:
                if self._client is not None:
                    resp = self._client.get(url, params=params, timeout=self.settings.weather_timeout_seconds)
                else:
                    with httpx.Client() as client:
                        resp = client.get(url, params=params, timeout=self.settings.weather_timeout_seconds)
                if resp.status_code == 429:
                    raise WeatherQuotaError("Fournisseur météo : quota dépassé (HTTP 429).")
                resp.raise_for_status()
                return resp.json()
            except WeatherQuotaError:
                raise
            except (httpx.HTTPError, ValueError) as exc:
                last_error = exc
                if attempt < attempts - 1:
                    time.sleep(0.4)
        raise WeatherProviderError(
            f"Fournisseur météo injoignable ({last_error.__class__.__name__ if last_error else 'erreur'})."
        )

    def fetch_daily(self, lat: float, lon: float, start: date, end: date) -> ProviderSeries:
        key = f"{location_key(lat, lon)}|{start.isoformat()}|{end.isoformat()}"
        now = time.monotonic()
        hit = self._cache.get(key)
        ttl = (
            self.settings.weather_cache_ttl_seconds
            if end >= date.today()
            else self.settings.weather_history_cache_ttl_seconds
        )
        if hit and now - hit[0] < ttl:
            return hit[1]

        self._guard_quota()
        today = date.today()
        days_back = (today - start).days
        days_ahead = (end - today).days

        daily_vars = ",".join(
            [
                "precipitation_sum",
                "temperature_2m_max",
                "temperature_2m_min",
                "relative_humidity_2m_mean",
                "wind_speed_10m_max",
            ]
        )

        if days_back <= MAX_PAST_DAYS_FORECAST_API and days_ahead <= MAX_FORECAST_DAYS:
            payload = self._get(
                self.settings.weather_base_url,
                {
                    "latitude": round(float(lat), 4),
                    "longitude": round(float(lon), 4),
                    "daily": daily_vars,
                    "timezone": "UTC",
                    "past_days": max(0, days_back),
                    "forecast_days": max(1, days_ahead + 1),
                },
            )
        else:
            # Historique plus ancien : API archive (pas de prévision).
            archive_end = min(end, today - timedelta(days=1))
            payload = self._get(
                self.settings.weather_archive_url,
                {
                    "latitude": round(float(lat), 4),
                    "longitude": round(float(lon), 4),
                    "start_date": start.isoformat(),
                    "end_date": archive_end.isoformat(),
                    "daily": daily_vars,
                    "timezone": "UTC",
                },
            )

        points = self._parse_daily(payload, start, end)
        if not points:
            raise WeatherProviderError("Le fournisseur météo a renvoyé une série vide.")
        series = ProviderSeries(points=points, source=self.name, attribution=self.attribution)
        self._cache[key] = (now, series)
        return series

    def _parse_daily(self, payload: dict[str, Any], start: date, end: date) -> list[DailyWeather]:
        daily = payload.get("daily") or {}
        times: list[str] = daily.get("time") or []
        out: list[DailyWeather] = []
        for idx, iso in enumerate(times):
            try:
                day = date.fromisoformat(iso)
            except ValueError:
                continue
            if not (start <= day <= end):
                continue

            def val(name: str, index: int = idx) -> float | None:
                arr = daily.get(name) or []
                if index >= len(arr):
                    return None
                v = arr[index]
                return None if v is None else float(v)

            out.append(
                DailyWeather(
                    day=day,
                    precipitation_mm=val("precipitation_sum"),
                    temperature_min=val("temperature_2m_min"),
                    temperature_max=val("temperature_2m_max"),
                    humidity_pct=val("relative_humidity_2m_mean"),
                    wind_speed_kmh=val("wind_speed_10m_max"),
                    forecast=day > date.today(),
                    source=self.name,
                    is_synthetic=False,
                )
            )
        return sorted(out, key=lambda p: p.day)


class DemoWeatherDataset:
    """Jeu météo de démonstration déterministe, explicitement synthétique.

    Les valeurs sont stockées en décalage de jours par rapport à une date de référence :
    le jeu reste donc utilisable quelle que soit la date d'exécution de la démo.
    """

    def __init__(self, path: Path, attribution: str) -> None:
        self.path = path
        self.attribution = attribution
        self._data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))

    @property
    def meta(self) -> dict[str, Any]:
        return self._data.get("meta", {})

    def locations(self) -> list[dict[str, Any]]:
        return self._data.get("locations", [])

    def nearest(self, lat: float, lon: float) -> dict[str, Any] | None:
        best: tuple[float, dict[str, Any]] | None = None
        for loc in self.locations():
            d = (loc["latitude"] - float(lat)) ** 2 + (loc["longitude"] - float(lon)) ** 2
            if best is None or d < best[0]:
                best = (d, loc)
        if best is None:
            return None
        return best[1]

    def series(self, lat: float, lon: float, start: date, end: date) -> ProviderSeries:
        loc = self.nearest(lat, lon)
        if loc is None:
            raise WeatherProviderError("Jeu de démonstration indisponible pour cette localisation.")
        today = date.today()
        points: list[DailyWeather] = []
        for row in loc["days"]:
            day = today + timedelta(days=int(row["offset"]))
            if not (start <= day <= end):
                continue
            points.append(
                DailyWeather(
                    day=day,
                    precipitation_mm=row.get("precipitation_mm"),
                    temperature_min=row.get("temperature_min"),
                    temperature_max=row.get("temperature_max"),
                    humidity_pct=row.get("humidity_pct"),
                    wind_speed_kmh=row.get("wind_speed_kmh"),
                    forecast=day > today,
                    source="demo_dataset",
                    is_synthetic=True,
                )
            )
        if not points:
            raise WeatherProviderError("Fenêtre demandée hors du jeu de démonstration.")
        return ProviderSeries(
            points=points,
            source="demo_dataset",
            attribution="Jeu de données de démonstration synthétique (aucune valeur réelle)",
            is_synthetic=True,
        )


class WeatherService:
    """Orchestration cache mémoire → base → fournisseur → repli démo."""

    def __init__(
        self,
        settings: Settings,
        provider: WeatherProvider | None = None,
        demo: DemoWeatherDataset | None = None,
    ) -> None:
        self.settings = settings
        self.provider = provider or OpenMeteoProvider(settings)
        self.demo = demo
        if self.demo is None and settings.weather_allow_demo_fallback:
            path = settings.demo_dataset_file
            if path.exists():
                self.demo = DemoWeatherDataset(path, settings.weather_attribution)

    # -- helpers -----------------------------------------------------------
    def _rows_from_db(self, db: Session, key: str, start: date, end: date) -> list[WeatherRecord]:
        stmt = (
            select(WeatherRecord)
            .where(
                WeatherRecord.location_key == key,
                WeatherRecord.observed_on >= start,
                WeatherRecord.observed_on <= end,
            )
            .order_by(WeatherRecord.observed_on)
        )
        rows = list(db.scalars(stmt))
        # Une seule valeur par jour : on privilégie la source non synthétique la plus récente.
        by_day: dict[date, WeatherRecord] = {}
        for row in rows:
            current = by_day.get(row.observed_on)
            if current is None:
                by_day[row.observed_on] = row
                continue
            if (current.is_synthetic and not row.is_synthetic) or (
                current.is_synthetic == row.is_synthetic and row.fetched_at > current.fetched_at
            ):
                by_day[row.observed_on] = row
        return [by_day[d] for d in sorted(by_day)]

    def _upsert(self, db: Session, key: str, series: ProviderSeries) -> None:
        try:
            source = WeatherSource(series.source)
        except ValueError:  # fournisseur non répertorié -> tracé comme saisie manuelle
            source = WeatherSource.MANUAL
        for p in series.points:
            stmt = select(WeatherRecord).where(
                WeatherRecord.location_key == key,
                WeatherRecord.observed_on == p.day,
                WeatherRecord.forecast_flag == bool(p.forecast),
                WeatherRecord.source == source,
            )
            row = db.scalar(stmt)
            if row is None:
                row = WeatherRecord(
                    location_key=key,
                    observed_on=p.day,
                    forecast_flag=bool(p.forecast),
                    source=source,
                )
                db.add(row)
            row.temperature_min = p.temperature_min
            row.temperature_max = p.temperature_max
            row.precipitation_mm = p.precipitation_mm
            row.humidity_pct = p.humidity_pct
            row.wind_speed_kmh = p.wind_speed_kmh
            row.is_synthetic = p.is_synthetic
            row.fetched_at = series.fetched_at
        db.flush()

    # -- API ---------------------------------------------------------------
    def get_series(
        self,
        db: Session,
        lat: float,
        lon: float,
        start: date,
        end: date,
        *,
        force_refresh: bool = False,
    ) -> WeatherSeries:
        key = location_key(lat, lon)
        if start > end:
            raise ValueError("Fenêtre météo invalide")

        if not force_refresh:
            cached_rows = self._rows_from_db(db, key, start, end)
            expected = (end - start).days + 1
            fresh_enough = all(
                (datetime.now(UTC) - _aware(r.fetched_at)).total_seconds()
                < self.settings.weather_cache_ttl_seconds
                for r in cached_rows
                if r.forecast_flag
            )
            if len(cached_rows) >= expected and fresh_enough:
                points = [self._to_point(r) for r in cached_rows]
                return self._series(points, key, cached=True, degraded=False, reason=None)

        try:
            fetched = self.provider.fetch_daily(lat, lon, start, end)
            self._upsert(db, key, fetched)
            db.commit()
            return self._series(
                fetched.points, key, cached=False, degraded=False, reason=None, series=fetched
            )
        except WeatherProviderError as exc:
            logger.warning(
                "weather_provider_unavailable",
                extra={"event": "weather_provider_unavailable"},
            )
            partial = self._rows_from_db(db, key, start, end)
            if partial:
                points = [self._to_point(r) for r in partial]
                return self._series(
                    points,
                    key,
                    cached=True,
                    degraded=True,
                    reason=f"Fournisseur indisponible ({exc.__class__.__name__}) — cache base utilisé.",
                )
            if self.demo is not None:
                demo = self.demo.series(lat, lon, start, end)
                self._upsert(db, key, demo)
                db.commit()
                return self._series(
                    demo.points,
                    key,
                    cached=False,
                    degraded=True,
                    reason="Fournisseur indisponible — jeu de démonstration synthétique utilisé.",
                    series=demo,
                )
            raise WeatherProviderError(str(exc)) from exc

    def _to_point(self, row: WeatherRecord) -> DailyWeather:
        return DailyWeather(
            day=row.observed_on,
            precipitation_mm=_f(row.precipitation_mm),
            temperature_min=_f(row.temperature_min),
            temperature_max=_f(row.temperature_max),
            humidity_pct=_f(row.humidity_pct),
            wind_speed_kmh=_f(row.wind_speed_kmh),
            forecast=row.forecast_flag,
            source=row.source.value,
            is_synthetic=row.is_synthetic,
        )

    def _series(
        self,
        points: list[DailyWeather],
        key: str,
        *,
        cached: bool,
        degraded: bool,
        reason: str | None,
        series: ProviderSeries | None = None,
    ) -> WeatherSeries:
        fetched_at = (
            series.fetched_at
            if series
            else max((datetime.now(UTC) for _ in points), default=datetime.now(UTC))
        )
        return WeatherSeries(
            points=points,
            location_key=key,
            source=series.source if series else (points[0].source if points else "unknown"),
            fetched_at=fetched_at,
            cached=cached,
            degraded=degraded,
            degraded_reason=reason,
            is_synthetic=bool(points) and all(p.is_synthetic for p in points),
            attribution=(
                series.attribution
                if series
                else (
                    "Jeu de démonstration synthétique"
                    if points and points[0].is_synthetic
                    else self.settings.weather_attribution
                )
            ),
        )

    def purge_location(self, db: Session, key: str) -> int:
        """Suppression explicite (RGPD/démo) de la série météo locale."""
        result = db.execute(delete(WeatherRecord).where(WeatherRecord.location_key == key))
        db.commit()
        return int(result.rowcount or 0)


def _f(value: Any) -> float | None:
    return None if value is None else float(value)


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


_service: WeatherService | None = None


def get_weather_service(settings: Settings | None = None) -> WeatherService:
    global _service
    if _service is None:
        from agrosignal.config import get_settings

        _service = WeatherService(settings or get_settings())
    return _service


def reset_weather_service() -> None:
    global _service
    _service = None
