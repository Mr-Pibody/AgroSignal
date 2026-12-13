"""Modèles ORM — monolithe modulaire, domaine explicite.

Conventions :
- identifiants UUID v4 générés côté application ;
- tous les horodatages sont stockés en UTC (TIMESTAMPTZ) ;
- contraintes de cohérence en base (CHECK / UNIQUE / FK), pas seulement côté frontend.
"""

from __future__ import annotations

import enum
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy import (
    Enum as SAEnum,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from agrosignal.db import Base


def enum_col(enum_cls, name: str):
    """Enum PostgreSQL natif stockant les *valeurs* (minuscules) et non les noms Python."""
    return SAEnum(
        enum_cls,
        name=name,
        native_enum=True,
        values_callable=lambda e: [member.value for member in e],
    )


def utcnow() -> datetime:
    return datetime.now(UTC)


class UserRole(enum.StrEnum):
    ADMIN = "admin"
    OPERATOR = "operator"
    READER = "reader"


class IrrigationType(enum.StrEnum):
    RAIN_FED = "rain_fed"
    DRIP = "drip"
    FURROW = "furrow"
    SPRINKLER = "sprinkler"
    MANUAL = "manual"


class CropCycleStatus(enum.StrEnum):
    ACTIVE = "active"
    HARVESTED = "harvested"
    ABANDONED = "abandoned"


class ObservationType(enum.StrEnum):
    CROP_CONDITION = "crop_condition"
    SOIL_MOISTURE = "soil_moisture"
    RAINFALL = "rainfall"
    PEST_SYMPTOM = "pest_symptom"
    IRRIGATION = "irrigation"
    FIELD_WORK = "field_work"
    OTHER = "other"


class WeatherSource(enum.StrEnum):
    OPEN_METEO = "open_meteo"
    DEMO_DATASET = "demo_dataset"
    MANUAL = "manual"


class AlertSeverity(enum.StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class AlertStatus(enum.StrEnum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    CLOSED = "closed"


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = _uuid_pk()
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        enum_col(UserRole, "user_role"), nullable=False, default=UserRole.OPERATOR
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )

    farms: Mapped[list[Farm]] = relationship(back_populates="owner", cascade="all, delete-orphan")


class Farm(Base):
    __tablename__ = "farms"
    __table_args__ = (
        UniqueConstraint("owner_id", "name", name="uq_farms_owner_name"),
        CheckConstraint("char_length(trim(name)) > 0", name="ck_farms_name_not_blank"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    region: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    country_code: Mapped[str] = mapped_column(String(2), nullable=False, default="BJ")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )

    owner: Mapped[User] = relationship(back_populates="farms")
    plots: Mapped[list[Plot]] = relationship(
        back_populates="farm", cascade="all, delete-orphan", passive_deletes=True
    )


class CropCycle(Base):
    __tablename__ = "crop_cycles"
    __table_args__ = (
        CheckConstraint(
            "expected_harvest_date IS NULL OR expected_harvest_date >= planting_date",
            name="ck_crop_cycles_dates_order",
        ),
        Index("ix_crop_cycles_plot_status", "plot_id", "status"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    plot_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("plots.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    crop_code: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    variety: Mapped[str | None] = mapped_column(String(120))
    planting_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    expected_harvest_date: Mapped[date | None] = mapped_column(Date)
    growth_stage: Mapped[str | None] = mapped_column(String(60))
    status: Mapped[CropCycleStatus] = mapped_column(
        enum_col(CropCycleStatus, "crop_cycle_status"),
        nullable=False,
        default=CropCycleStatus.ACTIVE,
    )
    calendar_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("calendar_profiles.id", ondelete="SET NULL")
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )

    plot: Mapped[Plot] = relationship(back_populates="crop_cycles", foreign_keys=[plot_id])
    observations: Mapped[list[FieldObservation]] = relationship(back_populates="crop_cycle")
    calendar_profile: Mapped[CalendarProfile | None] = relationship(back_populates="cycles")


class Plot(Base):
    __tablename__ = "plots"
    __table_args__ = (
        UniqueConstraint("farm_id", "name", name="uq_plots_farm_name"),
        CheckConstraint("area_ha > 0", name="ck_plots_area_positive"),
        CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_plots_latitude_range"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="ck_plots_longitude_range"),
        Index("ix_plots_lat_lon", "latitude", "longitude"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    farm_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    area_ha: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    latitude: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    longitude: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    soil_type: Mapped[str | None] = mapped_column(String(80))
    irrigation_type: Mapped[IrrigationType | None] = mapped_column(
        enum_col(IrrigationType, "irrigation_type")
    )
    active_cycle_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("crop_cycles.id", ondelete="SET NULL", use_alter=True)
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )

    farm: Mapped[Farm] = relationship(back_populates="plots")
    crop_cycles: Mapped[list[CropCycle]] = relationship(
        back_populates="plot",
        cascade="all, delete-orphan",
        foreign_keys="CropCycle.plot_id",
        order_by="CropCycle.planting_date.desc()",
    )
    active_cycle: Mapped[CropCycle | None] = relationship(
        foreign_keys=[active_cycle_id], post_update=True, lazy="joined"
    )
    observations: Mapped[list[FieldObservation]] = relationship(
        back_populates="plot", cascade="all, delete-orphan", passive_deletes=True
    )
    alerts: Mapped[list[Alert]] = relationship(
        back_populates="plot", cascade="all, delete-orphan", passive_deletes=True
    )


class FieldObservation(Base):
    __tablename__ = "field_observations"
    __table_args__ = (
        Index("ix_obs_plot_observed_at", "plot_id", "observed_at"),
        Index("ix_obs_type_observed_at", "observation_type", "observed_at"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    plot_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("plots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    crop_cycle_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("crop_cycles.id", ondelete="SET NULL"), index=True
    )
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    observation_type: Mapped[ObservationType] = mapped_column(
        enum_col(ObservationType, "observation_type"), nullable=False
    )
    value_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    notes: Mapped[str | None] = mapped_column(Text)
    photo_key: Mapped[str | None] = mapped_column(String(255))
    # Référence externe stable : garantit l'idempotence du seed et des imports CSV.
    external_ref: Mapped[str | None] = mapped_column(String(120), unique=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )

    plot: Mapped[Plot] = relationship(back_populates="observations")
    crop_cycle: Mapped[CropCycle | None] = relationship(back_populates="observations")
    author: Mapped[User] = relationship(lazy="joined")


class WeatherRecord(Base):
    """Série météo journalière — porte toujours sa source et son horodatage de récupération."""

    __tablename__ = "weather_records"
    __table_args__ = (
        UniqueConstraint(
            "location_key",
            "observed_on",
            "forecast_flag",
            "source",
            name="uq_weather_location_day_kind_source",
        ),
        CheckConstraint(
            "temperature_max IS NULL OR temperature_min IS NULL OR temperature_max >= temperature_min",
            name="ck_weather_temp_order",
        ),
        CheckConstraint("precipitation_mm IS NULL OR precipitation_mm >= 0", name="ck_weather_rain_pos"),
        Index("ix_weather_location_day", "location_key", "observed_on"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    location_key: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    observed_on: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    source: Mapped[WeatherSource] = mapped_column(enum_col(WeatherSource, "weather_source"), nullable=False)
    temperature_min: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    temperature_max: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    precipitation_mm: Mapped[Decimal | None] = mapped_column(Numeric(7, 2))
    humidity_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    wind_speed_kmh: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    forecast_flag: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        # Idempotence : une seule alerte par (parcelle, règle, fenêtre temporelle).
        UniqueConstraint("plot_id", "rule_code", "window_start", "window_end", name="uq_alerts_rule_window"),
        Index("ix_alerts_plot_status", "plot_id", "status"),
        Index("ix_alerts_status_created", "status", "created_at"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    plot_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("plots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rule_code: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    rule_version: Mapped[str] = mapped_column(String(20), nullable=False)
    severity: Mapped[AlertSeverity] = mapped_column(enum_col(AlertSeverity, "alert_severity"), nullable=False)
    status: Mapped[AlertStatus] = mapped_column(
        enum_col(AlertStatus, "alert_status"),
        nullable=False,
        default=AlertStatus.OPEN,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    window_start: Mapped[date] = mapped_column(Date, nullable=False)
    window_end: Mapped[date] = mapped_column(Date, nullable=False)
    suggested_checks: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    acknowledged_by: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolution_note: Mapped[str | None] = mapped_column(Text)

    plot: Mapped[Plot] = relationship(back_populates="alerts")


class CalendarProfile(Base):
    __tablename__ = "calendar_profiles"
    __table_args__ = (
        UniqueConstraint("crop_code", "region_code", "version", name="uq_calendar_crop_region_version"),
        CheckConstraint("char_length(source_note) > 0", name="ck_calendar_source_note_required"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    crop_code: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    crop_label: Mapped[str] = mapped_column(String(120), nullable=False)
    region_code: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    stages_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    thresholds_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    source_note: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[str] = mapped_column(String(20), nullable=False, default="1.0.0")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )

    cycles: Mapped[list[CropCycle]] = relationship(back_populates="calendar_profile")
