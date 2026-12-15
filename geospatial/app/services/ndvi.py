"""Normalized Difference Vegetation Index helpers."""

from __future__ import annotations

import numpy as np


def compute_ndvi(near_infrared: float, red: float) -> float:
    """Compute NDVI from surface reflectance bands.

    NDVI = (NIR - Red) / (NIR + Red). Values range from -1 to 1; healthy
    vegetation typically has positive values. This helper is intended for a
    future real-data provider.
    """

    denominator = near_infrared + red
    if denominator == 0:
        raise ValueError("NDVI is undefined when NIR + Red equals zero")

    value = (near_infrared - red) / denominator
    if not -1 <= value <= 1:
        raise ValueError("NDVI outside the expected [-1, 1] range")
    return value


def classify_ndvi(value: float) -> str:
    if value < 0.1:
        return "very_sparse"
    if value < 0.2:
        return "sparse"
    if value < 0.35:
        return "moderate"
    return "dense"


def compute_ndvi_array(
    nir: np.ndarray,
    red: np.ndarray,
    valid_mask: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Vectorized NDVI = (NIR - Red) / (NIR + Red) on calibrated surface reflectance."""

    nir_f = nir.astype(np.float32, copy=False)
    red_f = red.astype(np.float32, copy=False)
    denom = nir_f + red_f

    mask = (
        valid_mask
        & np.isfinite(nir_f)
        & np.isfinite(red_f)
        & np.isfinite(denom)
        & (np.abs(denom) > 1e-6)
    )

    ndvi = np.full(nir_f.shape, np.nan, dtype=np.float32)
    if np.any(mask):
        values = (nir_f[mask] - red_f[mask]) / denom[mask]
        ndvi[mask] = np.clip(values, -1.0, 1.0)

    mask &= np.isfinite(ndvi) & (ndvi >= -1.0) & (ndvi <= 1.0)
    ndvi[~mask] = np.nan
    return ndvi, mask
