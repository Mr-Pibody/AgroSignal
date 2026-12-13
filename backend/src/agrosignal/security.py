"""Authentification JWT (HS256) + hachage Argon2id + rôles.

Stratégie documentée dans docs/DECISIONS.md :
- JWT d'accès signé HS256, durée de vie configurable (8 h par défaut en démo) ;
- mot de passe haché avec Argon2id (argon2-cffi) ;
- rôles minimalistes : admin / operator / reader ;
- limitation de débit en mémoire sur /auth/login ;
- aucun token ni secret journalisé.
"""

from __future__ import annotations

import time
import uuid
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from agrosignal.config import Settings, get_settings
from agrosignal.db import get_db
from agrosignal.models import User, UserRole

_hasher = PasswordHasher()
_bearer = HTTPBearer(auto_error=False)

ROLE_RANK = {UserRole.READER: 1, UserRole.OPERATOR: 2, UserRole.ADMIN: 3}


# --------------------------------------------------------------------------- #
# Mots de passe
# --------------------------------------------------------------------------- #
def hash_password(plain: str) -> str:
    return _hasher.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return _hasher.verify(hashed, plain)
    except (VerificationError, ValueError):
        return False


# --------------------------------------------------------------------------- #
# JWT
# --------------------------------------------------------------------------- #
def create_access_token(user: User, settings: Settings | None = None) -> tuple[str, int]:
    settings = settings or get_settings()
    now = datetime.now(UTC)
    expires = now + timedelta(minutes=settings.access_token_ttl_minutes)
    payload: dict[str, Any] = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role.value,
        "iat": int(now.timestamp()),
        "exp": int(expires.timestamp()),
        "jti": uuid.uuid4().hex,
        "iss": "agrosignal",
    }
    token = jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)
    return token, settings.access_token_ttl_minutes * 60


def decode_token(token: str, settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    return jwt.decode(
        token,
        settings.secret_key,
        algorithms=[settings.jwt_algorithm],
        issuer="agrosignal",
    )


# --------------------------------------------------------------------------- #
# Limitation de débit (en mémoire, par processus)
# --------------------------------------------------------------------------- #
_attempts: dict[str, deque[float]] = defaultdict(deque)


def check_rate_limit(key: str, settings: Settings) -> None:
    now = time.monotonic()
    window = settings.login_rate_limit_window_seconds
    bucket = _attempts[key]
    while bucket and now - bucket[0] > window:
        bucket.popleft()
    if len(bucket) >= settings.login_rate_limit_attempts:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Trop de tentatives de connexion. Réessayez dans quelques minutes.",
        )
    bucket.append(now)


def reset_rate_limit() -> None:
    _attempts.clear()


# --------------------------------------------------------------------------- #
# Dépendances FastAPI
# --------------------------------------------------------------------------- #
def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentification requise.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_token(credentials.credentials, settings)
        user_id = uuid.UUID(payload["sub"])
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Jeton invalide ou expiré.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Compte inactif.")
    request.state.current_user_id = str(user.id)
    return user


def require_role(minimum: UserRole):
    """Fabrique de dépendance : exige un rôle au moins égal à ``minimum``."""

    def _dep(user: User = Depends(get_current_user)) -> User:
        if ROLE_RANK[user.role] < ROLE_RANK[minimum]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Votre rôle ne permet pas cette action.",
            )
        return user

    return _dep


require_reader = require_role(UserRole.READER)
require_operator = require_role(UserRole.OPERATOR)
require_admin = require_role(UserRole.ADMIN)


def find_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.strip().lower()))
