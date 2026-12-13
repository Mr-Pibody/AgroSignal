"""Exploitations."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from agrosignal.api.deps import (
    PageParams,
    accessible_farm_ids,
    assert_can_delete,
    get_farm_for_user,
    page_params,
    paginate,
)
from agrosignal.db import get_db
from agrosignal.errors import conflict, not_found
from agrosignal.models import Farm, Plot, User
from agrosignal.schemas import FarmCreate, FarmOut, FarmUpdate, Message, Page
from agrosignal.security import require_admin, require_operator, require_reader

router = APIRouter(prefix="/farms", tags=["Exploitations"])


def _to_out(db: Session, farm: Farm) -> FarmOut:
    count = db.scalar(select(func.count(Plot.id)).where(Plot.farm_id == farm.id)) or 0
    data = FarmOut.model_validate(farm)
    data.plot_count = int(count)
    return data


@router.get("", response_model=Page[FarmOut], summary="Lister les exploitations accessibles")
def list_farms(
    params: PageParams = Depends(page_params),
    search: str | None = Query(None, max_length=120, description="Recherche sur le nom ou la région"),
    db: Session = Depends(get_db),
    user: User = Depends(require_reader),
) -> Page[FarmOut]:
    stmt = select(Farm)
    ids = accessible_farm_ids(db, user)
    if ids is not None:
        stmt = stmt.where(Farm.id.in_(ids)) if ids else stmt.where(False)
    if search:
        pattern = f"%{search.strip().lower()}%"
        stmt = stmt.where(or_(func.lower(Farm.name).like(pattern), func.lower(Farm.region).like(pattern)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = list(db.scalars(stmt.order_by(Farm.name).offset(params.offset).limit(params.page_size)))
    return Page[FarmOut](**paginate(params.page, params.page_size, total, [_to_out(db, f) for f in rows]))


@router.post(
    "",
    response_model=FarmOut,
    status_code=status.HTTP_201_CREATED,
    summary="Créer une exploitation",
)
def create_farm(
    payload: FarmCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_operator),
) -> FarmOut:
    exists = db.scalar(select(Farm).where(Farm.owner_id == user.id, Farm.name == payload.name))
    if exists is not None:
        raise conflict("Vous avez déjà une exploitation portant ce nom.")
    farm = Farm(
        name=payload.name,
        region=payload.region,
        country_code=payload.country_code,
        owner_id=user.id,
        is_demo=False,
    )
    db.add(farm)
    db.commit()
    db.refresh(farm)
    return _to_out(db, farm)


@router.get("/{farm_id}", response_model=FarmOut, summary="Détail d'une exploitation")
def get_farm(
    farm_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(require_reader),
) -> FarmOut:
    return _to_out(db, get_farm_for_user(db, farm_id, user))


@router.patch("/{farm_id}", response_model=FarmOut, summary="Modifier une exploitation")
def update_farm(
    farm_id: uuid.UUID,
    payload: FarmUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_operator),
) -> FarmOut:
    farm = get_farm_for_user(db, farm_id, user)
    data = payload.model_dump(exclude_unset=True)
    if data.get("country_code"):
        data["country_code"] = data["country_code"].upper()
    if "name" in data and data["name"] and data["name"] != farm.name:
        dup = db.scalar(
            select(Farm).where(Farm.owner_id == farm.owner_id, Farm.name == data["name"], Farm.id != farm.id)
        )
        if dup is not None:
            raise conflict("Une exploitation portant ce nom existe déjà pour ce propriétaire.")
    for key, value in data.items():
        setattr(farm, key, value)
    db.commit()
    db.refresh(farm)
    return _to_out(db, farm)


@router.delete(
    "/{farm_id}",
    response_model=Message,
    summary="Supprimer une exploitation (administrateur)",
    description="Suppression en cascade des parcelles, cycles, observations et alertes associés.",
)
def delete_farm(
    farm_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> Message:
    assert_can_delete(user)
    farm = db.get(Farm, farm_id)
    if farm is None:
        raise not_found("Exploitation")
    db.delete(farm)
    db.commit()
    return Message(message="Exploitation supprimée.")
