"""Indicateurs agro-météorologiques explicables.

Règles de conception (vérifiées par les tests) :
- toute fonction travaille sur une fenêtre temporelle explicite et bornée ;
- un jour sans donnée n'est JAMAIS remplacé silencieusement par zéro : il est compté
  dans ``missing_days`` et interrompt les séries « consécutives » ;
- chaque résultat expose sa formule, sa période, sa source et son caractère synthétique.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any


@dataclass(frozen=True)
class DailyWeather:
    """Un point de série météo journalier, avec sa provenance."""

    day: date
    precipitation_mm: float | None = None
    temperature_min: float | None = None
    temperature_max: float | None = None
    humidity_pct: float | None = None
    wind_speed_kmh: float | None = None
    forecast: bool = False
    source: str = "unknown"
    is_synthetic: bool = False


@dataclass(frozen=True)
class DateWindow:
    start: date
    end: date

    def __post_init__(self) -> None:
        if self.end < self.start:
            raise ValueError("La fenêtre est invalide : end doit être >= start")

    @property
    def day_count(self) -> int:
        return (self.end - self.start).days + 1

    def days(self) -> list[date]:
        return [self.start + timedelta(days=i) for i in range(self.day_count)]

    def as_dict(self) -> dict[str, str]:
        return {"start": self.start.isoformat(), "end": self.end.isoformat()}


@dataclass(frozen=True)
class Thresholds:
    """Seuils configurables — tous indicatifs, à valider localement."""

    dry_day_mm: float = 0.5
    heavy_rain_72h_mm: float = 40.0
    heat_max_c: float = 38.0
    cold_min_c: float = 15.0
    dry_spell_days: int = 10
    low_soil_moisture_pct: float = 20.0
    reference_rain_mm: float = 20.0
    label: str = "seuil indicatif — à valider localement"

    def as_dict(self) -> dict[str, Any]:
        return {
            "dry_day_mm": self.dry_day_mm,
            "heavy_rain_72h_mm": self.heavy_rain_72h_mm,
            "heat_max_c": self.heat_max_c,
            "cold_min_c": self.cold_min_c,
            "dry_spell_days": self.dry_spell_days,
            "low_soil_moisture_pct": self.low_soil_moisture_pct,
            "reference_rain_mm": self.reference_rain_mm,
            "disclaimer": self.label,
        }


@dataclass(frozen=True)
class Indicator:
    code: str
    label: str
    value: float | int | None
    unit: str
    formula: str
    window: DateWindow
    source: str
    is_synthetic: bool
    sample_days: int
    missing_days: int
    missing_dates: list[str] = field(default_factory=list)
    note: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "label": self.label,
            "value": self.value,
            "unit": self.unit,
            "formula": self.formula,
            "period": self.window.as_dict(),
            "source": self.source,
            "is_synthetic": self.is_synthetic,
            "sample_days": self.sample_days,
            "missing_days": self.missing_days,
            "missing_dates": self.missing_dates,
            "note": self.note,
        }


# --------------------------------------------------------------------------- #
# Fonctions élémentaires (pures)
# --------------------------------------------------------------------------- #
def index_by_day(points: Iterable[DailyWeather]) -> dict[date, DailyWeather]:
    """Indexe les points par jour en conservant le dernier point fourni par jour."""
    out: dict[date, DailyWeather] = {}
    for p in points:
        out[p.day] = p
    return out


def _window_slice(points: Sequence[DailyWeather], window: DateWindow) -> list[DailyWeather]:
    return [p for p in points if window.start <= p.day <= window.end]


def rain_sum(points: Sequence[DailyWeather]) -> float | None:
    """Somme des précipitations disponibles dans la fenêtre (None si aucune valeur)."""
    values = [p.precipitation_mm for p in points if p.precipitation_mm is not None]
    if not values:
        return None
    return round(sum(values), 2)


def consecutive_dry_days(
    points: Sequence[DailyWeather], window: DateWindow, dry_day_mm: float = 0.5
) -> tuple[int, date | None, bool]:
    """Nombre de jours consécutifs secs en remontant depuis la fin de fenêtre.

    Retourne (nombre de jours, date de début de la série, drapeau indiquant qu'une
    donnée manquante a interrompu le décompte). Un jour manquant interrompt la série :
    on ne suppose pas qu'il était sec.
    """
    by_day = index_by_day(points)
    count = 0
    first_dry: date | None = None
    truncated = False
    for day in reversed(window.days()):
        p = by_day.get(day)
        if p is None or p.precipitation_mm is None:
            truncated = count > 0
            break
        if p.precipitation_mm <= dry_day_mm:
            count += 1
            first_dry = day
        else:
            break
    return count, first_dry, truncated


def average(values: Sequence[float]) -> float | None:
    clean = [v for v in values if v is not None]
    if not clean:
        return None
    return round(sum(clean) / len(clean), 2)


def thermal_amplitude(points: Sequence[DailyWeather]) -> float | None:
    """Amplitude thermique moyenne journalière (tmax - tmin) sur les jours complets."""
    deltas = [
        float(p.temperature_max) - float(p.temperature_min)
        for p in points
        if p.temperature_max is not None and p.temperature_min is not None
    ]
    return average(deltas)


def count_heat_days(points: Sequence[DailyWeather], threshold_c: float) -> int:
    return sum(1 for p in points if p.temperature_max is not None and p.temperature_max >= threshold_c)


def count_cold_days(points: Sequence[DailyWeather], threshold_c: float) -> int:
    return sum(1 for p in points if p.temperature_min is not None and p.temperature_min <= threshold_c)


def source_label(points: Sequence[DailyWeather]) -> str:
    names = sorted({p.source for p in points})
    return ",".join(names) if names else "aucune"


# --------------------------------------------------------------------------- #
# Agrégation : jeu d'indicateurs exposé à l'API
# --------------------------------------------------------------------------- #
def compute_indicators(
    points: Sequence[DailyWeather],
    observed_window: DateWindow,
    forecast_window: DateWindow,
    thresholds: Thresholds,
) -> list[Indicator]:
    """Calcule le jeu d'indicateurs reproductible exposé par ``/plots/{id}/indicators``."""
    observed = _window_slice(points, observed_window)
    forecast = _window_slice(points, forecast_window)

    present_days = {p.day for p in observed if p.precipitation_mm is not None}
    missing = [d for d in observed_window.days() if d not in present_days]
    is_synthetic = bool(observed) and all(p.is_synthetic for p in observed)
    src = source_label(observed)

    results: list[Indicator] = []

    total_rain = rain_sum(observed)
    results.append(
        Indicator(
            code="rain_sum_mm",
            label="Cumul de pluie observée",
            value=total_rain,
            unit="mm",
            formula="Σ précipitations journalières (mm) des jours disponibles de la fenêtre",
            window=observed_window,
            source=src,
            is_synthetic=is_synthetic,
            sample_days=len(present_days),
            missing_days=len(missing),
            missing_dates=[d.isoformat() for d in missing],
            note=(
                "Les jours sans donnée ne sont pas remplacés par 0 : le cumul porte sur "
                f"{len(present_days)} jour(s) sur {observed_window.day_count}."
            ),
        )
    )

    dry_days, dry_start, truncated = consecutive_dry_days(observed, observed_window, thresholds.dry_day_mm)
    results.append(
        Indicator(
            code="consecutive_dry_days",
            label="Jours consécutifs sans pluie",
            value=dry_days,
            unit="jours",
            formula=(
                f"décompte décroissant depuis {observed_window.end.isoformat()} des jours où "
                f"pluie ≤ {thresholds.dry_day_mm} mm"
            ),
            window=observed_window,
            source=src,
            is_synthetic=is_synthetic,
            sample_days=len(present_days),
            missing_days=len(missing),
            note=(
                "Une journée sans donnée interrompt le décompte (elle n'est pas supposée sèche)."
                if truncated
                else None
            ),
        )
    )
    del dry_start  # servant à la règle DRY_SPELL, calculé à part

    results.append(
        Indicator(
            code="temperature_min_avg_c",
            label="Température minimale moyenne",
            value=average([float(p.temperature_min) for p in observed if p.temperature_min is not None]),
            unit="°C",
            formula="moyenne des températures minimales journalières disponibles",
            window=observed_window,
            source=src,
            is_synthetic=is_synthetic,
            sample_days=len([p for p in observed if p.temperature_min is not None]),
            missing_days=len(missing),
        )
    )
    results.append(
        Indicator(
            code="temperature_max_avg_c",
            label="Température maximale moyenne",
            value=average([float(p.temperature_max) for p in observed if p.temperature_max is not None]),
            unit="°C",
            formula="moyenne des températures maximales journalières disponibles",
            window=observed_window,
            source=src,
            is_synthetic=is_synthetic,
            sample_days=len([p for p in observed if p.temperature_max is not None]),
            missing_days=len(missing),
        )
    )
    results.append(
        Indicator(
            code="thermal_amplitude_avg_c",
            label="Amplitude thermique moyenne",
            value=thermal_amplitude(observed),
            unit="°C",
            formula="moyenne de (Tmax − Tmin) sur les jours où les deux valeurs existent",
            window=observed_window,
            source=src,
            is_synthetic=is_synthetic,
            sample_days=len(
                [p for p in observed if p.temperature_max is not None and p.temperature_min is not None]
            ),
            missing_days=len(missing),
        )
    )

    forecast_rain = rain_sum(forecast)
    forecast_src = source_label(forecast)
    results.append(
        Indicator(
            code="forecast_rain_mm",
            label="Pluie prévue (fenêtre de prévision)",
            value=forecast_rain,
            unit="mm",
            formula="Σ précipitations journalières prévues (mm) sur la fenêtre de prévision",
            window=forecast_window,
            source=forecast_src,
            is_synthetic=bool(forecast) and all(p.is_synthetic for p in forecast),
            sample_days=len([p for p in forecast if p.precipitation_mm is not None]),
            missing_days=forecast_window.day_count
            - len([p for p in forecast if p.precipitation_mm is not None]),
            note="Prévision fournisseur — distincte des observations météo.",
        )
    )

    heat = count_heat_days(observed, thresholds.heat_max_c)
    results.append(
        Indicator(
            code="heat_days",
            label="Jours de chaleur marquée",
            value=heat,
            unit="jours",
            formula=f"nombre de jours où Tmax ≥ {thresholds.heat_max_c} °C",
            window=observed_window,
            source=src,
            is_synthetic=is_synthetic,
            sample_days=len([p for p in observed if p.temperature_max is not None]),
            missing_days=len(missing),
            note=thresholds.label,
        )
    )

    deficit = None
    if total_rain is not None:
        deficit = round(total_rain - thresholds.reference_rain_mm, 2)
    results.append(
        Indicator(
            code="rain_deficit_mm",
            label="Écart au cumul de référence",
            value=deficit,
            unit="mm",
            formula=(
                f"cumul observé − cumul de référence ({thresholds.reference_rain_mm} mm "
                f"sur {observed_window.day_count} jours)"
            ),
            window=observed_window,
            source=src,
            is_synthetic=is_synthetic,
            sample_days=len(present_days),
            missing_days=len(missing),
            note="Valeur négative = déficit par rapport à la référence configurée. " + thresholds.label,
        )
    )

    coverage = (
        round(100 * len(present_days) / observed_window.day_count, 1) if observed_window.day_count else None
    )
    results.append(
        Indicator(
            code="data_coverage_pct",
            label="Couverture des données météo",
            value=coverage,
            unit="%",
            formula="100 × jours avec donnée / jours de la fenêtre",
            window=observed_window,
            source=src,
            is_synthetic=is_synthetic,
            sample_days=len(present_days),
            missing_days=len(missing),
            missing_dates=[d.isoformat() for d in missing],
        )
    )

    return results
