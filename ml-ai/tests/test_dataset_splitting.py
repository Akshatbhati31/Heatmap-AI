from __future__ import annotations

import pytest

from app.services.dataset_splitting import (
    DatasetSplitError,
    SplitConfig,
    leave_one_city_out_folds,
    split_and_preprocess,
    split_dataset,
)
from app.services.feature_engineering import FeatureEngineeringConfig


def _multi_city_records() -> list[dict]:
    return [
        {
            "zone_id": "del_1",
            "name": "Delhi Z1",
            "city": "Delhi",
            "acquisition_date": "2026-03-10T05:00:00+00:00",
            "land_surface_temp_c": 36.0,
            "ndvi": 0.22,
            "ndbi": 0.31,
            "vegetation_pct": 25.0,
            "built_up_pct": 60.0,
            "priority_level": "moderate",
            "is_synthetic": False,
        },
        {
            "zone_id": "del_2",
            "name": "Delhi Z2",
            "city": "Delhi",
            "acquisition_date": "2026-05-15T05:00:00+00:00",
            "land_surface_temp_c": 42.5,
            "ndvi": 0.10,
            "ndbi": 0.52,
            "vegetation_pct": 12.0,
            "built_up_pct": 80.0,
            "priority_level": "critical",
            "is_synthetic": False,
        },
        {
            "zone_id": "jai_1",
            "name": "Jaipur Z1",
            "city": "Jaipur",
            "acquisition_date": "2026-03-12T05:00:00+00:00",
            "land_surface_temp_c": 37.2,
            "ndvi": 0.19,
            "ndbi": 0.35,
            "vegetation_pct": 20.0,
            "built_up_pct": 65.0,
            "priority_level": "high",
            "is_synthetic": False,
        },
        {
            "zone_id": "jai_2",
            "name": "Jaipur Z2",
            "city": "Jaipur",
            "acquisition_date": "2026-05-20T05:00:00+00:00",
            "land_surface_temp_c": 43.1,
            "ndvi": 0.08,
            "ndbi": 0.55,
            "vegetation_pct": 9.0,
            "built_up_pct": 82.0,
            "priority_level": "critical",
            "is_synthetic": False,
        },
        {
            "zone_id": "pun_1",
            "name": "Pune Z1",
            "city": "Pune",
            "acquisition_date": "2026-03-14T05:00:00+00:00",
            "land_surface_temp_c": 33.4,
            "ndvi": 0.41,
            "ndbi": 0.12,
            "vegetation_pct": 45.0,
            "built_up_pct": 38.0,
            "priority_level": "low",
            "is_synthetic": False,
        },
        {
            "zone_id": "pun_2",
            "name": "Pune Z2",
            "city": "Pune",
            "acquisition_date": "2026-05-22T05:00:00+00:00",
            "land_surface_temp_c": 35.8,
            "ndvi": 0.35,
            "ndbi": 0.18,
            "vegetation_pct": 38.0,
            "built_up_pct": 44.0,
            "priority_level": "moderate",
            "is_synthetic": False,
        },
    ]


def test_grouped_spatial_and_loco_no_overlapping_groups() -> None:
    records = _multi_city_records()
    res = split_dataset(
        records,
        SplitConfig(strategy="grouped_spatial", target_col="land_surface_temp_c"),
    )
    train_cities = set(res.train_summary.geographic_groups)
    test_cities = set(res.test_summary.geographic_groups)
    assert train_cities and test_cities
    assert not (train_cities & test_cities)
    assert res.train_summary.target_distribution["type"] == "continuous"

    folds = leave_one_city_out_folds(records, target_col="priority_level")
    assert len(folds) == 3
    for fold in folds:
        assert not (
            set(fold.train_summary.geographic_groups)
            & set(fold.test_summary.geographic_groups)
        )
        assert fold.test_summary.target_distribution["type"] == "categorical"


def test_temporal_and_spatial_temporal_no_leakage() -> None:
    records = _multi_city_records()
    t_res = split_dataset(
        records,
        SplitConfig(
            strategy="temporal_holdout",
            cutoff_date="2026-05-01T00:00:00+00:00",
            target_col="land_surface_temp_c",
        ),
    )
    assert t_res.train_summary.date_range[1] < t_res.test_summary.date_range[0]

    st_res = split_dataset(
        records,
        SplitConfig(
            strategy="spatial_temporal_holdout",
            cutoff_date="2026-05-01T00:00:00+00:00",
            holdout_cities=("Pune",),
        ),
    )
    assert not (
        set(st_res.train_summary.geographic_groups)
        & set(st_res.test_summary.geographic_groups)
    )
    assert st_res.train_summary.date_range[1] < st_res.test_summary.date_range[0]


def test_deterministic_splits() -> None:
    records = _multi_city_records()
    cfg = SplitConfig(strategy="grouped_spatial", random_seed=123)
    r1 = split_dataset(records, cfg)
    r2 = split_dataset(records, cfg)
    assert [r["zone_id"] for r in r1.train_records] == [r["zone_id"] for r in r2.train_records]
    assert [r["zone_id"] for r in r1.test_records] == [r["zone_id"] for r in r2.test_records]
    assert r1.train_summary == r2.train_summary
    assert r1.test_summary == r2.test_summary


def test_missing_group_or_date_never_falls_back_to_random() -> None:
    records = _multi_city_records()
    no_city = [dict(r) for r in records]
    no_city[0]["city"] = ""
    with pytest.raises(DatasetSplitError, match="refusing to fall back to random"):
        split_dataset(no_city, SplitConfig(strategy="grouped_spatial"))

    no_date = [dict(r) for r in records]
    no_date[1]["acquisition_date"] = None
    with pytest.raises(DatasetSplitError, match="acquisition_date"):
        split_dataset(no_date, SplitConfig(strategy="temporal_holdout"))


def test_insufficient_dataset_raises() -> None:
    records = _multi_city_records()
    with pytest.raises(DatasetSplitError, match="At least 2 records"):
        split_dataset(records[:1], SplitConfig(strategy="random_dev"))

    single_city = [dict(r, city="Delhi") for r in records[:3]]
    with pytest.raises(DatasetSplitError, match="at least 2 distinct"):
        split_dataset(single_city, SplitConfig(strategy="grouped_spatial"))


def test_synthetic_provenance_and_preprocess_isolation() -> None:
    records = _multi_city_records()
    records[0]["is_synthetic"] = True

    res = split_dataset(
        records,
        SplitConfig(strategy="grouped_spatial", holdout_cities=(), allow_synthetic=True),
    )
    total_syn = res.train_summary.synthetic_count + res.test_summary.synthetic_count
    total_real = res.train_summary.real_count + res.test_summary.real_count
    assert total_syn == 1
    assert total_real == 5

    with pytest.raises(DatasetSplitError, match="Synthetic records are disallowed"):
        split_dataset(
            records,
            SplitConfig(strategy="grouped_spatial", allow_synthetic=False),
        )

    split_res, train_ds, test_ds = split_and_preprocess(
        _multi_city_records(),
        SplitConfig(strategy="grouped_spatial"),
        FeatureEngineeringConfig(task="lst_regression", scale_features=True),
        require_target=True,
    )
    assert len(train_ds.X) == len(split_res.train_records)
    assert len(test_ds.X) == len(split_res.test_records)
    assert "land_surface_temp_c" not in train_ds.X.columns
    assert "land_surface_temp_c" not in test_ds.X.columns
