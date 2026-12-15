from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import pytest
import rasterio
from fastapi.testclient import TestClient
from rasterio.transform import from_bounds
from shapely.geometry import shape
from shapely.ops import unary_union

from app.core.config import Settings
from app.main import app
from app.schemas.geospatial import GeospatialFeatureCollection
from app.services.acquisition import LANDSAT_COLLECTION, BoundingBox
from app.services.geocoding import (
    GeocodingError,
    GeocodingUnavailableError,
    geocode_city,
)
from app.services.processing import process_acquired_data
from app.services.satellite import _GEOCODE_CACHE, _LIVE_DATASET_CACHE
from app.services.zoning import aggregate_zones_from_processed, build_dynamic_zones

client = TestClient(app)


@pytest.fixture(autouse=True)
def _clear_caches() -> None:
    _GEOCODE_CACHE.clear()
    _LIVE_DATASET_CACHE.clear()


def _write_geotiff(path: Path, array: np.ndarray, bbox: tuple[float, float, float, float]) -> str:
    h, w = array.shape
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=h,
        width=w,
        count=1,
        dtype=array.dtype,
        crs="EPSG:4326",
        transform=from_bounds(*bbox, w, h),
        nodata=0,
    ) as dst:
        dst.write(array, 1)
    return str(path)


def test_city_geocoding_success_and_clamping() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=[
                {
                    "display_name": "Delhi, India",
                    "lat": "28.6139",
                    "lon": "77.2090",
                    "importance": 0.9,
                    # Oversized bbox (1.0 x 1.0 deg) -> should clamp to max_aoi_span_deg=0.25
                    "boundingbox": ["28.1139", "29.1139", "76.7090", "77.7090"],
                }
            ],
        )

    settings = Settings(max_aoi_span_deg=0.25)

    async def run() -> Any:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as hc:
            return await geocode_city("Delhi", settings, http_client=hc)

    aoi = asyncio.run(run())
    assert aoi.requested_city == "Delhi"
    assert aoi.bbox.east - aoi.bbox.west == pytest.approx(0.25, abs=1e-5)
    assert aoi.bbox.north - aoi.bbox.south == pytest.approx(0.25, abs=1e-5)


def test_city_geocoding_invalid_and_unavailable_errors() -> None:
    def empty_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[])

    settings = Settings()

    async def run_empty() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(empty_handler)) as hc:
            await geocode_city("AtlantisUnknownXYZ", settings, http_client=hc)

    with pytest.raises(GeocodingError, match="no matching location"):
        asyncio.run(run_empty())

    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timeout", request=request)

    async def run_timeout() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(timeout_handler)) as hc:
            await geocode_city("Delhi", settings, http_client=hc)

    with pytest.raises(GeocodingUnavailableError, match="timed out"):
        asyncio.run(run_timeout())


def test_invalid_aoi_bbox_rejected() -> None:
    with pytest.raises(ValueError):
        BoundingBox(west=77.5, south=28.0, east=77.0, north=28.5)
    with pytest.raises(ValueError):
        BoundingBox(west=-200.0, south=28.0, east=77.0, north=28.5)


def test_dynamic_zoning_coverage_and_non_overlap() -> None:
    for bbox, expected_count in [
        (BoundingBox(77.20, 28.60, 77.22, 28.62), 4),   # small -> 2x2
        (BoundingBox(77.10, 28.58, 77.24, 28.65), 6),   # wide -> 2x3
        (BoundingBox(77.18, 28.50, 77.24, 28.66), 6),   # tall -> 3x2
        (BoundingBox(77.10, 28.50, 77.30, 28.70), 9),   # large -> 3x3
    ]:
        zones = build_dynamic_zones(bbox)
        assert len(zones) == expected_count

        polys = [shape(z.geometry) for z in zones]
        for poly in polys:
            assert poly.is_valid and not poly.is_empty
            minx, miny, maxx, maxy = poly.bounds
            assert minx >= bbox.west - 1e-6
            assert miny >= bbox.south - 1e-6
            assert maxx <= bbox.east + 1e-6
            assert maxy <= bbox.north + 1e-6

        # Non-overlapping: sum of individual areas == union area == AOI area
        total_area = sum(p.area for p in polys)
        union_area = unary_union(polys).area
        expected_area = (bbox.east - bbox.west) * (bbox.north - bbox.south)
        assert total_area == pytest.approx(union_area, rel=1e-4)
        assert union_area == pytest.approx(expected_area, rel=1e-4)


def test_environmental_aggregation_per_zone(tmp_path: Path) -> None:
    from app.services.acquisition import (
        AcquiredBandAsset,
        AcquiredScene,
        AcquisitionResult,
        RasterBandMetadata,
    )

    bbox = BoundingBox(west=77.20, south=28.60, east=77.24, north=28.64)
    raster_bounds = (77.20, 28.60, 77.24, 28.64)

    # 4x4 grid: top half hotter (DN=48025 -> ~40C) & built-up, bottom half cooler (DN=46000 -> ~33C) & vegetated
    thermal = np.array(
        [
            [48025, 48025, 48025, 48025],
            [48025, 48025, 48025, 48025],
            [46000, 46000, 46000, 46000],
            [46000, 46000, 46000, 46000],
        ],
        dtype=np.uint16,
    )
    red = np.full((4, 4), 10909, dtype=np.uint16)  # ~0.10
    nir = np.array(
        [
            [10909, 10909, 10909, 10909],  # top: NIR=0.10 -> NDVI=0.0
            [10909, 10909, 10909, 10909],
            [25455, 25455, 25455, 25455],  # bottom: NIR=0.50 -> NDVI=0.67
            [25455, 25455, 25455, 25455],
        ],
        dtype=np.uint16,
    )
    swir = np.array(
        [
            [21818, 21818, 21818, 21818],  # top: SWIR=0.40 -> NDBI=0.60
            [21818, 21818, 21818, 21818],
            [10909, 10909, 10909, 10909],  # bottom: SWIR=0.10 -> NDBI=-0.67
            [10909, 10909, 10909, 10909],
        ],
        dtype=np.uint16,
    )

    def asset(role: str, key: str, arr: np.ndarray, scale: float, offset: float) -> AcquiredBandAsset:
        p = _write_geotiff(tmp_path / f"{key}.tif", arr, raster_bounds)
        return AcquiredBandAsset(
            role=role,
            asset_key=key,
            href=p,
            signed_href=p,
            media_type="image/tiff",
            raster=RasterBandMetadata(
                epsg=4326,
                crs_wkt=None,
                width=4,
                height=4,
                resolution_m=30.0,
                nodata=0,
                scale=scale,
                offset=offset,
            ),
        )

    scene = AcquiredScene(
        scene_id="LC08_ZONE_TEST",
        collection=LANDSAT_COLLECTION,
        acquisition_date="2026-04-01T05:15:00Z",
        cloud_cover_pct=5.0,
        bbox=raster_bounds,
        platform="landsat-8",
        instruments=("oli", "tirs"),
        data_source="Test Landsat",
        supports_thermal=True,
        bands={
            "thermal": asset("thermal", "lwir11", thermal, 0.00341802, 149.0),
            "red": asset("red", "red", red, 0.0000275, -0.2),
            "nir": asset("nir", "nir08", nir, 0.0000275, -0.2),
            "swir1": asset("swir1", "swir16", swir, 0.0000275, -0.2),
        },
    )
    acq = AcquisitionResult(
        city="Zone Test",
        aoi_bbox=bbox,
        requested_start="2026-01-01T00:00:00Z",
        requested_end="2026-04-01T00:00:00Z",
        primary_scene=scene,
    )
    processed = process_acquired_data(acq)
    zones = build_dynamic_zones(bbox, rows=2, cols=2)
    agg = aggregate_zones_from_processed(processed, zones)

    assert len(agg) == 4
    # Top zones (North-West, North-East) are hotter & built-up
    assert agg[0].land_surface_temp_c == pytest.approx(40.0, abs=0.2)
    assert agg[0].built_up_pct == 100.0
    assert agg[0].vegetation_pct == 0.0
    # Bottom zones (South-West, South-East) are cooler & vegetated
    assert agg[2].land_surface_temp_c < agg[0].land_surface_temp_c
    assert agg[2].vegetation_pct == 100.0
    assert agg[2].built_up_pct == 0.0


def test_end_to_end_live_mode_api_and_caching(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    raster_bounds = (77.19, 28.59, 77.25, 28.65)
    t_path = _write_geotiff(tmp_path / "lwir11.tif", np.full((6, 6), 48025, dtype=np.uint16), raster_bounds)
    r_path = _write_geotiff(tmp_path / "red.tif", np.full((6, 6), 10909, dtype=np.uint16), raster_bounds)
    n_path = _write_geotiff(tmp_path / "nir08.tif", np.full((6, 6), 25455, dtype=np.uint16), raster_bounds)
    s_path = _write_geotiff(tmp_path / "swir16.tif", np.full((6, 6), 14545, dtype=np.uint16), raster_bounds)

    live_settings = Settings(
        satellite_provider="planetary_computer",
        enable_sentinel2_supplement=False,
        cache_ttl_seconds=900,
    )
    monkeypatch.setattr("app.routes.geospatial.get_settings", lambda: live_settings)
    monkeypatch.setattr("app.routes.health.get_settings", lambda: live_settings)

    geocode_calls = 0
    stac_calls = 0

    async def fake_geocode(city: str, settings: Settings, http_client: Any = None) -> Any:
        nonlocal geocode_calls
        geocode_calls += 1
        from app.services.geocoding import GeocodedAOI

        return GeocodedAOI(
            requested_city=city,
            display_name="Delhi, India",
            center_lat=28.62,
            center_lon=77.22,
            bbox=BoundingBox(77.20, 28.60, 77.24, 28.64),
        )

    async def fake_acquire(self: Any, city: str, aoi_bbox: BoundingBox, **kwargs: Any) -> Any:
        nonlocal stac_calls
        stac_calls += 1
        from app.services.acquisition import (
            AcquiredBandAsset,
            AcquiredScene,
            AcquisitionResult,
            RasterBandMetadata,
        )

        def band(role: str, key: str, path: str, scale: float, offset: float) -> AcquiredBandAsset:
            return AcquiredBandAsset(
                role=role,
                asset_key=key,
                href=path,
                signed_href=path,
                media_type="image/tiff",
                raster=RasterBandMetadata(
                    epsg=4326,
                    crs_wkt=None,
                    width=6,
                    height=6,
                    resolution_m=30.0,
                    nodata=0,
                    scale=scale,
                    offset=offset,
                ),
            )

        scene = AcquiredScene(
            scene_id="LC08_L2SP_LIVE_01",
            collection=LANDSAT_COLLECTION,
            acquisition_date="2026-04-01T05:15:00Z",
            cloud_cover_pct=6.5,
            bbox=raster_bounds,
            platform="landsat-8",
            instruments=("oli", "tirs"),
            data_source="USGS/NASA Landsat Collection 2 Level-2 via Microsoft Planetary Computer (LC08_L2SP_LIVE_01)",
            supports_thermal=True,
            bands={
                "thermal": band("thermal", "lwir11", t_path, 0.00341802, 149.0),
                "red": band("red", "red", r_path, 0.0000275, -0.2),
                "nir": band("nir", "nir08", n_path, 0.0000275, -0.2),
                "swir1": band("swir1", "swir16", s_path, 0.0000275, -0.2),
            },
        )
        return AcquisitionResult(
            city=city,
            aoi_bbox=aoi_bbox,
            requested_start="2026-01-01T00:00:00Z",
            requested_end="2026-04-01T00:00:00Z",
            primary_scene=scene,
        )

    monkeypatch.setattr("app.services.satellite.geocode_city", fake_geocode)
    monkeypatch.setattr("app.services.satellite.PlanetaryComputerClient.acquire", fake_acquire)

    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json()["providers"]["live"] == "available"

    resp1 = client.post("/internal/v1/geospatial/analyze", json={"city": "Delhi", "data_mode": "live"})
    assert resp1.status_code == 200
    body = resp1.json()
    GeospatialFeatureCollection.model_validate(body)

    assert body["metadata"]["data_mode"] == "live"
    assert body["metadata"]["provider"] == "planetary_computer"
    assert body["metadata"]["is_synthetic"] is False
    assert body["metadata"]["test_area"] is None
    assert len(body["features"]) >= 4
    for feat in body["features"]:
        assert feat["properties"]["is_synthetic"] is False
        assert feat["properties"]["acquisition_date"] == "2026-04-01T05:15:00Z"
        assert feat["properties"]["data_quality"] == "observed_l2"

    # Second call should hit TTL cache
    resp2 = client.post("/internal/v1/geospatial/analyze", json={"city": "Delhi", "data_mode": "live"})
    assert resp2.status_code == 200
    assert geocode_calls == 1
    assert stac_calls == 1

    # Demo mode remains completely independent and synthetic even when live is configured
    demo_resp = client.post("/internal/v1/geospatial/analyze", json={"city": "Delhi", "data_mode": "demo"})
    assert demo_resp.status_code == 200
    demo_body = demo_resp.json()
    assert demo_body["metadata"]["is_synthetic"] is True
    assert demo_body["metadata"]["provider"] == "demo"
    assert demo_body["features"][0]["properties"]["acquisition_date"] is None


def test_live_mode_errors_never_fall_back_to_demo(monkeypatch: pytest.MonkeyPatch) -> None:
    live_settings = Settings(satellite_provider="planetary_computer")
    monkeypatch.setattr("app.routes.geospatial.get_settings", lambda: live_settings)

    async def fail_geocode(city: str, settings: Settings, http_client: Any = None) -> Any:
        raise GeocodingError("Unknown city")

    monkeypatch.setattr("app.services.satellite.geocode_city", fail_geocode)
    resp_422 = client.post("/internal/v1/geospatial/analyze", json={"city": "NoSuchPlace", "data_mode": "live"})
    assert resp_422.status_code == 422

    async def ok_geocode(city: str, settings: Settings, http_client: Any = None) -> Any:
        from app.services.geocoding import GeocodedAOI

        return GeocodedAOI("Delhi", "Delhi", 28.62, 77.22, BoundingBox(77.20, 28.60, 77.24, 28.64))

    async def fail_acquire(self: Any, city: str, aoi_bbox: BoundingBox, **kwargs: Any) -> Any:
        from app.services.acquisition import NoScenesFoundError

        raise NoScenesFoundError("No cloud-free scenes found")

    monkeypatch.setattr("app.services.satellite.geocode_city", ok_geocode)
    monkeypatch.setattr("app.services.satellite.PlanetaryComputerClient.acquire", fail_acquire)

    resp_503 = client.post("/internal/v1/geospatial/analyze", json={"city": "Delhi", "data_mode": "live"})
    assert resp_503.status_code == 503
    assert "No cloud-free scenes found" in resp_503.json()["detail"]
