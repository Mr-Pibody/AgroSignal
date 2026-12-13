"""Schémas Pydantic d'entrée / sortie — distincts des modèles ORM.

Toutes les dates/heures de sortie sont en UTC (ISO 8601, suffixe ``Z``) ; le frontend
les convertit dans le fuseau d'affichage configuré.
"""

from __future__ import annotations

import re
import uuid
from datetime import UTC, date, datetime
from typing import Annotated, Any, Generic, Literal, TypeVar

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from agrosignal.models import (
    AlertSeverity,
    AlertStatus,
    CropCycleStatus,
    IrrigationType,
    ObservationType,
    UserRole,
)

# Domaine volontairement local (.local, non routable) pour les comptes de démonstration :
# email_validator refuse les TLD réservés, on utilise donc une validation explicite et
# documentée (docs/DECISIONS.md). Elle interdit les caractères de contrôle et les espaces.
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+){1,4}$")


def _validate_email(value: str) -> str:
    value = value.strip()
    if len(value) > 254 or not _EMAIL_RE.match(value) or ".." in value:
        raise ValueError("Adresse e-mail invalide.")
    return value.lower()


EmailAddress = Annotated[str, AfterValidator(_validate_email)]


T = TypeVar("T")


# --------------------------------------------------------------------------- #
# Base
# --------------------------------------------------------------------------- #
class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel, Generic[T]):
    items: list[T]
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=200)
    total: int = Field(ge=0)
    pages: int = Field(ge=0)


class ErrorDetail(BaseModel):
    field: str | None = None
    message: str
    type: str | None = None
    constraint: str | None = None


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[ErrorDetail] = []
    request_id: str


class ErrorEnvelope(BaseModel):
    error: ErrorBody


class Message(BaseModel):
    message: str


class Meta(BaseModel):
    """Bloc de provenance attaché aux données météo/indicateurs."""

    source: str
    fetched_at: datetime | None = None
    cached: bool = False
    degraded: bool = False
    degraded_reason: str | None = None
    is_synthetic: bool = False
    attribution: str | None = None
    synthetic_warning: str | None = None


# --------------------------------------------------------------------------- #
# Auth
# --------------------------------------------------------------------------- #
class LoginRequest(BaseModel):
    email: EmailAddress
    password: str = Field(min_length=1, max_length=200)


class UserOut(ORMModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: UserRole
    is_active: bool
    is_demo: bool


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserOut


# --------------------------------------------------------------------------- #
# Exploitations
# --------------------------------------------------------------------------- #
class FarmCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=160)
    region: str = Field(min_length=1, max_length=120)
    country_code: str = Field(default="BJ", min_length=2, max_length=2)

    @field_validator("name", "region")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Ce champ ne peut pas être vide.")
        return v

    @field_validator("country_code")
    @classmethod
    def _country(cls, v: str) -> str:
        v = v.strip().upper()
        if not v.isalpha():
            raise ValueError("Le code pays doit contenir 2 lettres (ISO 3166-1 alpha-2).")
        return v


class FarmUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=160)
    region: str | None = Field(default=None, min_length=1, max_length=120)
    country_code: str | None = Field(default=None, min_length=2, max_length=2)


class FarmOut(ORMModel):
    id: uuid.UUID
    name: str
    region: str
    country_code: str
    owner_id: uuid.UUID
    is_demo: bool
    created_at: datetime
    plot_count: int = 0


# --------------------------------------------------------------------------- #
# Calendrier cultural
# --------------------------------------------------------------------------- #
class CalendarStage(BaseModel):
    code: str
    label: str
    start_day: int = Field(ge=0)
    end_day: int = Field(ge=0)

    @model_validator(mode="after")
    def _order(self) -> CalendarStage:
        if self.end_day < self.start_day:
            raise ValueError("end_day doit être >= start_day")
        return self


class CalendarProfileOut(ORMModel):
    id: uuid.UUID
    crop_code: str
    crop_label: str
    region_code: str
    stages_json: list[dict[str, Any]]
    thresholds_json: dict[str, Any]
    source_note: str
    version: str
    is_demo: bool


class CropCalendarResponse(BaseModel):
    profile: CalendarProfileOut
    planting_date: date | None = None
    current_stage: dict[str, Any] | None = None
    day_of_cycle: int | None = None
    stages_with_dates: list[dict[str, Any]] = []
    warnings: list[str] = []


# --------------------------------------------------------------------------- #
# Cycles culturaux
# --------------------------------------------------------------------------- #
class CropCycleCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    crop_code: str = Field(min_length=2, max_length=40)
    variety: str | None = Field(default=None, max_length=120)
    planting_date: date
    expected_harvest_date: date | None = None
    growth_stage: str | None = Field(default=None, max_length=60)

    @model_validator(mode="after")
    def _dates(self) -> CropCycleCreate:
        if self.expected_harvest_date is not None and self.expected_harvest_date < self.planting_date:
            raise ValueError(
                "La date de récolte prévisionnelle doit être postérieure à la date de plantation."
            )
        return self


class CropCycleOut(ORMModel):
    id: uuid.UUID
    plot_id: uuid.UUID
    crop_code: str
    variety: str | None
    planting_date: date
    expected_harvest_date: date | None
    growth_stage: str | None
    status: CropCycleStatus
    calendar_profile_id: uuid.UUID | None
    is_demo: bool


# --------------------------------------------------------------------------- #
# Parcelles
# --------------------------------------------------------------------------- #
class PlotCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    farm_id: uuid.UUID
    name: str = Field(min_length=1, max_length=160)
    area_ha: float = Field(gt=0, le=100_000, description="Superficie en hectares (strictement > 0)")
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    soil_type: str | None = Field(default=None, max_length=80)
    irrigation_type: IrrigationType | None = None
    cycle: CropCycleCreate | None = None


class PlotUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=160)
    area_ha: float | None = Field(default=None, gt=0, le=100_000)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    soil_type: str | None = Field(default=None, max_length=80)
    irrigation_type: IrrigationType | None = None


class FarmSummary(ORMModel):
    id: uuid.UUID
    name: str
    region: str
    country_code: str


class PlotOut(ORMModel):
    id: uuid.UUID
    farm_id: uuid.UUID
    name: str
    area_ha: float
    latitude: float
    longitude: float
    soil_type: str | None
    irrigation_type: IrrigationType | None
    active_cycle_id: uuid.UUID | None
    is_demo: bool
    created_at: datetime
    farm: FarmSummary | None = None
    active_cycle: CropCycleOut | None = None
    open_alert_count: int = 0
    last_observation_at: datetime | None = None


class PlotListMeta(BaseModel):
    demo_count: int
    synthetic_warning: str | None = None


# --------------------------------------------------------------------------- #
# Observations
# --------------------------------------------------------------------------- #
class ObservationValue(BaseModel):
    model_config = ConfigDict(extra="forbid")

    numeric: float | None = None
    unit: str | None = Field(default=None, max_length=20)
    text: str | None = Field(default=None, max_length=1000)
    condition: Literal["good", "fair", "bad", "critical"] | None = None
    severity: int | None = Field(default=None, ge=1, le=5)


class ObservationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    observation_type: ObservationType
    observed_at: datetime
    value: ObservationValue = Field(default_factory=ObservationValue)
    notes: str | None = Field(default=None, max_length=2000)
    crop_cycle_id: uuid.UUID | None = None

    @field_validator("observed_at")
    @classmethod
    def _aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("La date d'observation doit inclure un fuseau horaire (ISO 8601).")
        return v.astimezone(UTC)

    @model_validator(mode="after")
    def _value_required(self) -> ObservationCreate:
        numeric_types = {
            ObservationType.SOIL_MOISTURE,
            ObservationType.RAINFALL,
            ObservationType.IRRIGATION,
        }
        if self.observation_type in numeric_types:
            if self.value.numeric is None:
                raise ValueError("Une valeur numérique est requise pour ce type d'observation.")
            if self.value.numeric < 0:
                raise ValueError("La valeur numérique doit être positive ou nulle.")
            if not self.value.unit:
                self.value.unit = "%" if self.observation_type == ObservationType.SOIL_MOISTURE else "mm"
        if self.observation_type == ObservationType.PEST_SYMPTOM and not (self.value.text or self.notes):
            raise ValueError("Décrivez le ravageur ou le symptôme observé (texte ou commentaire).")
        if not any(
            [
                self.value.numeric is not None,
                self.value.text,
                self.value.condition,
                self.value.severity is not None,
            ]
        ):
            raise ValueError("Renseignez au moins une valeur d'observation.")
        return self


class ObservationAuthor(ORMModel):
    id: uuid.UUID
    email: str
    full_name: str


class ObservationOut(ORMModel):
    id: uuid.UUID
    plot_id: uuid.UUID
    crop_cycle_id: uuid.UUID | None
    observed_at: datetime
    observation_type: ObservationType
    value_json: dict[str, Any]
    notes: str | None
    photo_key: str | None
    is_demo: bool
    created_at: datetime
    author: ObservationAuthor | None = None


# --------------------------------------------------------------------------- #
# Météo
# --------------------------------------------------------------------------- #
class WeatherPointOut(BaseModel):
    date: date
    precipitation_mm: float | None
    temperature_min: float | None
    temperature_max: float | None
    humidity_pct: float | None
    wind_speed_kmh: float | None
    forecast: bool
    source: str
    is_synthetic: bool


class WeatherForecastOut(BaseModel):
    location_key: str
    latitude: float
    longitude: float
    meta: Meta
    daily: list[WeatherPointOut]


class WeatherHistoryOut(BaseModel):
    location_key: str
    period: dict[str, str]
    meta: Meta
    daily: list[WeatherPointOut]


# --------------------------------------------------------------------------- #
# Indicateurs
# --------------------------------------------------------------------------- #
class IndicatorOut(BaseModel):
    code: str
    label: str
    value: float | int | None
    unit: str
    formula: str
    period: dict[str, str]
    source: str
    is_synthetic: bool
    sample_days: int
    missing_days: int
    missing_dates: list[str] = []
    note: str | None = None


class ThresholdsOut(BaseModel):
    dry_day_mm: float
    heavy_rain_72h_mm: float
    heat_max_c: float
    cold_min_c: float
    dry_spell_days: int
    low_soil_moisture_pct: float
    reference_rain_mm: float
    disclaimer: str


class IndicatorsResponse(BaseModel):
    plot_id: uuid.UUID
    period: dict[str, str]
    forecast_period: dict[str, str]
    meta: Meta
    thresholds: ThresholdsOut
    indicators: list[IndicatorOut]


# --------------------------------------------------------------------------- #
# Alertes
# --------------------------------------------------------------------------- #
class AlertOut(ORMModel):
    id: uuid.UUID
    plot_id: uuid.UUID
    plot_name: str | None = None
    farm_name: str | None = None
    rule_code: str
    rule_version: str
    severity: AlertSeverity
    status: AlertStatus
    title: str
    explanation: str
    evidence_json: dict[str, Any]
    suggested_checks: list[str]
    window_start: date
    window_end: date
    created_at: datetime
    acknowledged_at: datetime | None
    closed_at: datetime | None
    resolution_note: str | None
    is_demo: bool = False


class AlertUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: AlertStatus
    resolution_note: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _note_required_for_close(self) -> AlertUpdate:
        if self.status == AlertStatus.CLOSED and not (self.resolution_note or "").strip():
            raise ValueError("Un commentaire est requis pour clôturer une alerte.")
        return self


class RuleOut(BaseModel):
    code: str
    version: str
    severity: str
    title: str
    formula: str
    inputs: str


class AlertRefreshResult(BaseModel):
    plot_id: uuid.UUID
    evaluated_at: datetime
    triggered: int
    total_open: int
    alerts: list[AlertOut]


# --------------------------------------------------------------------------- #
# Vue d'ensemble parcelle
# --------------------------------------------------------------------------- #
class PlotOverviewOut(BaseModel):
    plot: PlotOut
    cycle: CropCycleOut | None
    calendar: CropCalendarResponse | None
    weather_meta: Meta
    weather_daily: list[WeatherPointOut]
    indicators: list[IndicatorOut]
    thresholds: ThresholdsOut
    alerts: list[AlertOut]
    observation_count: int
    last_observation_at: datetime | None


class ImportResultRow(BaseModel):
    line: int
    status: Literal["created", "error"]
    message: str | None = None
    plot_id: uuid.UUID | None = None


class ImportResult(BaseModel):
    total_lines: int
    created: int
    errors: int
    rows: list[ImportResultRow]


class DashboardStats(BaseModel):
    farms: int
    plots: int
    area_ha: float
    open_alerts: int
    high_severity_alerts: int
    observations_last_7_days: int
    demo_data: bool


class WeatherStatusOut(BaseModel):
    provider: str
    configured: bool
    last_fetch_at: datetime | None
    cache_entries: int
    degraded_plots: int
