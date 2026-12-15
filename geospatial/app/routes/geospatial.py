"""HTTP routes for the geospatial service."""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, status

from app.core.config import get_settings
from app.schemas.geospatial import GeospatialAnalyzeRequest, GeospatialFeatureCollection
from app.services.geocoding import GeocodingError, GeocodingUnavailableError
from app.services.geojson import build_feature_collection
from app.services.satellite import (
    DemoDataProvider,
    LiveDataProvider,
    SatelliteProviderNotConfigured,
    SatelliteProviderUnavailable,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/internal/v1/geospatial", tags=["geospatial"])


@router.post(
    "/analyze",
    response_model=GeospatialFeatureCollection,
    summary="Return environmental metrics as a GeoJSON FeatureCollection",
)
async def analyze_geospatial(payload: GeospatialAnalyzeRequest) -> GeospatialFeatureCollection:
    settings = get_settings()

    if payload.data_mode == "live":
        live_provider = LiveDataProvider(settings)
        if not live_provider.is_configured:
            raise HTTPException(
                status_code=status.HTTP_501_NOT_IMPLEMENTED,
                detail=(
                    "Live satellite data is not configured in this milestone. "
                    "Use data_mode='demo' for clearly labelled synthetic data."
                ),
            )
        try:
            dataset = await live_provider.load_async(payload.city)
        except SatelliteProviderNotConfigured as exc:
            raise HTTPException(
                status_code=status.HTTP_501_NOT_IMPLEMENTED,
                detail=str(exc),
            ) from exc
        except GeocodingError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(exc),
            ) from exc
        except (GeocodingUnavailableError, SatelliteProviderUnavailable) as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc

        return build_feature_collection(dataset, payload.city, payload.data_mode)

    provider = DemoDataProvider(settings)

    try:
        dataset = provider.load(payload.city)
    except SatelliteProviderUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except FileNotFoundError as exc:
        logger.exception("Demo dataset file is missing")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Demo dataset is not available on the server.",
        ) from exc
    except ValueError as exc:
        logger.exception("Demo dataset failed validation")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Demo dataset validation failed: {exc}",
        ) from exc

    return build_feature_collection(dataset, payload.city, payload.data_mode)
