"""Service health and readiness routes."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter

from app import __version__
from app.core.config import get_settings
from app.schemas.geospatial import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="Geospatial service health")
async def health() -> HealthResponse:
    settings = get_settings()
    live_configured = settings.satellite_provider.strip().lower() == "planetary_computer"
    return HealthResponse(
        status="ok",
        service="heatmap-geospatial",
        version=__version__,
        data_mode=settings.data_mode,
        providers={
            "demo": "available",
            "live": "available" if live_configured else "not_configured",
        },
        timestamp=datetime.now(timezone.utc).isoformat(),
    )
