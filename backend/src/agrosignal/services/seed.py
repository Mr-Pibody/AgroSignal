"""Seed idempotent du jeu de démonstration.

Idempotence garantie par des clés naturelles :
- utilisateur : email ;
- calendrier : (crop_code, region_code, version) ;
- exploitation : (owner_id, name) ;
- parcelle : (farm_id, name) ;
- cycle : un seul cycle de démonstration actif par parcelle ;
- observation : ``external_ref`` déterministe (contrainte UNIQUE en base).

Une seconde exécution ne crée donc aucun doublon, même un autre jour.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from agrosignal.models import (
    CalendarProfile,
    CropCycle,
    CropCycleStatus,
    Farm,
    FieldObservation,
    IrrigationType,
    ObservationType,
    Plot,
    User,
    UserRole,
)
from agrosignal.observability import logger
from agrosignal.security import hash_password
from agrosignal.seed_data import (
    CALENDAR_PROFILES,
    CALENDAR_SOURCE_NOTE,
    DEMO_FARMS,
    DEMO_OBSERVATIONS,
    DEMO_PASSWORD,
    DEMO_USERS,
)


@dataclass
class SeedReport:
    users_created: int = 0
    farms_created: int = 0
    plots_created: int = 0
    cycles_created: int = 0
    observations_created: int = 0
    calendars_created: int = 0
    skipped: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, object]:
        return {
            "users_created": self.users_created,
            "farms_created": self.farms_created,
            "plots_created": self.plots_created,
            "cycles_created": self.cycles_created,
            "observations_created": self.observations_created,
            "calendars_created": self.calendars_created,
            "skipped": self.skipped,
        }


def seed_demo_data(db: Session, *, anchor: date | None = None, password: str = DEMO_PASSWORD) -> SeedReport:
    anchor = anchor or date.today()
    report = SeedReport()

    # --- Utilisateurs -----------------------------------------------------
    users: dict[str, User] = {}
    for spec in DEMO_USERS:
        email = spec["email"].lower()
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(
                email=email,
                full_name=spec["full_name"],
                password_hash=hash_password(password),
                role=UserRole(spec["role"]),
                is_demo=True,
            )
            db.add(user)
            db.flush()
            report.users_created += 1
        users[email] = user

    # --- Calendriers culturaux -------------------------------------------
    calendars: dict[tuple[str, str], CalendarProfile] = {}
    for spec in CALENDAR_PROFILES:
        key = (spec["crop_code"], spec["region_code"])
        existing = db.scalar(
            select(CalendarProfile).where(
                CalendarProfile.crop_code == spec["crop_code"],
                CalendarProfile.region_code == spec["region_code"],
                CalendarProfile.version == "1.0.0",
            )
        )
        if existing is None:
            existing = CalendarProfile(
                crop_code=spec["crop_code"],
                crop_label=spec["crop_label"],
                region_code=spec["region_code"],
                stages_json=spec["stages"],
                thresholds_json=spec["thresholds"],
                source_note=CALENDAR_SOURCE_NOTE,
                version="1.0.0",
                is_demo=True,
            )
            db.add(existing)
            db.flush()
            report.calendars_created += 1
        calendars[key] = existing

    # --- Exploitations, parcelles, cycles --------------------------------
    plot_by_name: dict[str, Plot] = {}
    for farm_spec in DEMO_FARMS:
        owner = users[farm_spec["owner_email"].lower()]
        farm = db.scalar(select(Farm).where(Farm.owner_id == owner.id, Farm.name == farm_spec["name"]))
        if farm is None:
            farm = Farm(
                name=farm_spec["name"],
                owner_id=owner.id,
                region=farm_spec["region"],
                country_code=farm_spec["country_code"],
                is_demo=True,
            )
            db.add(farm)
            db.flush()
            report.farms_created += 1

        for plot_spec in farm_spec["plots"]:
            plot = db.scalar(select(Plot).where(Plot.farm_id == farm.id, Plot.name == plot_spec["name"]))
            if plot is None:
                plot = Plot(
                    farm_id=farm.id,
                    name=plot_spec["name"],
                    area_ha=plot_spec["area_ha"],
                    latitude=plot_spec["latitude"],
                    longitude=plot_spec["longitude"],
                    soil_type=plot_spec["soil_type"],
                    irrigation_type=IrrigationType(plot_spec["irrigation_type"]),
                    is_demo=True,
                )
                db.add(plot)
                db.flush()
                report.plots_created += 1
            plot_by_name[plot.name] = plot

            cycle_spec = plot_spec["cycle"]
            cycle = db.scalar(
                select(CropCycle).where(
                    CropCycle.plot_id == plot.id,
                    CropCycle.is_demo.is_(True),
                    CropCycle.status == CropCycleStatus.ACTIVE,
                )
            )
            if cycle is None:
                cycle = CropCycle(
                    plot_id=plot.id,
                    crop_code=cycle_spec["crop_code"],
                    variety=cycle_spec["variety"],
                    planting_date=anchor + timedelta(days=cycle_spec["planting_offset_days"]),
                    expected_harvest_date=anchor + timedelta(days=cycle_spec["harvest_offset_days"]),
                    growth_stage=cycle_spec["growth_stage"],
                    status=CropCycleStatus.ACTIVE,
                    calendar_profile_id=(
                        profile.id
                        if (profile := calendars.get((cycle_spec["crop_code"], farm_spec["region"])))
                        else None
                    ),
                    is_demo=True,
                )
                db.add(cycle)
                db.flush()
                report.cycles_created += 1
            if plot.active_cycle_id != cycle.id:
                plot.active_cycle_id = cycle.id
                db.flush()

    # --- Observations -----------------------------------------------------
    for index, obs_spec in enumerate(DEMO_OBSERVATIONS, start=1):
        plot = plot_by_name.get(obs_spec["plot"])
        if plot is None:  # pragma: no cover - garde-fou de cohérence du dataset
            report.skipped.append(f"observation {index} : parcelle inconnue")
            continue
        ref = f"demo-obs-{index:03d}"
        if db.scalar(select(FieldObservation).where(FieldObservation.external_ref == ref)):
            continue
        observed_on = anchor + timedelta(days=obs_spec["offset_days"])
        observed_at = datetime.combine(observed_on, time(8, 0), tzinfo=UTC)
        cycle = db.scalar(
            select(CropCycle).where(CropCycle.plot_id == plot.id, CropCycle.status == CropCycleStatus.ACTIVE)
        )
        db.add(
            FieldObservation(
                plot_id=plot.id,
                crop_cycle_id=cycle.id if cycle else None,
                observed_at=observed_at,
                observation_type=ObservationType(obs_spec["type"]),
                value_json=obs_spec["value"],
                notes=obs_spec.get("notes"),
                created_by=users["exploitant@demo.agrosignal.local"].id,
                is_demo=True,
                external_ref=ref,
            )
        )
        report.observations_created += 1

    db.commit()
    logger.info(
        "seed_completed",
        extra={"event": "seed_completed"},
    )
    return report
