"""Land-surface temperature helpers.

Important: LST is the temperature of the land surface as estimated from thermal
remote sensing. It is NOT human-level air temperature and should not be presented
as such.
"""

from __future__ import annotations

import math

import numpy as np


def celsius_from_kelvin(kelvin: float) -> float:
    if kelvin < 0:
        raise ValueError("Kelvin value cannot be negative")
    return kelvin - 273.15


def land_surface_temperature_c(
    brightness_temperature_k: float,
    emissivity: float = 0.95,
) -> float:
    """Convert at-sensor brightness temperature to an LST approximation.

    Uses a common single-channel approximation. For production use, apply a
    validated split-window or atmospheric-correction method and document the
    sensor, emissivity source and acquisition time.

    This helper is provided for a future real-data provider; the demo dataset
    supplies clearly labelled illustrative LST values instead.
    """

    if brightness_temperature_k <= 0:
        raise ValueError("Brightness temperature must be positive")
    if not 0 < emissivity <= 1:
        raise ValueError("Emissivity must be in the interval (0, 1]")

    wavelength = 10.895e-6
    correction = 1 + (wavelength * brightness_temperature_k / emissivity) * math.log(
        emissivity
    )
    return brightness_temperature_k / correction - 273.15


def classify_lst(value_c: float) -> str:
    if value_c >= 40:
        return "very_high"
    if value_c >= 37:
        return "high"
    if value_c >= 34:
        return "moderate"
    return "lower"


def compute_lst_celsius_array(
    raw_dn: np.ndarray,
    valid_mask: np.ndarray,
    *,
    scale: float,
    offset: float,
    min_valid_c: float = -30.0,
    max_valid_c: float = 80.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Calibrate Landsat thermal DN to Land Surface Temperature (°C).

    Applies product metadata calibration: Kelvin = DN * scale + offset,
    then Celsius = Kelvin - 273.15. Pixels with DN <= 0, outside valid_mask,
    or outside [min_valid_c, max_valid_c] are masked as NaN.
    """

    if scale <= 0:
        raise ValueError(f"Thermal scale factor must be positive, got {scale}")

    raw_f = raw_dn.astype(np.float32, copy=False)
    mask = valid_mask & np.isfinite(raw_f) & (raw_f > 0)

    lst_c = np.full(raw_f.shape, np.nan, dtype=np.float32)
    if np.any(mask):
        kelvin = raw_f[mask] * np.float32(scale) + np.float32(offset)
        celsius = kelvin - np.float32(273.15)
        lst_c[mask] = celsius

    mask &= np.isfinite(lst_c) & (lst_c >= min_valid_c) & (lst_c <= max_valid_c)
    lst_c[~mask] = np.nan
    return lst_c, mask
