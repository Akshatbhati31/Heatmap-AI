"""Offline tests for Phase 2.5 auxiliary-feature helpers.

All fixtures are fabricated test data, never genuine observations.
Weather/static acquisition is exercised separately by the scripts.
"""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
_SPEC = importlib.util.spec_from_file_location(
    "auxiliary_common", _SCRIPTS / "auxiliary_common.py"
)
assert _SPEC is not None and _SPEC.loader is not None
ac = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(ac)


# --- UTC parsing / temporal matching ---

def test_parse_iso_utc_normalises_offsets() -> None:
    dt = ac.parse_iso_utc("2024-05-10T10:48:00+05:30")
    assert dt.hour == 5 and dt.minute == 18
    assert dt.tzinfo is not None
    z = ac.parse_iso_utc("2024-05-10T05:24:36.185832Z")
    assert z.hour == 5 and z.microsecond == 185832
    naive = ac.parse_iso_utc("2024-05-10T05:24:00")
    assert naive.hour == 5  # naive treated as UTC, documented assumption


def test_floor_hour_match_never_uses_future() -> None:
    times = [f"2024-05-10T{h:02d}:00" for h in range(24)]
    idx, diff_min = ac.floor_hour_match(times, "2024-05-10T05:18:36Z")
    assert idx == 5
    assert diff_min == pytest.approx(-18.6, abs=0.1)
    # satellite before first weather hour -> no match, never future
    idx2, diff2 = ac.floor_hour_match(times, "2024-05-09T23:31:00Z")
    assert idx2 is None and diff2 is None
    # exact hour matches itself
    idx3, diff3 = ac.floor_hour_match(times, "2024-05-10T05:00:00Z")
    assert idx3 == 5 and diff3 == 0.0


def test_antecedent_windows_preceding_only_and_null_propagates() -> None:
    times = [f"2024-05-10T{h:02d}:00" for h in range(24)] + [f"2024-05-11T{h:02d}:00" for h in range(24)]
    precip = [1.0] * 48
    precip[-1] = 999.0  # future value must never be counted
    assert ac.window_sum(precip, idx=30, hours=24) == pytest.approx(24.0)
    assert ac.window_sum(precip, idx=30, hours=72) is None  # insufficient preceding data
    with_none = [1.0] * 48
    with_none[29] = None
    assert ac.window_sum(with_none, idx=30, hours=24) is None  # null propagates
    assert ac.window_mean([2.0] * 48, idx=30, hours=24) == pytest.approx(2.0)


# --- units ---

def test_unit_conversions() -> None:
    assert ac.kmh_to_ms(36.0) == pytest.approx(10.0)
    assert ac.kmh_to_ms(None) is None
    # Magnus: dew point equals temperature -> saturated 100%
    assert ac.relative_humidity_magnus(30.0, 30.0) == pytest.approx(100.0, abs=0.5)
    rh = ac.relative_humidity_magnus(30.0, 20.0)
    assert 50.0 < rh < 60.0
    assert ac.relative_humidity_magnus(None, 20.0) is None


# --- spatial grid dedupe ---

def test_dedupe_grid_points_by_returned_coords() -> None:
    pts = [
        {"id": "centre", "requested_lat": 28.60, "requested_lon": 77.20, "returned_lat": 28.50, "returned_lon": 77.25},
        {"id": "east", "requested_lat": 28.60, "requested_lon": 77.28, "returned_lat": 28.50, "returned_lon": 77.25},
        {"id": "west", "requested_lat": 28.65, "requested_lon": 77.09, "returned_lat": 28.75, "returned_lon": 77.00},
    ]
    unique = ac.dedupe_grid_points(pts)
    assert [p["id"] for p in unique] == ["centre", "west"]


def test_haversine_km() -> None:
    d = ac.haversine_km(28.60, 77.20, 28.50, 77.25)
    assert 10.0 < d < 14.0
    assert ac.haversine_km(28.5, 77.25, 28.5, 77.25) == 0.0


# --- weather request construction ---

def test_build_weather_params_explicit_era5_utc() -> None:
    params = ac.build_weather_params(28.6, 77.2, "2024-05-07", "2024-05-10")
    assert params["models"] == "era5"
    assert params["timezone"] == "UTC"
    assert params["hourly"] and "temperature_2m" in params["hourly"]
    assert params["start_date"] == "2024-05-07" and params["end_date"] == "2024-05-10"


# --- landcover classes ---

def test_worldcover_class_validation() -> None:
    assert ac.validate_class_codes({10, 50, 80}) == {10, 50, 80}
    with pytest.raises(ValueError):
        ac.validate_class_codes({999})
    assert ac.WORLDCOVER_CLASSES[80] == "permanent_water"
    assert ac.WORLDCOVER_CLASSES[50] == "built_up"


# --- feature registry ---

def _entry(name: str, role: str) -> dict:
    return {
        "name": name, "description": "d", "source_dataset": "x", "units": "degC",
        "role": role, "temporal": "hourly", "spatial_resolution": "0.25deg",
    }


def test_registry_validation() -> None:
    ac.validate_registry([_entry("temperature_2m", "candidate_predictor"), _entry("lst_c", "target")])
    with pytest.raises(ValueError):
        ac.validate_registry([_entry("dup", "candidate_predictor"), _entry("dup", "candidate_predictor")])
    with pytest.raises(ValueError):
        ac.validate_registry([_entry("x", "made_up_role")])
    bad = _entry("no_units", "candidate_predictor")
    bad["units"] = ""
    with pytest.raises(ValueError):
        ac.validate_registry([bad])


# --- temporal features ---

def test_temporal_features_cyclic() -> None:
    tf = ac.temporal_features("2024-05-10T05:24:00Z")
    assert tf["year"] == 2024 and tf["month"] == 5 and tf["hour_utc"] == 5
    assert tf["day_of_year"] == 131  # 2024 leap year, May 10
    assert tf["sin_doy"] == pytest.approx(math.sin(2 * math.pi * 131 / 366), abs=1e-9)
    assert tf["season"] == "MAM"


# --- config validation ---

def test_aux_config_validation() -> None:
    cfg = {
        "dataset_id": "delhi-auxiliary-v1",
        "weather": {"provider": "open-meteo-archive", "models": "era5", "timezone": "UTC"},
        "resources": {"timeout_seconds": 30, "retries": 3},
    }
    ac.validate_aux_config(cfg)
    bad = {"dataset_id": "x", "weather": {"models": "auto"}, "resources": {}}
    with pytest.raises(ValueError):
        ac.validate_aux_config(bad)
