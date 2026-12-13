"""Authentification et profil courant."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from agrosignal.config import Settings, get_settings
from agrosignal.db import get_db
from agrosignal.errors import ApiError
from agrosignal.models import User
from agrosignal.schemas import LoginRequest, TokenResponse, UserOut
from agrosignal.security import (
    check_rate_limit,
    create_access_token,
    get_current_user,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["Authentification"])


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Obtenir un jeton d'accès",
    responses={
        401: {"description": "Identifiants invalides"},
        429: {"description": "Trop de tentatives"},
    },
)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    client = request.client.host if request.client else "unknown"
    check_rate_limit(f"login:{client}", settings)

    from agrosignal.security import find_user_by_email

    user = find_user_by_email(db, str(payload.email))
    if user is None or not verify_password(payload.password, user.password_hash) or not user.is_active:
        raise ApiError(
            "INVALID_CREDENTIALS",
            "Adresse e-mail ou mot de passe incorrect.",
            status.HTTP_401_UNAUTHORIZED,
        )
    token, expires_in = create_access_token(user, settings)
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserOut.model_validate(user),
    )


@router.get("/me", response_model=UserOut, summary="Profil de l'utilisateur connecté")
def me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(user)
