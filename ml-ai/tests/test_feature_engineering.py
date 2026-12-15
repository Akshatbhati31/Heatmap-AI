from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from app.services.feature_engineering import (
    FORBIDDEN_LEAKAGE_COLS,
    IDENTIFIER_AND_PROVENANCE_COLS,
    RAW_COORDINATE_COLS,
    FeatureEngineeringConfig,
    FeatureLeakageError,
    FeatureValidationError,
    UrbanHeatFeaturePipeline,
)

DEMO_ZONES_PATH = (
    Path(__file__).resolve().parents[2] / "geospatial" / "app" / "data" / "demo_zones.json"
)


def _load_demo_records() -> list[dict]:
    raw = json.loads(DEMO_ZONES_PATH.read_text(encoding="utf-8"))
    records = []
    for z in raw["zones"]:
        rec = dict(z)
        rec.update(
            {
                "city": "Demo City",
                "data_source": "Synthetic demo dataset",
                "data_quality": "synthetic_demo",
                "acquisition_date": None,
                "is_synthetic": True,
                "priority_score": 88 if z["zone_id"] == "zone_001" else 50,
                "priority_level": "critical" if z["zone_id"] == "zone_001" else "moderate",
                "centroid_lat": 28.6139,
                "centroid_lon": 77.2090,
            }
        )
        records.append(rec)
    return records


def _live_record() -> dict:
    return {
        "zone_id": "live_001",
        "name": "Observed Zone 01",
        "city": "Jaipur",
        "land_surface_temp_c": 41.2,
        "ndvi": 0.14,
        "ndbi": 0.41,
        "vegetation_pct": 18.0,
        "built_up_pct": 72.0,
        "data_source": "Landsat C2 L2 (Planetary Computer)",
        "data_quality": "observed_clear",
        "acquisition_date": "2026-05-14T05:12:00+00:00",
        "is_synthetic": False,
        "geometry": {
            "type": "Polygon",
            "coordinates": [
                [
                    [75.78, 26.90],
                    [75.80, 26.90],
                    [75.80, 26.92],
                    [75.78, 26.92],
                    [75.78, 26.90],
                ]
            ],
        },
        "weather": {
            "air_temp_c": 38.5,
            "relative_humidity_pct": 24.0,
            "wind_speed_mps": 3.4,
        },
    }


def test_valid_demo_records_regression_and_classification() -> None:
    records = _load_demo_records()

    reg_pipe = UrbanHeatFeaturePipeline(
        FeatureEngineeringConfig(task="lst_regression")
    )
    reg_ds = reg_pipe.fit_transform(records, require_target=True)
    assert len(reg_ds.X) == 6
    assert reg_ds.y is not None and reg_ds.y.name == "land_surface_temp_c"
    assert "land_surface_temp_c" not in reg_ds.X.columns
    assert set(reg_ds.X.columns) == {
        "ndvi",
        "ndbi",
        "vegetation_pct",
        "built_up_pct",
        "vegetation_deficit_pct",
        "other_cover_pct",
        "built_to_veg_ratio",
        "ndbi_ndvi_diff",
    }

    cls_pipe = UrbanHeatFeaturePipeline(
        FeatureEngineeringConfig(task="heat_classification")
    )
    cls_ds = cls_pipe.fit_transform(records, require_target=True)
    assert "land_surface_temp_c" in cls_ds.X.columns
    assert cls_ds.y is not None and cls_ds.y.name == "priority_level"
    assert cls_ds.is_synthetic_only is True


def test_missing_values_explicit_handling() -> None:
    records = _load_demo_records()
    broken = [dict(r) for r in records]
    broken[2]["ndvi"] = None

    with pytest.raises(FeatureValidationError, match="missing required metric 'ndvi'"):
        UrbanHeatFeaturePipeline(
            FeatureEngineeringConfig(task="lst_regression", missing_policy="raise")
        ).fit_transform(broken)

    train = records[:4]
    test = [broken[2]]
    pipe = UrbanHeatFeaturePipeline(
        FeatureEngineeringConfig(
            task="lst_regression", missing_policy="impute_with_indicator"
        )
    )
    pipe.fit(train)
    ds_test = pipe.transform(test)
    expected_median = float(pd.Series([r["ndvi"] for r in train]).median())
    assert ds_test.X.loc[0, "ndvi_is_missing"] == 1.0
    assert math.isclose(float(ds_test.X.loc[0, "ndvi"]), expected_median, rel_tol=1e-9)


@pytest.mark.parametrize(
    ("field", "bad_value"),
    [
        ("ndvi", 1.25),
        ("ndvi", -1.5),
        ("ndvi", float("nan")),
        ("ndbi", float("inf")),
        ("vegetation_pct", -2.0),
        ("built_up_pct", 105.0),
        ("land_surface_temp_c", 95.0),
    ],
)
def test_invalid_bounds_raise(field: str, bad_value: float) -> None:
    records = _load_demo_records()
    records[0][field] = bad_value
    task = "heat_classification" if field == "land_surface_temp_c" else "lst_regression"
    pipe = UrbanHeatFeaturePipeline(FeatureEngineeringConfig(task=task))
    with pytest.raises(FeatureValidationError):
        pipe.fit_transform(records)


def test_land_cover_sum_above_100_raises() -> None:
    records = _load_demo_records()
    records[0]["vegetation_pct"] = 60.0
    records[0]["built_up_pct"] = 50.0
    pipe = UrbanHeatFeaturePipeline(FeatureEngineeringConfig(task="lst_regression"))
    with pytest.raises(FeatureValidationError, match="exceeds 100%"):
        pipe.fit_transform(records)


def test_leakage_prevention_and_split_isolation() -> None:
    records = _load_demo_records()
    pipe = UrbanHeatFeaturePipeline(
        FeatureEngineeringConfig(task="lst_regression", scale_features=True)
    )

    with pytest.raises(RuntimeError, match="must be fit"):
        pipe.transform(records)

    train = records[:4]
    test = records[4:]
    pipe.fit(train)
    ds_test = pipe.transform(test)

    cols = set(ds_test.X.columns)
    assert "land_surface_temp_c" not in cols
    assert not (cols & FORBIDDEN_LEAKAGE_COLS)
    assert not (cols & set(IDENTIFIER_AND_PROVENANCE_COLS))
    assert not (cols & RAW_COORDINATE_COLS)

    # Verify scaling used train mean/std, not test mean/std
    train_ndvi = np.array([r["ndvi"] for r in train], dtype=float)
    expected_z = (test[0]["ndvi"] - train_ndvi.mean()) / train_ndvi.std(ddof=0)
    assert math.isclose(float(ds_test.X.loc[0, "ndvi"]), float(expected_z), rel_tol=1e-9)


def test_synthetic_provenance_and_weather_guard() -> None:
    demo = _load_demo_records()
    ds = UrbanHeatFeaturePipeline().fit_transform(demo)
    assert ds.metadata["is_synthetic"].all()
    assert ds.metadata["acquisition_date"].isna().all()
    assert ds.is_synthetic_only is True

    with pytest.raises(FeatureLeakageError, match="weather features cannot be enabled"):
        UrbanHeatFeaturePipeline(
            FeatureEngineeringConfig(include_weather=True)
        ).fit_transform(demo)

    live_ds = UrbanHeatFeaturePipeline(
        FeatureEngineeringConfig(
            task="lst_regression",
            include_temporal=True,
            include_spatial=True,
            include_weather=True,
        )
    ).fit_transform([_live_record()])
    assert live_ds.is_synthetic_only is False
    assert "air_temp_c" in live_ds.X.columns
    assert "month_sin" in live_ds.X.columns
    assert "season_spring" in live_ds.X.columns
    assert live_ds.X.loc[0, "season_spring"] == 1.0
    assert live_ds.X.loc[0, "zone_area_km2"] > 0.0


def test_deterministic_outputs() -> None:
    records = _load_demo_records()
    cfg = FeatureEngineeringConfig(task="lst_regression", scale_features=True)
    ds1 = UrbanHeatFeaturePipeline(cfg).fit_transform(records, require_target=True)
    ds2 = UrbanHeatFeaturePipeline(cfg).fit_transform(records, require_target=True)

    pd.testing.assert_frame_equal(ds1.X, ds2.X)
    pd.testing.assert_series_equal(ds1.y, ds2.y)
    pd.testing.assert_frame_equal(ds1.metadata, ds2.metadata)
