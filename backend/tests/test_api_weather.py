"""Tests — météo : fournisseur, cache, mode dégradé, indicateurs et provenance."""

from __future__ import annotations

from datetime import date, timedelta

import httpx
import pytest
from tests.conftest import FakeProvider

from agrosignal.config import get_settings
from agrosignal.services.weather import (
    DemoWeatherDataset,
    OpenMeteoProvider,
    WeatherProviderError,
    WeatherQuotaError,
    WeatherService,
    location_key,
)


def test_forecast_endpoint_exposes_provenance(client, auth_headers):
    headers = auth_headers("reader")
    resp = client.get("/api/v1/weather/forecast?lat=7.0&lon=2.0&days=5", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["meta"]["source"] == "manual"
    assert body["meta"]["is_synthetic"] is False
    assert body["meta"]["attribution"]
    assert len(body["daily"]) == 5
    assert all("forecast" in row and "source" in row for row in body["daily"])


def test_forecast_rejects_invalid_coordinates(client, auth_headers):
    headers = auth_headers("reader")
    assert client.get("/api/v1/weather/forecast?lat=100&lon=2", headers=headers).status_code == 422
    assert client.get("/api/v1/weather/forecast?lat=6&lon=200", headers=headers).status_code == 422


def test_history_endpoint_rejects_future_dates(client, auth_headers):
    headers = auth_headers("reader")
    future = (date.today() + timedelta(days=5)).isoformat()
    resp = client.get(f"/api/v1/weather/history?lat=7&lon=2&start=2026-01-01&end={future}", headers=headers)
    assert resp.status_code == 422


def test_history_returns_cached_points(client, auth_headers):
    headers = auth_headers("reader")
    start = (date.today() - timedelta(days=10)).isoformat()
    end = (date.today() - timedelta(days=1)).isoformat()
    resp = client.get(f"/api/v1/weather/history?lat=7&lon=2&start={start}&end={end}", headers=headers)
    assert resp.status_code == 200
    assert len(resp.json()["daily"]) == 10


def test_indicators_endpoint_lists_formulas_and_thresholds(client, farm_and_plot):
    headers = farm_and_plot["headers"]
    plot_id = farm_and_plot["plot"]["id"]
    resp = client.get(f"/api/v1/plots/{plot_id}/indicators?window_days=14", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["period"]["start"] and body["period"]["end"]
    assert body["meta"]["source"] == "manual"
    codes = {i["code"] for i in body["indicators"]}
    assert {"rain_sum_mm", "consecutive_dry_days", "thermal_amplitude_avg_c"} <= codes
    for indicator in body["indicators"]:
        assert indicator["formula"]
        assert indicator["unit"]
        assert "missing_days" in indicator
    assert "à valider localement" in body["thresholds"]["disclaimer"]


def test_indicators_recompute_from_known_data(client, farm_and_plot):
    """Le faux fournisseur produit 1 jour à 5 mm puis 13 jours secs sur 14 jours."""
    headers = farm_and_plot["headers"]
    plot_id = farm_and_plot["plot"]["id"]
    body = client.get(f"/api/v1/plots/{plot_id}/indicators?window_days=14", headers=headers).json()
    by_code = {i["code"]: i for i in body["indicators"]}
    assert by_code["rain_sum_mm"]["value"] == 5.0
    assert by_code["consecutive_dry_days"]["value"] == 13
    assert by_code["data_coverage_pct"]["value"] == 100.0
    assert by_code["forecast_rain_mm"]["value"] == 54.0  # 3 x 18 mm


def test_degraded_mode_uses_demo_dataset(client, farm_and_plot, app):
    """Fournisseur en panne + aucune donnée en cache -> repli explicite sur la démo."""
    from agrosignal.api import deps

    settings = get_settings()
    broken = WeatherService(settings, provider=FakeProvider(fail=True))
    app.dependency_overrides[deps.get_weather] = lambda: broken

    headers = farm_and_plot["headers"]
    plot_id = farm_and_plot["plot"]["id"]
    resp = client.get(f"/api/v1/plots/{plot_id}/indicators", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["meta"]["degraded"] is True
    assert body["meta"]["is_synthetic"] is True
    assert body["meta"]["degraded_reason"]
    assert body["meta"]["synthetic_warning"]


def test_cached_data_used_when_provider_fails(client, farm_and_plot, app):
    """Le cache base prend le relais si le fournisseur tombe après un premier appel réussi."""
    from agrosignal.api import deps

    headers = farm_and_plot["headers"]
    plot_id = farm_and_plot["plot"]["id"]

    healthy = client.get(f"/api/v1/plots/{plot_id}/indicators", headers=headers).json()
    assert healthy["meta"]["degraded"] is False

    app.dependency_overrides[deps.get_weather] = lambda: WeatherService(
        get_settings(), provider=FakeProvider(fail=True), demo=None
    )
    fallback = client.get(f"/api/v1/plots/{plot_id}/indicators", headers=headers)
    assert fallback.status_code == 200
    body = fallback.json()
    # Sans repli démo, la donnée servie est celle du cache base
    assert body["meta"]["cached"] is True or body["meta"]["degraded"] is True
    assert body["indicators"][0]["value"] is not None


def test_weather_status_endpoint(client, farm_and_plot):
    headers = farm_and_plot["headers"]
    client.get(f"/api/v1/plots/{farm_and_plot['plot']['id']}/indicators", headers=headers)
    status = client.get("/api/v1/weather/status", headers=headers).json()
    assert status["provider"]
    assert status["cache_entries"] >= 1
    assert status["last_fetch_at"]


# --------------------------------------------------------------------------- #
# Adaptateur Open-Meteo (sans réseau, via un client HTTP factice)
# --------------------------------------------------------------------------- #
class _StubResponse:
    def __init__(self, payload: dict, status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code
        self._text = str(payload)

    def json(self) -> dict:
        return self._payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("erreur", request=None, response=None)

    @property
    def text(self) -> str:
        return self._text


class _StubClient:
    def __init__(self, response: _StubResponse | None = None, *, raise_timeout: bool = False) -> None:
        self.response = response
        self.raise_timeout = raise_timeout
        self.calls = 0

    def get(self, url, params=None, timeout=None):
        self.calls += 1
        if self.raise_timeout:
            raise httpx.ConnectTimeout("timeout")
        return self.response


def _payload(days: int = 3) -> dict:
    today = date.today()
    return {
        "daily": {
            "time": [(today + timedelta(days=i)).isoformat() for i in range(days)],
            "precipitation_sum": [1.0] * days,
            "temperature_2m_max": [30.0] * days,
            "temperature_2m_min": [22.0] * days,
            "relative_humidity_2m_mean": [70.0] * days,
            "wind_speed_10m_max": [10.0] * days,
        }
    }


def test_open_meteo_provider_parses_daily_payload():
    provider = OpenMeteoProvider(get_settings(), client=_StubClient(_StubResponse(_payload(3))))
    series = provider.fetch_daily(6.4, 2.4, date.today(), date.today() + timedelta(days=2))
    assert series.source == "open_meteo"
    assert len(series.points) == 3
    assert series.points[0].precipitation_mm == 1.0
    assert series.points[0].forecast is False  # aujourd'hui = observation côté API


def test_open_meteo_provider_raises_on_timeout():
    provider = OpenMeteoProvider(get_settings(), client=_StubClient(raise_timeout=True))
    with pytest.raises(WeatherProviderError):
        provider.fetch_daily(6.4, 2.4, date.today(), date.today() + timedelta(days=2))


def test_open_meteo_provider_retries_then_fails():
    client = _StubClient(raise_timeout=True)
    provider = OpenMeteoProvider(get_settings(), client=client)
    with pytest.raises(WeatherProviderError):
        provider.fetch_daily(6.4, 2.4, date.today(), date.today() + timedelta(days=2))
    assert client.calls == 1 + get_settings().weather_max_retries


def test_open_meteo_quota_guard():
    settings = get_settings()
    provider = OpenMeteoProvider(settings, client=_StubClient(_StubResponse(_payload(2))))
    # Épuise le quota autorisé par minute
    for i in range(settings.weather_max_calls_per_minute):
        provider._calls.append(10_000_000.0 + i)
    with pytest.raises(WeatherQuotaError):
        provider.fetch_daily(6.4, 2.4, date.today(), date.today() + timedelta(days=1))


def test_demo_dataset_is_marked_synthetic_and_offset_based():
    settings = get_settings()
    demo = DemoWeatherDataset(settings.demo_dataset_file, settings.weather_attribution)
    assert demo.meta["synthetic"] is True
    series = demo.series(6.3654, 2.4183, date.today() - timedelta(days=5), date.today() + timedelta(days=2))
    assert series.is_synthetic is True
    assert all(p.is_synthetic for p in series.points)
    assert all(p.source == "demo_dataset" for p in series.points)
    assert min(p.day for p in series.points) >= date.today() - timedelta(days=5)


def test_location_key_is_stable_and_rounded():
    assert location_key(6.36541, 2.41831) == "6.365,2.418"
    assert location_key(6.36549, 2.41849) == location_key(6.36541, 2.41831)
