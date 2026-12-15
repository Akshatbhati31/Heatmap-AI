"""Offline known-answer tests for Phase 2.6 training-dataset helpers.

All fixtures are fabricated miniature data, never genuine observations.
Genuine generation is exercised separately by the builder scripts.
"""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import numpy as np
import pytest

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
_SPEC = importlib.util.spec_from_file_location(
    "training_common", _SCRIPTS / "training_common.py"
)
assert _SPEC is not None and _SPEC.loader is not None
tc = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(tc)


def test_canonical_grid_determinism_and_cell_ids() -> None:
    bbox = (700200.0, 3180000.0, 700500.0, 3180300.0)
    g1 = tc.make_canonical_grid(bbox)
    g2 = tc.make_canonical_grid(bbox)
    assert g1 == g2
    assert g1["width"] == 3 and g1["height"] == 3
    assert g1["origin_x"] == 700200.0 and g1["origin_y_top"] == 3180300.0
    assert tc.cell_id(0, 0) == "r000c000"
    assert tc.cell_id(1, 2) == "r001c002"
    assert tc.spatial_block_id(16, 31) == "b01_02"


def test_intersection_fraction_edges() -> None:
    grid = tc.make_canonical_grid((700200.0, 3180000.0, 700500.0, 3180300.0))
    rect = (700200.0, 3180000.0, 700500.0, 3180300.0)
    assert tc.intersection_fraction(0, 0, grid, rect) == pytest.approx(1.0)
    half = (700250.0, 3180000.0, 700500.0, 3180300.0)
    assert tc.intersection_fraction(0, 0, grid, half) == pytest.approx(0.5)
    outside = (700500.0, 3180000.0, 700900.0, 3180300.0)
    assert tc.intersection_fraction(0, 0, grid, outside) == 0.0


def test_aggregate_block_means_known_answer() -> None:
    values = np.array([[1.0, 2.0, 3.0, 4.0], [5.0, 6.0, 7.0, 8.0],
                       [9.0, 10.0, 11.0, 12.0], [13.0, 14.0, 15.0, 16.0]])
    mask = np.array([[1, 1, 1, 0], [1, 0, 1, 1], [0, 0, 1, 1], [1, 1, 1, 1]], dtype=np.uint8)
    means, coverage = tc.aggregate_block_means(values, mask, factor=2)
    assert coverage.shape == (2, 2)
    assert coverage[0, 0] == pytest.approx(0.75)
    assert means[0, 0] == pytest.approx((1.0 + 2.0 + 5.0) / 3.0)
    assert means[0, 1] == pytest.approx((3.0 + 7.0 + 8.0) / 3.0)
    assert means[1, 0] == pytest.approx((13.0 + 14.0) / 2.0)
    assert coverage[1, 1] == pytest.approx(1.0)


def test_circular_aspect_mean() -> None:
    sin_m, cos_m = tc.circular_aspect_stats(np.array([359.0, 1.0]), np.array([True, True]))
    assert sin_m == pytest.approx(0.0, abs=1e-9)
    assert cos_m == pytest.approx(1.0)
    sin_none, cos_none = tc.circular_aspect_stats(np.array([-1.0, -1.0]), np.array([False, False]))
    assert sin_none is None and cos_none is None


def test_weather_assignment_nearest_and_future_rejection() -> None:
    rows = [
        {"returned_lat": 28.5, "returned_lon": 77.25, "weather_datetime_utc": "2024-05-10T05:00:00Z", "marker": "near"},
        {"returned_lat": 29.5, "returned_lon": 78.25, "weather_datetime_utc": "2024-05-10T05:00:00Z", "marker": "far"},
        {"returned_lat": 28.51, "returned_lon": 77.26, "weather_datetime_utc": "2024-05-10T06:00:00Z", "marker": "future"},
    ]
    row, dist = tc.assign_weather(28.61, 77.21, rows, "2024-05-10T05:24:00Z")
    assert row is not None and row["marker"] == "near"
    assert dist is not None and dist < 20.0
    only_future = [rows[2]]
    row2, dist2 = tc.assign_weather(28.61, 77.21, only_future, "2024-05-10T05:24:00Z")
    assert row2 is None and dist2 is None


def test_quality_threshold_and_missing_target() -> None:
    assert tc.passes_quality(0.7, 0.7) is True
    assert tc.passes_quality(0.69, 0.7) is False
    assert tc.passes_quality(None, 0.7) is False


def test_schema_forbidden_enforcement() -> None:
    registry = tc.FEATURE_REGISTRY
    tc.validate_training_schema(registry)
    assert "observed_lst_c" in tc.FORBIDDEN_PREDICTORS
    assert "observed_lst_c" not in tc.PREDICTOR_ALLOWLIST
    bad = [dict(entry) for entry in registry]
    for entry in bad:
        if entry["name"] == "observed_lst_c":
            entry["role"] = "candidate_predictor"
    with pytest.raises(ValueError, match="forbidden"):
        tc.validate_training_schema(bad)


def test_storage_roundtrip_and_duplicate_keys(tmp_path: Path) -> None:
    rows = [
        {"cell_id": "r000c000", "observation_timestamp_utc": "2024-05-10T05:24:00Z", "observed_lst_c": 41.5, "ndvi_mean": None},
        {"cell_id": "r000c001", "observation_timestamp_utc": "2024-05-10T05:24:00Z", "observed_lst_c": 40.0, "ndvi_mean": 0.3},
    ]
    cols = ["cell_id", "observation_timestamp_utc", "observed_lst_c", "ndvi_mean"]
    path = tmp_path / "mini.csv.gz"
    tc.write_dataset_csv_gz(path, rows, cols)
    back = tc.read_dataset_csv_gz(path)
    assert len(back) == 2
    assert back[0]["cell_id"] == "r000c000"
    assert back[0]["ndvi_mean"] == ""  # missing preserved as empty, not zero
    pairs = [(r["cell_id"], r["observation_timestamp_utc"]) for r in rows]
    tc.assert_unique_keys(pairs)
    with pytest.raises(ValueError, match="duplicate"):
        tc.assert_unique_keys(pairs + [pairs[0]])
