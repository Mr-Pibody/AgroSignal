"""Application FastAPI — point d'entrée unique du monolithe modulaire."""

from __future__ import annotations

from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from agrosignal import RULE_SET_VERSION, __version__
from agrosignal.api.v1 import api_router
from agrosignal.config import PROJECT_DIR, Settings, get_settings
from agrosignal.db import check_database
from agrosignal.errors import install_error_handlers
from agrosignal.observability import (
    RequestContextMiddleware,
    configure_logging,
    logger,
    request_id_ctx,
)
from agrosignal.schemas import ErrorEnvelope

DESCRIPTION = """
**AgroSignal** — système d'aide à la décision agricole fondé sur des observations de terrain,
des données météo publiques et des règles explicables.

Principes :
- **Traçabilité** — chaque valeur météo porte sa source, son horodatage, son indicateur
  observation/prévision et son unité ;
- **Transparence** — chaque indicateur et chaque alerte expose sa formule, sa période, ses seuils
  et les données utilisées ;
- **Prudence** — aucun diagnostic automatique de maladie, aucune prescription de produit,
  aucune garantie de rendement ;
- **Données synthétiques** — le jeu de démonstration est explicitement marqué comme tel.

Erreurs : format uniforme `{"error": {"code", "message", "details", "request_id"}}`.
""".strip()

TAGS_METADATA = [
    {"name": "Santé", "description": "Sondes de disponibilité et de préparation."},
    {"name": "Authentification", "description": "Connexion JWT et profil courant."},
    {"name": "Exploitations", "description": "Création et suivi des exploitations."},
    {"name": "Parcelles", "description": "Parcelles, cycles culturaux, calendrier, indicateurs."},
    {"name": "Journal de terrain", "description": "Observations datées et attribuées."},
    {"name": "Météo", "description": "Prévisions et historique par coordonnées."},
    {"name": "Alertes", "description": "Alertes explicables, acquittement et clôture."},
    {"name": "Rapports", "description": "Exports CSV et PDF."},
    {"name": "Métadonnées", "description": "Énumérations, statistiques et configuration publique."},
]


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="AgroSignal API",
        version=__version__,
        description=DESCRIPTION,
        openapi_tags=TAGS_METADATA,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID", "Content-Disposition"],
    )

    install_error_handlers(app)
    app.include_router(api_router)

    # -------------------------- Santé --------------------------
    @app.get(
        "/health",
        tags=["Santé"],
        summary="Sonde de vivacité (ne contacte aucune dépendance)",
        response_model=dict,
    )
    def health() -> dict:
        return {
            "status": "ok",
            "app": settings.app_name,
            "version": __version__,
            "rule_set_version": RULE_SET_VERSION,
        }

    @app.get(
        "/ready",
        tags=["Santé"],
        summary="Sonde de préparation : vérifie la base de données",
        responses={503: {"description": "Dépendance indisponible"}},
    )
    def ready() -> JSONResponse:
        db_ok, db_error = check_database()
        weather_configured = bool(settings.weather_base_url)
        body = {
            "status": "ready" if db_ok else "degraded",
            "checks": {
                "database": {"ok": db_ok, "error": db_error},
                "weather_provider": {
                    "ok": weather_configured,
                    "provider": settings.weather_provider,
                    "demo_fallback": settings.weather_allow_demo_fallback,
                },
            },
            "request_id": request_id_ctx.get(),
        }
        return JSONResponse(status_code=200 if db_ok else 503, content=body)

    @app.get(
        "/api/v1/openapi-error",
        include_in_schema=False,
        response_model=ErrorEnvelope,
    )
    def _error_model(_request: Request) -> dict:  # pragma: no cover - uniquement pour OpenAPI
        return {
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Exemple d'erreur structurée.",
                "details": [{"field": "area_ha", "message": "doit être > 0"}],
                "request_id": "0123abcd",
            }
        }

    _mount_frontend(app)
    logger.info("app_started", extra={"event": "app_started"})
    return app


def _mount_frontend(app: FastAPI) -> None:
    """Sert le build React s'il existe (déploiement mono-origine, sans proxy)."""
    dist = PROJECT_DIR / "frontend" / "dist"
    if not dist.exists():
        return
    assets = dist / "assets"
    if assets.exists():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/", include_in_schema=False, response_model=None)
    def index() -> FileResponse:
        return FileResponse(dist / "index.html")

    @app.get("/{full_path:path}", include_in_schema=False, response_model=None)
    def spa_fallback(full_path: str) -> FileResponse | JSONResponse:
        # Ne jamais intercepter les routes API.
        if full_path.startswith(("api/", "docs", "redoc", "openapi.json", "health", "ready")):
            return JSONResponse(status_code=404, content={"detail": "Not Found"})
        candidate = (dist / full_path).resolve()
        if candidate.is_file() and str(candidate).startswith(str(dist.resolve())):
            return FileResponse(candidate)
        return FileResponse(dist / "index.html")


app = create_app()


__all__ = ["Depends", "Path", "app", "create_app"]
