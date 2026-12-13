"""Journal de terrain : observations datées et horodatées."""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from agrosignal.api.deps import (
    PageParams,
    get_plot_for_user,
    page_params,
    paginate,
)
from agrosignal.db import get_db
from agrosignal.errors import ApiError, not_found
from agrosignal.models import CropCycle, FieldObservation, ObservationType, User
from agrosignal.schemas import (
    ObservationAuthor,
    ObservationCreate,
    ObservationOut,
    Page,
)
from agrosignal.security import require_operator, require_reader

router = APIRouter(prefix="/plots/{plot_id}/observations", tags=["Journal de terrain"])


def observation_out(row: FieldObservation) -> ObservationOut:
    data = ObservationOut.model_validate(row)
    if row.author is not None:
        data.author = ObservationAuthor(
            id=row.author.id, email=row.author.email, full_name=row.author.full_name
        )
    return data


@router.get("", response_model=Page[ObservationOut], summary="Lister les observations d'une parcelle")
def list_observations(
    plot_id: uuid.UUID,
    params: PageParams = Depends(page_params),
    observation_type: ObservationType | None = Query(None),
    date_from: datetime | None = Query(None, description="Borne basse (ISO 8601, incluse)"),
    date_to: datetime | None = Query(None, description="Borne haute (ISO 8601, incluse)"),
    order: str = Query("desc", pattern="^(asc|desc)$"),
    db: Session = Depends(get_db),
    user: User = Depends(require_reader),
) -> Page[ObservationOut]:
    plot = get_plot_for_user(db, plot_id, user)
    stmt = select(FieldObservation).where(FieldObservation.plot_id == plot.id)
    if observation_type is not None:
        stmt = stmt.where(FieldObservation.observation_type == observation_type)
    if date_from is not None:
        stmt = stmt.where(FieldObservation.observed_at >= date_from)
    if date_to is not None:
        stmt = stmt.where(FieldObservation.observed_at <= date_to)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    ordering = FieldObservation.observed_at.asc() if order == "asc" else FieldObservation.observed_at.desc()
    rows = list(db.scalars(stmt.order_by(ordering).offset(params.offset).limit(params.page_size)))
    return Page[ObservationOut](
        **paginate(params.page, params.page_size, total, [observation_out(r) for r in rows])
    )


@router.post(
    "",
    response_model=ObservationOut,
    status_code=status.HTTP_201_CREATED,
    summary="Enregistrer une observation",
)
def create_observation(
    plot_id: uuid.UUID,
    payload: ObservationCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_operator),
) -> ObservationOut:
    plot = get_plot_for_user(db, plot_id, user)

    cycle_id = payload.crop_cycle_id
    if cycle_id is not None:
        cycle = db.get(CropCycle, cycle_id)
        if cycle is None or cycle.plot_id != plot.id:
            raise ApiError(
                "VALIDATION_ERROR",
                "Le cycle cultural indiqué n'appartient pas à cette parcelle.",
                422,
            )
    elif plot.active_cycle is not None:
        cycle_id = plot.active_cycle.id

    if payload.observed_at.year < 2000:
        raise ApiError("VALIDATION_ERROR", "La date d'observation est trop ancienne.", 422)

    row = FieldObservation(
        plot_id=plot.id,
        crop_cycle_id=cycle_id,
        observed_at=payload.observed_at,
        observation_type=payload.observation_type,
        value_json=payload.value.model_dump(exclude_none=True),
        notes=payload.notes,
        created_by=user.id,
        is_demo=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return observation_out(row)


@router.get("/{observation_id}", response_model=ObservationOut, summary="Détail d'une observation")
def get_observation(
    plot_id: uuid.UUID,
    observation_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(require_reader),
) -> ObservationOut:
    plot = get_plot_for_user(db, plot_id, user)
    row = db.get(FieldObservation, observation_id)
    if row is None or row.plot_id != plot.id:
        raise not_found("Observation")
    return observation_out(row)


@router.delete(
    "/{observation_id}",
    response_model=dict,
    summary="Supprimer une observation",
)
def delete_observation(
    plot_id: uuid.UUID,
    observation_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(require_operator),
) -> dict:
    plot = get_plot_for_user(db, plot_id, user)
    row = db.get(FieldObservation, observation_id)
    if row is None or row.plot_id != plot.id:
        raise not_found("Observation")
    if row.created_by != user.id and user.role.value != "admin":
        raise ApiError(
            "FORBIDDEN", "Seul l'auteur ou un administrateur peut supprimer cette observation.", 403
        )
    db.delete(row)
    db.commit()
    return {"message": "Observation supprimée."}
