"""Phase 4.5 — Leakage-Safe Meteorological Feature Engineering Pipeline.

Matches hourly UTC reanalysis observations (e.g. ERA5 / ERA5-Land) to
Landsat acquisition timestamps without future-weather leakage:
  - Overpass-hour match: latest weather timestamp `<= acquisition_date` within
    `max_overpass_lag_hours` (default 1.5 h).
  - Antecedent 24h aggregations: strictly `(acquisition_date - 24h, acquisition_date]`.
  - Converts Kelvin to Celsius where needed.
  - Computes Relative Humidity via Alduchov & Eskridge (1996) Magnus-Tetens.
  - Preserves explicit missing-data indicators and never invents missing weather.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd

MET_FEATURE_NAMES: tuple[str, ...] = (
    "met_air_temp_c",
    "met_dewpoint_c",
    "met_relative_humidity_pct",
    "met_solar_rad_wm2",
    "met_surface_pressure_hpa",
    "met_wind_speed_mps",
    "met_wind_u10_mps",
    "met_wind_v10_mps",
    "met_precip_24h_mm",
    "met_air_temp_24h_mean_c",
    "met_diurnal_temp_range_24h_c",
)


class MeteorologicalValidationError(ValueError):
    """Raised when meteorological inputs fail physical bounds or timestamp checks."""


class MeteorologicalLeakageError(ValueError):
    """Raised when future weather data would leak into a prediction."""


def kelvin_to_celsius(temp_k: float) -> float:
    """Convert Kelvin to Celsius with physical positivity check."""
    if not math.isfinite(temp_k) or temp_k <= 0.0:
        raise MeteorologicalValidationError(f"Invalid Kelvin temperature: {temp_k!r}")
    return float(temp_k - 273.15)


def compute_relative_humidity_pct(temp_c: float, dewpoint_c: float) -> float:
    """Compute 2m relative humidity (%) using Alduchov & Eskridge (1996) Magnus-Tetens.

    RH = 100 * exp((17.625 * Td) / (243.04 + Td) - (17.625 * T) / (243.04 + T))
    """
    if not (math.isfinite(temp_c) and math.isfinite(dewpoint_c)):
        raise MeteorologicalValidationError("Air and dewpoint temperatures must be finite.")
    if not (-80.0 <= temp_c <= 65.0) or not (-90.0 <= dewpoint_c <= 50.0):
        raise MeteorologicalValidationError(
            f"Temperatures out of physical range: T={temp_c}, Td={dewpoint_c}"
        )
    if dewpoint_c > temp_c + 0.5:
        raise MeteorologicalValidationError(
            f"Dewpoint ({dewpoint_c}°C) cannot exceed air temperature ({temp_c}°C) by > 0.5°C."
        )
    td = min(dewpoint_c, temp_c)
    num = (17.625 * td) / (243.04 + td)
    den = (17.625 * temp_c) / (243.04 + temp_c)
    rh = 100.0 * math.exp(num - den)
    return float(min(100.0, max(0.0, rh)))


def wind_components_mps(speed_mps: float, direction_deg: float) -> tuple[float, float]:
    """Convert meteorological wind speed (m/s) and direction (deg) to (u10, v10) m/s."""
    if not (math.isfinite(speed_mps) and math.isfinite(direction_deg)) or speed_mps < 0.0:
        raise MeteorologicalValidationError(
            f"Invalid wind speed/direction: speed={speed_mps}, dir={direction_deg}"
        )
    rad = math.radians(direction_deg)
    u10 = -speed_mps * math.sin(rad)
    v10 = -speed_mps * math.cos(rad)
    return float(u10), float(v10)


def _parse_utc(ts: Any) -> datetime:
    if not isinstance(ts, str) or not ts.strip():
        raise MeteorologicalValidationError(f"Missing or empty timestamp: {ts!r}")
    s = ts.strip().replace("Z", "+00:00")
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


@dataclass(frozen=True)
class MeteorologicalConfig:
    """Configuration for leakage-safe weather alignment."""

    max_overpass_lag_hours: float = 1.5
    antecedent_hours: int = 24
    allow_missing: bool = False


class MeteorologicalFeaturePipeline:
    """Aligns hourly UTC weather records to satellite overpass timestamps."""

    def __init__(self, config: MeteorologicalConfig | None = None) -> None:
        self.config = config or MeteorologicalConfig()

    def build_features_for_records(
        self,
        zone_records: Sequence[Mapping[str, Any]],
        weather_hourly: Sequence[Mapping[str, Any]],
    ) -> tuple[pd.DataFrame, dict[str, Any]]:
        """Return aligned meteorological DataFrame + missingness audit report."""
        if not zone_records:
            raise MeteorologicalValidationError("zone_records must not be empty.")
        if not weather_hourly:
            raise MeteorologicalValidationError("weather_hourly must not be empty.")

        parsed_weather: list[tuple[datetime, Mapping[str, Any]]] = []
        for w in weather_hourly:
            w_dt = _parse_utc(w.get("timestamp_utc", w.get("time")))
            parsed_weather.append((w_dt, w))
        parsed_weather.sort(key=lambda item: item[0])

        # Cache per unique acquisition_date to keep multi-zone scenes fast
        cache: dict[str, dict[str, float]] = {}
        missing_counts: dict[str, int] = {col: 0 for col in MET_FEATURE_NAMES}
        rows: list[dict[str, float]] = []

        for rec in zone_records:
            acq_raw = rec.get("acquisition_date")
            acq_dt = _parse_utc(acq_raw)
            cache_key = acq_dt.isoformat()

            if cache_key not in cache:
                cache[cache_key] = self._compute_for_timestamp(acq_dt, parsed_weather)

            feat_row = dict(cache[cache_key])
            for col in MET_FEATURE_NAMES:
                if math.isnan(feat_row[col]):
                    missing_counts[col] += 1
                    if not self.config.allow_missing:
                        raise MeteorologicalValidationError(
                            f"Missing meteorological feature '{col}' at {cache_key} and allow_missing=False."
                        )
            rows.append(feat_row)

        df = pd.DataFrame(rows)
        report = {
            "total_records": len(zone_records),
            "unique_acquisition_timestamps": len(cache),
            "missing_counts": missing_counts,
            "max_overpass_lag_hours": self.config.max_overpass_lag_hours,
            "antecedent_hours": self.config.antecedent_hours,
        }
        return df, report

    def _compute_for_timestamp(
        self,
        acq_dt: datetime,
        parsed_weather: list[tuple[datetime, Mapping[str, Any]]],
    ) -> dict[str, float]:
        # Strictly <= acq_dt (never future weather)
        prior = [(dt, w) for dt, w in parsed_weather if dt <= acq_dt]
        if not prior:
            raise MeteorologicalLeakageError(
                f"No meteorological record <= acquisition_date {acq_dt.isoformat()}; "
                "refusing to use future weather observations."
            )

        overpass_dt, ow = prior[-1]
        lag_h = (acq_dt - overpass_dt).total_seconds() / 3600.0
        if lag_h > self.config.max_overpass_lag_hours:
            raise MeteorologicalValidationError(
                f"Closest prior weather ({overpass_dt.isoformat()}) lags acquisition ({acq_dt.isoformat()}) by {lag_h:.2f}h > {self.config.max_overpass_lag_hours}h."
            )

        air_c = ow.get("air_temp_c")
        if air_c is None and ow.get("air_temp_k") is not None:
            air_c = kelvin_to_celsius(float(ow["air_temp_k"]))

        dew_c = ow.get("dewpoint_c")
        if dew_c is None and ow.get("dewpoint_k") is not None:
            dew_c = kelvin_to_celsius(float(ow["dewpoint_k"]))

        rh = (
            compute_relative_humidity_pct(float(air_c), float(dew_c))
            if (air_c is not None and dew_c is not None)
            else float("nan")
        )

        wind_mps = ow.get("wind_speed_mps")
        if wind_mps is None and ow.get("wind_speed_kmh") is not None:
            wind_mps = float(ow["wind_speed_kmh"]) / 3.6
        wind_dir = ow.get("wind_direction_deg")
        if wind_mps is not None and wind_dir is not None:
            u10, v10 = wind_components_mps(float(wind_mps), float(wind_dir))
        else:
            u10, v10 = float("nan"), float("nan")

        # Strictly antecedent 24h window: (acq_dt - 24h, acq_dt]
        win_start = acq_dt - timedelta(hours=self.config.antecedent_hours)
        ant_rows = [w for dt, w in prior if dt > win_start]
        ant_temps = [
            float(w["air_temp_c"])
            if w.get("air_temp_c") is not None
            else kelvin_to_celsius(float(w["air_temp_k"]))
            for w in ant_rows
            if w.get("air_temp_c") is not None or w.get("air_temp_k") is not None
        ]
        ant_precips = [
            float(w["precip_mm"])
            for w in ant_rows
            if w.get("precip_mm") is not None and math.isfinite(float(w["precip_mm"]))
        ]

        out = {
            "met_air_temp_c": float(air_c) if air_c is not None else float("nan"),
            "met_dewpoint_c": float(dew_c) if dew_c is not None else float("nan"),
            "met_relative_humidity_pct": rh,
            "met_solar_rad_wm2": float(ow["solar_rad_wm2"]) if ow.get("solar_rad_wm2") is not None else float("nan"),
            "met_surface_pressure_hpa": float(ow["surface_pressure_hpa"]) if ow.get("surface_pressure_hpa") is not None else float("nan"),
            "met_wind_speed_mps": float(wind_mps) if wind_mps is not None else float("nan"),
            "met_wind_u10_mps": u10,
            "met_wind_v10_mps": v10,
            "met_precip_24h_mm": float(sum(ant_precips)) if ant_precips else float("nan"),
            "met_air_temp_24h_mean_c": float(np.mean(ant_temps)) if ant_temps else float("nan"),
            "met_diurnal_temp_range_24h_c": float(max(ant_temps) - min(ant_temps)) if ant_temps else float("nan"),
            "met_missing_indicator": 0.0,
        }
        any_missing = any(math.isnan(v) for k, v in out.items() if k != "met_missing_indicator")
        out["met_missing_indicator"] = 1.0 if any_missing else 0.0
        return out
