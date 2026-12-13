"""Routeur agrégé /api/v1."""

from fastapi import APIRouter

from agrosignal.api.v1 import (
    alerts,
    auth,
    farms,
    meta,
    observations,
    plots,
    reports,
    weather,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(farms.router)
api_router.include_router(plots.router)
api_router.include_router(observations.router)
api_router.include_router(weather.router)
api_router.include_router(alerts.router)
api_router.include_router(reports.router)
api_router.include_router(meta.router)
