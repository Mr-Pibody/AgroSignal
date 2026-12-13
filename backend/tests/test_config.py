"""Tests de garde-fous de configuration, notamment en production."""

import pytest
from pydantic import ValidationError

from agrosignal.config import Settings


def test_production_rejects_default_or_short_secret():
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(
            app_env="production",
            secret_key="short",
            cors_origins="https://agrosignal.example",
            seed_demo_data=False,
        )


def test_production_rejects_localhost_cors():
    with pytest.raises(ValidationError, match="CORS_ORIGINS"):
        Settings(
            app_env="production",
            secret_key="a" * 64,
            cors_origins="http://localhost:8000",
            seed_demo_data=False,
        )


def test_production_rejects_demo_seed():
    with pytest.raises(ValidationError, match="SEED_DEMO_DATA"):
        Settings(
            app_env="production",
            secret_key="a" * 64,
            cors_origins="https://agrosignal.example",
            seed_demo_data=True,
        )


def test_production_accepts_explicit_secure_configuration():
    settings = Settings(
        app_env="production",
        secret_key="a" * 64,
        cors_origins="https://agrosignal.example",
        database_url="postgresql+psycopg://agrosignal:secure-password@db:5432/agrosignal",
        seed_demo_data=False,
    )
    assert settings.is_production
    assert settings.seed_demo_data is False


def test_production_rejects_default_database_url():
    with pytest.raises(ValidationError, match="DATABASE_URL"):
        Settings(
            _env_file=None,
            app_env="production",
            database_url="postgresql+psycopg://agrosignal:agrosignal@127.0.0.1:5432/agrosignal",
            secret_key="a" * 64,
            cors_origins="https://agrosignal.example",
            seed_demo_data=False,
        )
