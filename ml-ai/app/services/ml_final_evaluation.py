"""Phase 3.8 — Final Model Evaluation, Multi-Strategy Comparison & Selection Framework.

Compares all baseline, untuned, and tuned models on identical outer test splits
(test data is never touched during hyperparameter tuning), computes residual,
spatial-block, acquisition-date, and per-class diagnostics, generates SVG
diagnostic plots, and persists reproducible evaluation artifacts.

Strictly enforces provenance guards:
  - Synthetic experiment results (`is_synthetic_experiment=True`) are never
    eligible for production model selection.
  - Rule-derived proxy classification labels (`label_provenance='rule_based_proxy'`)
    are explicitly separated from independently observed labels.
"""

from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass
from html import escape
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd

from app.services.dataset_splitting import SplitConfig
from app.services.feature_engineering import FeatureEngineeringConfig
from app.services.ml_data_prep import LabelProvenance
from app.services.ml_evaluation import (
    compute_residual_diagnostics,
    evaluate_classification_per_class,
    evaluate_regression,
)
from app.services.ml_training import (
    run_classification_experiment,
    run_regression_experiment,
)
from app.services.ml_tuning import (
    CVStrategy,
    tune_classification_models,
    tune_regression_models,
)


@dataclass(frozen=True)
class ModelSelectionDecision:
    """Structured model-selection decision with explicit production-eligibility guard."""

    selected_model: str
    task: str
    eligible_for_production: bool
    selection_status: str
    rationale: str
    criteria_scores: dict[str, dict[str, float]]


@dataclass(frozen=True)
class FinalEvaluationReport:
    """Complete Phase 3.8 evaluation output."""

    task: str
    validation_strategy: str
    is_synthetic_experiment: bool
    label_provenance: LabelProvenance | None
    comparison_table: list[dict[str, Any]]
    diagnostics: dict[str, Any]
    selection: ModelSelectionDecision
    saved_files: list[str]


def _group_regression_errors(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    group_values: Sequence[Any],
) -> dict[str, dict[str, float | int]]:
    grouped: dict[str, dict[str, float | int]] = {}
    unique_vals = sorted({str(v) for v in group_values})
    for val in unique_vals:
        idx = [i for i, g in enumerate(group_values) if str(g) == val]
        yt_g = y_true[idx]
        yp_g = y_pred[idx]
        m = evaluate_regression(yt_g, yp_g)
        grouped[val] = {
            "count": int(len(idx)),
            "mae": m["mae"],
            "rmse": m["rmse"],
        }
    return grouped


def _write_prediction_vs_actual_svg(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    model_name: str,
    is_synthetic: bool,
    out_path: Path,
) -> None:
    width, height = 640, 420
    ox, oy, pw, ph = 72, 82, 520, 275
    vmin = float(min(np.min(y_true), np.min(y_pred)))
    vmax = float(max(np.max(y_true), np.max(y_pred)))
    pad = (vmax - vmin) * 0.12 if vmax > vmin else 1.0
    lo, hi = vmin - pad, vmax + pad

    def sx(v: float) -> float:
        return ox + ((v - lo) / (hi - lo)) * pw

    def sy(v: float) -> float:
        return oy + ph - ((v - lo) / (hi - lo)) * ph

    banner = (
        "SYNTHETIC EXPERIMENT — NOT FOR PRODUCTION SELECTION"
        if is_synthetic
        else "OBSERVED SATELLITE EVALUATION"
    )
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" style="font-family: Inter, Segoe UI, Arial, sans-serif; background:#ffffff;">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="24" y="28" font-size="15" font-weight="700" fill="#111827">Prediction vs. Actual LST — {escape(model_name)}</text>',
        f'<text x="24" y="46" font-size="10.5" fill="#6b7280">{escape(banner)}</text>',
        f'<rect x="{ox}" y="{oy}" width="{pw}" height="{ph}" fill="#f9fafb" stroke="#d1d5db"/>',
        f'<line x1="{sx(lo):.1f}" y1="{sy(lo):.1f}" x2="{sx(hi):.1f}" y2="{sy(hi):.1f}" stroke="#94a3b8" stroke-width="1.5" stroke-dasharray="5,4"/>',
    ]
    for yt, yp in zip(y_true, y_pred):
        lines.append(
            f'<circle cx="{sx(float(yt)):.1f}" cy="{sy(float(yp)):.1f}" r="4.5" fill="#2563eb" fill-opacity="0.78" stroke="#ffffff" stroke-width="1"/>'
        )
    lines.append(
        f'<text x="{ox + pw / 2}" y="{oy + ph + 36}" text-anchor="middle" font-size="11" font-weight="600" fill="#1f2937">Actual LST (°C)</text>'
    )
    lines.append(
        f'<text x="20" y="{oy + ph / 2}" transform="rotate(-90 20 {oy + ph / 2})" text-anchor="middle" font-size="11" font-weight="600" fill="#1f2937">Predicted LST (°C)</text>'
    )
    lines.append("</svg>")
    out_path.write_text("\n".join(lines), encoding="utf-8")


def _write_residual_distribution_svg(
    residuals: np.ndarray,
    model_name: str,
    is_synthetic: bool,
    out_path: Path,
) -> None:
    width, height = 640, 380
    ox, oy, pw, ph = 72, 82, 520, 235
    counts, edges = np.histogram(residuals, bins=min(10, max(4, len(residuals) // 2)))
    max_c = max(1, int(np.max(counts)))
    bw = pw / len(counts)

    banner = (
        "SYNTHETIC EXPERIMENT — NOT FOR PRODUCTION SELECTION"
        if is_synthetic
        else "OBSERVED SATELLITE EVALUATION"
    )
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" style="font-family: Inter, Segoe UI, Arial, sans-serif; background:#ffffff;">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="24" y="28" font-size="15" font-weight="700" fill="#111827">Residual Distribution (Actual - Predicted) — {escape(model_name)}</text>',
        f'<text x="24" y="46" font-size="10.5" fill="#6b7280">{escape(banner)}</text>',
        f'<rect x="{ox}" y="{oy}" width="{pw}" height="{ph}" fill="#f9fafb" stroke="#d1d5db"/>',
    ]
    for i, cnt in enumerate(counts):
        bh = (int(cnt) / max_c) * (ph - 16)
        bx = ox + i * bw + 2
        by = oy + ph - bh
        lines.append(
            f'<rect x="{bx:.1f}" y="{by:.1f}" width="{max(2.0, bw - 4):.1f}" height="{bh:.1f}" fill="#60a5fa" stroke="#1d4ed8" stroke-width="1"/>'
        )
    lines.append(
        f'<text x="{ox + pw / 2}" y="{oy + ph + 34}" text-anchor="middle" font-size="11" font-weight="600" fill="#1f2937">Residual (°C) [{float(edges[0]):.2f} to {float(edges[-1]):.2f}]</text>'
    )
    lines.append(
        f'<text x="20" y="{oy + ph / 2}" transform="rotate(-90 20 {oy + ph / 2})" text-anchor="middle" font-size="11" font-weight="600" fill="#1f2937">Count</text>'
    )
    lines.append("</svg>")
    out_path.write_text("\n".join(lines), encoding="utf-8")


def select_candidate_model(
    comparison_table: Sequence[Mapping[str, Any]],
    *,
    task: str,
    is_synthetic_experiment: bool,
    label_provenance: LabelProvenance | None = None,
    cross_strategy_spread: Mapping[str, float] | None = None,
) -> ModelSelectionDecision:
    """Rank candidates by performance, generalization spread, complexity, and latency."""
    non_dummy = [
        row
        for row in comparison_table
        if row["model_name"] not in {"mean_regressor", "dummy_classifier"}
    ] or list(comparison_table)

    latencies = [float(r.get("inference_time_ms", 0.0)) for r in non_dummy]
    max_lat = max(latencies) if latencies and max(latencies) > 0 else 1.0

    criteria_scores: dict[str, dict[str, float]] = {}
    best_name = non_dummy[0]["model_name"]
    best_composite = -math.inf

    if task == "lst_regression":
        rmses = [float(r["rmse"]) for r in non_dummy]
        min_rmse, max_rmse = min(rmses), max(rmses)
        span = (max_rmse - min_rmse) if max_rmse > min_rmse else 1.0
        for row in non_dummy:
            name = str(row["model_name"])
            perf_score = 1.0 - (float(row["rmse"]) - min_rmse) / span
            gen_penalty = float((cross_strategy_spread or {}).get(name, 0.0)) * 0.1
            complexity_penalty = 0.05 if ("forest" in name or "xgboost" in name) else 0.0
            latency_penalty = 0.05 * (float(row.get("inference_time_ms", 0.0)) / max_lat)
            composite = perf_score - gen_penalty - complexity_penalty - latency_penalty
            criteria_scores[name] = {
                "performance_score": round(perf_score, 4),
                "generalization_penalty": round(gen_penalty, 4),
                "complexity_penalty": round(complexity_penalty, 4),
                "latency_penalty": round(latency_penalty, 4),
                "composite_score": round(composite, 4),
            }
            if composite > best_composite:
                best_composite = composite
                best_name = name
    else:
        f1s = [float(r["macro_f1"]) for r in non_dummy]
        min_f1, max_f1 = min(f1s), max(f1s)
        span = (max_f1 - min_f1) if max_f1 > min_f1 else 1.0
        for row in non_dummy:
            name = str(row["model_name"])
            perf_score = (float(row["macro_f1"]) - min_f1) / span if max_f1 > min_f1 else float(row["macro_f1"])
            gen_penalty = float((cross_strategy_spread or {}).get(name, 0.0)) * 0.1
            complexity_penalty = 0.05 if ("forest" in name or "xgboost" in name) else 0.0
            latency_penalty = 0.05 * (float(row.get("inference_time_ms", 0.0)) / max_lat)
            composite = perf_score - gen_penalty - complexity_penalty - latency_penalty
            criteria_scores[name] = {
                "performance_score": round(perf_score, 4),
                "generalization_penalty": round(gen_penalty, 4),
                "complexity_penalty": round(complexity_penalty, 4),
                "latency_penalty": round(latency_penalty, 4),
                "composite_score": round(composite, 4),
            }
            if composite > best_composite:
                best_composite = composite
                best_name = name

    if is_synthetic_experiment:
        eligible = False
        status = "rejected_synthetic_only"
        rationale = (
            f"Top offline candidate on fixture: '{best_name}'. Production selection is "
            "blocked because evaluation used synthetic data (is_synthetic_experiment=True)."
        )
    elif task == "heat_classification" and label_provenance == "rule_based_proxy":
        eligible = False
        status = "experimental_proxy_only"
        rationale = (
            f"Top offline candidate: '{best_name}'. Production selection is blocked "
            "because classification labels are rule_based_proxy rather than independently observed."
        )
    else:
        eligible = True
        status = "candidate_selected"
        rationale = (
            f"Selected '{best_name}' based on primary predictive metric, cross-strategy "
            "generalization consistency, model complexity, and inference latency."
        )

    return ModelSelectionDecision(
        selected_model=best_name,
        task=task,
        eligible_for_production=eligible,
        selection_status=status,
        rationale=rationale,
        criteria_scores=criteria_scores,
    )


def evaluate_regression_suite(
    records: Sequence[Mapping[str, Any]],
    *,
    split_config: SplitConfig | None = None,
    fe_config: FeatureEngineeringConfig | None = None,
    cv_strategy: CVStrategy = "spatial_group",
    cv_group_col: str = "spatial_block_id",
    n_splits: int = 3,
    n_iter: int = 4,
    real_training_only: bool = True,
    random_seed: int = 42,
    output_dir: str | Path | None = None,
) -> FinalEvaluationReport:
    """Evaluate all 6 regression models on an identical split and save diagnostics."""
    scfg = split_config or SplitConfig(strategy="spatial_block", random_seed=random_seed)
    fcfg = fe_config or FeatureEngineeringConfig(task="lst_regression", scale_features=True)

    untuned = run_regression_experiment(
        records,
        split_config=scfg,
        fe_config=fcfg,
        real_training_only=real_training_only,
        random_seed=random_seed,
    )
    tuned = tune_regression_models(
        records,
        split_config=scfg,
        fe_config=fcfg,
        cv_strategy=cv_strategy,
        cv_group_col=cv_group_col,
        n_splits=n_splits,
        n_iter=n_iter,
        real_training_only=real_training_only,
        random_seed=random_seed,
    )

    prepared = untuned.prepared_data
    y_test = np.asarray(prepared.test.y, dtype=float)
    test_records = prepared.split_result.test_records
    test_blocks = [r.get(cv_group_col, r.get("city", "unknown")) for r in test_records]
    test_dates = [r.get("acquisition_date", "unknown") for r in test_records]

    # Collect all 6 models with exact test predictions
    all_entries: list[tuple[str, Any, dict[str, Any], float, float, bool]] = []
    for name, res in untuned.models.items():
        all_entries.append(
            (name, res.model, res.metrics, res.train_time_ms, res.inference_time_ms, False)
        )

    # Tuned models expect unscaled X because StandardScaler is inside their sklearn Pipeline
    unscaled_pipe = tuned.tuned_models["random_forest_regressor_tuned"].estimator
    # Extract unscaled test matrix once via unscaled FeatureEngineeringConfig
    from app.services.feature_engineering import UrbanHeatFeaturePipeline

    unscaled_fe = UrbanHeatFeaturePipeline(
        FeatureEngineeringConfig(
            task="lst_regression",
            missing_policy=fcfg.missing_policy,
            scale_features=False,
            include_temporal=fcfg.include_temporal,
            include_spatial=fcfg.include_spatial,
            include_raw_coordinates=fcfg.include_raw_coordinates,
            include_weather=fcfg.include_weather,
        )
    )
    unscaled_fe.fit(prepared.split_result.train_records)
    test_unscaled = unscaled_fe.transform(test_records, require_target=True)

    for name, tres in tuned.tuned_models.items():
        t1 = time.perf_counter()
        _ = tres.estimator.predict(test_unscaled.X)
        infer_ms = round((time.perf_counter() - t1) * 1000.0, 3)
        all_entries.append(
            (name, tres.estimator, tres.test_metrics, tres.tuning_time_ms, infer_ms, True)
        )

    comparison_table: list[dict[str, Any]] = []
    diagnostics_by_model: dict[str, Any] = {}
    preds_by_model: dict[str, np.ndarray] = {}

    for name, model_obj, metrics, train_ms, infer_ms, uses_unscaled in all_entries:
        X_eval = test_unscaled.X if uses_unscaled else prepared.test.X
        preds = np.asarray(model_obj.predict(X_eval), dtype=float)
        preds_by_model[name] = preds
        res_diag = compute_residual_diagnostics(y_test, preds)
        block_err = _group_regression_errors(y_test, preds, test_blocks)
        date_err = _group_regression_errors(y_test, preds, test_dates)

        comparison_table.append(
            {
                "model_name": name,
                "mae": metrics["mae"],
                "rmse": metrics["rmse"],
                "r2": metrics["r2"],
                "train_or_tune_time_ms": train_ms,
                "inference_time_ms": infer_ms,
                "is_tuned": uses_unscaled,
            }
        )
        diagnostics_by_model[name] = {
            "residual_distribution": res_diag,
            "error_by_block": block_err,
            "error_by_date": date_err,
        }

    selection = select_candidate_model(
        comparison_table,
        task="lst_regression",
        is_synthetic_experiment=prepared.is_synthetic_experiment,
    )

    saved_files: list[str] = []
    if output_dir is not None:
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        sel_preds = preds_by_model[selection.selected_model]

        pva_path = out / "prediction_vs_actual.svg"
        res_path = out / "residual_distribution.svg"
        _write_prediction_vs_actual_svg(
            y_test, sel_preds, selection.selected_model, prepared.is_synthetic_experiment, pva_path
        )
        _write_residual_distribution_svg(
            y_test - sel_preds, selection.selected_model, prepared.is_synthetic_experiment, res_path
        )

        csv_path = out / "comparison_table.csv"
        pd.DataFrame(comparison_table).to_csv(csv_path, index=False)

        metrics_path = out / "evaluation_metrics.json"
        metrics_payload = {
            "task": "lst_regression",
            "validation_strategy": scfg.strategy,
            "cv_strategy": cv_strategy,
            "random_seed": random_seed,
            "is_synthetic_experiment": prepared.is_synthetic_experiment,
            "data_origin": "synthetic_fixture" if prepared.is_synthetic_experiment else "real_satellite_observations",
            "comparison_table": comparison_table,
            "diagnostics": diagnostics_by_model,
        }
        metrics_path.write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")

        sel_path = out / "selected_model.json"
        sel_payload = {
            "selected_model": selection.selected_model,
            "task": selection.task,
            "eligible_for_production": selection.eligible_for_production,
            "selection_status": selection.selection_status,
            "rationale": selection.rationale,
            "criteria_scores": selection.criteria_scores,
            "is_synthetic_experiment": prepared.is_synthetic_experiment,
        }
        sel_path.write_text(json.dumps(sel_payload, indent=2), encoding="utf-8")

        table_md = "\n".join(
            f"| `{r['model_name']}` | {r['mae']:.4f} | {r['rmse']:.4f} | {r['r2']:.4f} | {r['inference_time_ms']:.3f} |"
            for r in comparison_table
        )
        origin_banner = (
            "**SYNTHETIC EXPERIMENT RESULTS** (`is_synthetic_experiment: true`) — Do NOT claim real-world accuracy or select for production."
            if prepared.is_synthetic_experiment
            else "**REAL SATELLITE OBSERVATION RESULTS** (`is_synthetic_experiment: false`)."
        )
        report_md = f"""# HEATMAP AI — Final Regression Evaluation Report

> {origin_banner}

- **Task:** `lst_regression` (`land_surface_temp_c`)
- **Validation strategy:** `{scfg.strategy}` (inner CV: `{cv_strategy}`)
- **Selection status:** `{selection.selection_status}` (`eligible_for_production: {selection.eligible_for_production}`)
- **Candidate:** `{selection.selected_model}` — {selection.rationale}

## Model Comparison

| Model | MAE (°C) | RMSE (°C) | R² | Inference (ms) |
| --- | ---: | ---: | ---: | ---: |
{table_md}
"""
        rep_path = out / "evaluation_report.md"
        rep_path.write_text(report_md, encoding="utf-8")
        saved_files = [str(p) for p in (rep_path, metrics_path, csv_path, sel_path, pva_path, res_path)]

    return FinalEvaluationReport(
        task="lst_regression",
        validation_strategy=scfg.strategy,
        is_synthetic_experiment=prepared.is_synthetic_experiment,
        label_provenance=None,
        comparison_table=comparison_table,
        diagnostics=diagnostics_by_model,
        selection=selection,
        saved_files=saved_files,
    )


def evaluate_classification_suite(
    records: Sequence[Mapping[str, Any]],
    *,
    label_provenance: LabelProvenance,
    split_config: SplitConfig | None = None,
    fe_config: FeatureEngineeringConfig | None = None,
    cv_strategy: CVStrategy = "spatial_group",
    cv_group_col: str = "spatial_block_id",
    n_splits: int = 3,
    n_iter: int = 4,
    real_training_only: bool = True,
    random_seed: int = 42,
    output_dir: str | Path | None = None,
) -> FinalEvaluationReport:
    """Evaluate Dummy, RF, XGBoost, and tuned classification variants with per-class metrics."""
    scfg = split_config or SplitConfig(strategy="spatial_block", random_seed=random_seed)
    fcfg = fe_config or FeatureEngineeringConfig(
        task="heat_classification",
        allow_lst_in_classification=True,
    )

    untuned = run_classification_experiment(
        records,
        label_provenance=label_provenance,
        split_config=scfg,
        fe_config=fcfg,
        real_training_only=real_training_only,
        random_seed=random_seed,
    )
    tuned = tune_classification_models(
        records,
        label_provenance=label_provenance,
        split_config=scfg,
        fe_config=fcfg,
        cv_strategy=cv_strategy,
        cv_group_col=cv_group_col,
        n_splits=n_splits,
        n_iter=n_iter,
        real_training_only=real_training_only,
        random_seed=random_seed,
    )

    prepared = untuned.prepared_data
    y_test = np.asarray(prepared.test.y)
    all_labels = untuned.models["dummy_classifier"].metrics["labels"]

    comparison_table: list[dict[str, Any]] = []
    diagnostics_by_model: dict[str, Any] = {}

    for name, res in untuned.models.items():
        preds = np.asarray(res.model.predict(prepared.test.X))
        per_class = evaluate_classification_per_class(y_test, preds, labels=all_labels)
        comparison_table.append(
            {
                "model_name": name,
                "accuracy": res.metrics["accuracy"],
                "macro_f1": res.metrics["macro_f1"],
                "macro_precision": res.metrics["macro_precision"],
                "macro_recall": res.metrics["macro_recall"],
                "inference_time_ms": res.inference_time_ms,
                "is_tuned": False,
                "label_provenance": label_provenance,
            }
        )
        diagnostics_by_model[name] = {
            "confusion_matrix": res.metrics["confusion_matrix"],
            "labels": all_labels,
            "per_class_metrics": per_class,
        }

    for name, tres in tuned.tuned_models.items():
        preds = np.asarray(tres.estimator.predict(prepared.test.X))
        per_class = evaluate_classification_per_class(y_test, preds, labels=all_labels)
        comparison_table.append(
            {
                "model_name": name,
                "accuracy": tres.test_metrics["accuracy"],
                "macro_f1": tres.test_metrics["macro_f1"],
                "macro_precision": tres.test_metrics["macro_precision"],
                "macro_recall": tres.test_metrics["macro_recall"],
                "inference_time_ms": tres.tuning_time_ms,
                "is_tuned": True,
                "label_provenance": label_provenance,
            }
        )
        diagnostics_by_model[name] = {
            "confusion_matrix": tres.test_metrics["confusion_matrix"],
            "labels": all_labels,
            "per_class_metrics": per_class,
        }

    selection = select_candidate_model(
        comparison_table,
        task="heat_classification",
        is_synthetic_experiment=prepared.is_synthetic_experiment,
        label_provenance=label_provenance,
    )

    saved_files: list[str] = []
    if output_dir is not None:
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        csv_path = out / "classification_comparison_table.csv"
        pd.DataFrame(comparison_table).to_csv(csv_path, index=False)

        metrics_path = out / "classification_evaluation_metrics.json"
        metrics_path.write_text(
            json.dumps(
                {
                    "task": "heat_classification",
                    "validation_strategy": scfg.strategy,
                    "is_synthetic_experiment": prepared.is_synthetic_experiment,
                    "label_provenance": label_provenance,
                    "comparison_table": comparison_table,
                    "diagnostics": diagnostics_by_model,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        sel_path = out / "classification_selected_model.json"
        sel_path.write_text(
            json.dumps(
                {
                    "selected_model": selection.selected_model,
                    "eligible_for_production": selection.eligible_for_production,
                    "selection_status": selection.selection_status,
                    "rationale": selection.rationale,
                    "label_provenance": label_provenance,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        saved_files = [str(csv_path), str(metrics_path), str(sel_path)]

    return FinalEvaluationReport(
        task="heat_classification",
        validation_strategy=scfg.strategy,
        is_synthetic_experiment=prepared.is_synthetic_experiment,
        label_provenance=label_provenance,
        comparison_table=comparison_table,
        diagnostics=diagnostics_by_model,
        selection=selection,
        saved_files=saved_files,
    )


def run_multi_strategy_evaluation(
    records: Sequence[Mapping[str, Any]],
    *,
    split_configs: Sequence[SplitConfig],
    fe_config: FeatureEngineeringConfig | None = None,
    real_training_only: bool = True,
    random_seed: int = 42,
) -> dict[str, Any]:
    """Compare regression performance across spatial, temporal, and combined strategies."""
    fcfg = fe_config or FeatureEngineeringConfig(task="lst_regression", scale_features=True)
    strategy_tables: dict[str, list[dict[str, Any]]] = {}
    rmse_by_model: dict[str, list[float]] = {}

    for scfg in split_configs:
        suite = run_regression_experiment(
            records,
            split_config=scfg,
            fe_config=fcfg,
            real_training_only=real_training_only,
            random_seed=random_seed,
        )
        rows = []
        for name, res in suite.models.items():
            rows.append(
                {
                    "strategy": scfg.strategy,
                    "model_name": name,
                    "mae": res.metrics["mae"],
                    "rmse": res.metrics["rmse"],
                    "r2": res.metrics["r2"],
                }
            )
            rmse_by_model.setdefault(name, []).append(float(res.metrics["rmse"]))
        strategy_tables[scfg.strategy] = rows

    spread = {
        name: round(float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0, 6)
        for name, vals in rmse_by_model.items()
    }
    return {
        "strategies": strategy_tables,
        "cross_strategy_rmse_std": spread,
    }
