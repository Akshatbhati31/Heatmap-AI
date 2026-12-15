from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx
import pytest

from app.core.config import Settings
from app.services.acquisition import (
    LANDSAT_COLLECTION,
    SENTINEL2_COLLECTION,
    AssetSigningError,
    BoundingBox,
    NoScenesFoundError,
    ProviderRequestError,
    SceneValidationError,
    validate_stac_item,
)
from app.services.planetary_computer import PlanetaryComputerClient

TEST_BBOX = BoundingBox(west=77.15, south=28.55, east=77.25, north=28.65)


def _landsat_item(
    scene_id: str = "LC08_L2SP_146040_20260401_02_T1",
    cloud_cover: float = 8.5,
    dt: str = "2026-04-01T05:15:00Z",
    omit_band: str | None = None,
    epsg: int | None = 32643,
    shape: list[int] | None = None,
    gsd: float | None = 30.0,
) -> dict[str, Any]:
    assets: dict[str, Any] = {
        "lwir11": {
            "href": f"https://landsateuwest.blob.core.windows.net/{scene_id}/ST_B10.TIF",
            "type": "image/tiff; application=geotiff; profile=cloud-optimized",
            "gsd": gsd if gsd is not None else 100.0,
            "proj:shape": shape or [7801, 7671],
            "raster:bands": [{"nodata": 0, "scale": 0.00341802, "offset": 149.0, "data_type": "uint16"}],
        },
        "red": {
            "href": f"https://landsateuwest.blob.core.windows.net/{scene_id}/SR_B4.TIF",
            "type": "image/tiff; application=geotiff; profile=cloud-optimized",
            "gsd": gsd,
            "proj:shape": shape or [7801, 7671],
            "raster:bands": [{"nodata": 0, "scale": 0.0000275, "offset": -0.2, "data_type": "uint16"}],
        },
        "nir08": {
            "href": f"https://landsateuwest.blob.core.windows.net/{scene_id}/SR_B5.TIF",
            "type": "image/tiff; application=geotiff; profile=cloud-optimized",
            "gsd": gsd,
            "proj:shape": shape or [7801, 7671],
            "raster:bands": [{"nodata": 0, "scale": 0.0000275, "offset": -0.2, "data_type": "uint16"}],
        },
        "swir16": {
            "href": f"https://landsateuwest.blob.core.windows.net/{scene_id}/SR_B6.TIF",
            "type": "image/tiff; application=geotiff; profile=cloud-optimized",
            "gsd": gsd,
            "proj:shape": shape or [7801, 7671],
            "raster:bands": [{"nodata": 0, "scale": 0.0000275, "offset": -0.2, "data_type": "uint16"}],
        },
        "qa_pixel": {
            "href": f"https://landsateuwest.blob.core.windows.net/{scene_id}/QA_PIXEL.TIF",
            "type": "image/tiff; application=geotiff; profile=cloud-optimized",
            "gsd": 30.0,
            "proj:shape": shape or [7801, 7671],
        },
    }
    if omit_band:
        assets.pop(omit_band, None)

    props: dict[str, Any] = {
        "datetime": dt,
        "eo:cloud_cover": cloud_cover,
        "platform": "landsat-8",
        "instruments": ["oli", "tirs"],
    }
    if epsg is not None:
        props["proj:epsg"] = epsg

    return {
        "type": "Feature",
        "id": scene_id,
        "bbox": [76.5, 27.8, 78.2, 29.4],
        "properties": props,
        "assets": assets,
    }


def _sentinel2_item(
    scene_id: str = "S2B_MSIL2A_20260402T052649_R105_T43RGM_20260402T090000",
    cloud_cover: float = 5.0,
) -> dict[str, Any]:
    return {
        "type": "Feature",
        "id": scene_id,
        "bbox": [76.9, 28.0, 77.9, 29.0],
        "properties": {
            "datetime": "2026-04-02T05:26:49Z",
            "eo:cloud_cover": cloud_cover,
            "platform": "Sentinel-2B",
            "instruments": ["msi"],
            "proj:epsg": 32643,
        },
        "assets": {
            "B04": {
                "href": f"https://sentinel2l2a01.blob.core.windows.net/{scene_id}/B04.tif",
                "type": "image/tiff; application=geotiff; profile=cloud-optimized",
                "gsd": 10.0,
                "proj:shape": [10980, 10980],
            },
            "B08": {
                "href": f"https://sentinel2l2a01.blob.core.windows.net/{scene_id}/B08.tif",
                "type": "image/tiff; application=geotiff; profile=cloud-optimized",
                "gsd": 10.0,
                "proj:shape": [10980, 10980],
            },
            "B11": {
                "href": f"https://sentinel2l2a01.blob.core.windows.net/{scene_id}/B11.tif",
                "type": "image/tiff; application=geotiff; profile=cloud-optimized",
                "gsd": 20.0,
                "proj:shape": [5490, 5490],
            },
        },
    }


def _make_settings(**overrides: Any) -> Settings:
    defaults: dict[str, Any] = {
        "satellite_provider": "planetary_computer",
        "planetary_computer_stac_url": "https://pc.example.com/stac/v1",
        "planetary_computer_sas_url": "https://pc.example.com/sas/v1",
        "stac_max_cloud_cover_pct": 30.0,
        "stac_max_pages": 3,
    }
    defaults.update(overrides)
    return Settings(**defaults)


def test_successful_stac_search_with_pagination_and_signing() -> None:
    from datetime import datetime, timezone

    landsat_now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    seen_headers: list[dict[str, str]] = []
    search_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal search_calls
        seen_headers.append(dict(request.headers))

        if request.url.path == "/stac/v1/search":
            search_calls += 1
            body = json.loads(request.content.decode("utf-8"))
            collection = body["collections"][0]
            if collection == LANDSAT_COLLECTION:
                if body.get("token") == "page2":
                    return httpx.Response(
                        200,
                        json={
                            "type": "FeatureCollection",
                            "features": [_landsat_item("LC08_BEST", cloud_cover=4.2, dt=landsat_now)],
                            "links": [],
                        },
                    )
                return httpx.Response(
                    200,
                    json={
                        "type": "FeatureCollection",
                        "features": [_landsat_item("LC08_CLOUDY", cloud_cover=22.0)],
                        "links": [
                            {
                                "rel": "next",
                                "href": "https://pc.example.com/stac/v1/search",
                                "method": "POST",
                                "merge": True,
                                "body": {"token": "page2"},
                            }
                        ],
                    },
                )
            if collection == SENTINEL2_COLLECTION:
                return httpx.Response(
                    200,
                    json={
                        "type": "FeatureCollection",
                        "features": [_sentinel2_item()],
                        "links": [],
                    },
                )

        if request.url.path == "/sas/v1/sign":
            raw_href = request.url.params["href"]
            return httpx.Response(200, json={"href": f"{raw_href}?sas=signed_token"})

        return httpx.Response(404)

    settings = _make_settings(planetary_computer_api_key="test-key-123")
    transport = httpx.MockTransport(handler)

    async def run() -> Any:
        async with httpx.AsyncClient(transport=transport) as http_client:
            pc = PlanetaryComputerClient(settings, http_client=http_client)
            return await pc.acquire("Delhi", TEST_BBOX)

    result = asyncio.run(run())

    assert result.is_synthetic is False
    assert result.primary_scene.scene_id == "LC08_BEST"
    assert result.primary_scene.collection == LANDSAT_COLLECTION
    assert result.primary_scene.supports_thermal is True
    assert set(["thermal", "red", "nir", "swir1", "qa"]).issubset(result.primary_scene.bands.keys())
    assert result.primary_scene.bands["thermal"].signed_href.endswith("?sas=signed_token")
    assert result.primary_scene.bands["thermal"].raster.epsg == 32643
    assert result.primary_scene.bands["thermal"].raster.scale == pytest.approx(0.00341802)

    assert result.supplemental_scene is not None
    assert result.supplemental_scene.collection == SENTINEL2_COLLECTION
    assert result.supplemental_scene.supports_thermal is False
    assert "thermal" not in result.supplemental_scene.bands
    assert search_calls == 3  # 2 Landsat pages + 1 Sentinel-2 page
    assert any(h.get("ocp-apim-subscription-key") == "test-key-123" for h in seen_headers)


def test_no_matching_scenes_raises() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"type": "FeatureCollection", "features": [], "links": []})

    settings = _make_settings()
    async def run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
            pc = PlanetaryComputerClient(settings, http_client=http_client)
            await pc.acquire("Delhi", TEST_BBOX)

    with pytest.raises(NoScenesFoundError, match="No scenes found"):
        asyncio.run(run())


def test_high_cloud_coverage_scenes_rejected() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "type": "FeatureCollection",
                "features": [_landsat_item("LC08_TOO_CLOUDY", cloud_cover=65.0)],
                "links": [],
            },
        )

    settings = _make_settings(stac_max_cloud_cover_pct=20.0)
    async def run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
            pc = PlanetaryComputerClient(settings, http_client=http_client)
            await pc.acquire("Delhi", TEST_BBOX)

    with pytest.raises(NoScenesFoundError, match="cloud cover"):
        asyncio.run(run())


def test_missing_required_bands_rejected() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "type": "FeatureCollection",
                "features": [_landsat_item("LC08_NO_THERMAL", omit_band="lwir11")],
                "links": [],
            },
        )

    settings = _make_settings()
    async def run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
            pc = PlanetaryComputerClient(settings, http_client=http_client)
            await pc.acquire("Delhi", TEST_BBOX)

    with pytest.raises(NoScenesFoundError, match="required spectral band"):
        asyncio.run(run())


def test_invalid_raster_metadata_raises_scene_validation_error() -> None:
    no_crs = _landsat_item(epsg=None)
    signed = {k: f"https://signed/{k}" for k in no_crs["assets"]}
    with pytest.raises(SceneValidationError, match="Coordinate reference system"):
        validate_stac_item(no_crs, LANDSAT_COLLECTION, signed)

    bad_shape = _landsat_item(shape=[0, 100])
    with pytest.raises(SceneValidationError, match="dimensions must be positive"):
        validate_stac_item(bad_shape, LANDSAT_COLLECTION, signed)

    bad_gsd = _landsat_item(gsd=-10.0)
    with pytest.raises(SceneValidationError, match="resolution must be positive"):
        validate_stac_item(bad_gsd, LANDSAT_COLLECTION, signed)


def test_network_timeout_and_provider_errors() -> None:
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Timed out", request=request)

    settings = _make_settings()

    async def run_timeout() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(timeout_handler)) as http_client:
            pc = PlanetaryComputerClient(settings, http_client=http_client)
            await pc.acquire("Delhi", TEST_BBOX)

    with pytest.raises(ProviderRequestError, match="timed out"):
        asyncio.run(run_timeout())

    def error_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="Service Unavailable")

    async def run_http_err() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(error_handler)) as http_client:
            pc = PlanetaryComputerClient(settings, http_client=http_client)
            await pc.acquire("Delhi", TEST_BBOX)

    with pytest.raises(ProviderRequestError, match="HTTP 503"):
        asyncio.run(run_http_err())


def test_asset_signing_failure_raises_asset_signing_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/stac/v1/search":
            return httpx.Response(
                200,
                json={"type": "FeatureCollection", "features": [_landsat_item()], "links": []},
            )
        if request.url.path == "/sas/v1/sign":
            return httpx.Response(403, json={"error": "Forbidden"})
        return httpx.Response(404)

    settings = _make_settings()

    async def run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
            pc = PlanetaryComputerClient(settings, http_client=http_client)
            await pc.acquire("Delhi", TEST_BBOX)

    with pytest.raises(AssetSigningError, match="Failed to sign asset URL"):
        asyncio.run(run())
