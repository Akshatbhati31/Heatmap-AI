"""Microsoft Planetary Computer STAC API & SAS signing client (Module A)."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from app.core.config import Settings
from app.services.acquisition import (
    LANDSAT_COLLECTION,
    LANDSAT_OPTIONAL_BANDS,
    LANDSAT_REQUIRED_BANDS,
    SENTINEL2_COLLECTION,
    SENTINEL2_OPTIONAL_BANDS,
    SENTINEL2_REQUIRED_BANDS,
    AcquiredScene,
    AcquisitionResult,
    AssetSigningError,
    BoundingBox,
    DataAcquisitionError,
    NoScenesFoundError,
    ProviderRequestError,
    SceneValidationError,
    validate_stac_item,
)

logger = logging.getLogger(__name__)


def _scene_has_required_bands(item: dict[str, Any], collection: str) -> bool:
    assets = item.get("assets")
    if not isinstance(assets, dict):
        return False
    required = LANDSAT_REQUIRED_BANDS if collection == LANDSAT_COLLECTION else SENTINEL2_REQUIRED_BANDS
    for candidates in required.values():
        if not any(
            isinstance(assets.get(k), dict) and isinstance(assets[k].get("href"), str)
            for k in candidates
        ):
            return False
    return True


def _collect_asset_keys_to_sign(item: dict[str, Any], collection: str) -> list[str]:
    assets = item.get("assets") or {}
    required = LANDSAT_REQUIRED_BANDS if collection == LANDSAT_COLLECTION else SENTINEL2_REQUIRED_BANDS
    optional = LANDSAT_OPTIONAL_BANDS if collection == LANDSAT_COLLECTION else SENTINEL2_OPTIONAL_BANDS

    keys: list[str] = []
    for band_map in (required, optional):
        for candidates in band_map.values():
            for key in candidates:
                asset = assets.get(key)
                if isinstance(asset, dict) and isinstance(asset.get("href"), str) and asset["href"].strip():
                    keys.append(key)
                    break
    return keys


class PlanetaryComputerClient:
    """Async client for searching Planetary Computer STAC and signing required assets."""

    def __init__(
        self,
        settings: Settings,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self._external_client = http_client

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        api_key = (self.settings.planetary_computer_api_key or "").strip()
        if api_key:
            headers["Ocp-Apim-Subscription-Key"] = api_key
        return headers

    async def _request_json(
        self,
        client: httpx.AsyncClient,
        method: str,
        url: str,
        *,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        try:
            response = await client.request(
                method,
                url,
                json=json_body,
                params=params,
                headers=self._headers(),
            )
        except httpx.TimeoutException as exc:
            raise ProviderRequestError(f"Planetary Computer request timed out: {url}") from exc
        except httpx.HTTPError as exc:
            raise ProviderRequestError(f"Planetary Computer network error: {exc}") from exc

        if response.status_code >= 400:
            raise ProviderRequestError(
                f"Planetary Computer returned HTTP {response.status_code} for {url}"
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise ProviderRequestError(
                f"Planetary Computer returned invalid JSON from {url}"
            ) from exc

        if not isinstance(payload, dict):
            raise ProviderRequestError(
                f"Planetary Computer returned unexpected payload type from {url}"
            )
        return payload

    async def search_collection(
        self,
        client: httpx.AsyncClient,
        collection: str,
        aoi_bbox: BoundingBox,
        start_iso: str,
        end_iso: str,
    ) -> list[dict[str, Any]]:
        """Search a STAC collection with pagination and cloud-cover filtering."""

        search_url = f"{self.settings.planetary_computer_stac_url.rstrip('/')}/search"
        request_body: dict[str, Any] = {
            "collections": [collection],
            "bbox": aoi_bbox.as_list(),
            "datetime": f"{start_iso}/{end_iso}",
            "query": {
                "eo:cloud_cover": {"lte": self.settings.stac_max_cloud_cover_pct},
            },
            "limit": 10,
        }

        items: list[dict[str, Any]] = []
        next_method: str | None = "POST"
        next_url: str | None = search_url
        next_body: dict[str, Any] | None = request_body

        for _ in range(max(1, self.settings.stac_max_pages)):
            if not next_url or not next_method:
                break

            page = await self._request_json(
                client,
                next_method,
                next_url,
                json_body=next_body if next_method == "POST" else None,
            )
            features = page.get("features")
            if not isinstance(features, list):
                raise ProviderRequestError(
                    f"STAC search response for '{collection}' is missing 'features' list"
                )

            items.extend(f for f in features if isinstance(f, dict))

            # Inspect STAC pagination link
            next_link = next(
                (
                    link
                    for link in (page.get("links") or [])
                    if isinstance(link, dict) and link.get("rel") == "next" and link.get("href")
                ),
                None,
            )
            if not next_link:
                break

            next_url = str(next_link["href"])
            next_method = str(next_link.get("method", "GET")).upper()
            if next_method == "POST":
                link_body = next_link.get("body") or {}
                if next_link.get("merge") and isinstance(link_body, dict):
                    next_body = {**request_body, **link_body}
                elif isinstance(link_body, dict):
                    next_body = link_body
            else:
                next_body = None

        return items

    async def get_collection_token(
        self,
        client: httpx.AsyncClient,
        collection: str,
    ) -> str:
        """Fetch a collection-scoped SAS token (1 request signs all assets in the collection)."""

        token_url = f"{self.settings.planetary_computer_sas_url.rstrip('/')}/token/{collection}"
        try:
            payload = await self._request_json(client, "GET", token_url)
        except ProviderRequestError as exc:
            raise AssetSigningError(f"Failed to fetch SAS token for '{collection}': {exc}") from exc

        token = payload.get("token")
        if not isinstance(token, str) or not token.strip():
            raise AssetSigningError(f"Planetary Computer SAS token response missing 'token' for '{collection}'")
        return token.strip()

    async def sign_asset_url(
        self,
        client: httpx.AsyncClient,
        href: str,
    ) -> str:
        """Sign a single Planetary Computer asset URL using the SAS endpoint."""

        sign_url = f"{self.settings.planetary_computer_sas_url.rstrip('/')}/sign"
        try:
            payload = await self._request_json(
                client,
                "GET",
                sign_url,
                params={"href": href},
            )
        except ProviderRequestError as exc:
            raise AssetSigningError(f"Failed to sign asset URL: {exc}") from exc

        signed_href = payload.get("href")
        if not isinstance(signed_href, str) or not signed_href.strip():
            raise AssetSigningError("Planetary Computer SAS sign response missing 'href'")
        return signed_href.strip()

    @staticmethod
    def _apply_sas_token(href: str, token: str) -> str:
        separator = "&" if "?" in href else "?"
        return f"{href}{separator}{token.lstrip('?')}"

    async def select_and_validate_scene(
        self,
        client: httpx.AsyncClient,
        collection: str,
        aoi_bbox: BoundingBox,
        start_iso: str,
        end_iso: str,
    ) -> AcquiredScene:
        """Search, rank, sign required assets, and validate the best scene."""

        raw_items = await self.search_collection(
            client, collection, aoi_bbox, start_iso, end_iso
        )
        if not raw_items:
            raise NoScenesFoundError(
                f"No scenes found in '{collection}' for bbox {aoi_bbox.as_list()} "
                f"between {start_iso} and {end_iso}"
            )

        eligible: list[dict[str, Any]] = []
        for item in raw_items:
            props = item.get("properties") or {}
            cloud = props.get("eo:cloud_cover")
            if cloud is None:
                continue
            try:
                cloud_val = float(cloud)
            except (TypeError, ValueError):
                continue
            if cloud_val > self.settings.stac_max_cloud_cover_pct:
                continue
            if not _scene_has_required_bands(item, collection):
                continue
            eligible.append(item)

        if not eligible:
            raise NoScenesFoundError(
                f"No '{collection}' scenes met cloud cover <= {self.settings.stac_max_cloud_cover_pct}% "
                "and required spectral band availability."
            )

        # Sort by lowest cloud cover, then newest datetime (Python's sort is stable)
        eligible.sort(
            key=lambda item: str((item.get("properties") or {}).get("datetime", "")),
            reverse=True,
        )
        eligible.sort(
            key=lambda item: float((item.get("properties") or {}).get("eo:cloud_cover", 100.0))
        )

        last_validation_error: Exception | None = None
        for candidate in eligible:
            keys_to_sign = _collect_asset_keys_to_sign(candidate, collection)
            assets = candidate.get("assets") or {}
            # Pre-validate metadata with unsigned hrefs before making SAS token requests
            placeholder_urls = {key: assets[key]["href"] for key in keys_to_sign}
            try:
                validate_stac_item(candidate, collection, placeholder_urls)
            except SceneValidationError as exc:
                logger.warning(
                    "Skipping invalid scene %s (%s): %s",
                    candidate.get("id"),
                    collection,
                    exc,
                )
                last_validation_error = exc
                continue

            # Prefer single collection-level SAS token; fall back to /sign if mocked/unavailable
            signed_urls: dict[str, str] = {}
            try:
                token = await self.get_collection_token(client, collection)
                signed_urls = {
                    key: self._apply_sas_token(assets[key]["href"], token)
                    for key in keys_to_sign
                }
            except AssetSigningError:
                for key in keys_to_sign:
                    signed_urls[key] = await self.sign_asset_url(client, assets[key]["href"])

            return validate_stac_item(candidate, collection, signed_urls)

        if last_validation_error is not None:
            raise last_validation_error
        raise NoScenesFoundError(f"No valid '{collection}' scenes available")

    async def acquire(
        self,
        city: str,
        aoi_bbox: BoundingBox,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> AcquisitionResult:
        """Acquire primary Landsat C2 L2 and optional Sentinel-2 L2A scenes."""

        end_dt = end_date or datetime.now(timezone.utc)
        start_dt = start_date or (end_dt - timedelta(days=self.settings.stac_lookback_days))
        start_iso = start_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        end_iso = end_dt.strftime("%Y-%m-%dT%H:%M:%SZ")

        async def _run(client: httpx.AsyncClient) -> AcquisitionResult:
            if not self.settings.enable_sentinel2_supplement:
                primary_scene = await self.select_and_validate_scene(
                    client, LANDSAT_COLLECTION, aoi_bbox, start_iso, end_iso
                )
                return AcquisitionResult(
                    city=city,
                    aoi_bbox=aoi_bbox,
                    requested_start=start_iso,
                    requested_end=end_iso,
                    primary_scene=primary_scene,
                    supplemental_scene=None,
                    is_synthetic=False,
                )

            landsat_res = await self.select_and_validate_scene(client, LANDSAT_COLLECTION, aoi_bbox, start_iso, end_iso)
            landsat_dt = datetime.fromisoformat(landsat_res.acquisition_date.replace('Z', '+00:00'))
            match = timedelta(days=self.settings.stac_temporal_match_days)
            s2_start_dt = max(start_dt, landsat_dt - match)
            s2_end_dt = min(end_dt, landsat_dt + match)
            s2_start_iso = s2_start_dt.strftime('%Y-%m-%dT%H:%M:%SZ')
            s2_end_iso = s2_end_dt.strftime('%Y-%m-%dT%H:%M:%SZ')
            if s2_start_dt > s2_end_dt:
                logger.info("Optional Sentinel-2 L2A supplement unavailable for '%s': temporal window empty", city)
                supplemental_scene = None
            else:
                try:
                    supplemental_scene = await self.select_and_validate_scene(client, SENTINEL2_COLLECTION, aoi_bbox, s2_start_iso, s2_end_iso)
                except Exception as exc:
                    logger.info("Optional Sentinel-2 L2A supplement unavailable for '%s': %s", city, exc)
                    supplemental_scene = None

            return AcquisitionResult(
                city=city,
                aoi_bbox=aoi_bbox,
                requested_start=start_iso,
                requested_end=end_iso,
                primary_scene=landsat_res,
                supplemental_scene=supplemental_scene,
                is_synthetic=False,
            )

        if self._external_client is not None:
            return await _run(self._external_client)

        timeout = httpx.Timeout(self.settings.stac_timeout_seconds)
        async with httpx.AsyncClient(timeout=timeout) as client:
            return await _run(client)
