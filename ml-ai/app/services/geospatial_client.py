"""HTTP client for the independent geospatial service."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class GeospatialServiceError(RuntimeError):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


async def fetch_geospatial_analysis(
    city: str,
    data_mode: str,
    settings: Settings | None = None,
) -> dict[str, Any]:
    config = settings or get_settings()
    url = f"{config.geospatial_api_url.rstrip('/')}/internal/v1/geospatial/analyze"

    try:
        async with httpx.AsyncClient(timeout=config.geospatial_timeout_seconds) as client:
            response = await client.post(
                url,
                json={"city": city, "data_mode": data_mode},
            )
    except httpx.TimeoutException as exc:
        logger.warning("Geospatial service timed out at %s", url)
        raise GeospatialServiceError(
            "Geospatial service timed out.", status_code=504
        ) from exc
    except httpx.HTTPError as exc:
        logger.warning("Geospatial service request failed: %s", exc)
        raise GeospatialServiceError(
            "Geospatial service is unreachable.", status_code=502
        ) from exc

    if response.status_code == 501:
        detail = "Live satellite data is not configured."
        try:
            body = response.json()
            if isinstance(body, dict) and isinstance(body.get("detail"), str):
                detail = body["detail"][:400]
        except ValueError:
            pass
        raise GeospatialServiceError(detail, status_code=501)

    if response.status_code >= 400:
        logger.warning(
            "Geospatial service returned %s: %s",
            response.status_code,
            response.text[:300],
        )
        raise GeospatialServiceError(
            f"Geospatial service returned HTTP {response.status_code}.",
            status_code=502,
        )

    try:
        payload = response.json()
    except ValueError as exc:
        raise GeospatialServiceError(
            "Geospatial service returned invalid JSON.", status_code=502
        ) from exc

    if not isinstance(payload, dict):
        raise GeospatialServiceError(
            "Geospatial service returned an unexpected payload.", status_code=502
        )

    return payload
