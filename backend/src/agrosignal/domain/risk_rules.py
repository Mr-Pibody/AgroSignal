"""Module RiskRules versionné — règles d'alerte explicables.

Contrat :
- entrées explicites (:class:`RuleContext`), aucune dépendance base/réseau ;
- chaque règle expose seuils, fenêtre, formule, gravité, explication et actions de vérification ;
- sortie purement déterministe → idempotence possible sur (parcelle, règle, fenêtre) ;
- aucune prescription de produit phytosanitaire, aucun dosage, aucun diagnostic automatique.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

from agrosignal.domain.indicators import DailyWeather, DateWindow, Thresholds

RULESET_VERSION = "1.0.0"

DISCLAIMER = (
    "Alerte de suivi issue d'une règle indicatif — à valider localement par un professionnel. "
    "AgroSignal ne pose pas de diagnostic et ne prescrit aucun traitement."
)


@dataclass(frozen=True)
class ObservationSnapshot:
    id: str
    observed_at: datetime
    observation_type: str
    value: dict[str, Any]
    notes: str | None = None


@dataclass(frozen=True)
class RuleContext:
    plot_name: str
    crop_label: str | None
    today: date
    observed_window: DateWindow
    forecast_window: DateWindow
    points: Sequence[DailyWeather]
    indicators: dict[str, Any]
    observations: Sequence[ObservationSnapshot]
    thresholds: Thresholds


@dataclass(frozen=True)
class AlertCandidate:
    rule_code: str
    rule_version: str
    severity: str
    title: str
    explanation: str
    evidence: dict[str, Any]
    window_start: date
    window_end: date
    suggested_checks: list[str] = field(default_factory=list)


RuleFn = Callable[[RuleContext], AlertCandidate | None]

# Codes de gravité autorisés (mêmes valeurs que l'enum DB alert_severity).
SEVERITIES = ("low", "medium", "high")


def _fmt(value: float | int | None, unit: str = "") -> str:
    if value is None:
        return "donnée indisponible"
    txt = f"{value:.1f}" if isinstance(value, float) else str(value)
    return f"{txt} {unit}".strip()


def _forecast_points(ctx: RuleContext) -> list[DailyWeather]:
    return [p for p in ctx.points if ctx.forecast_window.start <= p.day <= ctx.forecast_window.end]


# --------------------------------------------------------------------------- #
# Règles
# --------------------------------------------------------------------------- #
def rule_heavy_rain_forecast(ctx: RuleContext) -> AlertCandidate | None:
    """Pluie forte prévue sur 72 h."""
    forecast = _forecast_points(ctx)
    values = [p for p in forecast if p.precipitation_mm is not None]
    if not values:
        return None
    total = round(sum(float(p.precipitation_mm) for p in values), 2)
    threshold = ctx.thresholds.heavy_rain_72h_mm
    if total < threshold:
        return None
    peak = max(values, key=lambda p: float(p.precipitation_mm or 0))
    return AlertCandidate(
        rule_code="RAIN_HEAVY_FORECAST_72H",
        rule_version=RULESET_VERSION,
        severity="high",
        title=f"Pluie forte prévue : {_fmt(total, 'mm')} en 72 h",
        explanation=(
            f"La règle RAIN_HEAVY_FORECAST_72H déclenche lorsque le cumul de pluie prévu sur les "
            f"{len(values)} prochains jours atteint le seuil de {_fmt(threshold, 'mm')}. "
            f"Cumul prévu calculé : {_fmt(total, 'mm')} (Σ précipitations journalières prévues). "
            f"Pic prévu le {peak.day.isoformat()} avec {_fmt(peak.precipitation_mm, 'mm')}. "
            f"{DISCLAIMER}"
        ),
        evidence={
            "rule": "RAIN_HEAVY_FORECAST_72H",
            "version": RULESET_VERSION,
            "formula": "Σ précipitations prévues (mm) sur 3 jours consécutifs",
            "threshold_mm": threshold,
            "value_mm": total,
            "daily": [
                {
                    "date": p.day.isoformat(),
                    "precipitation_mm": float(p.precipitation_mm) if p.precipitation_mm is not None else None,
                    "source": p.source,
                    "forecast": p.forecast,
                    "is_synthetic": p.is_synthetic,
                }
                for p in values
            ],
            "threshold_label": ctx.thresholds.label,
        },
        window_start=ctx.forecast_window.start,
        window_end=ctx.forecast_window.end,
        suggested_checks=[
            "Vérifier le drainage et les zones basses de la parcelle.",
            "Contrôler les ouvrages de rétention et l'accès aux parcelles.",
            "Confirmer la prévision sur une source météo locale avant toute intervention.",
        ],
    )


def rule_dry_spell(ctx: RuleContext) -> AlertCandidate | None:
    """Période sèche prolongée (jours consécutifs sans pluie)."""
    dry_days = ctx.indicators.get("consecutive_dry_days")
    if dry_days is None:
        return None
    threshold = ctx.thresholds.dry_spell_days
    if int(dry_days) < threshold:
        return None
    start = ctx.observed_window.end - timedelta(days=int(dry_days) - 1)
    return AlertCandidate(
        rule_code="DRY_SPELL",
        rule_version=RULESET_VERSION,
        severity="medium",
        title=f"Période sèche : {int(dry_days)} jours sans pluie",
        explanation=(
            f"La règle DRY_SPELL déclenche lorsque le nombre de jours consécutifs avec une pluie "
            f"≤ {_fmt(ctx.thresholds.dry_day_mm, 'mm')} atteint {threshold} jours. "
            f"Décompte calculé : {int(dry_days)} jours depuis le {start.isoformat()} jusqu'au "
            f"{ctx.observed_window.end.isoformat()}. Une journée sans donnée météo interrompt le "
            f"décompte (elle n'est pas supposée sèche). {DISCLAIMER}"
        ),
        evidence={
            "rule": "DRY_SPELL",
            "version": RULESET_VERSION,
            "formula": "décompte décroissant des jours où pluie ≤ seuil, depuis la fin de fenêtre",
            "threshold_days": threshold,
            "value_days": int(dry_days),
            "dry_day_mm": ctx.thresholds.dry_day_mm,
            "rain_sum_mm": ctx.indicators.get("rain_sum_mm"),
            "data_coverage_pct": ctx.indicators.get("data_coverage_pct"),
            "threshold_label": ctx.thresholds.label,
        },
        window_start=start,
        window_end=ctx.observed_window.end,
        suggested_checks=[
            "Vérifier l'humidité réelle du sol sur la parcelle.",
            "Contrôler l'état des jeunes plants et la présence de flétrissement.",
            "Comparer avec les relevés pluviométriques locaux de l'exploitation.",
        ],
    )


def rule_heat_stress(ctx: RuleContext) -> AlertCandidate | None:
    """Températures maximales prévues hors plage configurée."""
    forecast = _forecast_points(ctx)
    hot = [
        p
        for p in forecast
        if p.temperature_max is not None and float(p.temperature_max) >= ctx.thresholds.heat_max_c
    ]
    if not hot:
        return None
    peak = max(hot, key=lambda p: float(p.temperature_max or 0))
    return AlertCandidate(
        rule_code="HEAT_STRESS_FORECAST",
        rule_version=RULESET_VERSION,
        severity="medium",
        title=f"Chaleur marquée prévue : {_fmt(float(peak.temperature_max or 0), '°C')}",
        explanation=(
            f"La règle HEAT_STRESS_FORECAST déclenche lorsqu'une température maximale prévue "
            f"atteint le seuil de {_fmt(ctx.thresholds.heat_max_c, '°C')}. "
            f"{len(hot)} jour(s) concerné(s) sur la fenêtre {ctx.forecast_window.start.isoformat()} → "
            f"{ctx.forecast_window.end.isoformat()}, pic à {_fmt(float(peak.temperature_max or 0), '°C')} "
            f"le {peak.day.isoformat()}. {DISCLAIMER}"
        ),
        evidence={
            "rule": "HEAT_STRESS_FORECAST",
            "version": RULESET_VERSION,
            "formula": "comptage des jours prévus où Tmax ≥ seuil",
            "threshold_c": ctx.thresholds.heat_max_c,
            "days_over_threshold": [
                {
                    "date": p.day.isoformat(),
                    "temperature_max": float(p.temperature_max) if p.temperature_max is not None else None,
                    "source": p.source,
                    "is_synthetic": p.is_synthetic,
                }
                for p in hot
            ],
            "threshold_label": ctx.thresholds.label,
        },
        window_start=ctx.forecast_window.start,
        window_end=ctx.forecast_window.end,
        suggested_checks=[
            "Vérifier l'état des plants aux heures les plus chaudes.",
            "Contrôler la disponibilité en eau et l'ombrage éventuel.",
            "Confirmer la prévision auprès d'une source météo locale.",
        ],
    )


def rule_cold_night(ctx: RuleContext) -> AlertCandidate | None:
    """Températures minimales prévues sous le seuil configuré."""
    forecast = _forecast_points(ctx)
    cold = [
        p
        for p in forecast
        if p.temperature_min is not None and float(p.temperature_min) <= ctx.thresholds.cold_min_c
    ]
    if not cold:
        return None
    lowest = min(cold, key=lambda p: float(p.temperature_min or 0))
    return AlertCandidate(
        rule_code="COLD_NIGHT_FORECAST",
        rule_version=RULESET_VERSION,
        severity="low",
        title=f"Nuit fraîche prévue : {_fmt(float(lowest.temperature_min or 0), '°C')}",
        explanation=(
            f"La règle COLD_NIGHT_FORECAST déclenche lorsqu'une température minimale prévue "
            f"descend au seuil de {_fmt(ctx.thresholds.cold_min_c, '°C')}. "
            f"{len(cold)} nuit(s) concernée(s), minimum à "
            f"{_fmt(float(lowest.temperature_min or 0), '°C')} le {lowest.day.isoformat()}. "
            f"{DISCLAIMER}"
        ),
        evidence={
            "rule": "COLD_NIGHT_FORECAST",
            "version": RULESET_VERSION,
            "formula": "comptage des nuits prévues où Tmin ≤ seuil",
            "threshold_c": ctx.thresholds.cold_min_c,
            "nights_under_threshold": [
                {
                    "date": p.day.isoformat(),
                    "temperature_min": float(p.temperature_min) if p.temperature_min is not None else None,
                    "source": p.source,
                    "is_synthetic": p.is_synthetic,
                }
                for p in cold
            ],
            "threshold_label": ctx.thresholds.label,
        },
        window_start=ctx.forecast_window.start,
        window_end=ctx.forecast_window.end,
        suggested_checks=[
            "Vérifier la sensibilité de la culture au stade actuel.",
            "Contrôler les jeunes plants les plus exposés.",
        ],
    )


def rule_observation_needs_check(ctx: RuleContext) -> AlertCandidate | None:
    """Observation de terrain signalant un ravageur ou un symptôme à vérifier par un humain."""
    since = ctx.today - timedelta(days=7)
    flagged = [
        o
        for o in ctx.observations
        if o.observation_type in {"pest_symptom", "crop_condition"}
        and o.observed_at.date() >= since
        and _observation_flags_check(o)
    ]
    if not flagged:
        return None
    latest = max(flagged, key=lambda o: o.observed_at)
    return AlertCandidate(
        rule_code="OBSERVATION_NEEDS_CHECK",
        rule_version=RULESET_VERSION,
        severity="medium",
        title="Observation de terrain à vérifier",
        explanation=(
            "La règle OBSERVATION_NEEDS_CHECK déclenche lorsqu'une observation de type "
            "« symptôme/ravageur » ou « état de culture » dégradé est enregistrée dans les 7 "
            f"derniers jours. {len(flagged)} observation(s) concernée(s) sur la période "
            f"{since.isoformat()} → {ctx.today.isoformat()}, la plus récente le "
            f"{latest.observed_at.date().isoformat()}. AgroSignal ne pose aucun diagnostic : "
            "une vérification humaine sur la parcelle est nécessaire. "
            "Aucune prescription de produit n'est fournie. " + DISCLAIMER
        ),
        evidence={
            "rule": "OBSERVATION_NEEDS_CHECK",
            "version": RULESET_VERSION,
            "formula": (
                "présence d'une observation flaggée (pest_symptom, ou crop_condition "
                "sévérité ≥ 3) sur les 7 derniers jours"
            ),
            "period_start": since.isoformat(),
            "period_end": ctx.today.isoformat(),
            "observations": [
                {
                    "id": o.id,
                    "observed_at": o.observed_at.isoformat(),
                    "observation_type": o.observation_type,
                    "value": o.value,
                    "notes": o.notes,
                }
                for o in sorted(flagged, key=lambda x: x.observed_at, reverse=True)
            ],
            "threshold_label": ctx.thresholds.label,
        },
        window_start=since,
        window_end=ctx.today,
        suggested_checks=[
            "Observer la parcelle et confirmer la présence du symptôme sur plusieurs plants.",
            "Photographier et comparer avec les observations précédentes.",
            "Consulter un conseiller agricole local avant toute intervention.",
        ],
    )


def rule_soil_moisture_low(ctx: RuleContext) -> AlertCandidate | None:
    """Humidité du sol faible observée alors que la pluie récente est très faible."""
    since = ctx.today - timedelta(days=7)
    readings: list[tuple[ObservationSnapshot, float]] = []
    for o in ctx.observations:
        if o.observation_type != "soil_moisture" or o.observed_at.date() < since:
            continue
        value = o.value.get("numeric")
        if isinstance(value, int | float):
            readings.append((o, float(value)))
    if not readings:
        return None
    low = [(o, v) for o, v in readings if v < ctx.thresholds.low_soil_moisture_pct]
    if not low:
        return None
    rain = ctx.indicators.get("rain_sum_mm")
    if rain is None or float(rain) > 5.0:
        return None
    latest_obs, latest_value = min(low, key=lambda r: r[1])
    return AlertCandidate(
        rule_code="SOIL_MOISTURE_LOW",
        rule_version=RULESET_VERSION,
        severity="medium",
        title=f"Humidité du sol basse : {_fmt(latest_value, '%')}",
        explanation=(
            f"La règle SOIL_MOISTURE_LOW déclenche lorsque l'humidité du sol mesurée est inférieure "
            f"à {_fmt(ctx.thresholds.low_soil_moisture_pct, '%')} et que le cumul de pluie observé "
            f"sur la fenêtre est ≤ 5 mm. Dernier relevé bas : {_fmt(latest_value, '%')} le "
            f"{latest_obs.observed_at.date().isoformat()} ; cumul de pluie {_fmt(rain, 'mm')} sur "
            f"{ctx.observed_window.start.isoformat()} → {ctx.observed_window.end.isoformat()}. "
            f"{DISCLAIMER}"
        ),
        evidence={
            "rule": "SOIL_MOISTURE_LOW",
            "version": RULESET_VERSION,
            "formula": "humidité observée < seuil ET cumul de pluie ≤ 5 mm sur la fenêtre",
            "threshold_pct": ctx.thresholds.low_soil_moisture_pct,
            "rain_sum_mm": rain,
            "readings": [
                {
                    "id": o.id,
                    "observed_at": o.observed_at.isoformat(),
                    "value": v,
                }
                for o, v in readings
            ],
            "threshold_label": ctx.thresholds.label,
        },
        window_start=since,
        window_end=ctx.today,
        suggested_checks=[
            "Vérifier l'humidité du sol en plusieurs points de la parcelle.",
            "Contrôler l'état des plants et la présence de flétrissement.",
        ],
    )


def _observation_flags_check(obs: ObservationSnapshot) -> bool:
    """Critère explicite et testable de « observation nécessitant vérification »."""
    if obs.observation_type == "pest_symptom":
        return True
    severity = obs.value.get("severity")
    if isinstance(severity, int | float) and severity >= 3:
        return True
    condition = obs.value.get("condition")
    return condition in {"bad", "critical"}


# Registre ordonné : l'ordre est stable, ce qui rend la génération d'alertes déterministe.
RULES: tuple[tuple[str, RuleFn], ...] = (
    ("RAIN_HEAVY_FORECAST_72H", rule_heavy_rain_forecast),
    ("DRY_SPELL", rule_dry_spell),
    ("HEAT_STRESS_FORECAST", rule_heat_stress),
    ("COLD_NIGHT_FORECAST", rule_cold_night),
    ("OBSERVATION_NEEDS_CHECK", rule_observation_needs_check),
    ("SOIL_MOISTURE_LOW", rule_soil_moisture_low),
)


def rule_catalogue() -> list[dict[str, Any]]:
    """Catalogue lisible des règles actives (exposé par l'API et dans l'UI)."""
    return [
        {
            "code": "RAIN_HEAVY_FORECAST_72H",
            "version": RULESET_VERSION,
            "severity": "high",
            "title": "Pluie forte prévue sur 72 h",
            "formula": "Σ précipitations prévues (mm) sur 3 jours ≥ seuil",
            "inputs": "prévisions journalières de précipitation",
        },
        {
            "code": "DRY_SPELL",
            "version": RULESET_VERSION,
            "severity": "medium",
            "title": "Période sèche prolongée",
            "formula": "jours consécutifs sans pluie ≥ seuil",
            "inputs": "observations météo journalières",
        },
        {
            "code": "HEAT_STRESS_FORECAST",
            "version": RULESET_VERSION,
            "severity": "medium",
            "title": "Chaleur marquée prévue",
            "formula": "jours prévus avec Tmax ≥ seuil",
            "inputs": "prévisions de température maximale",
        },
        {
            "code": "COLD_NIGHT_FORECAST",
            "version": RULESET_VERSION,
            "severity": "low",
            "title": "Nuit fraîche prévue",
            "formula": "nuits prévues avec Tmin ≤ seuil",
            "inputs": "prévisions de température minimale",
        },
        {
            "code": "OBSERVATION_NEEDS_CHECK",
            "version": RULESET_VERSION,
            "severity": "medium",
            "title": "Observation de terrain à vérifier",
            "formula": "observation flaggée sur les 7 derniers jours",
            "inputs": "journal de terrain",
        },
        {
            "code": "SOIL_MOISTURE_LOW",
            "version": RULESET_VERSION,
            "severity": "medium",
            "title": "Humidité du sol basse sans pluie",
            "formula": "humidité < seuil ET cumul de pluie ≤ 5 mm",
            "inputs": "journal de terrain + météo observée",
        },
    ]


def evaluate_rules(ctx: RuleContext) -> list[AlertCandidate]:
    """Évalue toutes les règles ; retourne les alertes déclenchées (déterministe)."""
    out: list[AlertCandidate] = []
    for _code, fn in RULES:
        candidate = fn(ctx)
        if candidate is not None:
            if candidate.severity not in SEVERITIES:  # garde-fou programmatique
                raise ValueError(f"Gravité invalide produite par {candidate.rule_code}")
            out.append(candidate)
    return out


def thresholds_from_settings(settings: Any) -> Thresholds:
    """Construit les seuils de règle à partir de la configuration applicative."""
    return Thresholds(
        dry_day_mm=settings.threshold_dry_day_mm,
        heavy_rain_72h_mm=settings.threshold_heavy_rain_72h_mm,
        heat_max_c=settings.threshold_heat_max_c,
        cold_min_c=settings.threshold_cold_min_c,
        dry_spell_days=settings.threshold_dry_spell_days,
        low_soil_moisture_pct=settings.threshold_low_soil_moisture_pct,
    )
