from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.services.dataset_splitting import SplitConfig
from app.services.feature_engineering import FeatureEngineeringConfig
from app.services.ml_explainability import (
    UnsupportedExplainabilityModelError,
    explain_with_shap,
)
from app.services.ml_training import (
    XGBoostConfig,
    run_classification_experiment,
    run_regression_experiment,
)
from app.services.ml_tuning import tune_regression_models
from tests.test_ml_baselines import _generated_fixture_records


def test_shap_rf_and_xgboost_regression_and_artifacts(tmp_path: Path) -> None:
    records = _generated_fixture_records(is_synthetic=False)
    suite = run_regression_experiment(
        records,
        split_config=SplitConfig(strategy="spatial_block", test_fraction=0.25, random_seed=42),
        fe_config=FeatureEngineeringConfig(task="lst_regression", scale_features=True),
        real_training_only=True,
        random_seed=42,
        rf_n_estimators=25,
        xgb_config=XGBoostConfig(n_estimators=25, max_depth=4, random_state=42),
    )
    X_test = suite.prepared_data.test.X
    zone_ids = suite.prepared_data.test.metadata["zone_id"].tolist()

    for model_name in ("random_forest_regressor", "xgboost_regressor"):
        out_dir = tmp_path / model_name
        rep = explain_with_shap(
            suite.models[model_name].model,
            X_test,
            model_name=model_name,
            task="lst_regression",
            zone_ids=zone_ids,
            is_synthetic_experiment=False,
            output_dir=out_dir,
        )
        assert rep.feature_names == list(X_test.columns)
        assert len(rep.global_importance) == len(X_test.columns)
        assert [g["rank"] for g in rep.global_importance] == list(range(1, len(X_test.columns) + 1))
        assert len(rep.per_prediction) == len(X_test)
        assert any("not physical causality" in w for w in rep.scientific_warnings)
        assert any("Correlated" in w for w in rep.scientific_warnings)

        expected = {
            "shap_explanations.json",
            "shap_feature_importance.svg",
            "shap_summary_plot.svg",
            "shap_individual_explanation.svg",
        }
        assert expected <= {p.name for p in out_dir.iterdir()}
        parsed = json.loads((out_dir / "shap_explanations.json").read_text(encoding="utf-8"))
        assert parsed["model_name"] == model_name
        assert parsed["global_importance"][0]["unit"]


def test_shap_tuned_pipeline_unwrapping_preserves_feature_names() -> None:
    records = _generated_fixture_records(is_synthetic=False)
    tuned = tune_regression_models(
        records,
        split_config=SplitConfig(strategy="spatial_block", test_fraction=0.25, random_seed=42),
        cv_strategy="spatial_group",
        n_splits=3,
        n_iter=2,
        random_seed=42,
    )
    res = tuned.tuned_models["xgboost_regressor_tuned"]
    X_sample = tuned.tuned_models["xgboost_regressor_tuned"].metadata["feature_names"]
    # Transform a subset via unscaled feature pipeline
    from app.services.feature_engineering import UrbanHeatFeaturePipeline

    fe = UrbanHeatFeaturePipeline(FeatureEngineeringConfig(task="lst_regression", scale_features=False))
    ds = fe.fit_transform([r for r in records if r["spatial_block_id"] == "block_d"])
    rep = explain_with_shap(
        res.estimator,
        ds.X,
        model_name="xgboost_regressor_tuned",
        task="lst_regression",
        zone_ids=ds.metadata["zone_id"].tolist(),
    )
    assert rep.feature_names == X_sample


def test_shap_classification_encoded_labels_and_provenance(tmp_path: Path) -> None:
    records = _generated_fixture_records(is_synthetic=False)
    cls_suite = run_classification_experiment(
        records,
        label_provenance="rule_based_proxy",
        split_config=SplitConfig(strategy="temporal_holdout", cutoff_date="2025-01-01T00:00:00+00:00"),
        real_training_only=True,
        random_seed=42,
        rf_n_estimators=25,
        xgb_config=XGBoostConfig(n_estimators=25, max_depth=3, random_state=42),
    )
    X_test = cls_suite.prepared_data.test.X
    zone_ids = cls_suite.prepared_data.test.metadata["zone_id"].tolist()

    for model_name in ("random_forest_classifier", "xgboost_classifier"):
        rep = explain_with_shap(
            cls_suite.models[model_name].model,
            X_test,
            model_name=model_name,
            task="heat_classification",
            zone_ids=zone_ids,
            is_synthetic_experiment=True,
            label_provenance="rule_based_proxy",
            output_dir=tmp_path / model_name,
        )
        assert rep.is_synthetic_experiment is True
        assert rep.label_provenance == "rule_based_proxy"
        assert any("SYNTHETIC DATA" in w for w in rep.scientific_warnings)
        assert any("PROXY LABELS" in w for w in rep.scientific_warnings)
        assert all(isinstance(p["predicted_value"], str) for p in rep.per_prediction)


def test_shap_rejects_unsupported_or_missing_models() -> None:
    records = _generated_fixture_records(is_synthetic=False)
    suite = run_regression_experiment(records, real_training_only=True, random_seed=42)
    X_test = suite.prepared_data.test.X

    with pytest.raises(UnsupportedExplainabilityModelError):
        explain_with_shap(None, X_test, model_name="none", task="lst_regression")

    with pytest.raises(UnsupportedExplainabilityModelError):
        explain_with_shap(
            suite.models["linear_regression"].model,
            X_test,
            model_name="linear_regression",
            task="lst_regression",
        )

    with pytest.raises(UnsupportedExplainabilityModelError):
        explain_with_shap(
            suite.models["mean_regressor"].model,
            X_test,
            model_name="mean_regressor",
            task="lst_regression",
        )


def test_shap_reproducibility() -> None:
    records = _generated_fixture_records(is_synthetic=False)
    suite = run_regression_experiment(
        records,
        real_training_only=True,
        random_seed=42,
        rf_n_estimators=25,
        xgb_config=XGBoostConfig(n_estimators=25, max_depth=4, random_state=42),
    )
    X_test = suite.prepared_data.test.X
    r1 = explain_with_shap(
        suite.models["xgboost_regressor"].model,
        X_test,
        model_name="xgboost_regressor",
        task="lst_regression",
    )
    r2 = explain_with_shap(
        suite.models["xgboost_regressor"].model,
        X_test,
        model_name="xgboost_regressor",
        task="lst_regression",
    )
    assert r1.global_importance == r2.global_importance
    assert r1.per_prediction == r2.per_prediction
