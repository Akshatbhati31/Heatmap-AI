"""HEATMAP AI — ML & AI FastAPI service (port 8000)."""

from __future__ import annotations

import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.core.config import get_settings
from app.routes.analyze import router as analyze_router
from app.routes.health import router as health_router
from app.routes.shadow import router as shadow_router
from app.services.shadow_ml import ShadowMLService

# Ensure application INFO logs (including [MEMORY_DIAGNOSTIC]) are emitted under
# Uvicorn, whose default LOGGING_CONFIG only configures uvicorn.* loggers and leaves
# the root logger at WARNING with no handlers.
_app_logger = logging.getLogger("app")
if _app_logger.level == logging.NOTSET or _app_logger.level > logging.INFO:
    _app_logger.setLevel(logging.INFO)
if not _app_logger.handlers and not logging.getLogger().handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(logging.Formatter("%(levelname)s:     %(name)s - %(message)s"))
    _app_logger.addHandler(_handler)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.shadow_ml.initialize(get_settings())
    yield


app = FastAPI(
    title="HEATMAP AI — ML & AI Service",
    version=__version__,
    lifespan=lifespan,
    description=(
        "Public analysis API for HEATMAP AI. It fetches environmental measurements "
        "from the independent geospatial service, applies transparent rule-based "
        "scoring, ranks candidate cooling actions, and optionally enriches zone "
        "explanations with Gemini. Deterministic fallback is always available."
    ),
)

app.state.shadow_ml = ShadowMLService()

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(analyze_router)
app.include_router(shadow_router)


@app.get("/", include_in_schema=False)
async def root() -> dict:
    return {
        "service": "heatmap-ml-ai",
        "version": __version__,
        "docs": "/docs",
        "health": "/health",
        "analyze": "/api/v1/analyze",
    }
