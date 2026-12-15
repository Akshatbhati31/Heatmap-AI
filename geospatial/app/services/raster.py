"""COG windowed raster reading and spatial alignment using Rasterio."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import rasterio
from rasterio.crs import CRS
from rasterio.enums import Resampling
from rasterio.transform import Affine
from rasterio.warp import reproject, transform_bounds
from rasterio.windows import Window, from_bounds
from rasterio.windows import transform as window_transform

from app.services.acquisition import AcquiredBandAsset, BoundingBox

DEFAULT_MAX_GRID_DIM = 512


class RasterReadError(RuntimeError):
    """Raised when a satellite raster asset cannot be read or validated."""


@dataclass(frozen=True)
class RasterWindowData:
    """In-memory windowed raster array with spatial reference and validity mask."""

    data: np.ndarray  # float32 2D array
    valid_mask: np.ndarray  # bool 2D array (True = valid non-nodata finite pixel)
    crs: CRS
    transform: Affine
    nodata: float | int | None
    width: int
    height: int


def _bounded_out_shape(
    win_height: int,
    win_width: int,
    max_dim: int,
) -> tuple[int, int]:
    if win_height <= max_dim and win_width <= max_dim:
        return win_height, win_width
    scale = max_dim / float(max(win_height, win_width))
    out_h = max(1, int(round(win_height * scale)))
    out_w = max(1, int(round(win_width * scale)))
    return out_h, out_w


def read_band_window(
    asset: AcquiredBandAsset,
    aoi_bbox: BoundingBox,
    *,
    max_dim: int = DEFAULT_MAX_GRID_DIM,
    is_categorical: bool = False,
) -> RasterWindowData:
    """Read only the AOI geographical window from a COG asset without full-scene download."""

    try:
        with rasterio.open(asset.signed_href) as src:
            if src.crs is None:
                raise RasterReadError(
                    f"Raster asset '{asset.asset_key}' has no coordinate reference system"
                )
            if src.width <= 0 or src.height <= 0:
                raise RasterReadError(
                    f"Raster asset '{asset.asset_key}' has invalid dimensions {src.width}x{src.height}"
                )

            native_bounds = transform_bounds(
                "EPSG:4326",
                src.crs,
                aoi_bbox.west,
                aoi_bbox.south,
                aoi_bbox.east,
                aoi_bbox.north,
                densify_pts=21,
            )
            raw_window = from_bounds(*native_bounds, transform=src.transform)
            full_window = Window(0, 0, src.width, src.height)
            try:
                clipped = raw_window.intersection(full_window)
            except rasterio.errors.WindowError as exc:
                raise RasterReadError(
                    f"AOI bbox {aoi_bbox.as_list()} does not intersect asset '{asset.asset_key}'"
                ) from exc

            win_w = int(np.ceil(clipped.width))
            win_h = int(np.ceil(clipped.height))
            if win_w <= 0 or win_h <= 0:
                raise RasterReadError(
                    f"Empty intersection window for asset '{asset.asset_key}'"
                )

            read_window = Window(
                col_off=float(clipped.col_off),
                row_off=float(clipped.row_off),
                width=float(win_w),
                height=float(win_h),
            )
            out_h, out_w = _bounded_out_shape(win_h, win_w, max_dim)
            if is_categorical:
                resampling = Resampling.nearest
            elif (out_h, out_w) != (win_h, win_w) and (out_h < win_h or out_w < win_w):
                resampling = Resampling.average
            else:
                resampling = Resampling.bilinear

            arr = src.read(
                1,
                window=read_window,
                out_shape=(out_h, out_w),
                resampling=resampling,
            )

            win_tf = window_transform(read_window, src.transform)
            if (out_h, out_w) != (win_h, win_w):
                scale_x = win_w / float(out_w)
                scale_y = win_h / float(out_h)
                out_transform = win_tf * Affine.scale(scale_x, scale_y)
            else:
                out_transform = win_tf

            nodata = src.nodata if src.nodata is not None else asset.raster.nodata
            data = arr.astype(np.float32, copy=False)
            valid_mask = np.isfinite(data)
            if nodata is not None and np.isfinite(float(nodata)):
                valid_mask &= data != np.float32(nodata)

            return RasterWindowData(
                data=data,
                valid_mask=valid_mask,
                crs=src.crs,
                transform=out_transform,
                nodata=nodata,
                width=out_w,
                height=out_h,
            )
    except RasterReadError:
        raise
    except Exception as exc:
        raise RasterReadError(
            f"Failed to read COG window for '{asset.asset_key}': {exc}"
        ) from exc


def align_to_reference(
    band: RasterWindowData,
    ref_crs: CRS,
    ref_transform: Affine,
    ref_height: int,
    ref_width: int,
    *,
    is_categorical: bool = False,
) -> RasterWindowData:
    """Reproject/resample a band window to match the reference grid exactly."""

    if (
        band.crs == ref_crs
        and band.transform == ref_transform
        and band.height == ref_height
        and band.width == ref_width
    ):
        return band

    dst_data = np.full((ref_height, ref_width), np.nan, dtype=np.float32)
    src_data = np.where(band.valid_mask, band.data, np.nan).astype(np.float32)

    reproject(
        source=src_data,
        destination=dst_data,
        src_transform=band.transform,
        src_crs=band.crs,
        src_nodata=np.nan,
        dst_transform=ref_transform,
        dst_crs=ref_crs,
        dst_nodata=np.nan,
        resampling=Resampling.nearest if is_categorical else Resampling.bilinear,
    )

    valid_mask = np.isfinite(dst_data)
    if band.nodata is not None and np.isfinite(float(band.nodata)):
        valid_mask &= dst_data != np.float32(band.nodata)

    return RasterWindowData(
        data=dst_data,
        valid_mask=valid_mask,
        crs=ref_crs,
        transform=ref_transform,
        nodata=band.nodata,
        width=ref_width,
        height=ref_height,
    )
