"""Fixtures de test — base PostgreSQL réelle, migrations Alembic, fournisseur météo factice.

Les tests d'intégration s'exécutent sur une base PostgreSQL dédiée (``agrosignal_test``)
créée par ``scripts/test_backend.sh`` / docker compose. Aucun test ne doit dépendre d'Internet.
"""

from __future__ import annotations

import os
import uuid
from datetime import date, timedelta

# --- Configuration AVANT tout import applicatif -----------------------------
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://agrosignal:agrosignal@127.0.0.1:5432/agrosignal_test",
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["APP_ENV"] = "test"
os.environ["SECRET_KEY"] = "test-secret-key-0123456789abcdef0123456789abcdef"
os.environ["WEATHER_ALLOW_DEMO_FALLBACK"] = "true"
os.environ["LOG_LEVEL"] = "WARNING"

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from agrosignal.config import BACKEND_DIR, get_settings
from agrosignal.db import SessionLocal, engine
from agrosignal.domain.indicators import DailyWeather
from agrosignal.models import User, UserRole
from agrosignal.security import hash_password, reset_rate_limit
from agrosignal.services.weather import ProviderSeries, WeatherProviderError, WeatherService

PASSWORD = "MotDePasse-Test-1"


class FakeProvider:
    """Fournisseur météo déterministe : 14 jours observés secs et 3 jours de pluie forte.

    Permet de tester le pipeline complet (indicateurs, règles, alertes) sans réseau.
    """

    name = "manual"  # valeur d'énumération valide ; le fournisseur est un double de test
    attribution = "Fournisseur de test (données fabriquées pour les tests)"

    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.calls = 0

    def fetch_daily(self, lat: float, lon: float, start: date, end: date) -> ProviderSeries:
        self.calls += 1
        if self.fail:
            raise WeatherProviderError("Panne simulée du fournisseur")
        today = date.today()
        points: list[DailyWeather] = []
        day = start
        while day <= end:
            if day <= today - timedelta(days=1):
                # 14 jours observés : secs, sauf le plus ancien
                precip = 5.0 if day == start else 0.0
                points.append(
                    DailyWeather(
                        day=day,
                        precipitation_mm=precip,
                        temperature_min=22.0,
                        temperature_max=33.0,
                        humidity_pct=70.0,
                        wind_speed_kmh=8.0,
                        forecast=False,
                        source=self.name,
                    )
                )
            else:
                points.append(
                    DailyWeather(
                        day=day,
                        precipitation_mm=18.0,
                        temperature_min=24.0,
                        temperature_max=39.0,
                        humidity_pct=80.0,
                        wind_speed_kmh=12.0,
                        forecast=True,
                        source=self.name,
                    )
                )
            day += timedelta(days=1)
        return ProviderSeries(points=points, source=self.name, attribution=self.attribution)


@pytest.fixture(scope="session", autouse=True)
def _migrate_database() -> None:
    """Applique les migrations Alembic sur la base de test (preuve que les migrations passent)."""
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", TEST_DATABASE_URL)
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(autouse=True)
def _clean_database(_migrate_database) -> None:
    """Base vide avant chaque test (TRUNCATE … CASCADE, rapide et sans effet de bord)."""
    tables = (
        "alerts, field_observations, crop_cycles, plots, farms, weather_records, calendar_profiles, users"
    )
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    reset_rate_limit()
    yield


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def make_user(db):
    def _make(role: str = "operator", email: str | None = None, password: str = PASSWORD) -> User:
        user = User(
            email=email or f"{role}-{uuid.uuid4().hex[:8]}@test.local",
            full_name=f"Utilisateur {role}",
            password_hash=hash_password(password),
            role=UserRole(role),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    return _make


@pytest.fixture
def fake_provider() -> FakeProvider:
    return FakeProvider()


@pytest.fixture
def app(fake_provider):
    from agrosignal.api import deps
    from agrosignal.main import create_app

    application = create_app(get_settings())
    service = WeatherService(get_settings(), provider=fake_provider, demo=None)

    def _override() -> WeatherService:
        return service

    application.dependency_overrides[deps.get_weather] = _override
    yield application
    application.dependency_overrides.clear()


@pytest.fixture
def client(app) -> TestClient:
    return TestClient(app, raise_server_exceptions=True)


@pytest.fixture
def auth_headers(client, make_user):
    def _headers(role: str = "operator", email: str | None = None) -> dict[str, str]:
        user = make_user(role=role, email=email)
        resp = client.post("/api/v1/auth/login", json={"email": user.email, "password": PASSWORD})
        assert resp.status_code == 200, resp.text
        return {"Authorization": f"Bearer {resp.json()['access_token']}"}

    return _headers


@pytest.fixture
def farm_and_plot(client, auth_headers):
    headers = auth_headers("operator")

    farm = client.post("/api/v1/farms", headers=headers, json={"name": "Ferme Test", "region": "ZOU"}).json()
    plot = client.post(
        "/api/v1/plots",
        headers=headers,
        json={
            "farm_id": farm["id"],
            "name": "Parcelle Test",
            "area_ha": 2.5,
            "latitude": 7.0,
            "longitude": 2.0,
            "soil_type": "limoneux",
            "irrigation_type": "drip",
            "cycle": {
                "crop_code": "maize",
                "variety": "Test",
                "planting_date": (date.today() - timedelta(days=40)).isoformat(),
                "expected_harvest_date": (date.today() + timedelta(days=60)).isoformat(),
                "growth_stage": "Floraison",
            },
        },
    ).json()
    return {"headers": headers, "farm": farm, "plot": plot}
