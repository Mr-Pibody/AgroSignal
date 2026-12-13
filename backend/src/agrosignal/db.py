"""Session SQLAlchemy 2.x, Base déclarative et dépendance FastAPI."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from agrosignal.config import get_settings


class Base(DeclarativeBase):
    """Base déclarative commune."""


_settings = get_settings()

engine = create_engine(
    _settings.database_url,
    echo=_settings.db_echo,
    pool_pre_ping=True,
    pool_size=_settings.db_pool_size,
    max_overflow=_settings.db_max_overflow,
    future=True,
)

# Horodatage UTC garanti côté base pour les colonnes TIMESTAMPTZ.
if engine.dialect.name == "postgresql":

    @event.listens_for(engine, "connect")
    def _set_utc(dbapi_connection, _record):  # pragma: no cover - dépend du driver
        with dbapi_connection.cursor() as cur:
            cur.execute("SET TIME ZONE 'UTC'")


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_db() -> Iterator[Session]:
    """Dépendance FastAPI : une session par requête, rollback en cas d'erreur."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def session_scope() -> Iterator[Session]:
    """Contexte transactionnel explicite pour scripts et services."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def check_database() -> tuple[bool, str | None]:
    """Vérification utilisée par /ready."""
    from sqlalchemy import text

    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, None
    except Exception as exc:  # pragma: no cover - dépend de l'environnement
        return False, exc.__class__.__name__
