"""Tests unitaires du module RiskRules versionné."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest

from agrosignal.domain.indicators import DailyWeather, DateWindow, Thresholds
from agrosignal.domain.risk_rules import (
    RULESET_VERSION,
    ObservationSnapshot,
    RuleContext,
    evaluate_rules,
    rule_catalogue,
    rule_dry_spell,
    rule_heavy_rain_forecast,
    rule_observation_needs_check,
    rule_soil_moisture_low,
)

TODAY = date(2026, 12, 4)
OBSERVED = DateWindow(TODAY - timedelta(days=14), TODAY - timedelta(days=1))
FORECAST = DateWindow(TODAY, TODAY + timedelta(days=2))


def build_ctx(
    *,
    observed_precip: float = 0.0,
    forecast_precip: float = 0.0,
    tmax: float = 32.0,
    tmin: float = 22.0,
    observations: list[ObservationSnapshot] | None = None,
    dry_days: int | None = None,
    rain_sum: float | None = None,
    thresholds: Thresholds | None = None,
) -> RuleContext:
    points: list[DailyWeather] = []
    for d in OBSERVED.days():
        points.append(
            DailyWeather(
                day=d,
                precipitation_mm=observed_precip,
                temperature_min=tmin,
                temperature_max=tmax,
                source="test",
            )
        )
    for d in FORECAST.days():
        points.append(
            DailyWeather(
                day=d,
                precipitation_mm=forecast_precip,
                temperature_min=tmin,
                temperature_max=tmax,
                forecast=True,
                source="test",
            )
        )
    indicators = {
        "consecutive_dry_days": dry_days if dry_days is not None else 14,
        "rain_sum_mm": rain_sum if rain_sum is not None else observed_precip * 14,
        "data_coverage_pct": 100.0,
    }
    return RuleContext(
        plot_name="Parcelle test",
        crop_label="maize",
        today=TODAY,
        observed_window=OBSERVED,
        forecast_window=FORECAST,
        points=points,
        indicators=indicators,
        observations=observations or [],
        thresholds=thresholds or Thresholds(),
    )


def test_heavy_rain_triggers_above_threshold():
    alert = rule_heavy_rain_forecast(build_ctx(forecast_precip=14.0))  # 3 x 14 = 42 mm >= 40
    assert alert is not None
    assert alert.rule_code == "RAIN_HEAVY_FORECAST_72H"
    assert alert.severity == "high"
    assert alert.evidence["value_mm"] == 42.0
    assert alert.evidence["threshold_mm"] == 40.0
    assert "42.0 mm" in alert.explanation
    assert alert.window_start == FORECAST.start


def test_heavy_rain_not_triggered_below_threshold():
    assert rule_heavy_rain_forecast(build_ctx(forecast_precip=5.0)) is None


def test_dry_spell_triggers_at_threshold_and_records_window():
    alert = rule_dry_spell(build_ctx(dry_days=10))
    assert alert is not None
    assert alert.rule_code == "DRY_SPELL"
    assert alert.severity == "medium"
    assert alert.evidence["value_days"] == 10
    assert (alert.window_end - alert.window_start).days == 9


def test_dry_spell_below_threshold_no_alert():
    assert rule_dry_spell(build_ctx(dry_days=9)) is None


def test_observation_needs_check_on_pest_symptom():
    obs = ObservationSnapshot(
        id="obs-1",
        observed_at=datetime.now(UTC) - timedelta(days=1),
        observation_type="pest_symptom",
        value={"text": "chenilles"},
        notes="3 plants sur 20",
    )
    alert = rule_observation_needs_check(build_ctx(observations=[obs]))
    assert alert is not None
    assert alert.rule_code == "OBSERVATION_NEEDS_CHECK"
    assert alert.evidence["observations"][0]["id"] == "obs-1"
    assert "aucun diagnostic" in alert.explanation.lower()


def test_observation_outside_seven_day_window_ignored():
    obs = ObservationSnapshot(
        id="obs-old",
        observed_at=datetime.now(UTC) - timedelta(days=30),
        observation_type="pest_symptom",
        value={"text": "ancien"},
    )
    assert rule_observation_needs_check(build_ctx(observations=[obs])) is None


def test_crop_condition_severity_threshold():
    def obs(severity: int) -> ObservationSnapshot:
        return ObservationSnapshot(
            id=f"s{severity}",
            observed_at=datetime.now(UTC) - timedelta(days=2),
            observation_type="crop_condition",
            value={"condition": "fair", "severity": severity},
        )

    assert rule_observation_needs_check(build_ctx(observations=[obs(2)])) is None
    assert rule_observation_needs_check(build_ctx(observations=[obs(3)])) is not None


def test_soil_moisture_low_requires_dry_weather():
    low = ObservationSnapshot(
        id="sm-1",
        observed_at=datetime.now(UTC) - timedelta(days=1),
        observation_type="soil_moisture",
        value={"numeric": 15.0, "unit": "%"},
    )
    assert rule_soil_moisture_low(build_ctx(observations=[low], rain_sum=0.0)) is not None
    # Même relevé, mais pluie abondante sur la fenêtre : pas d'alerte
    assert rule_soil_moisture_low(build_ctx(observations=[low], rain_sum=40.0)) is None


def test_soil_moisture_above_threshold_no_alert():
    ok = ObservationSnapshot(
        id="sm-2",
        observed_at=datetime.now(UTC) - timedelta(days=1),
        observation_type="soil_moisture",
        value={"numeric": 45.0, "unit": "%"},
    )
    assert rule_soil_moisture_low(build_ctx(observations=[ok], rain_sum=0.0)) is None


def test_thresholds_are_configurable():
    strict = Thresholds(heavy_rain_72h_mm=70.0)
    assert rule_heavy_rain_forecast(build_ctx(forecast_precip=14.0, thresholds=strict)) is None


def test_evaluate_rules_is_deterministic_and_versioned():
    ctx = build_ctx(forecast_precip=20.0, dry_days=14)
    first = evaluate_rules(ctx)
    second = evaluate_rules(ctx)
    assert [a.rule_code for a in first] == [a.rule_code for a in second]
    assert all(a.rule_version == RULESET_VERSION for a in first)
    assert all(a.severity in {"low", "medium", "high"} for a in first)
    assert {a.rule_code for a in first} >= {"RAIN_HEAVY_FORECAST_72H", "DRY_SPELL"}


def test_every_alert_explains_rule_window_and_checks():
    for candidate in evaluate_rules(build_ctx(forecast_precip=20.0, dry_days=14)):
        assert candidate.explanation
        assert candidate.suggested_checks
        assert candidate.evidence["rule"] == candidate.rule_code
        assert candidate.evidence["version"] == RULESET_VERSION
        assert candidate.window_start <= candidate.window_end
        assert "à valider localement" in candidate.explanation


@pytest.mark.parametrize("alert", evaluate_rules(build_ctx(forecast_precip=20.0, dry_days=14)))
def test_no_pesticide_prescription_in_alerts(alert):
    """Exigence produit : aucune prescription de produit ni de dosage."""
    text = (alert.explanation + " " + " ".join(alert.suggested_checks)).lower()
    forbidden = ["pulvéris", "insecticide", "fongicide", "herbicide", "dose", "litre/ha", "l/ha"]
    assert not any(word in text for word in forbidden)


def test_rule_catalogue_is_complete():
    catalogue = rule_catalogue()
    codes = {c["code"] for c in catalogue}
    assert {
        "RAIN_HEAVY_FORECAST_72H",
        "DRY_SPELL",
        "HEAT_STRESS_FORECAST",
        "COLD_NIGHT_FORECAST",
        "OBSERVATION_NEEDS_CHECK",
        "SOIL_MOISTURE_LOW",
    } == codes
    for entry in catalogue:
        assert entry["formula"] and entry["inputs"]
