"""Phase 3.9 — Model Explainability using SHAP (TreeExplainer).

Supports tree-based regression and classification models (`RandomForestRegressor`,
`RandomForestClassifier`, `XGBRegressor`, `XGBClassifier`, `EncodedXGBClassifier`,
and `sklearn.pipeline.Pipeline` wrapping them).

Scientific safeguards:
  - SHAP describes model behaviour, not physical causality.
  - Correlated urban-heat features (NDVI, NDBI, vegetation_pct, built_up_pct)
    share attribution mass under collinearity.
  - Synthetic experiments and rule-derived proxy classification labels are
    explicitly flagged in all outputs and plots.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from html import escape
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.pipeline import Pipeline
from xgboost import XGBClassifier, XGBRegressor

from app.services.ml_training import EncodedXGBClassifier

SUPPORTED_TREE_TYPES = (
    RandomForestRegressor,
    RandomForestClassifier,
    XGBRegressor,
    XGBClassifier,
)

FEATURE_UNITS: dict[str, str] = {
    "land_surface_temp_c": "°C",
    "ndvi": "unitless",
    "ndbi": "unitless",
    "vegetation_pct": "%",
    "built_up_pct": "%",
    "vegetation_deficit_pct": "%",
    "other_cover_pct": "%",
    "built_to_veg_ratio": "ratio",
    "ndbi_ndvi_diff": "unitless",
    "zone_area_km2": "km²",
    "zone_perimeter_km": "km",
    "zone_compactness": "unitless",
    "air_temp_c": "°C",
    "relative_humidity_pct": "%",
    "wind_speed_mps": "m/s",
}


class UnsupportedExplainabilityModelError(TypeError):
    """Raised when a model does not support TreeExplainer."""


@dataclass(frozen=True)
class ShapExplanationReport:
    """Structured SHAP explainability output with scientific provenance."""

    model_name: str
    task: str
    feature_names: list[str]
    is_synthetic_experiment: bool
    label_provenance: str | None
    scientific_warnings: list[str]
    global_importance: list[dict[str, Any]]
    per_prediction: list[dict[str, Any]]
    saved_files: list[str]


def _unwrap_model_and_transform_X(
    model: Any,
    X: pd.DataFrame,
) -> tuple[Any, np.ndarray, list[str] | None]:
    """Unwrap sklearn Pipeline / EncodedXGBClassifier while preserving feature names."""
    if model is None:
        raise UnsupportedExplainabilityModelError("Model is None; cannot run TreeExplainer.")

    X_eval = X.to_numpy(dtype=float)
    target_model = model

    if isinstance(target_model, Pipeline):
        if "estimator" in target_model.named_steps:
            pre_steps = target_model[:-1]
            if len(pre_steps) > 0:
                X_eval = np.asarray(pre_steps.transform(X), dtype=float)
            target_model = target_model.named_steps["estimator"]
        else:
            target_model = target_model.steps[-1][1]

    class_names: list[str] | None = None
    if isinstance(target_model, EncodedXGBClassifier):
        if not hasattr(target_model, "_xgb") or not hasattr(target_model, "_encoder"):
            raise UnsupportedExplainabilityModelError(
                "EncodedXGBClassifier must be fitted before SHAP explanation."
            )
        class_names = [str(c) for c in target_model._encoder.classes_]
        target_model = target_model._xgb

    if not isinstance(target_model, SUPPORTED_TREE_TYPES):
        raise UnsupportedExplainabilityModelError(
            f"Model type '{type(target_model).__name__}' does not support TreeExplainer. "
            "Supported: RandomForestRegressor, RandomForestClassifier, XGBRegressor, XGBClassifier."
        )

    if class_names is None and hasattr(target_model, "classes_"):
        class_names = [str(c) for c in target_model.classes_]

    return target_model, X_eval, class_names


def _build_warnings(
    *,
    is_synthetic_experiment: bool,
    label_provenance: str | None,
) -> list[str]:
    warnings = [
        "SHAP values describe model behaviour on the supplied features, not physical causality.",
        "Correlated urban-heat features (NDVI, NDBI, vegetation_pct, built_up_pct) share attribution mass under collinearity.",
    ]
    if is_synthetic_experiment:
        warnings.append(
            "SYNTHETIC DATA: Explanations were generated from synthetic fixtures, not real satellite observations."
        )
    if label_provenance == "rule_based_proxy":
        warnings.append(
            "PROXY LABELS: Classification explanations reflect imitation of weighted_rule_based scoring rules, not independent scientific discovery."
        )
    return warnings


def _normalize_shap_array(
    raw_shap: Any,
    *,
    is_classifier: bool,
    n_samples: int,
    n_features: int,
) -> np.ndarray:
    """Normalize TreeExplainer output to (n_samples, n_features) or (n_samples, n_features, n_classes)."""
    if not is_classifier:
        arr = np.asarray(raw_shap, dtype=float)
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)
        return arr

    if isinstance(raw_shap, list):
        # List of (n_samples, n_features) arrays, one per class
        stacked = np.stack([np.asarray(c, dtype=float) for c in raw_shap], axis=-1)
        return stacked

    arr = np.asarray(raw_shap, dtype=float)
    if arr.ndim == 2:
        # Binary classifier returning single (n_samples, n_features) array
        return np.stack([-arr, arr], axis=-1)
    if arr.ndim == 3 and arr.shape[0] != n_samples and arr.shape[1] == n_samples:
        # (n_classes, n_samples, n_features) -> (n_samples, n_features, n_classes)
        return np.transpose(arr, (1, 2, 0))
    return arr


def _write_importance_svg(
    global_importance: Sequence[Mapping[str, Any]],
    model_name: str,
    banner: str,
    out_path: Path,
) -> None:
    width, height = 680, max(260, 120 + len(global_importance) * 34)
    ox, oy, pw = 210, 88, 390
    max_val = max((float(item["mean_abs_shap"]) for item in global_importance), default=1.0)
    if max_val <= 0:
        max_val = 1.0

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" style="font-family: Inter, Segoe UI, Arial, sans-serif; background:#ffffff;">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="24" y="28" font-size="15" font-weight="700" fill="#111827">SHAP Global Feature Importance — {escape(model_name)}</text>',
        f'<text x="24" y="46" font-size="10.5" fill="#6b7280">{escape(banner)}</text>',
    ]
    for idx, item in enumerate(global_importance):
        y = oy + idx * 34
        val = float(item["mean_abs_shap"])
        bw = max(2.0, (val / max_val) * pw)
        lbl = f"{item['feature']} ({item['unit']})"
        lines.append(
            f'<text x="{ox - 10}" y="{y + 15}" text-anchor="end" font-size="11" font-weight="600" fill="#1f2937">{escape(lbl)}</text>'
        )
        lines.append(
            f'<rect x="{ox}" y="{y + 2}" width="{bw:.1f}" height="20" rx="3" fill="#2563eb"/>'
        )
        lines.append(
            f'<text x="{ox + bw + 8:.1f}" y="{y + 16}" font-size="10.5" fill="#374151">{val:.4f}</text>'
        )
    lines.append("</svg>")
    out_path.write_text("\n".join(lines), encoding="utf-8")


def _write_summary_beeswarm_svg(
    shap_2d: np.ndarray,
    X_raw: pd.DataFrame,
    global_importance: Sequence[Mapping[str, Any]],
    model_name: str,
    banner: str,
    out_path: Path,
) -> None:
    features_ordered = [item["feature"] for item in global_importance]
    col_indices = [list(X_raw.columns).index(f) for f in features_ordered]
    width, height = 700, max(280, 125 + len(features_ordered) * 34)
    ox, oy, pw = 210, 88, 430
    max_abs = float(np.max(np.abs(shap_2d))) if shap_2d.size else 1.0
    if max_abs <= 0:
        max_abs = 1.0
    zero_x = ox + pw / 2.0

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" style="font-family: Inter, Segoe UI, Arial, sans-serif; background:#ffffff;">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="24" y="28" font-size="15" font-weight="700" fill="#111827">SHAP Summary Plot — {escape(model_name)}</text>',
        f'<text x="24" y="46" font-size="10.5" fill="#6b7280">{escape(banner)}</text>',
        f'<line x1="{zero_x:.1f}" y1="{oy - 6}" x2="{zero_x:.1f}" y2="{oy + len(features_ordered) * 34}" stroke="#9ca3af" stroke-dasharray="4,3"/>',
    ]

    for row_i, (fname, col_idx) in enumerate(zip(features_ordered, col_indices)):
        cy = oy + row_i * 34 + 14
        lines.append(
            f'<text x="{ox - 10}" y="{cy + 4}" text-anchor="end" font-size="11" font-weight="600" fill="#1f2937">{escape(fname)}</text>'
        )
        fvals = X_raw.iloc[:, col_idx].to_numpy(dtype=float)
        fmin, fmax = float(np.min(fvals)), float(np.max(fvals))
        fspan = (fmax - fmin) if fmax > fmin else 1.0

        for s_i in range(shap_2d.shape[0]):
            sv = float(shap_2d[s_i, col_idx])
            px = zero_x + (sv / max_abs) * (pw * 0.46)
            norm_v = (float(fvals[s_i]) - fmin) / fspan
            # Blue (low feature) to Red (high feature)
            r_c = int(37 + (220 - 37) * norm_v)
            b_c = int(235 + (38 - 235) * norm_v)
            color = f"#{r_c:02x}45{b_c:02x}"
            jitter = ((s_i % 5) - 2) * 2.4
            lines.append(
                f'<circle cx="{px:.1f}" cy="{cy + jitter:.1f}" r="3.6" fill="{color}" fill-opacity="0.82" stroke="#ffffff" stroke-width="0.6"/>'
            )

    lines.append(
        f'<text x="{zero_x:.1f}" y="{height - 14}" text-anchor="middle" font-size="10.5" fill="#374151">SHAP value (impact on model output; blue=low feature, red=high feature)</text>'
    )
    lines.append("</svg>")
    out_path.write_text("\n".join(lines), encoding="utf-8")


def _write_individual_explanation_svg(
    prediction_entry: Mapping[str, Any],
    model_name: str,
    banner: str,
    out_path: Path,
) -> None:
    contribs = prediction_entry["contributions"]
    width, height = 700, max(280, 130 + len(contribs) * 32)
    ox, oy, pw = 210, 92, 390
    max_abs = max((abs(float(c["shap_value"])) for c in contribs), default=1.0)
    if max_abs <= 0:
        max_abs = 1.0
    zero_x = ox + pw / 2.0

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" style="font-family: Inter, Segoe UI, Arial, sans-serif; background:#ffffff;">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="24" y="28" font-size="15" font-weight="700" fill="#111827">Individual SHAP Explanation ({escape(str(prediction_entry["zone_id"]))}) — {escape(model_name)}</text>',
        f'<text x="24" y="46" font-size="10.5" fill="#6b7280">{escape(banner)} · pred={escape(str(prediction_entry["predicted_value"]))}</text>',
        f'<line x1="{zero_x:.1f}" y1="{oy - 6}" x2="{zero_x:.1f}" y2="{oy + len(contribs) * 32}" stroke="#9ca3af" stroke-dasharray="4,3"/>',
    ]
    for i, c in enumerate(contribs):
        y = oy + i * 32
        sv = float(c["shap_value"])
        bw = max(2.0, (abs(sv) / max_abs) * (pw * 0.45))
        bx = zero_x if sv >= 0 else zero_x - bw
        fill = "#dc2626" if sv >= 0 else "#2563eb"
        lbl = f"{c['feature']}={c['feature_value']:.3g} {c['unit']}"
        lines.append(
            f'<text x="{ox - 10}" y="{y + 15}" text-anchor="end" font-size="10.5" font-weight="600" fill="#1f2937">{escape(lbl)}</text>'
        )
        lines.append(
            f'<rect x="{bx:.1f}" y="{y + 2}" width="{bw:.1f}" height="18" rx="3" fill="{fill}"/>'
        )
        tx = bx + bw + 6 if sv >= 0 else bx - 6
        anchor = "start" if sv >= 0 else "end"
        lines.append(
            f'<text x="{tx:.1f}" y="{y + 15}" text-anchor="{anchor}" font-size="10" fill="#374151">{sv:+.4f}</text>'
        )
    lines.append("</svg>")
    out_path.write_text("\n".join(lines), encoding="utf-8")


def explain_with_shap(
    model: Any,
    X: pd.DataFrame,
    *,
    model_name: str,
    task: str,
    zone_ids: Sequence[str] | None = None,
    is_synthetic_experiment: bool = False,
    label_provenance: str | None = None,
    output_dir: str | Path | None = None,
    individual_index: int = 0,
) -> ShapExplanationReport:
    """Compute TreeExplainer SHAP global + per-prediction explanations and SVG plots."""
    if X.empty:
        raise ValueError("Input feature DataFrame X must not be empty.")

    target_model, X_eval, class_names = _unwrap_model_and_transform_X(model, X)
    feature_names = list(X.columns)
    n_samples, n_features = X_eval.shape
    is_classifier = task == "heat_classification"

    explainer = shap.TreeExplainer(target_model)
    raw_shap = explainer.shap_values(X_eval)
    shap_norm = _normalize_shap_array(
        raw_shap,
        is_classifier=is_classifier,
        n_samples=n_samples,
        n_features=n_features,
    )

    if is_classifier:
        preds = model.predict(X)
        # Map each sample's predicted class to its class index
        if class_names is None:
            raise UnsupportedExplainabilityModelError("Classifier missing class labels.")
        class_to_idx = {c: idx for idx, c in enumerate(class_names)}
        pred_indices = [class_to_idx[str(p)] for p in preds]
        # 2D matrix of SHAP values for each sample's predicted class
        shap_2d = np.array(
            [shap_norm[i, :, c_idx] for i, c_idx in enumerate(pred_indices)],
            dtype=float,
        )
        mean_abs = np.mean(np.abs(shap_norm), axis=(0, 2))
        exp_vals = np.asarray(explainer.expected_value, dtype=float).ravel()
    else:
        preds = np.asarray(model.predict(X), dtype=float)
        shap_2d = shap_norm
        mean_abs = np.mean(np.abs(shap_2d), axis=0)
        exp_val = float(np.asarray(explainer.expected_value, dtype=float).ravel()[0])

    # Global feature importance ranked descending
    order = np.argsort(-mean_abs)
    global_importance = [
        {
            "rank": rank + 1,
            "feature": feature_names[int(idx)],
            "unit": FEATURE_UNITS.get(feature_names[int(idx)], "unitless"),
            "mean_abs_shap": round(float(mean_abs[int(idx)]), 6),
        }
        for rank, idx in enumerate(order)
    ]

    zids = list(zone_ids) if zone_ids is not None else [f"sample_{i}" for i in range(n_samples)]
    per_prediction: list[dict[str, Any]] = []
    for i in range(n_samples):
        row_shap = shap_2d[i]
        row_order = np.argsort(-np.abs(row_shap))
        contribs = []
        pos_drivers = []
        neg_drivers = []
        for f_idx in row_order:
            fname = feature_names[int(f_idx)]
            sv = float(row_shap[int(f_idx)])
            fval = float(X.iloc[i, int(f_idx)])
            direction = "positive" if sv > 1e-9 else "negative" if sv < -1e-9 else "neutral"
            entry = {
                "feature": fname,
                "unit": FEATURE_UNITS.get(fname, "unitless"),
                "feature_value": round(fval, 6),
                "shap_value": round(sv, 6),
                "direction": direction,
            }
            contribs.append(entry)
            if direction == "positive":
                pos_drivers.append(f"{fname} ({sv:+.4f})")
            elif direction == "negative":
                neg_drivers.append(f"{fname} ({sv:+.4f})")

        base_val = (
            float(exp_vals[pred_indices[i]]) if is_classifier else exp_val
        )
        pred_val: Any = str(preds[i]) if is_classifier else round(float(preds[i]), 6)
        per_prediction.append(
            {
                "index": i,
                "zone_id": zids[i],
                "predicted_value": pred_val,
                "base_value": round(base_val, 6),
                "positive_drivers": pos_drivers,
                "negative_drivers": neg_drivers,
                "contributions": contribs,
            }
        )

    warnings = _build_warnings(
        is_synthetic_experiment=is_synthetic_experiment,
        label_provenance=label_provenance,
    )

    saved_files: list[str] = []
    if output_dir is not None:
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        banner = (
            "SYNTHETIC EXPERIMENT · MODEL BEHAVIOUR ONLY (NOT CAUSALITY)"
            if is_synthetic_experiment
            else "OBSERVED SATELLITE EXPERIMENT · MODEL BEHAVIOUR ONLY (NOT CAUSALITY)"
        )
        if label_provenance == "rule_based_proxy":
            banner += " · RULE-DERIVED PROXY LABELS"

        json_path = out / "shap_explanations.json"
        json_payload = {
            "model_name": model_name,
            "task": task,
            "feature_names": feature_names,
            "is_synthetic_experiment": is_synthetic_experiment,
            "label_provenance": label_provenance,
            "scientific_warnings": warnings,
            "global_importance": global_importance,
            "per_prediction": per_prediction,
        }
        json_path.write_text(json.dumps(json_payload, indent=2), encoding="utf-8")

        imp_svg = out / "shap_feature_importance.svg"
        sum_svg = out / "shap_summary_plot.svg"
        ind_svg = out / "shap_individual_explanation.svg"

        _write_importance_svg(global_importance, model_name, banner, imp_svg)
        _write_summary_beeswarm_svg(shap_2d, X, global_importance, model_name, banner, sum_svg)
        sel_idx = min(max(0, individual_index), len(per_prediction) - 1)
        _write_individual_explanation_svg(per_prediction[sel_idx], model_name, banner, ind_svg)

        saved_files = [str(p) for p in (json_path, imp_svg, sum_svg, ind_svg)]

    return ShapExplanationReport(
        model_name=model_name,
        task=task,
        feature_names=feature_names,
        is_synthetic_experiment=is_synthetic_experiment,
        label_provenance=label_provenance,
        scientific_warnings=warnings,
        global_importance=global_importance,
        per_prediction=per_prediction,
        saved_files=saved_files,
    )
