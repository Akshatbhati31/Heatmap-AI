"""HEATMAP AI — Geospatial FastAPI service (port 8001)."""

from __future__ import annotations

from fastapi import FastAPI

from app import __version__
from app.routes.geospatial import router as geospatial_router
from app.routes.health import router as health_router

app = FastAPI(
    title="HEATMAP AI — Geospatial Service",
    version=__version__,
    description=(
        "Independent geospatial service. Returns a GeoJSON FeatureCollection of "
        "environmental measurements. The default provider is a clearly labelled "
        "synthetic demo dataset, not satellite-observed data."
    ),
)

app.include_router(health_router)
app.include_router(geospatial_router)


@app.get("/", include_in_schema=False)
async def root() -> dict:
    return {
        "service": "heatmap-geospatial",
        "version": __version__,
        "docs": "/docs",
        "health": "/health",
    }
