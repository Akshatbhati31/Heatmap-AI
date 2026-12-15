"""Phase 2.2 scientific-validation tests (synthetic fixtures only, no network).

Guards lock behaviour already correct in Phase 2.0/2.1; the remaining tests
are RED against the Phase 2.1 code for the Phase 2.2 fixes documented in
docs/RASTER_PROCESSING.md (findings A-M).
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import rasterio
from affine import Affine
from rasterio.crs import CRS
from rasterio.transform import from_bounds

from app.core.config import Settings
from app.services.acquisition import (
    LANDSAT_COLLECTION,
    SENTINEL2_COLLECTION,
    AcquiredBandAsset,
    AcquiredScene,
    AcquisitionResult,
    BoundingBox,
    NoScenesFoundError,
    RasterBandMetadata,
    validate_stac_item,
)
from app.services.ndbi import compute_ndbi_array
from app.services.ndvi import compute_ndvi_array
from app.services.planetary_computer import PlanetaryComputerClient
from app.services.processing import (
    ProcessedEnvironmentData,
    build_quality_mask,
    calibrate_surface_reflectance,
    process_acquired_data,
)
from app.services.raster import RasterWindowData
from app.services.temperature import compute_lst_celsius_array
from app.services.zoning import aggregate_zones_from_processed, build_dynamic_zones

TEST_AOI = BoundingBox(west=77.20, south=28.60, east=77.24, north=28.64)
RASTER_BOUNDS = (77.19, 28.59, 77.25, 28.65)


# ---------------------------------------------------------------- helpers


def _write_geotiff(
    path: Path,
    array: np.ndarray,
    *,
    bbox: tuple[float, float, float, float] = RASTER_BOUNDS,
    nodata: float | int | None = 0,
) -> str:
    height, width = array.shape
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=height,
        width=width,
        count=1,
        dtype=array.dtype,
        crs="EPSG:4326",
        transform=from_bounds(*bbox, width, height),
        nodata=nodata,
    ) as dst:
        dst.write(array, 1)
    return str(path)


def _band(
    role: str,
    key: str,
    path: str,
    *,
    scale: float,
    offset: float,
    nodata: int | float | None = 0,
    width: int = 4,
    height: int = 4,
    res: float = 30.0,
) -> AcquiredBandAsset:
    return AcquiredBandAsset(
        role=role,
        asset_key=key,
        href=path,
        signed_href=path,
        media_type="image/tiff",
        raster=RasterBandMetadata(
            epsg=4326,
            crs_wkt=None,
            width=width,
            height=height,
            resolution_m=res,
            nodata=nodata,
            scale=scale,
            offset=offset,
            data_type="uint16",
        ),
    )


def _landsat_scene(
    tmp_path: Path,
    *,
    dt: str = "2025-05-21T05:24:28Z",
    radsat: np.ndarray | None = None,
    scene_id: str = "LC08_L2SP_147040_20250521_02_T1",
) -> AcquiredScene:
    bands = {
        "thermal": _band(
            "thermal", "lwir11",
            _write_geotiff(tmp_path / "lwir11.tif", np.full((2, 2), 48025, dtype=np.uint16)),
            scale=0.00341802, offset=149.0, width=2, height=2, res=100.0,
        ),
        "red": _band(
            "red", "red",
            _write_geotiff(tmp_path / "red.tif", np.full((4, 4), 10909, dtype=np.uint16)),
            scale=0.0000275, offset=-0.2,
        ),
        "nir": _band(
            "nir", "nir08",
            _write_geotiff(tmp_path / "nir08.tif", np.full((4, 4), 25455, dtype=np.uint16)),
            scale=0.0000275, offset=-0.2,
        ),
        "swir1": _band(
            "swir1", "swir16",
            _write_geotiff(tmp_path / "swir16.tif", np.full((4, 4), 14545, dtype=np.uint16)),
            scale=0.0000275, offset=-0.2,
        ),
        "qa": _band(
            "qa", "qa_pixel",
            _write_geotiff(tmp_path / "qa_pixel.tif", np.full((4, 4), 21824, dtype=np.uint16), nodata=1),
            scale=1.0, offset=0.0, nodata=1,
        ),
    }
    if radsat is not None:
        bands["qa_radsat"] = _band(
            "qa_radsat", "qa_radsat",
            _write_geotiff(tmp_path / "qa_radsat.tif", radsat, nodata=0),
            scale=1.0, offset=0.0,
        )
    return AcquiredScene(
        scene_id=scene_id,
        collection=LANDSAT_COLLECTION,
        acquisition_date=dt,
        cloud_cover_pct=0.0,
        bbox=RASTER_BOUNDS,
        platform="landsat-8",
        instruments=("oli", "tirs"),
        data_source=f"Test Landsat ({scene_id})",
        supports_thermal=True,
        bands=bands,
    )


def _sentinel2_scene(
    tmp_path: Path,
    *,
    dt: str = "2025-05-23T05:26:49Z",
    zero: bool = False,
    scene_id: str = "S2B_MSIL2A_20250523T052649_R105_T43RGM_20250523T073847",
) -> AcquiredScene:
    dn = 0 if zero else 2000
    swir_dn = 0 if zero else 4000
    return AcquiredScene(
        scene_id=scene_id,
        collection=SENTINEL2_COLLECTION,
        acquisition_date=dt,
        cloud_cover_pct=0.002837,
        bbox=RASTER_BOUNDS,
        platform="Sentinel-2B",
        instruments=("msi",),
        data_source=f"Test Sentinel-2 L2A ({scene_id})",
        supports_thermal=False,
        bands={
            "red": _band(
                "red", "B04",
                _write_geotiff(tmp_path / "B04.tif", np.full((4, 4), dn, dtype=np.uint16)),
                scale=0.0001, offset=0.0,
            ),
            "nir": _band(
                "nir", "B08",
                _write_geotiff(tmp_path / "B08.tif", np.full((4, 4), dn, dtype=np.uint16)),
                scale=0.0001, offset=0.0,
            ),
            "swir1": _band(
                "swir1", "B11",
                _write_geotiff(tmp_path / "B11.tif", np.full((2, 2), swir_dn, dtype=np.uint16)),
                scale=0.0001, offset=0.0, width=2, height=2, res=20.0,
            ),
            "qa": _band(
                "qa", "SCL",
                _write_geotiff(tmp_path / "SCL.tif", np.full((4, 4), 5, dtype=np.uint8), nodata=0),
                scale=1.0, offset=0.0,
            ),
        },
    )


def _acquisition(primary: AcquiredScene, supplemental: AcquiredScene | None = None) -> AcquisitionResult:
    return AcquisitionResult(
        city="Test City",
        aoi_bbox=TEST_AOI,
        requested_start="2025-05-01T00:00:00Z",
        requested_end="2025-05-31T00:00:00Z",
        primary_scene=primary,
        supplemental_scene=supplemental,
    )


def _qa_window(values: np.ndarray, nodata: int) -> RasterWindowData:
    h, w = values.shape
    return RasterWindowData(
        data=values,
        valid_mask=values != nodata,
        crs=CRS.from_epsg(4326),
        transform=Affine.identity(),
        nodata=nodata,
        width=w,
        height=h,
    )


# ---------------------------------------------------------------- guards


def test_guard_st_calibration_dn48025_is_40c() -> None:
    dn = np.array([[48025]], dtype=np.uint16)
    lst, mask = compute_lst_celsius_array(
        dn, np.array([[True]]), scale=0.00341802, offset=149.0
    )
    assert mask[0, 0]
    assert lst[0, 0] == pytest.approx(40.0, abs=0.05)


def test_guard_sr_calibration_dn10909_is_010() -> None:
    asset = _band("red", "red", "x.tif", scale=0.0000275, offset=-0.2)
    window = _qa_window(np.array([[10909]], dtype=np.uint16), nodata=0)
    scaled, mask = calibrate_surface_reflectance(window, asset)
    assert mask[0, 0]
    assert scaled[0, 0] == pytest.approx(0.10, abs=0.01)


def test_guard_ndvi_ndbi_known_values() -> None:
    nir = np.array([[0.5]], dtype=np.float32)
    red = np.array([[0.1]], dtype=np.float32)
    swir = np.array([[0.2]], dtype=np.float32)
    valid = np.array([[True]])
    ndvi, _ = compute_ndvi_array(nir, red, valid)
    ndbi, _ = compute_ndbi_array(swir, nir, valid)
    assert ndvi[0, 0] == pytest.approx(0.6667, abs=1e-3)
    assert ndbi[0, 0] == pytest.approx(-0.4286, abs=1e-3)


# ---------------------------------------------------------------- QA masks


def test_qa_pixel_snow_bit_invalid_water_bit_valid() -> None:
    clear = 21824
    values = np.array(
        [[clear, clear | (1 << 5)], [(1 << 7), clear | (1 << 3)]],
        dtype=np.uint16,
    )
    mask = build_quality_mask(_qa_window(values, nodata=1), LANDSAT_COLLECTION)
    assert mask is not None
    assert mask[0, 0]  # clear
    assert not mask[0, 1]  # snow bit 5
    assert mask[1, 0]  # water bit 7 stays valid
    assert not mask[1, 1]  # cloud bit 3


def test_scl_snow_class_11_invalid_classes_4_5_6_valid() -> None:
    values = np.array([[5, 11], [4, 6]], dtype=np.uint8)
    mask = build_quality_mask(_qa_window(values, nodata=0), SENTINEL2_COLLECTION)
    assert mask is not None
    assert mask.tolist() == [[True, False], [True, True]]


def test_qa_radsat_saturated_pixels_excluded_from_thermal(tmp_path: Path) -> None:
    radsat = np.zeros((4, 4), dtype=np.uint16)
    radsat[:, :2] = 1  # bit 0 saturated on left half
    scene = _landsat_scene(tmp_path, radsat=radsat)
    processed = process_acquired_data(_acquisition(scene))
    mask = processed.thermal_valid_mask
    assert mask.shape[1] >= 2
    assert not np.all(mask[:, 0])
    assert np.any(mask[:, -1])


# ---------------------------------------------------------------- S2 baseline


def _s2_item(baseline: str, *, with_raster_bands_offset: float | None = None) -> dict[str, Any]:
    def asset(key: str, gsd: int) -> dict[str, Any]:
        a: dict[str, Any] = {
            "href": f"https://example.test/{key}.tif",
            "type": "image/tiff",
            "gsd": gsd,
            "proj:shape": [100, 100],
        }
        if with_raster_bands_offset is not None and key in ("B04", "B08", "B11"):
            a["raster:bands"] = [
                {
                    "scale": 0.0001,
                    "offset": with_raster_bands_offset,
                    "nodata": 0,
                    "data_type": "uint16",
                }
            ]
        return a

    return {
        "type": "Feature",
        "id": "S2_TEST",
        "bbox": [77.19, 28.59, 77.25, 28.65],
        "properties": {
            "datetime": "2025-05-23T05:26:49Z",
            "eo:cloud_cover": 0.0,
            "platform": "Sentinel-2B",
            "instruments": ["msi"],
            "proj:epsg": 32643,
            "s2:processing_baseline": baseline,
            "s2:product_uri": "S2B_MSIL2A_TEST",
        },
        "assets": {
            "B04": asset("B04", 10),
            "B08": asset("B08", 10),
            "B11": asset("B11", 20),
            "SCL": asset("SCL", 20),
        },
    }


def _signed(item: dict[str, Any]) -> dict[str, str]:
    return {k: v["href"] for k, v in item["assets"].items()}


def test_s2_baseline_0511_applies_minus_01_offset() -> None:
    item = _s2_item("05.11")
    scene = validate_stac_item(item, SENTINEL2_COLLECTION, _signed(item))
    assert scene.bands["red"].raster.offset == pytest.approx(-0.1)
    assert scene.bands["nir"].raster.offset == pytest.approx(-0.1)
    assert scene.bands["swir1"].raster.offset == pytest.approx(-0.1)
    assert scene.properties["s2:processing_baseline"] == "05.11"


def test_s2_baseline_0301_has_no_offset() -> None:
    item = _s2_item("03.01")
    scene = validate_stac_item(item, SENTINEL2_COLLECTION, _signed(item))
    assert scene.bands["red"].raster.offset == pytest.approx(0.0)


def test_s2_raster_bands_offset_not_double_applied() -> None:
    item = _s2_item("05.11", with_raster_bands_offset=-0.1)
    scene = validate_stac_item(item, SENTINEL2_COLLECTION, _signed(item))
    assert scene.bands["red"].raster.offset == pytest.approx(-0.1)


# ---------------------------------------------------------------- processed provenance/status


def test_processed_landsat_only_status_and_counts(tmp_path: Path) -> None:
    processed = process_acquired_data(_acquisition(_landsat_scene(tmp_path)))
    assert processed.science_quality_status == "landsat_optical_only"
    assert processed.optical_acquisition_date == "2025-05-21T05:24:28Z"
    assert processed.temporal_diff_days is None
    assert processed.quality_counts["total_pixels"] > 0
    assert processed.quality_counts["thermal_valid"] > 0
    assert "valid_pixel_pct" in processed.quality_counts
    assert processed.warnings == ()


def test_processed_s2_pair_status_and_temporal_diff(tmp_path: Path) -> None:
    processed = process_acquired_data(
        _acquisition(_landsat_scene(tmp_path), _sentinel2_scene(tmp_path))
    )
    assert processed.science_quality_status == "ok"
    assert processed.optical_acquisition_date == "2025-05-23T05:26:49Z"
    assert processed.temporal_diff_days == pytest.approx(2.002, abs=0.01)
    assert processed.optical_source.startswith("Test Sentinel-2")


def test_processed_s2_failure_degrades_not_silent(tmp_path: Path) -> None:
    processed = process_acquired_data(
        _acquisition(_landsat_scene(tmp_path), _sentinel2_scene(tmp_path, zero=True))
    )
    assert processed.science_quality_status == "degraded_optical_fallback"
    assert processed.warnings
    assert processed.optical_source.startswith("Test Landsat")


# ---------------------------------------------------------------- zones


def _processed_grid(*, all_invalid: bool = False) -> ProcessedEnvironmentData:
    size = 40
    bbox = (77.20, 28.60, 77.24, 28.64)
    mask = np.ones((size, size), dtype=bool)
    if all_invalid:
        mask[:] = False
    else:
        mask[size // 2 :, :] = False  # bottom half invalid -> bottom zones excluded
    lst = np.where(mask, 40.0, np.nan).astype(np.float32)
    ndvi = np.where(mask, 0.5, np.nan).astype(np.float32)
    return ProcessedEnvironmentData(
        city="Test City",
        aoi_bbox=BoundingBox(*bbox),
        crs=CRS.from_epsg(4326),
        transform=from_bounds(*bbox, size, size),
        width=size,
        height=size,
        lst_c=lst,
        ndvi=ndvi,
        ndbi=np.full((size, size), -0.4, dtype=np.float32),
        thermal_valid_mask=mask,
        optical_valid_mask=mask,
        mean_lst_c=40.0,
        mean_ndvi=0.5,
        mean_ndbi=-0.4,
        vegetation_pct=100.0,
        built_up_pct=0.0,
        valid_pixel_pct=50.0,
        thermal_valid_pixel_pct=50.0,
        optical_valid_pixel_pct=50.0,
        thermal_class="high",
        vegetation_class="dense",
        built_up_class="low",
        thermal_source="Test Landsat",
        optical_source="Test Landsat",
        acquisition_date="2025-05-21T05:24:28Z",
        cloud_cover_pct=0.0,
    )


def test_zone_below_coverage_excluded_and_stats_present() -> None:
    processed = _processed_grid()
    zones = build_dynamic_zones(processed.aoi_bbox, rows=2, cols=2)
    agg = aggregate_zones_from_processed(processed, zones)
    assert 0 < len(agg) < 4  # bottom zones excluded, never zero-filled
    first = agg[0]
    assert first.lst_median_c == pytest.approx(40.0, abs=0.1)
    assert first.lst_std_c == pytest.approx(0.0, abs=0.1)
    assert first.lst_min_c == pytest.approx(40.0, abs=0.1)
    assert first.lst_max_c == pytest.approx(40.0, abs=0.1)
    assert first.valid_pixel_count > 0
    assert first.zone_pixel_count >= first.valid_pixel_count
    assert first.thermal_valid_count > 0
    assert first.optical_valid_count > 0


def test_zone_all_below_coverage_raises() -> None:
    processed = _processed_grid(all_invalid=True)
    zones = build_dynamic_zones(processed.aoi_bbox, rows=2, cols=2)
    with pytest.raises(ValueError):
        aggregate_zones_from_processed(processed, zones)


# ---------------------------------------------------------------- config & temporal acquire


def test_config_defaults_temporal_match_and_zone_coverage() -> None:
    settings = Settings()
    assert settings.stac_temporal_match_days == 7
    assert settings.min_zone_valid_coverage_pct == pytest.approx(10.0)


def test_temporal_acquire_narrows_s2_window_to_landsat(tmp_path: Path) -> None:
    from datetime import datetime, timedelta, timezone

    landsat_dt = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    landsat = _landsat_scene(tmp_path, dt=landsat_dt)
    calls: list[tuple[str, str, str]] = []

    async def fake_select(
        self: Any, client: Any, collection: str, aoi_bbox: Any, start_iso: str, end_iso: str
    ) -> Any:
        calls.append((collection, start_iso, end_iso))
        if collection == LANDSAT_COLLECTION:
            return landsat
        raise NoScenesFoundError("no S2 in window")

    settings = Settings(stac_lookback_days=90, enable_sentinel2_supplement=True)
    client = PlanetaryComputerClient(settings)
    client.select_and_validate_scene = fake_select.__get__(client, PlanetaryComputerClient)  # type: ignore[method-assign]

    async def run() -> AcquisitionResult:
        return await client.acquire("Delhi", TEST_AOI)

    result = asyncio.run(run())
    assert result.primary_scene.scene_id == landsat.scene_id
    assert result.supplemental_scene is None
    s2_calls = [c for c in calls if c[0] == SENTINEL2_COLLECTION]
    assert len(s2_calls) == 1
    _, start_iso, end_iso = s2_calls[0]
    assert start_iso <= landsat_dt <= end_iso
    expected_start = (datetime.fromisoformat(landsat_dt.replace("Z", "+00:00")) - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    assert start_iso == expected_start  # narrowed, not full 90d lookback
