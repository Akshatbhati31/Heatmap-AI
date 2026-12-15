"""Model training orchestrator for HEATMAP AI Phase 3.5B & 3.6 models.

Trains and evaluates:
  - Regression (`land_surface_temp_c`):
      * MeanRegressor (DummyRegressor strategy="mean")
      * LinearRegression
      * RandomForestRegressor
      * XGBRegressor (Phase 3.6)
  - Classification (`priority_level`):
      * DummyClassifier (strategy="most_frequent")
      * RandomForestClassifier
      * XGBClassifier (Phase 3.6, experimental)

Trained models are NOT integrated into production FastAPI routes here.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import LabelEncoder
from xgboost import XGBClassifier, XGBRegressor

from app.services.dataset_splitting import SplitConfig
from app.services.feature_engineering import FeatureEngineeringConfig
from app.services.ml_data_prep import LabelProvenance, PreparedMLData, prepare_ml_datasets
from app.services.ml_evaluation import (
    compare_against_baseline,
    evaluate_classification,
    evaluate_regression,
)
from app.services.ml_serialization import build_experiment_metadata, save_model_artifact


@dataclass(frozen=True)
class XGBoostConfig:
    """Reproducible hyperparameter configuration for XGBoost models."""

    n_estimators: int = 100
    max_depth: int = 5
    learning_rate: float = 0.08
    subsample: float = 0.8
    colsample_bytree: float = 0.8
    random_state: int = 42


class EncodedXGBClassifier(BaseEstimator, ClassifierMixin):
    """Label-encoding wrapper around XGBClassifier for string heat-category labels."""

    def __init__(
        self,
        *,
        n_estimators: int = 100,
        max_depth: int = 5,
        learning_rate: float = 0.08,
        subsample: float = 0.8,
        colsample_bytree: float = 0.8,
        reg_alpha: float = 0.0,
        reg_lambda: float = 1.0,
        random_state: int = 42,
    ) -> None:
        self.n_estimators = n_estimators
        self.max_depth = max_depth
        self.learning_rate = learning_rate
        self.subsample = subsample
        self.colsample_bytree = colsample_bytree
        self.reg_alpha = reg_alpha
        self.reg_lambda = reg_lambda
        self.random_state = random_state

    def fit(self, X: Any, y: Any) -> "EncodedXGBClassifier":
        self._encoder = LabelEncoder()
        y_enc = self._encoder.fit_transform(np.asarray(y))
        self._xgb = XGBClassifier(
            n_estimators=self.n_estimators,
            max_depth=self.max_depth,
            learning_rate=self.learning_rate,
            subsample=self.subsample,
            colsample_bytree=self.colsample_bytree,
            reg_alpha=self.reg_alpha,
            reg_lambda=self.reg_lambda,
            random_state=self.random_state,
            n_jobs=1,
            verbosity=0,
            eval_metric="mlogloss",
        )
        self._xgb.fit(X, y_enc)
        self.classes_ = self._encoder.classes_
        return self

    def predict(self, X: Any) -> np.ndarray:
        preds_enc = self._xgb.predict(X)
        return self._encoder.inverse_transform(np.asarray(preds_enc, dtype=int))

    def predict_proba(self, X: Any) -> np.ndarray:
        return self._xgb.predict_proba(X)


@dataclass(frozen=True)
class TrainedModelResult:
    """Single trained model with evaluation metrics, timing, baseline delta, and metadata."""

    model_name: str
    model: Any
    metrics: dict[str, Any]
    baseline_comparison: dict[str, float]
    metadata: dict[str, Any]
    train_time_ms: float = 0.0
    inference_time_ms: float = 0.0
    artifact_path: Path | None = None
    meta_path: Path | None = None


@dataclass(frozen=True)
class ExperimentSuiteResult:
    """Complete reproducible experiment output across all candidate models."""

    prepared_data: PreparedMLData
    models: dict[str, TrainedModelResult]


def build_comparison_table(suite: ExperimentSuiteResult) -> list[dict[str, Any]]:
    """Return a structured fair-comparison summary across all models in a suite."""
    rows: list[dict[str, Any]] = []
    for name, res in suite.models.items():
        row: dict[str, Any] = {
            "model_name": name,
            "train_time_ms": res.train_time_ms,
            "inference_time_ms": res.inference_time_ms,
        }
        if suite.prepared_data.task == "lst_regression":
            row.update(
                {
                    "mae": res.metrics["mae"],
                    "rmse": res.metrics["rmse"],
                    "r2": res.metrics["r2"],
                }
            )
        else:
            row.update(
                {
                    "accuracy": res.metrics["accuracy"],
                    "macro_f1": res.metrics["macro_f1"],
                }
            )
        rows.append(row)
    return rows


def run_regression_experiment(
    records: Sequence[Mapping[str, Any]],
    *,
    split_config: SplitConfig | None = None,
    fe_config: FeatureEngineeringConfig | None = None,
    real_training_only: bool = True,
    random_seed: int = 42,
    rf_n_estimators: int = 100,
    rf_max_depth: int | None = 8,
    xgb_config: XGBoostConfig | None = None,
    artifact_dir: str | Path | None = None,
) -> ExperimentSuiteResult:
    """Train and evaluate MeanRegressor, LinearRegression, RandomForestRegressor, and XGBRegressor."""
    scfg = split_config or SplitConfig(strategy="spatial_block", random_seed=random_seed)
    fcfg = fe_config or FeatureEngineeringConfig(task="lst_regression", scale_features=True)
    if fcfg.task != "lst_regression":
        raise ValueError("Regression experiment requires FeatureEngineeringConfig(task='lst_regression').")

    xcfg = xgb_config or XGBoostConfig(random_state=random_seed)

    prepared = prepare_ml_datasets(
        records,
        split_config=scfg,
        fe_config=fcfg,
        real_training_only=real_training_only,
    )

    X_train, y_train = prepared.train.X, prepared.train.y
    X_test, y_test = prepared.test.X, prepared.test.y

    candidates: list[tuple[str, Any, dict[str, Any]]] = [
        ("mean_regressor", DummyRegressor(strategy="mean"), {"strategy": "mean"}),
        ("linear_regression", LinearRegression(), {}),
        (
            "random_forest_regressor",
            RandomForestRegressor(
                n_estimators=rf_n_estimators,
                max_depth=rf_max_depth,
                random_state=random_seed,
            ),
            {
                "n_estimators": rf_n_estimators,
                "max_depth": rf_max_depth,
                "random_state": random_seed,
            },
        ),
        (
            "xgboost_regressor",
            XGBRegressor(
                n_estimators=xcfg.n_estimators,
                max_depth=xcfg.max_depth,
                learning_rate=xcfg.learning_rate,
                subsample=xcfg.subsample,
                colsample_bytree=xcfg.colsample_bytree,
                random_state=xcfg.random_state,
                n_jobs=1,
                verbosity=0,
            ),
            {
                "n_estimators": xcfg.n_estimators,
                "max_depth": xcfg.max_depth,
                "learning_rate": xcfg.learning_rate,
                "subsample": xcfg.subsample,
                "colsample_bytree": xcfg.colsample_bytree,
                "random_state": xcfg.random_state,
            },
        ),
    ]

    results: dict[str, TrainedModelResult] = {}
    baseline_metrics: dict[str, Any] | None = None

    for name, estimator, params in candidates:
        t0 = time.perf_counter()
        estimator.fit(X_train, y_train)
        train_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        t1 = time.perf_counter()
        preds = estimator.predict(X_test)
        infer_ms = round((time.perf_counter() - t1) * 1000.0, 3)

        metrics = evaluate_regression(y_test, preds)
        if baseline_metrics is None:
            baseline_metrics = metrics
        delta = compare_against_baseline(metrics, baseline_metrics, task="lst_regression")

        meta = build_experiment_metadata(
            task="lst_regression",
            target_name=prepared.target_name,
            label_provenance=None,
            label_provenance_note=prepared.label_provenance_note,
            feature_names=prepared.train.feature_names,
            split_strategy=scfg.strategy,
            random_seed=random_seed,
            is_synthetic_experiment=prepared.is_synthetic_experiment,
            train_summary=prepared.split_result.train_summary,
            test_summary=prepared.split_result.test_summary,
            metrics=metrics,
            baseline_comparison=delta,
            hyperparameters=params,
        )
        meta["train_time_ms"] = train_ms
        meta["inference_time_ms"] = infer_ms

        art_path, meta_path = (None, None)
        if artifact_dir is not None:
            art_path, meta_path = save_model_artifact(
                artifact_dir,
                name,
                model=estimator,
                pipeline=prepared.pipeline,
                metadata=meta,
            )

        results[name] = TrainedModelResult(
            model_name=name,
            model=estimator,
            metrics=metrics,
            baseline_comparison=delta,
            metadata=meta,
            train_time_ms=train_ms,
            inference_time_ms=infer_ms,
            artifact_path=art_path,
            meta_path=meta_path,
        )

    return ExperimentSuiteResult(prepared_data=prepared, models=results)


def run_classification_experiment(
    records: Sequence[Mapping[str, Any]],
    *,
    label_provenance: LabelProvenance,
    split_config: SplitConfig | None = None,
    fe_config: FeatureEngineeringConfig | None = None,
    real_training_only: bool = True,
    random_seed: int = 42,
    rf_n_estimators: int = 100,
    rf_max_depth: int | None = 8,
    xgb_config: XGBoostConfig | None = None,
    include_xgboost_experimental: bool = True,
    artifact_dir: str | Path | None = None,
) -> ExperimentSuiteResult:
    """Train and evaluate DummyClassifier, RandomForestClassifier, and experimental XGBClassifier."""
    scfg = split_config or SplitConfig(strategy="spatial_block", random_seed=random_seed)
    fcfg = fe_config or FeatureEngineeringConfig(
        task="heat_classification",
        allow_lst_in_classification=True,
    )
    if fcfg.task != "heat_classification":
        raise ValueError(
            "Classification experiment requires FeatureEngineeringConfig(task='heat_classification')."
        )

    xcfg = xgb_config or XGBoostConfig(random_state=random_seed)

    prepared = prepare_ml_datasets(
        records,
        split_config=scfg,
        fe_config=fcfg,
        real_training_only=real_training_only,
        label_provenance=label_provenance,
    )

    X_train, y_train = prepared.train.X, prepared.train.y
    X_test, y_test = prepared.test.X, prepared.test.y
    all_labels = sorted(set(np.asarray(y_train).tolist()) | set(np.asarray(y_test).tolist()))

    candidates: list[tuple[str, Any, dict[str, Any], bool]] = [
        (
            "dummy_classifier",
            DummyClassifier(strategy="most_frequent", random_state=random_seed),
            {"strategy": "most_frequent", "random_state": random_seed},
            False,
        ),
        (
            "random_forest_classifier",
            RandomForestClassifier(
                n_estimators=rf_n_estimators,
                max_depth=rf_max_depth,
                class_weight="balanced",
                random_state=random_seed,
            ),
            {
                "n_estimators": rf_n_estimators,
                "max_depth": rf_max_depth,
                "class_weight": "balanced",
                "random_state": random_seed,
            },
            False,
        ),
    ]
    if include_xgboost_experimental:
        candidates.append(
            (
                "xgboost_classifier",
                EncodedXGBClassifier(
                    n_estimators=xcfg.n_estimators,
                    max_depth=xcfg.max_depth,
                    learning_rate=xcfg.learning_rate,
                    subsample=xcfg.subsample,
                    colsample_bytree=xcfg.colsample_bytree,
                    random_state=xcfg.random_state,
                ),
                {
                    "n_estimators": xcfg.n_estimators,
                    "max_depth": xcfg.max_depth,
                    "learning_rate": xcfg.learning_rate,
                    "subsample": xcfg.subsample,
                    "colsample_bytree": xcfg.colsample_bytree,
                    "random_state": xcfg.random_state,
                },
                True,
            )
        )

    results: dict[str, TrainedModelResult] = {}
    baseline_metrics: dict[str, Any] | None = None

    for name, estimator, params, is_experimental in candidates:
        t0 = time.perf_counter()
        estimator.fit(X_train, y_train)
        train_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        t1 = time.perf_counter()
        preds = estimator.predict(X_test)
        infer_ms = round((time.perf_counter() - t1) * 1000.0, 3)

        metrics = evaluate_classification(y_test, preds, labels=all_labels)
        if baseline_metrics is None:
            baseline_metrics = metrics
        delta = compare_against_baseline(metrics, baseline_metrics, task="heat_classification")

        meta = build_experiment_metadata(
            task="heat_classification",
            target_name=prepared.target_name,
            label_provenance=prepared.label_provenance,
            label_provenance_note=prepared.label_provenance_note,
            feature_names=prepared.train.feature_names,
            split_strategy=scfg.strategy,
            random_seed=random_seed,
            is_synthetic_experiment=prepared.is_synthetic_experiment,
            train_summary=prepared.split_result.train_summary,
            test_summary=prepared.split_result.test_summary,
            metrics=metrics,
            baseline_comparison=delta,
            hyperparameters=params,
        )
        meta["is_experimental"] = is_experimental
        meta["train_time_ms"] = train_ms
        meta["inference_time_ms"] = infer_ms

        art_path, meta_path = (None, None)
        if artifact_dir is not None:
            art_path, meta_path = save_model_artifact(
                artifact_dir,
                name,
                model=estimator,
                pipeline=prepared.pipeline,
                metadata=meta,
            )

        results[name] = TrainedModelResult(
            model_name=name,
            model=estimator,
            metrics=metrics,
            baseline_comparison=delta,
            metadata=meta,
            train_time_ms=train_ms,
            inference_time_ms=infer_ms,
            artifact_path=art_path,
            meta_path=meta_path,
        )

    return ExperimentSuiteResult(prepared_data=prepared, models=results)
