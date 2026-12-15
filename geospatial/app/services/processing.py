"""Module B — Environmental Data Processing.

Consumes AcquisitionResult (Module A) and performs windowed COG reading,
cloud/quality masking, radiometric calibration, LST/NDVI/NDBI computation,
and valid-pixel-only percentage aggregation.
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Literal

import numpy as np
from rasterio.crs import CRS
from rasterio.transform import Affine

from app.services.acquisition import (
    LANDSAT_COLLECTION,
    SENTINEL2_COLLECTION,
    AcquiredBandAsset,
    AcquiredScene,
    AcquisitionResult,
    BoundingBox,
)
from app.services.ndbi import classify_ndbi, compute_ndbi_array
from app.services.ndvi import classify_ndvi, compute_ndvi_array
from app.services.raster import (
    DEFAULT_MAX_GRID_DIM,
    RasterReadError,
    RasterWindowData,
    align_to_reference,
    read_band_window,
)
from app.services.temperature import classify_lst, compute_lst_celsius_array

logger = logging.getLogger(__name__)

# Landsat C2 L2 QA_PIXEL bits 0..4: Fill, Dilated Cloud, Cirrus, Cloud, Cloud Shadow
LANDSAT_QA_INVALID_MASK = (1 << 0) | (1 << 1) | (1 << 2) | (1 << 3) | (1 << 4)

# Sentinel-2 L2A Scene Classification Layer (SCL) invalid/cloud classes:
# 0=No Data, 1=Saturated/Defective, 3=Cloud Shadows, 8=Cloud Medium, 9=Cloud High, 10=Thin Cirrus
SENTINEL2_SCL_INVALID_CLASSES = (0, 1, 3, 8, 9, 10)

NDVI_VEGETATION_THRESHOLD = 0.2
NDBI_BUILT_UP_THRESHOLD = 0.0


class ProcessingError(RuntimeError):
    """Raised when raster processing or environmental index computation fails."""


@dataclass(frozen=True)
class ProcessedEnvironmentData:
    """Clean Module B output structure ready for zoning and GeoJSON assembly."""

    city: str
    aoi_bbox: BoundingBox
    crs: CRS
    transform: Affine
    width: int
    height: int

    # Calibrated 2D arrays (float32, NaN at invalid/masked pixels)
    lst_c: np.ndarray
    ndvi: np.ndarray
    ndbi: np.ndarray

    # Boolean validity masks (True = valid, unmasked pixel)
    thermal_valid_mask: np.ndarray
    optical_valid_mask: np.ndarray

    # Aggregate statistics computed strictly over valid pixels
    mean_lst_c: float
    mean_ndvi: float
    mean_ndbi: float
    vegetation_pct: float
    built_up_pct: float
    valid_pixel_pct: float
    thermal_valid_pixel_pct: float
    optical_valid_pixel_pct: float

    # Classifications
    thermal_class: str
    vegetation_class: str
    built_up_class: str

    # Provenance
    thermal_source: str
    optical_source: str
    acquisition_date: str
    cloud_cover_pct: float
    is_synthetic: Literal[False] = False


def build_quality_mask(
    qa_window: RasterWindowData | None,
    collection: str,
) -> np.ndarray | None:
    """Return a boolean mask (True = clear/valid pixel) from QA_PIXEL or SCL."""

    if qa_window is None:
        return None

    qa_int = np.where(qa_window.valid_mask, np.rint(qa_window.data), -1).astype(np.int64)
    if collection == LANDSAT_COLLECTION:
        return qa_window.valid_mask & ((qa_int & LANDSAT_QA_INVALID_MASK) == 0)
    if collection == SENTINEL2_COLLECTION:
        return qa_window.valid_mask & (~np.isin(qa_int, SENTINEL2_SCL_INVALID_CLASSES))
    return qa_window.valid_mask


def calibrate_surface_reflectance(
    band: RasterWindowData,
    asset: AcquiredBandAsset,
) -> tuple[np.ndarray, np.ndarray]:
    """Convert raw DN to calibrated surface reflectance in [0.0, 1.0]."""

    raw_f = band.data.astype(np.float32, copy=False)
    mask = band.valid_mask & np.isfinite(raw_f) & (raw_f > 0)

    refl = np.full(raw_f.shape, np.nan, dtype=np.float32)
    if np.any(mask):
        scaled = raw_f[mask] * np.float32(asset.raster.scale) + np.float32(asset.raster.offset)
        # Reject grossly out-of-range artifacts, then clip minor atmospheric overshoot to [0, 1]
        in_range = np.isfinite(scaled) & (scaled >= -0.1) & (scaled <= 1.5)
        valid_indices = np.flatnonzero(mask)[in_range]
        refl_flat = refl.ravel()
        refl_flat[valid_indices] = np.clip(scaled[in_range], 0.0, 1.0)

        new_mask = np.zeros(raw_f.size, dtype=bool)
        new_mask[valid_indices] = True
        mask = new_mask.reshape(raw_f.shape)

    return refl, mask


def compute_valid_percentages(
    ndvi: np.ndarray,
    ndbi: np.ndarray,
    optical_valid_mask: np.ndarray,
    thermal_valid_mask: np.ndarray,
) -> tuple[float, float, float, float, float]:
    """Compute vegetation_pct, built_up_pct, and valid pixel percentages on valid pixels only."""

    total_pixels = int(optical_valid_mask.size)
    if total_pixels == 0:
        raise ProcessingError("Raster grid contains zero pixels")

    opt_count = int(np.count_nonzero(optical_valid_mask))
    thm_count = int(np.count_nonzero(thermal_valid_mask))
    both_count = int(np.count_nonzero(optical_valid_mask & thermal_valid_mask))

    if opt_count == 0:
        raise ProcessingError("No valid optical pixels remain after cloud/nodata masking")
    if thm_count == 0:
        raise ProcessingError("No valid thermal pixels remain after cloud/nodata masking")

    veg_pixels = int(np.count_nonzero(ndvi[optical_valid_mask] >= NDVI_VEGETATION_THRESHOLD))
    built_pixels = int(np.count_nonzero(ndbi[optical_valid_mask] >= NDBI_BUILT_UP_THRESHOLD))

    vegetation_pct = round((veg_pixels / opt_count) * 100.0, 1)
    built_up_pct = round((built_pixels / opt_count) * 100.0, 1)
    valid_pixel_pct = round((both_count / total_pixels) * 100.0, 1)
    thermal_valid_pct = round((thm_count / total_pixels) * 100.0, 1)
    optical_valid_pct = round((opt_count / total_pixels) * 100.0, 1)

    return (
        vegetation_pct,
        built_up_pct,
        valid_pixel_pct,
        thermal_valid_pct,
        optical_valid_pct,
    )


def _process_optical_scene(
    scene: AcquiredScene,
    aoi_bbox: BoundingBox,
    *,
    max_dim: int,
    ref_crs: CRS | None = None,
    ref_transform: Affine | None = None,
    ref_shape: tuple[int, int] | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, CRS, Affine, int, int]:
    """Read, align, mask, and compute NDVI & NDBI for an optical scene."""

    for required_role in ("red", "nir", "swir1"):
        if required_role not in scene.bands:
            raise ProcessingError(
                f"Scene '{scene.scene_id}' is missing required '{required_role}' band"
            )

    red_asset = scene.bands["red"]
    nir_asset = scene.bands["nir"]
    swir_asset = scene.bands["swir1"]

    with ThreadPoolExecutor(max_workers=4) as pool:
        red_fut = pool.submit(read_band_window, red_asset, aoi_bbox, max_dim=max_dim)
        nir_fut = pool.submit(read_band_window, nir_asset, aoi_bbox, max_dim=max_dim)
        swir_fut = pool.submit(read_band_window, swir_asset, aoi_bbox, max_dim=max_dim)
        qa_fut = (
            pool.submit(
                read_band_window,
                scene.bands["qa"],
                aoi_bbox,
                max_dim=max_dim,
                is_categorical=True,
            )
            if "qa" in scene.bands
            else None
        )

        red_win = red_fut.result()
        nir_win = nir_fut.result()
        swir_win = swir_fut.result()
        qa_win = qa_fut.result() if qa_fut is not None else None

    target_crs = ref_crs or red_win.crs
    target_tf = ref_transform or red_win.transform
    target_h, target_w = ref_shape or (red_win.height, red_win.width)

    red_aligned = align_to_reference(red_win, target_crs, target_tf, target_h, target_w)
    nir_aligned = align_to_reference(nir_win, target_crs, target_tf, target_h, target_w)
    swir_aligned = align_to_reference(swir_win, target_crs, target_tf, target_h, target_w)

    qa_mask: np.ndarray | None = None
    if qa_win is not None:
        qa_aligned = align_to_reference(
            qa_win, target_crs, target_tf, target_h, target_w, is_categorical=True
        )
        qa_mask = build_quality_mask(qa_aligned, scene.collection)

    red_refl, red_mask = calibrate_surface_reflectance(red_aligned, red_asset)
    nir_refl, nir_mask = calibrate_surface_reflectance(nir_aligned, nir_asset)
    swir_refl, swir_mask = calibrate_surface_reflectance(swir_aligned, swir_asset)

    base_optical_mask = red_mask & nir_mask & swir_mask
    if qa_mask is not None:
        base_optical_mask &= qa_mask

    ndvi, ndvi_mask = compute_ndvi_array(nir_refl, red_refl, base_optical_mask)
    ndbi, ndbi_mask = compute_ndbi_array(swir_refl, nir_refl, base_optical_mask)
    optical_valid_mask = ndvi_mask & ndbi_mask
    ndvi[~optical_valid_mask] = np.nan
    ndbi[~optical_valid_mask] = np.nan

    if int(np.count_nonzero(optical_valid_mask)) == 0:
        raise ProcessingError(
            f"Scene '{scene.scene_id}' yielded zero valid optical pixels after masking"
        )

    return ndvi, ndbi, optical_valid_mask, target_crs, target_tf, target_h, target_w


def process_acquired_data(
    acquisition: AcquisitionResult,
    *,
    max_dim: int = DEFAULT_MAX_GRID_DIM,
) -> ProcessedEnvironmentData:
    """Process Module A AcquisitionResult into calibrated LST, NDVI, NDBI, and percentages."""

    primary = acquisition.primary_scene
    if not primary.supports_thermal or "thermal" not in primary.bands:
        raise ProcessingError(
            f"Primary scene '{primary.scene_id}' does not provide a thermal band for LST"
        )

    thermal_asset = primary.bands["thermal"]

    # Determine optical source: prefer Sentinel-2 L2A when available (higher resolution),
    # falling back to Landsat C2 L2 optical bands if Sentinel-2 is absent or invalid.
    optical_scene: AcquiredScene = primary
    if acquisition.supplemental_scene is not None:
        try:
            (
                ndvi,
                ndbi,
                optical_valid_mask,
                ref_crs,
                ref_tf,
                ref_h,
                ref_w,
            ) = _process_optical_scene(
                acquisition.supplemental_scene,
                acquisition.aoi_bbox,
                max_dim=max_dim,
            )
            optical_scene = acquisition.supplemental_scene
        except (RasterReadError, ProcessingError) as exc:
            logger.warning(
                "Sentinel-2 optical processing failed (%s); falling back to Landsat optical bands",
                exc,
            )
            (
                ndvi,
                ndbi,
                optical_valid_mask,
                ref_crs,
                ref_tf,
                ref_h,
                ref_w,
            ) = _process_optical_scene(
                primary,
                acquisition.aoi_bbox,
                max_dim=max_dim,
            )
    else:
        (
            ndvi,
            ndbi,
            optical_valid_mask,
            ref_crs,
            ref_tf,
            ref_h,
            ref_w,
        ) = _process_optical_scene(
            primary,
            acquisition.aoi_bbox,
            max_dim=max_dim,
        )

    # Read and align Landsat thermal band + Landsat QA to the reference grid
    try:
        thermal_win = read_band_window(thermal_asset, acquisition.aoi_bbox, max_dim=max_dim)
        thermal_aligned = align_to_reference(thermal_win, ref_crs, ref_tf, ref_h, ref_w)

        landsat_qa_mask: np.ndarray | None = None
        if "qa" in primary.bands:
            qa_win = read_band_window(
                primary.bands["qa"],
                acquisition.aoi_bbox,
                max_dim=max_dim,
                is_categorical=True,
            )
            qa_aligned = align_to_reference(
                qa_win, ref_crs, ref_tf, ref_h, ref_w, is_categorical=True
            )
            landsat_qa_mask = build_quality_mask(qa_aligned, primary.collection)
    except RasterReadError as exc:
        raise ProcessingError(f"Failed to read Landsat thermal/QA raster: {exc}") from exc

    thermal_base_mask = thermal_aligned.valid_mask
    if landsat_qa_mask is not None:
        thermal_base_mask &= landsat_qa_mask

    lst_c, thermal_valid_mask = compute_lst_celsius_array(
        thermal_aligned.data,
        thermal_base_mask,
        scale=thermal_asset.raster.scale,
        offset=thermal_asset.raster.offset,
    )

    (
        vegetation_pct,
        built_up_pct,
        valid_pixel_pct,
        thermal_valid_pct,
        optical_valid_pct,
    ) = compute_valid_percentages(
        ndvi, ndbi, optical_valid_mask, thermal_valid_mask
    )

    mean_lst_c = round(float(np.mean(lst_c[thermal_valid_mask])), 2)
    mean_ndvi = round(float(np.mean(ndvi[optical_valid_mask])), 4)
    mean_ndbi = round(float(np.mean(ndbi[optical_valid_mask])), 4)

    return ProcessedEnvironmentData(
        city=acquisition.city,
        aoi_bbox=acquisition.aoi_bbox,
        crs=ref_crs,
        transform=ref_tf,
        width=ref_w,
        height=ref_h,
        lst_c=lst_c,
        ndvi=ndvi,
        ndbi=ndbi,
        thermal_valid_mask=thermal_valid_mask,
        optical_valid_mask=optical_valid_mask,
        mean_lst_c=mean_lst_c,
        mean_ndvi=mean_ndvi,
        mean_ndbi=mean_ndbi,
        vegetation_pct=vegetation_pct,
        built_up_pct=built_up_pct,
        valid_pixel_pct=valid_pixel_pct,
        thermal_valid_pixel_pct=thermal_valid_pct,
        optical_valid_pixel_pct=optical_valid_pct,
        thermal_class=classify_lst(mean_lst_c),
        vegetation_class=classify_ndvi(mean_ndvi),
        built_up_class=classify_ndbi(mean_ndbi),
        thermal_source=primary.data_source,
        optical_source=optical_scene.data_source,
        acquisition_date=primary.acquisition_date,
        cloud_cover_pct=primary.cloud_cover_pct,
        is_synthetic=False,
    )
