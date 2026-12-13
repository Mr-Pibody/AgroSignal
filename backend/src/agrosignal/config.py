"""Configuration centralisée (12-factor, via variables d'environnement)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/src/agrosignal/config.py -> remonte à la racine du dépôt
BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(PROJECT_DIR / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Application ---
    app_name: str = "AgroSignal"
    app_env: str = "development"
    app_version: str = "1.0.0"
    api_prefix: str = "/api/v1"
    log_level: str = "INFO"
    # Fuseau utilisé pour l'affichage ; le stockage reste en UTC.
    display_timezone: str = "Africa/Porto-Novo"

    # --- Base de données ---
    database_url: str = Field(
        default="postgresql+psycopg://agrosignal:agrosignal@127.0.0.1:5432/agrosignal",
        description="URL SQLAlchemy. Doit rester PostgreSQL pour l'application.",
    )
    db_echo: bool = False
    db_pool_size: int = 5
    db_max_overflow: int = 5

    # --- Sécurité ---
    secret_key: str = "dev-only-insecure-secret-change-me-0123456789abcdef"
    access_token_ttl_minutes: int = 480
    jwt_algorithm: str = "HS256"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000"
    # Limitation de débit simple (en mémoire) sur les endpoints sensibles.
    login_rate_limit_attempts: int = 8
    login_rate_limit_window_seconds: int = 300

    # --- Météo ---
    weather_provider: str = "open_meteo"
    weather_base_url: str = "https://api.open-meteo.com/v1/forecast"
    weather_archive_url: str = "https://archive-api.open-meteo.com/v1/archive"
    weather_timeout_seconds: float = 8.0
    weather_max_retries: int = 1
    weather_cache_ttl_seconds: int = 900
    weather_history_cache_ttl_seconds: int = 21600
    weather_max_calls_per_minute: int = 30
    weather_allow_demo_fallback: bool = True
    weather_attribution: str = "Données météo : Open-Meteo (licence CC BY 4.0)"
    demo_dataset_path: str = "data/sample/weather_demo.json"

    # --- Indicateurs / seuils (indicatifs, à valider localement) ---
    threshold_dry_day_mm: float = 0.5
    threshold_heavy_rain_72h_mm: float = 40.0
    threshold_heat_max_c: float = 38.0
    threshold_cold_min_c: float = 15.0
    threshold_dry_spell_days: int = 10
    threshold_low_soil_moisture_pct: float = 20.0
    indicator_default_window_days: int = 14

    # --- Rapports ---
    max_csv_rows: int = 20000
    max_upload_bytes: int = 2 * 1024 * 1024  # 2 Mo pour les imports CSV

    # --- Amorçage ---------------------------------------------------------
    seed_demo_data: bool = True

    @field_validator("app_env")
    @classmethod
    def _validate_env(cls, value: str) -> str:
        allowed = {"development", "test", "production"}
        if value not in allowed:
            raise ValueError(f"app_env doit être dans {sorted(allowed)}")
        return value

    @model_validator(mode="after")
    def _validate_production_security(self) -> Settings:
        if self.app_env == "production":
            if len(self.secret_key) < 32 or self.secret_key.startswith("dev-only"):
                raise ValueError("SECRET_KEY doit être une clé forte d'au moins 32 caractères en production")
            if "*" in self.cors_origin_list:
                raise ValueError("CORS_ORIGINS ne peut pas contenir '*' en production")
            if any("localhost" in origin or "127.0.0.1" in origin for origin in self.cors_origin_list):
                raise ValueError("CORS_ORIGINS doit contenir uniquement les origines publiques en production")
            if self.seed_demo_data:
                raise ValueError("SEED_DEMO_DATA doit être false en production")
            if self.database_url == "postgresql+psycopg://agrosignal:agrosignal@127.0.0.1:5432/agrosignal":
                raise ValueError("DATABASE_URL doit être explicitement configurée en production")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def demo_dataset_file(self) -> Path:
        p = Path(self.demo_dataset_path)
        return p if p.is_absolute() else PROJECT_DIR / p


@lru_cache
def get_settings() -> Settings:
    return Settings()


def reset_settings_cache() -> None:
    """Utilisé par les tests pour recharger la configuration."""
    get_settings.cache_clear()
