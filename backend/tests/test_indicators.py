"""Tests unitaires des calculs d'indicateurs — cas limites inclus."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from agrosignal.domain.indicators import (
    DailyWeather,
    DateWindow,
    Thresholds,
    compute_indicators,
    consecutive_dry_days,
    index_by_day,
    rain_sum,
    thermal_amplitude,
)

TODAY = date(2026, 12, 4)


def series(n_observed: int, *, precip: list[float] | None = None) -> list[DailyWeather]:
    """Série de n jours observés (finissant hier) + 3 jours de prévision."""
    points: list[DailyWeather] = []
    start = TODAY - timedelta(days=n_observed)
    for i in range(n_observed):
        day = start + timedelta(days=i)
        value = precip[i] if precip else 0.0
        points.append(
            DailyWeather(
                day=day,
                precipitation_mm=value,
                temperature_min=20.0,
                temperature_max=30.0,
                source="test",
            )
        )
    for i in range(3):
        points.append(
            DailyWeather(
                day=TODAY + timedelta(days=i),
                precipitation_mm=10.0,
                temperature_min=21.0,
                temperature_max=35.0,
                forecast=True,
                source="test",
            )
        )
    return points


def test_date_window_validation():
    with pytest.raises(ValueError):
        DateWindow(date(2026, 1, 2), date(2026, 1, 1))
    window = DateWindow(date(2026, 1, 1), date(2026, 1, 10))
    assert window.day_count == 10
    assert len(window.days()) == 10
    assert window.as_dict() == {"start": "2026-01-01", "end": "2026-01-10"}


def test_rain_sum_ignores_missing_values_and_never_fills_zero():
    points = [
        DailyWeather(day=date(2026, 1, 1), precipitation_mm=10.0),
        DailyWeather(day=date(2026, 1, 3), precipitation_mm=5.0),
    ]
    assert rain_sum(points) == 15.0
    assert rain_sum([]) is None


def test_dry_spell_counts_backwards_and_stops_on_missing_day():
    window = DateWindow(TODAY - timedelta(days=6), TODAY - timedelta(days=1))
    # Les 5 derniers jours sont secs, le plus ancien jour de la fenêtre est manquant.
    points = [
        DailyWeather(day=window.start + timedelta(days=i), precipitation_mm=0.0)
        for i in range(1, window.day_count)
    ]
    days, first, truncated = consecutive_dry_days(points, window, 0.5)
    assert days == 5
    assert first == window.start + timedelta(days=1)
    assert truncated is True  # le jour manquant interrompt le décompte

    full = [DailyWeather(day=d, precipitation_mm=0.0) for d in window.days()]
    days_full, sixth, truncated_full = consecutive_dry_days(full, window, 0.5)
    assert days_full == 6
    assert sixth == window.start
    assert truncated_full is False


def test_dry_spell_stops_at_first_rainy_day():
    window = DateWindow(TODAY - timedelta(days=4), TODAY - timedelta(days=1))
    points = [
        DailyWeather(day=window.start, precipitation_mm=0.0),
        DailyWeather(day=window.start + timedelta(days=1), precipitation_mm=0.0),
        DailyWeather(day=window.start + timedelta(days=2), precipitation_mm=12.0),
        DailyWeather(day=window.start + timedelta(days=3), precipitation_mm=0.0),
    ]
    days, _first, _trunc = consecutive_dry_days(points, window, 0.5)
    assert days == 1


def test_thermal_amplitude_requires_both_bounds():
    points = [
        DailyWeather(day=date(2026, 1, 1), temperature_min=20.0, temperature_max=32.0),
        DailyWeather(day=date(2026, 1, 2), temperature_min=None, temperature_max=31.0),
        DailyWeather(day=date(2026, 1, 3), temperature_min=22.0, temperature_max=30.0),
    ]
    assert thermal_amplitude(points) == 10.0  # (12 + 8) / 2


def test_index_by_day_keeps_last_value():
    d = date(2026, 1, 1)
    indexed = index_by_day(
        [DailyWeather(day=d, precipitation_mm=1.0), DailyWeather(day=d, precipitation_mm=4.0)]
    )
    assert indexed[d].precipitation_mm == 4.0


def test_compute_indicators_reports_missing_days_explicitly():
    window = DateWindow(TODAY - timedelta(days=14), TODAY - timedelta(days=1))
    forecast = DateWindow(TODAY, TODAY + timedelta(days=2))
    # Données pour 10 jours seulement : 4 jours manquants
    points = [
        DailyWeather(
            day=window.start + timedelta(days=i),
            precipitation_mm=2.0,
            temperature_min=21.0,
            temperature_max=31.0,
            source="test",
        )
        for i in range(10)
    ] + [
        DailyWeather(
            day=TODAY + timedelta(days=i),
            precipitation_mm=12.0,
            forecast=True,
            source="test",
        )
        for i in range(3)
    ]
    result = {i.code: i for i in compute_indicators(points, window, forecast, Thresholds())}

    assert result["rain_sum_mm"].value == 20.0
    assert result["rain_sum_mm"].missing_days == 4
    assert len(result["rain_sum_mm"].missing_dates) == 4
    assert result["data_coverage_pct"].value == pytest.approx(71.4, abs=0.1)
    assert result["forecast_rain_mm"].value == 36.0
    assert result["rain_deficit_mm"].value == 0.0  # 20 - 20 (référence par défaut)
    # Les indicateurs sont traçables : formule, période, source
    assert result["rain_sum_mm"].formula and result["rain_sum_mm"].window.start
    assert result["rain_sum_mm"].source == "test"


def test_compute_indicators_handles_empty_series():
    window = DateWindow(TODAY - timedelta(days=5), TODAY - timedelta(days=1))
    forecast = DateWindow(TODAY, TODAY + timedelta(days=2))
    out = {i.code: i for i in compute_indicators([], window, forecast, Thresholds())}
    assert out["rain_sum_mm"].value is None
    assert out["data_coverage_pct"].value == 0.0
    assert out["rain_sum_mm"].source == "aucune"


def test_heat_days_use_configured_threshold():
    window = DateWindow(TODAY - timedelta(days=3), TODAY - timedelta(days=1))
    forecast = DateWindow(TODAY, TODAY + timedelta(days=2))
    points = [
        DailyWeather(day=window.start + timedelta(days=i), temperature_max=t)
        for i, t in enumerate([35.0, 39.0, 40.5])
    ]
    out = {i.code: i for i in compute_indicators(points, window, forecast, Thresholds(heat_max_c=38.0))}
    assert out["heat_days"].value == 2
    out2 = {i.code: i for i in compute_indicators(points, window, forecast, Thresholds(heat_max_c=41.0))}
    assert out2["heat_days"].value == 0


def test_all_indicators_carry_window_and_provenance():
    points = series(14)
    window = DateWindow(TODAY - timedelta(days=14), TODAY - timedelta(days=1))
    forecast = DateWindow(TODAY, TODAY + timedelta(days=2))
    for ind in compute_indicators(points, window, forecast, Thresholds()):
        # L'indicateur de prévision porte la fenêtre de prévision, les autres l'observation.
        expected = forecast if ind.code == "forecast_rain_mm" else window
        assert ind.window == expected
        assert ind.formula
        assert ind.unit
        assert ind.source
