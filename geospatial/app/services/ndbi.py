"""Normalized Difference Built-up Index helpers."""

from __future__ import annotations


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
