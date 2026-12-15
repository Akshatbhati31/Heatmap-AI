"""Service health and readiness routes."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter

from app import __version__
from app.core.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/health", summary="Geospatial service health")
async def health() -> dict:
    settings = get_settings()
    return {
        "status": "ok",
        "service": "heatmap-geospatial",
        "version": __version__,
        "data_mode": settings.data_mode,
        "providers": {
            "demo": "available",
            "live": "not_configured",
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
