"""Public analysis route."""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, status

from app.schemas.analysis import AnalyzeRequest, AnalyzeResponse
from app.services.analysis import GeospatialContractError, build_analysis
from app.services.gemini import enrich_with_gemini
from app.services.geospatial_client import GeospatialServiceError, fetch_geospatial_analysis

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["analysis"])


@router.post(
    "/analyze",
    response_model=AnalyzeResponse,
    summary="Analyse urban heat zones and recommend cooling actions",
)
async def analyze(payload: AnalyzeRequest) -> AnalyzeResponse:
    try:
        geojson = await fetch_geospatial_analysis(payload.city, payload.data_mode)
    except GeospatialServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    try:
        analysis = build_analysis(geojson, payload.city, payload.data_mode)
    except GeospatialContractError as exc:
        logger.warning("Geospatial contract error: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Geospatial response did not match the API contract: {exc}",
        ) from exc

    try:
        return await enrich_with_gemini(analysis)
    except Exception:  # noqa: BLE001 - never break the deterministic analysis
        logger.exception("Unexpected Gemini enrichment failure")
        return analysis
