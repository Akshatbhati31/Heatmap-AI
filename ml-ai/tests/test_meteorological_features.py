from __future__ import annotations

import math

import pytest

from app.services.meteorological_features import (
    MeteorologicalConfig,
    MeteorologicalFeaturePipeline,
    MeteorologicalLeakageError,
    MeteorologicalValidationError,
    compute_relative_humidity_pct,
    kelvin_to_celsius,
)


def _sample_weather_hourly() -> list[dict]:
    return [
        {
            "timestamp_utc": "2024-04-25T04:00:00+00:00",
            "air_temp_k": 303.15,  # 30.0 °C
            "dewpoint_k": 288.15,  # 15.0 °C
            "solar_rad_wm2": 580.0,
            "surface_pressure_hpa": 986.0,
            "wind_speed_kmh": 7.2,  # 2.0 m/s
            "wind_direction_deg": 270.0,
            "precip_mm": 0.0,
        },
        {
            "timestamp_utc": "2024-04-25T05:00:00+00:00",
            "air_temp_c": 32.0,
            "dewpoint_c": 16.0,
            "solar_rad_wm2": 710.0,
            "surface_pressure_hpa": 985.5,
            "wind_speed_mps": 2.5,
            "wind_direction_deg": 180.0,
            "precip_mm": 0.2,
        },
        # Future hour after 05:18 overpass -> must NEVER be used
        {
            "timestamp_utc": "2024-04-25T06:00:00+00:00",
            "air_temp_c": 39.0,
            "dewpoint_c": 16.0,
            "solar_rad_wm2": 900.0,
            "surface_pressure_hpa": 984.0,
            "wind_speed_mps": 4.0,
            "wind_direction_deg": 180.0,
            "precip_mm": 5.0,
        },
    ]


def test_kelvin_conversion_and_relative_humidity() -> None:
    assert math.isclose(kelvin_to_celsius(300.15), 27.0, rel_tol=1e-9)
    rh = compute_relative_humidity_pct(30.0, 15.0)
    assert 39.0 < rh < 42.0

    with pytest.raises(MeteorologicalValidationError, match="Dewpoint"):
        compute_relative_humidity_pct(20.0, 22.0)


def test_overpass_matching_excludes_future_weather() -> None:
    pipe = MeteorologicalFeaturePipeline()
    zones = [{"zone_id": "z1", "acquisition_date": "2024-04-25T05:18:00Z"}]
    df, rep = pipe.build_features_for_records(zones, _sample_weather_hourly())

    assert rep["unique_acquisition_timestamps"] == 1
    # Must match 05:00 (32.0°C), NOT 06:00 (39.0°C)
    assert df.loc[0, "met_air_temp_c"] == 32.0
    # 24h precip must sum 04:00 (0.0) + 05:00 (0.2) = 0.2, excluding 06:00 (5.0)
    assert math.isclose(float(df.loc[0, "met_precip_24h_mm"]), 0.2, rel_tol=1e-9)
    assert df.loc[0, "met_missing_indicator"] == 0.0


def test_future_only_weather_raises_leakage_error() -> None:
    pipe = MeteorologicalFeaturePipeline()
    zones = [{"zone_id": "z1", "acquisition_date": "2024-04-25T03:00:00Z"}]
    with pytest.raises(MeteorologicalLeakageError, match="refusing to use future weather"):
        pipe.build_features_for_records(zones, _sample_weather_hourly())


def test_missing_weather_indicator_without_invention() -> None:
    weather = [dict(_sample_weather_hourly()[1], solar_rad_wm2=None)]
    zones = [{"zone_id": "z1", "acquisition_date": "2024-04-25T05:18:00Z"}]

    with pytest.raises(MeteorologicalValidationError, match="allow_missing=False"):
        MeteorologicalFeaturePipeline(MeteorologicalConfig(allow_missing=False)).build_features_for_records(zones, weather)

    df, rep = MeteorologicalFeaturePipeline(MeteorologicalConfig(allow_missing=True)).build_features_for_records(zones, weather)
    assert math.isnan(float(df.loc[0, "met_solar_rad_wm2"]))
    assert df.loc[0, "met_missing_indicator"] == 1.0
    assert rep["missing_counts"]["met_solar_rad_wm2"] == 1
