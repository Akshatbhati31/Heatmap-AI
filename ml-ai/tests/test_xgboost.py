from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from app.services.dataset_splitting import DatasetSplitError, SplitConfig
from app.services.feature_engineering import FeatureEngineeringConfig
from app.services.ml_serialization import load_model_artifact
from app.services.ml_training import (
    XGBoostConfig,
    build_comparison_table,
    run_classification_experiment,
    run_regression_experiment,
)
from tests.test_ml_baselines import _generated_fixture_records


def test_xgboost_regression_and_fair_comparison(tmp_path: Path) -> None:
    records = _generated_fixture_records(is_synthetic=False)
    xcfg = XGBoostConfig(
        n_estimators=40,
        max_depth=4,
        learning_rate=0.1,
        subsample=0.8,
        colsample_bytree=0.8,
        random_state=42,
    )
    suite = run_regression_experiment(
        records,
        split_config=SplitConfig(strategy="spatial_block", test_fraction=0.25, random_seed=42),
        fe_config=FeatureEngineeringConfig(task="lst_regression", scale_features=True),
        real_training_only=True,
        random_seed=42,
        rf_n_estimators=40,
        xgb_config=xcfg,
        artifact_dir=tmp_path,
    )

    assert set(suite.models.keys()) == {
        "mean_regressor",
        "linear_regression",
        "random_forest_regressor",
        "xgboost_regressor",
    }
    table = build_comparison_table(suite)
    assert len(table) == 4
    for row in table:
        assert {"mae", "rmse", "r2", "train_time_ms", "inference_time_ms"} <= set(row.keys())
        assert row["train_time_ms"] >= 0.0
        assert row["inference_time_ms"] >= 0.0

    xgb_res = suite.models["xgboost_regressor"]
    assert xgb_res.baseline_comparison["rmse_improvement"] > 0
    assert "land_surface_temp_c" not in suite.prepared_data.train.feature_names

    # Serialization and reload parity
    bundle = load_model_artifact(xgb_res.artifact_path)
    np.testing.assert_allclose(
        bundle["model"].predict(suite.prepared_data.test.X),
        xgb_res.model.predict(suite.prepared_data.test.X),
    )
    meta = json.loads(xgb_res.meta_path.read_text(encoding="utf-8"))
    assert meta["hyperparameters"]["learning_rate"] == 0.1
    assert meta["is_synthetic_experiment"] is False


def test_xgboost_classification_experimental_and_provenance(tmp_path: Path) -> None:
    records = _generated_fixture_records(is_synthetic=False)

    with pytest.raises(DatasetSplitError, match="label_provenance"):
        run_classification_experiment(
            records,
            label_provenance=None,  # type: ignore[arg-type]
        )

    suite = run_classification_experiment(
        records,
        label_provenance="rule_based_proxy",
        split_config=SplitConfig(strategy="temporal_holdout", cutoff_date="2025-01-01T00:00:00+00:00"),
        fe_config=FeatureEngineeringConfig(task="heat_classification", allow_lst_in_classification=True),
        real_training_only=True,
        xgb_config=XGBoostConfig(n_estimators=30, max_depth=3, random_state=42),
        artifact_dir=tmp_path,
    )

    assert "xgboost_classifier" in suite.models
    xgb_cls = suite.models["xgboost_classifier"]
    assert xgb_cls.metadata["is_experimental"] is True
    assert xgb_cls.metadata["label_provenance"] == "rule_based_proxy"
    assert "imitates the scoring rules" in xgb_cls.metadata["label_provenance_note"]
    assert "macro_f1" in xgb_cls.metrics

    bundle = load_model_artifact(xgb_cls.artifact_path)
    np.testing.assert_array_equal(
        bundle["model"].predict(suite.prepared_data.test.X),
        xgb_cls.model.predict(suite.prepared_data.test.X),
    )


def test_xgboost_deterministic_and_leakage_protection() -> None:
    synthetic_records = _generated_fixture_records(is_synthetic=True)
    with pytest.raises(DatasetSplitError, match="Synthetic records are disallowed"):
        run_regression_experiment(synthetic_records, real_training_only=True)

    records = _generated_fixture_records(is_synthetic=False)
    xcfg = XGBoostConfig(n_estimators=30, max_depth=4, random_state=123)
    s1 = run_regression_experiment(records, real_training_only=True, random_seed=123, xgb_config=xcfg)
    s2 = run_regression_experiment(records, real_training_only=True, random_seed=123, xgb_config=xcfg)

    assert s1.models["xgboost_regressor"].metrics == s2.models["xgboost_regressor"].metrics
    np.testing.assert_allclose(
        s1.models["xgboost_regressor"].model.predict(s1.prepared_data.test.X),
        s2.models["xgboost_regressor"].model.predict(s2.prepared_data.test.X),
    )
