"""Health route for the ML & AI service."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter

from app import __version__
from app.core.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/health", summary="ML & AI service health")
async def health() -> dict:
    settings = get_settings()
    return {
        "status": "ok",
        "service": "heatmap-ml-ai",
        "version": __version__,
        "geospatial_api_url": settings.geospatial_api_url,
        "gemini": {
            "configured": settings.gemini_configured,
            "model": settings.gemini_model_name if settings.gemini_configured else None,
            "fallback": "deterministic",
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
