from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_bounds

from app.services.acquisition import (
    LANDSAT_COLLECTION,
    SENTINEL2_COLLECTION,
    AcquiredBandAsset,
    AcquiredScene,
    AcquisitionResult,
    BoundingBox,
    RasterBandMetadata,
)
from app.services.ndbi import compute_ndbi_array
from app.services.ndvi import compute_ndvi_array
from app.services.processing import (
    ProcessingError,
    compute_valid_percentages,
    process_acquired_data,
)
from app.services.raster import RasterReadError, read_band_window
from app.services.temperature import compute_lst_celsius_array

# Synthetic test AOI in WGS84
TEST_AOI = BoundingBox(west=77.20, south=28.60, east=77.24, north=28.64)


def _write_test_geotiff(
    path: Path,
    array: np.ndarray,
    *,
    bbox: tuple[float, float, float, float] = (77.19, 28.59, 77.25, 28.65),
    crs: str | None = "EPSG:4326",
    nodata: float | int | None = 0,
) -> str:
    height, width = array.shape
    transform = from_bounds(*bbox, width, height)
    kwargs: dict = {
        "driver": "GTiff",
        "height": height,
        "width": width,
        "count": 1,
        "dtype": array.dtype,
        "transform": transform,
        "nodata": nodata,
    }
    if crs is not None:
        kwargs["crs"] = crs
    with rasterio.open(path, "w", **kwargs) as dst:
        dst.write(array, 1)
    return str(path)


def _make_band_asset(
    role: str,
    key: str,
    path_str: str,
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
        href=path_str,
        signed_href=path_str,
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


def test_lst_calibration_and_celsius_conversion() -> None:
    # Target 40.0 C = 313.15 K -> DN = (313.15 - 149.0) / 0.00341802 = 48024.88
    scale = 0.00341802
    offset = 149.0
    dn = np.array([[48025, 0], [45000, 65000]], dtype=np.uint16)
    valid = np.array([[True, True], [True, True]], dtype=bool)

    lst_c, out_mask = compute_lst_celsius_array(dn, valid, scale=scale, offset=offset)

    assert out_mask[0, 0]
    assert lst_c[0, 0] == pytest.approx(40.0, abs=0.05)
    # DN=0 is fill/nodata and must be masked
    assert not out_mask[0, 1]
    assert np.isnan(lst_c[0, 1])
    # DN=45000 -> ~29.66 C
    assert out_mask[1, 0]
    assert lst_c[1, 0] == pytest.approx(45000 * scale + offset - 273.15, abs=0.01)


def test_ndvi_and_ndbi_calculations_with_zero_denominators() -> None:
    nir = np.array([[0.5, 0.0, 0.2], [0.4, 0.1, 0.3]], dtype=np.float32)
    red = np.array([[0.1, 0.0, 0.2], [0.2, 0.3, 0.1]], dtype=np.float32)
    swir = np.array([[0.1, 0.0, 0.4], [0.6, 0.1, 0.3]], dtype=np.float32)
    valid = np.array([[True, True, True], [True, False, True]], dtype=bool)

    ndvi, ndvi_mask = compute_ndvi_array(nir, red, valid)
    ndbi, ndbi_mask = compute_ndbi_array(swir, nir, valid)

    # (0.5 - 0.1) / (0.5 + 0.1) = 0.6667
    assert ndvi_mask[0, 0]
    assert ndvi[0, 0] == pytest.approx(0.6667, abs=1e-3)
    # Zero denominator (0.0 + 0.0) masked cleanly
    assert not ndvi_mask[0, 1]
    assert np.isnan(ndvi[0, 1])
    assert not ndbi_mask[0, 1]
    assert np.isnan(ndbi[0, 1])
    # Pre-masked pixel (1, 1) remains invalid
    assert not ndvi_mask[1, 1]
    assert not ndbi_mask[1, 1]
    # NDBI at (1, 0): (0.6 - 0.4) / (0.6 + 0.4) = 0.2
    assert ndbi[1, 0] == pytest.approx(0.2, abs=1e-4)


def test_percentages_exclude_nodata_and_cloud_masked_pixels() -> None:
    # 4 total pixels: 2 valid optical (1 vegetated, 1 built-up), 2 masked (cloud/nodata)
    ndvi = np.array([[0.5, 0.05], [np.nan, np.nan]], dtype=np.float32)
    ndbi = np.array([[-0.2, 0.3], [np.nan, np.nan]], dtype=np.float32)
    opt_mask = np.array([[True, True], [False, False]], dtype=bool)
    thm_mask = np.array([[True, True], [True, False]], dtype=bool)

    veg_pct, built_pct, valid_pct, thm_pct, opt_pct = compute_valid_percentages(
        ndvi, ndbi, opt_mask, thm_mask
    )

    assert veg_pct == 50.0  # 1 of 2 valid optical pixels
    assert built_pct == 50.0  # 1 of 2 valid optical pixels
    assert valid_pct == 50.0  # 2 of 4 total pixels valid in both
    assert thm_pct == 75.0
    assert opt_pct == 50.0


def test_landsat_end_to_end_processing_with_qa_masking_and_alignment(tmp_path: Path) -> None:
    # Synthetic test rasters: 4x4 optical, 2x2 thermal (tests spatial alignment!)
    thermal_dn = np.array([[48025, 48025], [47000, 47000]], dtype=np.uint16)
    red_dn = np.full((4, 4), 10909, dtype=np.uint16)  # ~0.10 reflectance
    nir_dn = np.full((4, 4), 25455, dtype=np.uint16)  # ~0.50 reflectance -> NDVI ~0.67
    swir_dn = np.full((4, 4), 14545, dtype=np.uint16)  # ~0.20 reflectance -> NDBI ~-0.43

    # QA_PIXEL: 21824 = clear; row 1 (top row inside TEST_AOI window) has cloud (bit 3 = 8)
    qa_dn = np.full((4, 4), 21824, dtype=np.uint16)
    qa_dn[1, :] = 21824 | (1 << 3)

    t_path = _write_test_geotiff(tmp_path / "lwir11.tif", thermal_dn, nodata=0)
    r_path = _write_test_geotiff(tmp_path / "red.tif", red_dn, nodata=0)
    n_path = _write_test_geotiff(tmp_path / "nir08.tif", nir_dn, nodata=0)
    s_path = _write_test_geotiff(tmp_path / "swir16.tif", swir_dn, nodata=0)
    q_path = _write_test_geotiff(tmp_path / "qa_pixel.tif", qa_dn, nodata=1)

    scene = AcquiredScene(
        scene_id="LC08_TEST_SCENE",
        collection=LANDSAT_COLLECTION,
        acquisition_date="2026-04-01T05:15:00Z",
        cloud_cover_pct=12.0,
        bbox=(77.19, 28.59, 77.25, 28.65),
        platform="landsat-8",
        instruments=("oli", "tirs"),
        data_source="Test Landsat C2 L2",
        supports_thermal=True,
        bands={
            "thermal": _make_band_asset("thermal", "lwir11", t_path, scale=0.00341802, offset=149.0, width=2, height=2, res=100.0),
            "red": _make_band_asset("red", "red", r_path, scale=0.0000275, offset=-0.2),
            "nir": _make_band_asset("nir", "nir08", n_path, scale=0.0000275, offset=-0.2),
            "swir1": _make_band_asset("swir1", "swir16", s_path, scale=0.0000275, offset=-0.2),
            "qa": _make_band_asset("qa", "qa_pixel", q_path, scale=1.0, offset=0.0, nodata=1),
        },
    )
    acquisition = AcquisitionResult(
        city="Test City",
        aoi_bbox=TEST_AOI,
        requested_start="2026-01-01T00:00:00Z",
        requested_end="2026-04-01T00:00:00Z",
        primary_scene=scene,
        supplemental_scene=None,
    )

    processed = process_acquired_data(acquisition)

    assert processed.is_synthetic is False
    assert processed.width == processed.lst_c.shape[1]
    assert processed.height == processed.lst_c.shape[0]
    assert processed.lst_c.shape == processed.ndvi.shape == processed.ndbi.shape
    # Cloud-masked row 0 must have NaNs; clear rows must be valid
    assert not np.any(processed.optical_valid_mask[0, :])
    assert np.all(processed.optical_valid_mask[1:, :])
    assert processed.mean_ndvi == pytest.approx(0.6667, abs=0.01)
    assert processed.vegetation_pct == 100.0
    assert processed.built_up_pct == 0.0
    assert 35.0 <= processed.mean_lst_c <= 41.0


def test_sentinel2_supplement_used_for_optical_and_scl_masking(tmp_path: Path) -> None:
    thermal_dn = np.full((2, 2), 48025, dtype=np.uint16)
    t_path = _write_test_geotiff(tmp_path / "lwir11.tif", thermal_dn, nodata=0)
    r_l = _write_test_geotiff(tmp_path / "l_red.tif", np.full((2, 2), 10909, dtype=np.uint16))
    n_l = _write_test_geotiff(tmp_path / "l_nir.tif", np.full((2, 2), 25455, dtype=np.uint16))
    s_l = _write_test_geotiff(tmp_path / "l_swir.tif", np.full((2, 2), 14545, dtype=np.uint16))

    # Sentinel-2: built-up area (SWIR=0.4, NIR=0.2, Red=0.2 -> NDVI=0.0, NDBI=0.333)
    s2_red = _write_test_geotiff(tmp_path / "B04.tif", np.full((4, 4), 2000, dtype=np.uint16))
    s2_nir = _write_test_geotiff(tmp_path / "B08.tif", np.full((4, 4), 2000, dtype=np.uint16))
    s2_swir = _write_test_geotiff(tmp_path / "B11.tif", np.full((2, 2), 4000, dtype=np.uint16))
    scl_arr = np.full((4, 4), 5, dtype=np.uint8)  # 5 = bare/built-up valid
    scl_arr[1, 1] = 9  # 9 = cloud high probability (top-left of TEST_AOI window)
    s2_scl = _write_test_geotiff(tmp_path / "SCL.tif", scl_arr, nodata=0)

    landsat = AcquiredScene(
        scene_id="LC08_PRIMARY",
        collection=LANDSAT_COLLECTION,
        acquisition_date="2026-04-01T05:15:00Z",
        cloud_cover_pct=10.0,
        bbox=(77.19, 28.59, 77.25, 28.65),
        platform="landsat-8",
        instruments=("oli", "tirs"),
        data_source="Test Landsat",
        supports_thermal=True,
        bands={
            "thermal": _make_band_asset("thermal", "lwir11", t_path, scale=0.00341802, offset=149.0, width=2, height=2),
            "red": _make_band_asset("red", "red", r_l, scale=0.0000275, offset=-0.2, width=2, height=2),
            "nir": _make_band_asset("nir", "nir08", n_l, scale=0.0000275, offset=-0.2, width=2, height=2),
            "swir1": _make_band_asset("swir1", "swir16", s_l, scale=0.0000275, offset=-0.2, width=2, height=2),
        },
    )
    sentinel2 = AcquiredScene(
        scene_id="S2B_SUPP",
        collection=SENTINEL2_COLLECTION,
        acquisition_date="2026-04-02T05:26:49Z",
        cloud_cover_pct=5.0,
        bbox=(77.19, 28.59, 77.25, 28.65),
        platform="Sentinel-2B",
        instruments=("msi",),
        data_source="Test Sentinel-2 L2A",
        supports_thermal=False,
        bands={
            "red": _make_band_asset("red", "B04", s2_red, scale=0.0001, offset=0.0),
            "nir": _make_band_asset("nir", "B08", s2_nir, scale=0.0001, offset=0.0),
            "swir1": _make_band_asset("swir1", "B11", s2_swir, scale=0.0001, offset=0.0, width=2, height=2, res=20.0),
            "qa": _make_band_asset("qa", "SCL", s2_scl, scale=1.0, offset=0.0),
        },
    )
    acquisition = AcquisitionResult(
        city="Test City",
        aoi_bbox=TEST_AOI,
        requested_start="2026-01-01T00:00:00Z",
        requested_end="2026-04-02T00:00:00Z",
        primary_scene=landsat,
        supplemental_scene=sentinel2,
    )

    processed = process_acquired_data(acquisition)
    assert processed.optical_source == "Test Sentinel-2 L2A"
    assert processed.thermal_source == "Test Landsat"
    assert not processed.optical_valid_mask[0, 0]  # SCL=9 masked
    assert processed.built_up_pct == 100.0
    assert processed.vegetation_pct == 0.0
    assert processed.mean_lst_c == pytest.approx(40.0, abs=0.05)


def test_invalid_raster_crs_and_missing_bands_raise_errors(tmp_path: Path) -> None:
    no_crs_path = _write_test_geotiff(
        tmp_path / "no_crs.tif",
        np.ones((4, 4), dtype=np.uint16),
        crs=None,
    )
    bad_asset = _make_band_asset("thermal", "lwir11", no_crs_path, scale=0.00341802, offset=149.0)
    with pytest.raises(RasterReadError, match="no coordinate reference system"):
        read_band_window(bad_asset, TEST_AOI)

    missing_thermal = AcquiredScene(
        scene_id="S2_NO_THERMAL",
        collection=SENTINEL2_COLLECTION,
        acquisition_date="2026-04-01T00:00:00Z",
        cloud_cover_pct=5.0,
        bbox=(77.19, 28.59, 77.25, 28.65),
        platform="Sentinel-2B",
        instruments=("msi",),
        data_source="Test",
        supports_thermal=False,
        bands={},
    )
    acq = AcquisitionResult(
        city="Test",
        aoi_bbox=TEST_AOI,
        requested_start="2026-01-01T00:00:00Z",
        requested_end="2026-04-01T00:00:00Z",
        primary_scene=missing_thermal,
    )
    with pytest.raises(ProcessingError, match="does not provide a thermal band"):
        process_acquired_data(acq)
