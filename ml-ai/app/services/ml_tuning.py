"""Phase 3.7 — Leakage-Safe Hyperparameter Optimization for HEATMAP AI.

Uses `RandomizedSearchCV` with explicit spatial-grouped (`GroupKFold`) or
forward-temporal expanding (`temporal_expanding`) inner CV folds, with scaling
fitted strictly inside each inner training fold via `sklearn.pipeline.Pipeline`.

Never silently falls back to ordinary random K-Fold CV when grouping or
temporal metadata is missing or insufficient.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Literal, Mapping, Sequence

import numpy as np
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.model_selection import GroupKFold, RandomizedSearchCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

from app.services.dataset_splitting import (
    DatasetSplitError,
    SplitConfig,
    split_dataset,
)
from app.services.feature_engineering import (
    FeatureEngineeringConfig,
    UrbanHeatFeaturePipeline,
)
from app.services.ml_data_prep import (
    LabelProvenance,
    attach_rule_based_proxy_labels,
)
from app.services.ml_evaluation import (
    compare_against_baseline,
    evaluate_classification,
    evaluate_regression,
)
from app.services.ml_serialization import build_experiment_metadata, save_model_artifact
from app.services.ml_training import (
    EncodedXGBClassifier,
    run_classification_experiment,
    run_regression_experiment,
)

CVStrategy = Literal["spatial_group", "temporal_expanding"]

RF_REGRESSION_PARAM_SPACE: dict[str, list[Any]] = {
    "estimator__n_estimators": [40, 80, 120, 160],
    "estimator__max_depth": [3, 5, 8, None],
    "estimator__min_samples_split": [2, 4, 6],
    "estimator__min_samples_leaf": [1, 2, 4],
    "estimator__max_features": ["sqrt", 0.8, 1.0],
}

XGB_REGRESSION_PARAM_SPACE: dict[str, list[Any]] = {
    "estimator__n_estimators": [40, 80, 120, 160],
    "estimator__max_depth": [3, 4, 5, 6],
    "estimator__learning_rate": [0.03, 0.05, 0.08, 0.12],
    "estimator__subsample": [0.7, 0.85, 1.0],
    "estimator__colsample_bytree": [0.7, 0.85, 1.0],
    "estimator__reg_alpha": [0.0, 0.1, 0.5],
    "estimator__reg_lambda": [0.5, 1.0, 2.0],
}

RF_CLASSIFICATION_PARAM_SPACE: dict[str, list[Any]] = {
    "estimator__n_estimators": [40, 80, 120],
    "estimator__max_depth": [3, 5, 8, None],
    "estimator__min_samples_split": [2, 4, 6],
    "estimator__min_samples_leaf": [1, 2, 4],
}

XGB_CLASSIFICATION_PARAM_SPACE: dict[str, list[Any]] = {
    "estimator__n_estimators": [40, 80, 120],
    "estimator__max_depth": [3, 4, 5],
    "estimator__learning_rate": [0.03, 0.08, 0.12],
    "estimator__subsample": [0.75, 0.9, 1.0],
    "estimator__colsample_bytree": [0.75, 0.9, 1.0],
    "estimator__reg_alpha": [0.0, 0.1, 0.5],
    "estimator__reg_lambda": [0.5, 1.0, 2.0],
}


@dataclass(frozen=True)
class TunedModelResult:
    """Result of tuning one model, paired with untuned comparison on the same test split."""

    model_name: str
    estimator: Any
    best_params: dict[str, Any]
    best_cv_score: float
    cv_results_summary: list[dict[str, Any]]
    test_metrics: dict[str, Any]
    untuned_test_metrics: dict[str, Any]
    tuning_time_ms: float
    metadata: dict[str, Any]
    artifact_path: Path | None = None
    meta_path: Path | None = None


@dataclass(frozen=True)
class TuningSuiteResult:
    """Collection of tuned models and shared split provenance."""

    task: str
    validation_strategy: str
    cv_strategy: CVStrategy
    random_seed: int
    is_synthetic_experiment: bool
    label_provenance: LabelProvenance | None
    tuned_models: dict[str, TunedModelResult]


def _parse_iso(value: Any, idx: int, col: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise DatasetSplitError(
            f"Record {idx}: missing '{col}' required for temporal CV; refusing random CV."
        )
    try:
        return datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise DatasetSplitError(
            f"Record {idx}: invalid ISO '{col}' value {value!r}."
        ) from exc


def build_leakage_safe_cv_folds(
    train_records: Sequence[Mapping[str, Any]],
    *,
    cv_strategy: CVStrategy,
    n_splits: int = 3,
    group_col: str = "spatial_block_id",
    date_col: str = "acquisition_date",
) -> list[tuple[np.ndarray, np.ndarray]]:
    """Construct leakage-safe inner CV folds; never falls back to random K-Fold."""
    if n_splits < 2:
        raise DatasetSplitError(f"n_splits must be >= 2, got {n_splits}.")

    if cv_strategy == "spatial_group":
        groups: list[str] = []
        for idx, rec in enumerate(train_records):
            val = rec.get(group_col)
            if not isinstance(val, str) or not val.strip():
                raise DatasetSplitError(
                    f"Record {idx}: missing '{group_col}' for spatial_group CV; "
                    "refusing to fall back to random CV."
                )
            groups.append(val.strip())

        unique_groups = sorted(set(groups))
        if len(unique_groups) < n_splits:
            raise DatasetSplitError(
                f"spatial_group CV requires at least {n_splits} distinct '{group_col}' groups, "
                f"found {len(unique_groups)}."
            )
        gkf = GroupKFold(n_splits=n_splits)
        indices = np.arange(len(train_records))
        return [(tr, va) for tr, va in gkf.split(indices, groups=groups)]

    if cv_strategy == "temporal_expanding":
        parsed = [
            _parse_iso(rec.get(date_col), idx, date_col)
            for idx, rec in enumerate(train_records)
        ]
        unique_dates = sorted(set(parsed))
        if len(unique_dates) < n_splits + 1:
            raise DatasetSplitError(
                f"temporal_expanding CV requires at least {n_splits + 1} distinct timestamps, "
                f"found {len(unique_dates)}."
            )
        # Use the last `n_splits` distinct dates as sequential validation steps
        val_dates = unique_dates[-n_splits:]
        folds: list[tuple[np.ndarray, np.ndarray]] = []
        for vd in val_dates:
            tr_idx = np.array([i for i, dt in enumerate(parsed) if dt < vd], dtype=int)
            va_idx = np.array([i for i, dt in enumerate(parsed) if dt == vd], dtype=int)
            if len(tr_idx) == 0 or len(va_idx) == 0:
                raise DatasetSplitError(
                    "temporal_expanding CV produced an empty fold."
                )
            folds.append((tr_idx, va_idx))
        return folds

    raise DatasetSplitError(f"Unsupported cv_strategy: {cv_strategy!r}")


def _summarize_cv_results(cv_results: dict[str, Any], top_k: int = 5) -> list[dict[str, Any]]:
    order = np.argsort(cv_results["rank_test_score"])[:top_k]
    summary: list[dict[str, Any]] = []
    for idx in order:
        raw_params = cv_results["params"][int(idx)]
        clean_params = {
            k.replace("estimator__", ""): (
                None if v is None else (float(v) if isinstance(v, np.floating) else int(v) if isinstance(v, np.integer) else v)
            )
            for k, v in raw_params.items()
        }
        summary.append(
            {
                "rank": int(cv_results["rank_test_score"][int(idx)]),
                "mean_test_score": round(float(cv_results["mean_test_score"][int(idx)]), 6),
                "std_test_score": round(float(cv_results["std_test_score"][int(idx)]), 6),
                "params": clean_params,
            }
        )
    return summary


def tune_regression_models(
    records: Sequence[Mapping[str, Any]],
    *,
    split_config: SplitConfig | None = None,
    fe_config: FeatureEngineeringConfig | None = None,
    cv_strategy: CVStrategy = "spatial_group",
    cv_group_col: str = "spatial_block_id",
    n_splits: int = 3,
    n_iter: int = 6,
    real_training_only: bool = True,
    random_seed: int = 42,
    artifact_dir: str | Path | None = None,
) -> TuningSuiteResult:
    """Tune RandomForestRegressor and XGBRegressor and compare against untuned baselines."""
    scfg = split_config or SplitConfig(strategy="spatial_block", random_seed=random_seed)
    fcfg = fe_config or FeatureEngineeringConfig(task="lst_regression", scale_features=True)
    if fcfg.task != "lst_regression":
        raise ValueError("tune_regression_models requires task='lst_regression'.")

    untuned_suite = run_regression_experiment(
        records,
        split_config=scfg,
        fe_config=fcfg,
        real_training_only=real_training_only,
        random_seed=random_seed,
    )
    prepared = untuned_suite.prepared_data

    # Extract unscaled features so StandardScaler is fit strictly inside each inner CV fold
    unscaled_cfg = FeatureEngineeringConfig(
        task="lst_regression",
        missing_policy=fcfg.missing_policy,
        scale_features=False,
        include_temporal=fcfg.include_temporal,
        include_spatial=fcfg.include_spatial,
        include_raw_coordinates=fcfg.include_raw_coordinates,
        include_weather=fcfg.include_weather,
    )
    unscaled_pipe = UrbanHeatFeaturePipeline(unscaled_cfg)
    train_unscaled = unscaled_pipe.fit_transform(
        prepared.split_result.train_records, require_target=True
    )
    test_unscaled = unscaled_pipe.transform(
        prepared.split_result.test_records, require_target=True
    )

    cv_folds = build_leakage_safe_cv_folds(
        prepared.split_result.train_records,
        cv_strategy=cv_strategy,
        n_splits=n_splits,
        group_col=cv_group_col,
        date_col=scfg.date_col,
    )

    candidates = [
        (
            "random_forest_regressor_tuned",
            "random_forest_regressor",
            RandomForestRegressor(random_state=random_seed),
            RF_REGRESSION_PARAM_SPACE,
        ),
        (
            "xgboost_regressor_tuned",
            "xgboost_regressor",
            XGBRegressor(random_state=random_seed, n_jobs=1, verbosity=0),
            XGB_REGRESSION_PARAM_SPACE,
        ),
    ]

    baseline_metrics = untuned_suite.models["mean_regressor"].metrics
    tuned_results: dict[str, TunedModelResult] = {}

    for tuned_name, untuned_key, estimator, param_space in candidates:
        steps: list[tuple[str, Any]] = []
        if fcfg.scale_features:
            steps.append(("scaler", StandardScaler()))
        steps.append(("estimator", estimator))
        sk_pipe = Pipeline(steps)

        search = RandomizedSearchCV(
            estimator=sk_pipe,
            param_distributions=param_space,
            n_iter=n_iter,
            scoring="neg_root_mean_squared_error",
            cv=cv_folds,
            random_state=random_seed,
            n_jobs=1,
            refit=True,
        )

        t0 = time.perf_counter()
        search.fit(train_unscaled.X, train_unscaled.y)
        tune_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        preds = search.best_estimator_.predict(test_unscaled.X)
        test_metrics = evaluate_regression(test_unscaled.y, preds)
        untuned_metrics = untuned_suite.models[untuned_key].metrics
        delta = compare_against_baseline(test_metrics, baseline_metrics, task="lst_regression")
        clean_best = {k.replace("estimator__", ""): v for k, v in search.best_params_.items()}
        cv_summary = _summarize_cv_results(search.cv_results_)

        meta = build_experiment_metadata(
            task="lst_regression",
            target_name=prepared.target_name,
            label_provenance=None,
            label_provenance_note=prepared.label_provenance_note,
            feature_names=train_unscaled.feature_names,
            split_strategy=scfg.strategy,
            random_seed=random_seed,
            is_synthetic_experiment=prepared.is_synthetic_experiment,
            train_summary=prepared.split_result.train_summary,
            test_summary=prepared.split_result.test_summary,
            metrics=test_metrics,
            baseline_comparison=delta,
            hyperparameters=clean_best,
        )
        meta.update(
            {
                "validation_strategy": scfg.strategy,
                "cv_strategy": cv_strategy,
                "best_params": clean_best,
                "best_cv_score": round(float(search.best_score_), 6),
                "cv_results_summary": cv_summary,
                "untuned_test_metrics": untuned_metrics,
                "tuning_time_ms": tune_ms,
            }
        )

        art_path, meta_path = (None, None)
        if artifact_dir is not None:
            art_path, meta_path = save_model_artifact(
                artifact_dir,
                tuned_name,
                model=search.best_estimator_,
                pipeline=unscaled_pipe,
                metadata=meta,
            )

        tuned_results[tuned_name] = TunedModelResult(
            model_name=tuned_name,
            estimator=search.best_estimator_,
            best_params=clean_best,
            best_cv_score=round(float(search.best_score_), 6),
            cv_results_summary=cv_summary,
            test_metrics=test_metrics,
            untuned_test_metrics=untuned_metrics,
            tuning_time_ms=tune_ms,
            metadata=meta,
            artifact_path=art_path,
            meta_path=meta_path,
        )

    return TuningSuiteResult(
        task="lst_regression",
        validation_strategy=scfg.strategy,
        cv_strategy=cv_strategy,
        random_seed=random_seed,
        is_synthetic_experiment=prepared.is_synthetic_experiment,
        label_provenance=None,
        tuned_models=tuned_results,
    )


def tune_classification_models(
    records: Sequence[Mapping[str, Any]],
    *,
    label_provenance: LabelProvenance,
    split_config: SplitConfig | None = None,
    fe_config: FeatureEngineeringConfig | None = None,
    cv_strategy: CVStrategy = "spatial_group",
    cv_group_col: str = "spatial_block_id",
    n_splits: int = 3,
    n_iter: int = 6,
    real_training_only: bool = True,
    random_seed: int = 42,
    artifact_dir: str | Path | None = None,
) -> TuningSuiteResult:
    """Experimentally tune RandomForestClassifier and EncodedXGBClassifier."""
    scfg = split_config or SplitConfig(strategy="spatial_block", random_seed=random_seed)
    fcfg = fe_config or FeatureEngineeringConfig(
        task="heat_classification",
        allow_lst_in_classification=True,
    )
    if fcfg.task != "heat_classification":
        raise ValueError("tune_classification_models requires task='heat_classification'.")

    untuned_suite = run_classification_experiment(
        records,
        label_provenance=label_provenance,
        split_config=scfg,
        fe_config=fcfg,
        real_training_only=real_training_only,
        random_seed=random_seed,
    )
    prepared = untuned_suite.prepared_data

    # Rebuild unscaled records with the same provenance labels
    working_train = prepared.split_result.train_records
    working_test = prepared.split_result.test_records
    if label_provenance == "rule_based_proxy":
        working_train = attach_rule_based_proxy_labels(working_train)
        working_test = attach_rule_based_proxy_labels(working_test)

    unscaled_cfg = FeatureEngineeringConfig(
        task="heat_classification",
        missing_policy=fcfg.missing_policy,
        scale_features=False,
        include_temporal=fcfg.include_temporal,
        include_spatial=fcfg.include_spatial,
        include_raw_coordinates=fcfg.include_raw_coordinates,
        include_weather=fcfg.include_weather,
        allow_lst_in_classification=fcfg.allow_lst_in_classification,
    )
    unscaled_pipe = UrbanHeatFeaturePipeline(unscaled_cfg)
    train_unscaled = unscaled_pipe.fit_transform(working_train, require_target=True)
    test_unscaled = unscaled_pipe.transform(working_test, require_target=True)

    cv_folds = build_leakage_safe_cv_folds(
        working_train,
        cv_strategy=cv_strategy,
        n_splits=n_splits,
        group_col=cv_group_col,
        date_col=scfg.date_col,
    )

    all_labels = sorted(
        set(np.asarray(train_unscaled.y).tolist())
        | set(np.asarray(test_unscaled.y).tolist())
    )
    baseline_metrics = untuned_suite.models["dummy_classifier"].metrics

    candidates = [
        (
            "random_forest_classifier_tuned",
            "random_forest_classifier",
            RandomForestClassifier(class_weight="balanced", random_state=random_seed),
            RF_CLASSIFICATION_PARAM_SPACE,
        ),
        (
            "xgboost_classifier_tuned",
            "xgboost_classifier",
            EncodedXGBClassifier(random_state=random_seed),
            XGB_CLASSIFICATION_PARAM_SPACE,
        ),
    ]

    tuned_results: dict[str, TunedModelResult] = {}

    for tuned_name, untuned_key, estimator, param_space in candidates:
        steps: list[tuple[str, Any]] = []
        if fcfg.scale_features:
            steps.append(("scaler", StandardScaler()))
        steps.append(("estimator", estimator))
        sk_pipe = Pipeline(steps)

        search = RandomizedSearchCV(
            estimator=sk_pipe,
            param_distributions=param_space,
            n_iter=n_iter,
            scoring="f1_macro",
            cv=cv_folds,
            random_state=random_seed,
            n_jobs=1,
            refit=True,
        )

        t0 = time.perf_counter()
        search.fit(train_unscaled.X, train_unscaled.y)
        tune_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        preds = search.best_estimator_.predict(test_unscaled.X)
        test_metrics = evaluate_classification(test_unscaled.y, preds, labels=all_labels)
        untuned_metrics = untuned_suite.models[untuned_key].metrics
        delta = compare_against_baseline(test_metrics, baseline_metrics, task="heat_classification")
        clean_best = {k.replace("estimator__", ""): v for k, v in search.best_params_.items()}
        cv_summary = _summarize_cv_results(search.cv_results_)

        meta = build_experiment_metadata(
            task="heat_classification",
            target_name=prepared.target_name,
            label_provenance=prepared.label_provenance,
            label_provenance_note=prepared.label_provenance_note,
            feature_names=train_unscaled.feature_names,
            split_strategy=scfg.strategy,
            random_seed=random_seed,
            is_synthetic_experiment=prepared.is_synthetic_experiment,
            train_summary=prepared.split_result.train_summary,
            test_summary=prepared.split_result.test_summary,
            metrics=test_metrics,
            baseline_comparison=delta,
            hyperparameters=clean_best,
        )
        meta.update(
            {
                "is_experimental": True,
                "validation_strategy": scfg.strategy,
                "cv_strategy": cv_strategy,
                "best_params": clean_best,
                "best_cv_score": round(float(search.best_score_), 6),
                "cv_results_summary": cv_summary,
                "untuned_test_metrics": untuned_metrics,
                "tuning_time_ms": tune_ms,
            }
        )

        art_path, meta_path = (None, None)
        if artifact_dir is not None:
            art_path, meta_path = save_model_artifact(
                artifact_dir,
                tuned_name,
                model=search.best_estimator_,
                pipeline=unscaled_pipe,
                metadata=meta,
            )

        tuned_results[tuned_name] = TunedModelResult(
            model_name=tuned_name,
            estimator=search.best_estimator_,
            best_params=clean_best,
            best_cv_score=round(float(search.best_score_), 6),
            cv_results_summary=cv_summary,
            test_metrics=test_metrics,
            untuned_test_metrics=untuned_metrics,
            tuning_time_ms=tune_ms,
            metadata=meta,
            artifact_path=art_path,
            meta_path=meta_path,
        )

    return TuningSuiteResult(
        task="heat_classification",
        validation_strategy=scfg.strategy,
        cv_strategy=cv_strategy,
        random_seed=random_seed,
        is_synthetic_experiment=prepared.is_synthetic_experiment,
        label_provenance=prepared.label_provenance,
        tuned_models=tuned_results,
    )
