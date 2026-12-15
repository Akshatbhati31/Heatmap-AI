"""Land-surface temperature helpers.

Important: LST is the temperature of the land surface as estimated from thermal
remote sensing. It is NOT human-level air temperature and should not be presented
as such.
"""

from __future__ import annotations

import math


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
