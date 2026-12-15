"""Normalized Difference Vegetation Index helpers."""

from __future__ import annotations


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
