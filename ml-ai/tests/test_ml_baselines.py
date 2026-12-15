from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from app.services.dataset_splitting import DatasetSplitError, SplitConfig
from app.services.feature_engineering import FeatureEngineeringConfig
from app.services.ml_serialization import load_model_artifact
from app.services.ml_training import (
    run_classification_experiment,
    run_regression_experiment,
)


def _generated_fixture_records(*, is_synthetic: bool = False) -> list[dict]:
    """Small deterministic multi-block, multi-date fixture for ML pipeline tests."""
    rng = np.random.default_rng(7)
    blocks = ["block_a", "block_b", "block_c", "block_d"]
    dates = [
        "2023-05-01T05:00:00+00:00",
        "2024-05-01T05:00:00+00:00",
        "2025-05-01T05:00:00+00:00",
    ]
    rows: list[dict] = []
    for b_idx, block in enumerate(blocks):
        for z_i in range(3):
            zone_id = f"{block}_z{z_i}"
            base_veg = 12.0 + b_idx * 15.0 + z_i * 6.0
            base_built = min(85.0, max(10.0, 92.0 - base_veg - 8.0))
            ndvi = round(min(0.85, max(0.05, base_veg / 100.0)), 3)
            ndbi = round(min(0.85, max(-0.2, (base_built - 20.0) / 100.0)), 3)
            for d_idx, dt in enumerate(dates):
                noise = float(rng.normal(0.0, 0.2))
                lst = round(32.0 + 0.11 * base_built - 0.06 * base_veg + 0.4 * d_idx + noise, 2)
                rows.append(
                    {
                        "zone_id": zone_id,
                        "name": f"Zone {zone_id}",
                        "spatial_block_id": block,
                        "city": "FixtureCity",
                        "acquisition_date": dt,
                        "land_surface_temp_c": lst,
                        "ndvi": ndvi,
                        "ndbi": ndbi,
                        "vegetation_pct": round(base_veg, 1),
                        "built_up_pct": round(base_built, 1),
                        "is_synthetic": is_synthetic,
                        "data_source": "Fixture",
                        "data_quality": "test_fixture",
                        "priority_level": (
                            "critical" if lst >= 40.0 else "high" if lst >= 37.5 else "moderate" if lst >= 35.0 else "low"
                        ),
                    }
                )
    return rows


def test_regression_models_train_evaluate_and_serialize(tmp_path: Path) -> None:
    records = _generated_fixture_records(is_synthetic=False)
    res = run_regression_experiment(
        records,
        split_config=SplitConfig(strategy="spatial_block", test_fraction=0.25, random_seed=42),
        fe_config=FeatureEngineeringConfig(task="lst_regression", scale_features=True),
        real_training_only=True,
        random_seed=42,
        rf_n_estimators=25,
        artifact_dir=tmp_path,
    )

    assert {
        "mean_regressor",
        "linear_regression",
        "random_forest_regressor",
    } <= set(res.models.keys())
    assert "land_surface_temp_c" not in res.prepared_data.train.feature_names
    assert res.prepared_data.is_synthetic_experiment is False

    for name, item in res.models.items():
        assert set(item.metrics.keys()) == {"mae", "rmse", "r2"}
        assert item.artifact_path is not None and item.artifact_path.exists()
        assert item.meta_path is not None and item.meta_path.exists()
        meta = json.loads(item.meta_path.read_text(encoding="utf-8"))
        assert meta["is_synthetic_experiment"] is False
        assert meta["split_strategy"] == "spatial_block"

    # LinearRegression and RF should beat MeanRegressor on this structured fixture
    assert res.models["linear_regression"].baseline_comparison["rmse_improvement"] > 0
    assert res.models["random_forest_regressor"].baseline_comparison["rmse_improvement"] > 0

    # Serialization round-trip parity
    bundle = load_model_artifact(res.models["random_forest_regressor"].artifact_path)
    reloaded_preds = bundle["model"].predict(res.prepared_data.test.X)
    direct_preds = res.models["random_forest_regressor"].model.predict(res.prepared_data.test.X)
    np.testing.assert_allclose(reloaded_preds, direct_preds)


def test_classification_models_and_label_provenance(tmp_path: Path) -> None:
    records = _generated_fixture_records(is_synthetic=False)

    # Missing label_provenance must fail
    with pytest.raises(DatasetSplitError, match="label_provenance"):
        run_classification_experiment(
            records,
            label_provenance=None,  # type: ignore[arg-type]
        )

    # Rule-based proxy labels must be explicitly flagged in metadata
    proxy_res = run_classification_experiment(
        records,
        label_provenance="rule_based_proxy",
        split_config=SplitConfig(strategy="temporal_holdout", cutoff_date="2025-01-01T00:00:00+00:00"),
        fe_config=FeatureEngineeringConfig(task="heat_classification", allow_lst_in_classification=True),
        real_training_only=True,
        rf_n_estimators=25,
        artifact_dir=tmp_path,
    )
    rf_cls = proxy_res.models["random_forest_classifier"]
    assert set(rf_cls.metrics.keys()) == {
        "accuracy",
        "macro_f1",
        "macro_precision",
        "macro_recall",
        "labels",
        "confusion_matrix",
    }
    assert rf_cls.metadata["label_provenance"] == "rule_based_proxy"
    assert "imitates the scoring rules" in rf_cls.metadata["label_provenance_note"]
    assert (
        proxy_res.prepared_data.split_result.train_summary.date_range[1]
        < proxy_res.prepared_data.split_result.test_summary.date_range[0]
    )

    # Independent observed labels
    obs_res = run_classification_experiment(
        records,
        label_provenance="independent_observed",
        split_config=SplitConfig(strategy="spatial_block", random_seed=42),
        real_training_only=True,
        rf_n_estimators=25,
    )
    assert obs_res.models["random_forest_classifier"].metadata["label_provenance"] == "independent_observed"


def test_leakage_guards_and_deterministic_outputs() -> None:
    synthetic_records = _generated_fixture_records(is_synthetic=True)

    # Real-training mode rejects synthetic records
    with pytest.raises(DatasetSplitError, match="Synthetic records are disallowed"):
        run_regression_experiment(synthetic_records, real_training_only=True)

    # Explicit synthetic experiment flags metadata clearly and is deterministic
    r1 = run_regression_experiment(
        synthetic_records,
        real_training_only=False,
        random_seed=99,
        rf_n_estimators=20,
    )
    r2 = run_regression_experiment(
        synthetic_records,
        real_training_only=False,
        random_seed=99,
        rf_n_estimators=20,
    )
    assert r1.prepared_data.is_synthetic_experiment is True
    assert r1.models["random_forest_regressor"].metrics == r2.models["random_forest_regressor"].metrics
    np.testing.assert_allclose(
        r1.models["random_forest_regressor"].model.predict(r1.prepared_data.test.X),
        r2.models["random_forest_regressor"].model.predict(r2.prepared_data.test.X),
    )
