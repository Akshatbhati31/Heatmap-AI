"""Model evaluation module for HEATMAP AI regression and classification baselines."""

from __future__ import annotations

import math
from typing import Any, Sequence

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_recall_fscore_support,
    precision_score,
    r2_score,
    recall_score,
)


def evaluate_regression(
    y_true: Sequence[float] | np.ndarray,
    y_pred: Sequence[float] | np.ndarray,
) -> dict[str, float]:
    """Compute MAE, RMSE, and R^2 for continuous LST predictions."""
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    mae = float(mean_absolute_error(yt, yp))
    rmse = float(math.sqrt(mean_squared_error(yt, yp)))
    r2 = float(r2_score(yt, yp)) if len(yt) >= 2 and np.std(yt) > 0 else 0.0
    return {
        "mae": round(mae, 6),
        "rmse": round(rmse, 6),
        "r2": round(r2, 6),
    }


def evaluate_classification(
    y_true: Sequence[str] | np.ndarray,
    y_pred: Sequence[str] | np.ndarray,
    *,
    labels: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Compute Accuracy, Macro-F1, Macro-Precision, Macro-Recall, and confusion matrix."""
    yt = np.asarray(y_true)
    yp = np.asarray(y_pred)
    label_list = list(labels) if labels is not None else sorted(set(yt.tolist()) | set(yp.tolist()))

    acc = float(accuracy_score(yt, yp))
    macro_f1 = float(f1_score(yt, yp, labels=label_list, average="macro", zero_division=0))
    macro_prec = float(precision_score(yt, yp, labels=label_list, average="macro", zero_division=0))
    macro_rec = float(recall_score(yt, yp, labels=label_list, average="macro", zero_division=0))
    cm = confusion_matrix(yt, yp, labels=label_list).tolist()

    return {
        "accuracy": round(acc, 6),
        "macro_f1": round(macro_f1, 6),
        "macro_precision": round(macro_prec, 6),
        "macro_recall": round(macro_rec, 6),
        "labels": label_list,
        "confusion_matrix": cm,
    }


def compare_against_baseline(
    model_metrics: dict[str, Any],
    baseline_metrics: dict[str, Any],
    *,
    task: str,
) -> dict[str, float]:
    """Compute metric deltas relative to the simple baseline."""
    if task == "lst_regression":
        return {
            "mae_improvement": round(baseline_metrics["mae"] - model_metrics["mae"], 6),
            "rmse_improvement": round(baseline_metrics["rmse"] - model_metrics["rmse"], 6),
            "r2_delta": round(model_metrics["r2"] - baseline_metrics["r2"], 6),
        }
    return {
        "accuracy_delta": round(model_metrics["accuracy"] - baseline_metrics["accuracy"], 6),
        "macro_f1_delta": round(model_metrics["macro_f1"] - baseline_metrics["macro_f1"], 6),
    }


def compute_residual_diagnostics(
    y_true: Sequence[float] | np.ndarray,
    y_pred: Sequence[float] | np.ndarray,
) -> dict[str, float]:
    """Compute residual distribution summary (actual - predicted)."""
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    res = yt - yp
    q25, med, q75 = np.quantile(res, [0.25, 0.5, 0.75])
    return {
        "mean": round(float(np.mean(res)), 6),
        "std": round(float(np.std(res, ddof=1)) if len(res) > 1 else 0.0, 6),
        "min": round(float(np.min(res)), 6),
        "q25": round(float(q25), 6),
        "median": round(float(med), 6),
        "q75": round(float(q75), 6),
        "max": round(float(np.max(res)), 6),
        "iqr": round(float(q75 - q25), 6),
    }


def evaluate_classification_per_class(
    y_true: Sequence[str] | np.ndarray,
    y_pred: Sequence[str] | np.ndarray,
    *,
    labels: Sequence[str] | None = None,
) -> dict[str, dict[str, float | int]]:
    """Compute precision, recall, F1, and support for each class."""
    yt = np.asarray(y_true)
    yp = np.asarray(y_pred)
    label_list = list(labels) if labels is not None else sorted(set(yt.tolist()) | set(yp.tolist()))
    prec, rec, f1, sup = precision_recall_fscore_support(
        yt, yp, labels=label_list, zero_division=0
    )
    return {
        str(lbl): {
            "precision": round(float(p), 6),
            "recall": round(float(r), 6),
            "f1": round(float(f), 6),
            "support": int(s),
        }
        for lbl, p, r, f, s in zip(label_list, prec, rec, f1, sup)
    }
