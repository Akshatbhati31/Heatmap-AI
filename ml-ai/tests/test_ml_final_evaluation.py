from __future__ import annotations

import json
from pathlib import Path

from app.services.dataset_splitting import SplitConfig
from app.services.ml_final_evaluation import (
    evaluate_classification_suite,
    evaluate_regression_suite,
    run_multi_strategy_evaluation,
)
from tests.test_ml_baselines import _generated_fixture_records


def test_final_regression_evaluation_all_6_models_and_artifacts(tmp_path: Path) -> None:
    records = _generated_fixture_records(is_synthetic=False)
    report = evaluate_regression_suite(
        records,
        split_config=SplitConfig(strategy="spatial_block", test_fraction=0.25, random_seed=42),
        cv_strategy="spatial_group",
        n_splits=3,
        n_iter=3,
        real_training_only=True,
        random_seed=42,
        output_dir=tmp_path,
    )

    model_names = [row["model_name"] for row in report.comparison_table]
    assert model_names == [
        "mean_regressor",
        "linear_regression",
        "random_forest_regressor",
        "xgboost_regressor",
        "random_forest_regressor_tuned",
        "xgboost_regressor_tuned",
    ]
    for name in model_names:
        diag = report.diagnostics[name]
        assert {"mean", "std", "min", "q25", "median", "q75", "max", "iqr"} <= set(
            diag["residual_distribution"].keys()
        )
        assert diag["error_by_block"]
        assert diag["error_by_date"]

    expected_files = {
        "evaluation_report.md",
        "evaluation_metrics.json",
        "comparison_table.csv",
        "selected_model.json",
        "prediction_vs_actual.svg",
        "residual_distribution.svg",
    }
    assert expected_files <= {p.name for p in tmp_path.iterdir()}
    sel_json = json.loads((tmp_path / "selected_model.json").read_text(encoding="utf-8"))
    assert sel_json["eligible_for_production"] is True
    assert sel_json["selection_status"] == "candidate_selected"


def test_final_classification_evaluation_and_provenance(tmp_path: Path) -> None:
    records = _generated_fixture_records(is_synthetic=False)
    proxy_rep = evaluate_classification_suite(
        records,
        label_provenance="rule_based_proxy",
        split_config=SplitConfig(strategy="temporal_holdout", cutoff_date="2025-01-01T00:00:00+00:00"),
        cv_strategy="spatial_group",
        n_splits=3,
        n_iter=3,
        real_training_only=True,
        random_seed=42,
        output_dir=tmp_path,
    )
    assert [r["model_name"] for r in proxy_rep.comparison_table] == [
        "dummy_classifier",
        "random_forest_classifier",
        "xgboost_classifier",
        "random_forest_classifier_tuned",
        "xgboost_classifier_tuned",
    ]
    assert proxy_rep.selection.eligible_for_production is False
    assert proxy_rep.selection.selection_status == "experimental_proxy_only"

    for name in [r["model_name"] for r in proxy_rep.comparison_table]:
        assert "per_class_metrics" in proxy_rep.diagnostics[name]
        assert "confusion_matrix" in proxy_rep.diagnostics[name]

    obs_rep = evaluate_classification_suite(
        records,
        label_provenance="independent_observed",
        split_config=SplitConfig(strategy="spatial_block", test_fraction=0.25, random_seed=42),
        cv_strategy="spatial_group",
        n_splits=3,
        n_iter=3,
        real_training_only=True,
        random_seed=42,
    )
    assert obs_rep.selection.eligible_for_production is True
    assert obs_rep.selection.selection_status == "candidate_selected"


def test_multi_strategy_comparison_and_synthetic_rejection() -> None:
    records = _generated_fixture_records(is_synthetic=False)
    multi = run_multi_strategy_evaluation(
        records,
        split_configs=[
            SplitConfig(strategy="spatial_block", test_fraction=0.25, random_seed=42),
            SplitConfig(strategy="temporal_holdout", cutoff_date="2025-01-01T00:00:00+00:00"),
            SplitConfig(
                strategy="spatial_temporal_holdout",
                group_col="spatial_block_id",
                holdout_cities=("block_d",),
                cutoff_date="2025-01-01T00:00:00+00:00",
            ),
        ],
        real_training_only=True,
        random_seed=42,
    )
    assert set(multi["strategies"].keys()) == {
        "spatial_block",
        "temporal_holdout",
        "spatial_temporal_holdout",
    }
    assert "xgboost_regressor" in multi["cross_strategy_rmse_std"]

    # Synthetic experiment must never be eligible for production selection
    syn_records = _generated_fixture_records(is_synthetic=True)
    syn_report = evaluate_regression_suite(
        syn_records,
        real_training_only=False,
        n_splits=3,
        n_iter=2,
        random_seed=42,
    )
    assert syn_report.is_synthetic_experiment is True
    assert syn_report.selection.eligible_for_production is False
    assert syn_report.selection.selection_status == "rejected_synthetic_only"


def test_final_evaluation_reproducibility() -> None:
    records = _generated_fixture_records(is_synthetic=False)
    r1 = evaluate_regression_suite(records, n_splits=3, n_iter=3, random_seed=99)
    r2 = evaluate_regression_suite(records, n_splits=3, n_iter=3, random_seed=99)
    strip_timing = lambda rows: [
        {k: v for k, v in row.items() if k not in {"train_or_tune_time_ms", "inference_time_ms"}}
        for row in rows
    ]
    assert strip_timing(r1.comparison_table) == strip_timing(r2.comparison_table)
    assert r1.diagnostics == r2.diagnostics
    assert r1.selection.selected_model == r2.selection.selected_model
    assert r1.selection.selection_status == r2.selection.selection_status
