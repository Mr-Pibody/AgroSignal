"""Dépendances transverses : pagination, contrôle d'accès, services injectés."""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass

from fastapi import Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from agrosignal.config import Settings, get_settings
from agrosignal.errors import ApiError, forbidden, not_found
from agrosignal.models import Farm, Plot, User, UserRole
from agrosignal.services.weather import WeatherService, get_weather_service


@dataclass(frozen=True)
class PageParams:
    page: int
    page_size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


def page_params(
    page: int = Query(1, ge=1, description="Numéro de page (1-indexé)"),
    page_size: int = Query(20, ge=1, le=100, description="Taille de page (max 100)"),
) -> PageParams:
    return PageParams(page=page, page_size=page_size)


def paginate(page: int, page_size: int, total: int, items: list) -> dict:
    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "pages": math.ceil(total / page_size) if page_size else 0,
    }


def get_weather() -> WeatherService:
    return get_weather_service()


def get_settings_dep() -> Settings:
    return get_settings()


# --------------------------------------------------------------------------- #
# Contrôle d'accès (multi-exploitations)
# --------------------------------------------------------------------------- #
def is_global_reader(user: User) -> bool:
    """Les rôles admin et reader ont une vue globale ; l'opérateur est restreint à ses fermes."""
    return user.role in (UserRole.ADMIN, UserRole.READER)


def accessible_farm_ids(db: Session, user: User) -> list[uuid.UUID] | None:
    """None = accès global ; sinon liste des exploitations accessibles."""
    if is_global_reader(user):
        return None
    return list(db.scalars(select(Farm.id).where(Farm.owner_id == user.id)))


def ensure_farm_access(db: Session, farm: Farm, user: User) -> None:
    if is_global_reader(user) or farm.owner_id == user.id:
        return
    raise forbidden("Cette exploitation n'appartient pas à votre compte.")


def get_plot_for_user(db: Session, plot_id: uuid.UUID, user: User) -> Plot:
    plot = db.get(Plot, plot_id)
    if plot is None:
        raise not_found("Parcelle")
    ensure_farm_access(db, plot.farm, user)
    return plot


def get_farm_for_user(db: Session, farm_id: uuid.UUID, user: User) -> Farm:
    farm = db.get(Farm, farm_id)
    if farm is None:
        raise not_found("Exploitation")
    ensure_farm_access(db, farm, user)
    return farm


def assert_can_delete(user: User) -> None:
    if user.role != UserRole.ADMIN:
        raise ApiError(
            "FORBIDDEN",
            "Seul un administrateur peut supprimer une exploitation ou une parcelle.",
            403,
        )
