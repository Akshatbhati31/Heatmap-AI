"""City-name geocoding and AOI bounding-box validation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import Settings
from app.services.acquisition import BoundingBox


class GeocodingError(ValueError):
    """Raised when a city name is invalid, unresolvable, or yields an invalid AOI."""


class GeocodingUnavailableError(RuntimeError):
    """Raised when the geocoding service is unreachable or returns an upstream error."""


@dataclass(frozen=True)
class GeocodedAOI:
    """Validated AOI resolved from a city name."""

    requested_city: str
    display_name: str
    center_lat: float
    center_lon: float
    bbox: BoundingBox


def _clamp_bbox(
    west: float,
    south: float,
    east: float,
    north: float,
    max_span_deg: float,
) -> BoundingBox:
    """Clamp overly large bounding boxes around their center to bound raster reads."""

    lon_span = east - west
    lat_span = north - south

    if lon_span <= 0 or lat_span <= 0:
        raise GeocodingError("Geocoded bounding box has non-positive area")

    if lon_span > max_span_deg:
        center_lon = (west + east) / 2.0
        half = max_span_deg / 2.0
        west = max(-180.0, center_lon - half)
        east = min(180.0, center_lon + half)

    if lat_span > max_span_deg:
        center_lat = (south + north) / 2.0
        half = max_span_deg / 2.0
        south = max(-90.0, center_lat - half)
        north = min(90.0, center_lat + half)

    # Ensure a minimum non-degenerate span (~1 km) for point-like results
    min_span = 0.01
    if (east - west) < min_span:
        center_lon = (west + east) / 2.0
        west = max(-180.0, center_lon - min_span / 2.0)
        east = min(180.0, center_lon + min_span / 2.0)
    if (north - south) < min_span:
        center_lat = (south + north) / 2.0
        south = max(-90.0, center_lat - min_span / 2.0)
        north = min(90.0, center_lat + min_span / 2.0)

    return BoundingBox(
        west=round(west, 6),
        south=round(south, 6),
        east=round(east, 6),
        north=round(north, 6),
    )


def _parse_nominatim_result(city: str, raw: Any, max_span_deg: float) -> GeocodedAOI:
    if not isinstance(raw, list) or not raw:
        raise GeocodingError(f"Could not geocode city '{city}': no matching location found")

    # Prefer highest-importance place/boundary result
    best = max(
        (item for item in raw if isinstance(item, dict)),
        key=lambda item: float(item.get("importance") or 0.0),
        default=None,
    )
    if best is None:
        raise GeocodingError(f"Invalid geocoding response for city '{city}'")

    raw_bbox = best.get("boundingbox")
    if not isinstance(raw_bbox, (list, tuple)) or len(raw_bbox) != 4:
        raise GeocodingError(f"Geocoding result for '{city}' is missing a valid boundingbox")

    try:
        # Nominatim returns [south, north, west, east] as strings
        south, north, west, east = (float(v) for v in raw_bbox)
        center_lat = float(best.get("lat", (south + north) / 2.0))
        center_lon = float(best.get("lon", (west + east) / 2.0))
    except (TypeError, ValueError) as exc:
        raise GeocodingError(f"Invalid coordinates in geocoding result for '{city}'") from exc

    if not (-90.0 <= center_lat <= 90.0) or not (-180.0 <= center_lon <= 180.0):
        raise GeocodingError(f"Out-of-range center coordinates for '{city}'")

    bbox = _clamp_bbox(west, south, east, north, max_span_deg)
    display_name = str(best.get("display_name") or city).strip()

    return GeocodedAOI(
        requested_city=city,
        display_name=display_name,
        center_lat=round(center_lat, 6),
        center_lon=round(center_lon, 6),
        bbox=bbox,
    )


async def geocode_city(
    city: str,
    settings: Settings,
    http_client: httpx.AsyncClient | None = None,
) -> GeocodedAOI:
    """Resolve a city name to a validated WGS84 BoundingBox."""

    cleaned = city.strip()
    if not cleaned:
        raise GeocodingError("City name must not be empty")

    params = {
        "q": cleaned,
        "format": "jsonv2",
        "limit": 5,
        "addressdetails": 0,
    }
    headers = {
        "User-Agent": settings.geocoding_user_agent,
        "Accept": "application/json",
    }

    async def _fetch(client: httpx.AsyncClient) -> Any:
        try:
            response = await client.get(
                settings.geocoding_url,
                params=params,
                headers=headers,
            )
        except httpx.TimeoutException as exc:
            raise GeocodingUnavailableError(
                f"Geocoding service timed out while resolving '{cleaned}'"
            ) from exc
        except httpx.HTTPError as exc:
            raise GeocodingUnavailableError(
                f"Geocoding service network error: {exc}"
            ) from exc

        if response.status_code >= 400:
            raise GeocodingUnavailableError(
                f"Geocoding service returned HTTP {response.status_code}"
            )

        try:
            return response.json()
        except ValueError as exc:
            raise GeocodingUnavailableError(
                "Geocoding service returned invalid JSON"
            ) from exc

    if http_client is not None:
        raw = await _fetch(http_client)
    else:
        timeout = httpx.Timeout(settings.geocoding_timeout_seconds)
        async with httpx.AsyncClient(timeout=timeout) as client:
            raw = await _fetch(client)

    return _parse_nominatim_result(cleaned, raw, settings.max_aoi_span_deg)
