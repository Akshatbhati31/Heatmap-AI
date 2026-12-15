from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from app.services.dataset_splitting import DatasetSplitError, SplitConfig
from app.services.feature_engineering import FeatureEngineeringConfig
from app.services.ml_serialization import load_model_artifact
from app.services.ml_tuning import (
    build_leakage_safe_cv_folds,
    tune_classification_models,
    tune_regression_models,
)
from tests.test_ml_baselines import _generated_fixture_records


def test_regression_tuning_execution_comparison_and_serialization(tmp_path: Path) -> None:
    records = _generated_fixture_records(is_synthetic=False)
    suite = tune_regression_models(
        records,
        split_config=SplitConfig(strategy="spatial_block", test_fraction=0.25, random_seed=42),
        fe_config=FeatureEngineeringConfig(task="lst_regression", scale_features=True),
        cv_strategy="spatial_group",
        n_splits=3,
        n_iter=3,
        real_training_only=True,
        random_seed=42,
        artifact_dir=tmp_path,
    )

    assert set(suite.tuned_models.keys()) == {
        "random_forest_regressor_tuned",
        "xgboost_regressor_tuned",
    }
    assert suite.cv_strategy == "spatial_group"
    assert suite.is_synthetic_experiment is False

    for name, res in suite.tuned_models.items():
        assert res.best_params
        assert len(res.cv_results_summary) <= 5
        assert set(res.test_metrics.keys()) == {"mae", "rmse", "r2"}
        assert set(res.untuned_test_metrics.keys()) == {"mae", "rmse", "r2"}
        assert res.artifact_path is not None and res.artifact_path.exists()
        assert res.meta_path is not None and res.meta_path.exists()

        meta = json.loads(res.meta_path.read_text(encoding="utf-8"))
        assert meta["best_params"] == res.best_params
        assert meta["cv_strategy"] == "spatial_group"
        assert meta["validation_strategy"] == "spatial_block"
        assert meta["random_seed"] == 42
        assert "untuned_test_metrics" in meta

        # Reload parity
        bundle = load_model_artifact(res.artifact_path)
        unscaled = bundle["pipeline"].transform(
            # Smoke-check on a subset using pipeline + tuned estimator
            [r for r in records if r["spatial_block_id"] == "block_d"]
        )
        np.testing.assert_allclose(
            bundle["model"].predict(unscaled.X),
            res.estimator.predict(unscaled.X),
        )


def test_classification_tuning_and_provenance_enforcement(tmp_path: Path) -> None:
    records = _generated_fixture_records(is_synthetic=False)

    with pytest.raises(DatasetSplitError, match="label_provenance"):
        tune_classification_models(
            records,
            label_provenance=None,  # type: ignore[arg-type]
        )

    suite = tune_classification_models(
        records,
        label_provenance="rule_based_proxy",
        split_config=SplitConfig(strategy="temporal_holdout", cutoff_date="2025-01-01T00:00:00+00:00"),
        fe_config=FeatureEngineeringConfig(task="heat_classification", allow_lst_in_classification=True),
        cv_strategy="spatial_group",
        n_splits=3,
        n_iter=3,
        real_training_only=True,
        random_seed=42,
        artifact_dir=tmp_path,
    )

    assert set(suite.tuned_models.keys()) == {
        "random_forest_classifier_tuned",
        "xgboost_classifier_tuned",
    }
    assert suite.label_provenance == "rule_based_proxy"
    for res in suite.tuned_models.values():
        assert res.metadata["is_experimental"] is True
        assert res.metadata["label_provenance"] == "rule_based_proxy"
        assert "macro_f1" in res.test_metrics
        assert "confusion_matrix" in res.test_metrics


def test_tuning_reproducibility() -> None:
    records = _generated_fixture_records(is_synthetic=False)
    s1 = tune_regression_models(records, cv_strategy="spatial_group", n_splits=3, n_iter=3, random_seed=77)
    s2 = tune_regression_models(records, cv_strategy="spatial_group", n_splits=3, n_iter=3, random_seed=77)

    for key in s1.tuned_models:
        assert s1.tuned_models[key].best_params == s2.tuned_models[key].best_params
        assert s1.tuned_models[key].best_cv_score == s2.tuned_models[key].best_cv_score
        assert s1.tuned_models[key].test_metrics == s2.tuned_models[key].test_metrics


def test_cv_folds_leakage_prevention_and_insufficient_data_rejection() -> None:
    records = _generated_fixture_records(is_synthetic=False)

    # Spatial CV: zero block overlap per fold
    spatial_folds = build_leakage_safe_cv_folds(
        records, cv_strategy="spatial_group", n_splits=3, group_col="spatial_block_id"
    )
    for tr_idx, va_idx in spatial_folds:
        tr_blocks = {records[i]["spatial_block_id"] for i in tr_idx}
        va_blocks = {records[i]["spatial_block_id"] for i in va_idx}
        assert not (tr_blocks & va_blocks)

    # Temporal expanding CV: strictly past < future per fold
    temporal_folds = build_leakage_safe_cv_folds(
        records, cv_strategy="temporal_expanding", n_splits=2, date_col="acquisition_date"
    )
    for tr_idx, va_idx in temporal_folds:
        max_tr_date = max(records[i]["acquisition_date"] for i in tr_idx)
        min_va_date = min(records[i]["acquisition_date"] for i in va_idx)
        assert max_tr_date < min_va_date

    # Insufficient groups / timestamps must raise, never fall back to random CV
    two_blocks = [r for r in records if r["spatial_block_id"] in {"block_a", "block_b"}]
    with pytest.raises(DatasetSplitError, match="at least 3 distinct"):
        build_leakage_safe_cv_folds(two_blocks, cv_strategy="spatial_group", n_splits=3)

    with pytest.raises(DatasetSplitError, match="at least 4 distinct timestamps"):
        build_leakage_safe_cv_folds(records, cv_strategy="temporal_expanding", n_splits=3)
