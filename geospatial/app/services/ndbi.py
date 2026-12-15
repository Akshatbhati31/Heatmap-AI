"""Normalized Difference Built-up Index helpers."""

from __future__ import annotations

import numpy as np


def compute_ndbi(shortwave_infrared: float, near_infrared: float) -> float:
    """Compute NDBI from surface reflectance bands.

    NDBI = (SWIR - NIR) / (SWIR + NIR). Higher values generally indicate more
    impervious, built-up surfaces. This helper is intended for a future
    real-data provider.
    """

    denominator = shortwave_infrared + near_infrared
    if denominator == 0:
        raise ValueError("NDBI is undefined when SWIR + NIR equals zero")

    value = (shortwave_infrared - near_infrared) / denominator
    if not -1 <= value <= 1:
        raise ValueError("NDBI outside the expected [-1, 1] range")
    return value


def classify_ndbi(value: float) -> str:
    if value >= 0.4:
        return "very_high"
    if value >= 0.2:
        return "high"
    if value >= 0:
        return "moderate"
    return "low"


def compute_ndbi_array(
    swir: np.ndarray,
    nir: np.ndarray,
    valid_mask: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Vectorized NDBI = (SWIR - NIR) / (SWIR + NIR) on calibrated surface reflectance."""

    swir_f = swir.astype(np.float32, copy=False)
    nir_f = nir.astype(np.float32, copy=False)
    denom = swir_f + nir_f

    mask = (
        valid_mask
        & np.isfinite(swir_f)
        & np.isfinite(nir_f)
        & np.isfinite(denom)
        & (np.abs(denom) > 1e-6)
    )

    ndbi = np.full(swir_f.shape, np.nan, dtype=np.float32)
    if np.any(mask):
        values = (swir_f[mask] - nir_f[mask]) / denom[mask]
        ndbi[mask] = np.clip(values, -1.0, 1.0)

    mask &= np.isfinite(ndbi) & (ndbi >= -1.0) & (ndbi <= 1.0)
    ndbi[~mask] = np.nan
    return ndbi, mask
