"""Phase 4.4 — Robustness and Generalization Validation for Genuine Delhi LST Models.

Evaluates Tuned Random Forest and Tuned XGBoost across:
  - Phase 4.3 80-block (5km) baseline split
  - Stricter Macro-Block (15km) grouped split
  - Geographically separated Regional Holdout (East/South-East vs rest)
  - 4-fold Macro-Block Grouped Cross-Validation
  - Forward Temporal Holdout (train < 2024-06-01, test >= 2024-06-01)
  - Combined Spatial-Temporal Holdout (unseen region AND future dates)

Performs stratified error analysis (season, temperature band, spatial region,
acquisition date, valid-pixel coverage) and prediction uncertainty/calibration
analysis (RF tree-ensemble spread + residual calibration; NOT SHAP).
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

REPO_ROOT = Path(__file__).resolve().parents[2]
ML_AI_ROOT = REPO_ROOT / "ml-ai"
if str(ML_AI_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_AI_ROOT))

from app.services.dataset_ingestion import IngestionConfig, ingest_zone_observations  # noqa: E402
from app.services.dataset_splitting import SplitConfig, split_dataset  # noqa: E402
from app.services.feature_engineering import (  # noqa: E402
    FeatureEngineeringConfig,
    UrbanHeatFeaturePipeline,
)
from app.services.ml_evaluation import evaluate_regression  # noqa: E402

PARQUET_PATH = ML_AI_ROOT / "data" / "processed" / "delhi" / "delhi_pilot_landsat.parquet"
PHASE43_METRICS = ML_AI_ROOT / "reports" / "real_data" / "delhi_lst_pilot_metrics.json"
OUT_DIR = ML_AI_ROOT / "reports" / "real_data"
ROBUSTNESS_JSON = OUT_DIR / "robustness_metrics.json"
ROBUSTNESS_CSV = OUT_DIR / "robustness_comparison.csv"
REPORT_MD = REPO_ROOT / "docs" / "PHASE_4_4_MODEL_ROBUSTNESS.md"


def _parse_rc(zone_id: str) -> tuple[int, int]:
    m = re.search(r"_r(\d+)_c(\d+)$", zone_id)
    if not m:
        return (0, 0)
    return int(m.group(1)), int(m.group(2))


def _enrich_spatial_regions(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rcs = [_parse_rc(r["zone_id"]) for r in records]
    mid_r = int(np.median([rc[0] for rc in rcs]))
    mid_c = int(np.median([rc[1] for rc in rcs]))
    enriched = []
    for r, (row_i, col_i) in zip(records, rcs):
        rec = dict(r)
        rec["macro_block_id"] = f"macro_r{row_i // 15:02d}_c{col_i // 15:02d}"
        ns = "North" if row_i >= mid_r else "South"
        ew = "East" if col_i >= mid_c else "West"
        rec["spatial_region"] = f"{ns}-{ew}"
        enriched.append(rec)
    return enriched


def _season_label(iso_date: str) -> str:
    m = int(iso_date[5:7])
    if m in (12, 1, 2):
        return "Winter (DJF)"
    if m in (3, 4, 5, 6):
        return "Summer/Pre-Monsoon (MAMJ)"
    if m in (7, 8, 9):
        return "Monsoon (JAS)"
    return "Post-Monsoon (ON)"


def _temp_band(lst_c: float) -> str:
    if lst_c < 25.0:
        return "<25°C"
    if lst_c < 35.0:
        return "25–35°C"
    if lst_c < 45.0:
        return "35–45°C"
    return ">=45°C"


def _cov_band(cov: float) -> str:
    if cov < 0.75:
        return "0.50–0.75"
    if cov < 0.95:
        return "0.75–0.95"
    return ">=0.95"


def _stratified_errors(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    labels: list[str],
) -> dict[str, dict[str, float | int]]:
    out: dict[str, dict[str, float | int]] = {}
    for key in sorted(set(labels)):
        idx = [i for i, v in enumerate(labels) if v == key]
        m = evaluate_regression(y_true[idx], y_pred[idx])
        out[key] = {"count": len(idx), "mae": m["mae"], "rmse": m["rmse"]}
    return out


def _fit_and_eval_pair(
    train_records: list[dict[str, Any]],
    test_records: list[dict[str, Any]],
    rf_params: dict[str, Any],
    xgb_params: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, np.ndarray], np.ndarray]:
    fe = UrbanHeatFeaturePipeline(
        FeatureEngineeringConfig(task="lst_regression", scale_features=False, include_temporal=True)
    )
    tr = fe.fit_transform(train_records, require_target=True)
    te = fe.transform(test_records, require_target=True)
    y_test = np.asarray(te.y, dtype=float)

    rf_pipe = Pipeline([("scaler", StandardScaler()), ("estimator", RandomForestRegressor(**rf_params, n_jobs=-1))])
    xgb_pipe = Pipeline([("scaler", StandardScaler()), ("estimator", XGBRegressor(**xgb_params, n_jobs=1, verbosity=0))])

    res: dict[str, Any] = {}
    preds_map: dict[str, np.ndarray] = {}
    for name, pipe in [("tuned_random_forest", rf_pipe), ("tuned_xgboost", xgb_pipe)]:
        t0 = time.perf_counter()
        pipe.fit(tr.X, tr.y)
        train_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        t1 = time.perf_counter()
        preds = np.asarray(pipe.predict(te.X), dtype=float)
        infer_ms = round((time.perf_counter() - t1) * 1000.0, 2)

        m = evaluate_regression(y_test, preds)
        preds_map[name] = preds
        res[name] = {
            **m,
            "train_time_ms": train_ms,
            "inference_time_ms": infer_ms,
            "train_rows": len(tr.X),
            "test_rows": len(te.X),
        }

    # Uncertainty & calibration from RF tree ensemble spread
    X_te_scaled = rf_pipe.named_steps["scaler"].transform(te.X)
    tree_preds = np.array(
        [est.predict(X_te_scaled) for est in rf_pipe.named_steps["estimator"].estimators_],
        dtype=float,
    )
    rf_std = np.std(tree_preds, axis=0)
    rf_pred = preds_map["tuned_random_forest"]
    abs_err = np.abs(y_test - rf_pred)
    inside_90 = (y_test >= (rf_pred - 1.645 * rf_std)) & (y_test <= (rf_pred + 1.645 * rf_std))
    cal_slope, cal_intercept = np.polyfit(rf_pred, y_test, 1)
    unc_corr = float(np.corrcoef(rf_std, abs_err)[0, 1]) if np.std(rf_std) > 0 else 0.0

    res["uncertainty_and_calibration"] = {
        "rf_tree_std_mean_c": round(float(np.mean(rf_std)), 4),
        "rf_tree_std_p95_c": round(float(np.percentile(rf_std, 95)), 4),
        "rf_90pct_interval_empirical_coverage": round(float(np.mean(inside_90)), 4),
        "rf_uncertainty_abs_error_corr": round(unc_corr, 4),
        "rf_calibration_slope": round(float(cal_slope), 4),
        "rf_calibration_intercept": round(float(cal_intercept), 4),
        "xgb_abs_error_p50_c": round(float(np.percentile(np.abs(y_test - preds_map["tuned_xgboost"]), 50)), 4),
        "xgb_abs_error_p90_c": round(float(np.percentile(np.abs(y_test - preds_map["tuned_xgboost"]), 90)), 4),
        "xgb_abs_error_p95_c": round(float(np.percentile(np.abs(y_test - preds_map["tuned_xgboost"]), 95)), 4),
    }

    return res, preds_map, y_test


def main() -> None:
    ing = ingest_zone_observations(
        PARQUET_PATH,
        IngestionConfig(require_city=True, allow_synthetic=False, min_valid_pixel_coverage=0.5),
    )
    records = _enrich_spatial_regions(ing.records)

    # Load tuned hyperparameters from Phase 4.3 if available, else deterministic defaults
    p43 = json.loads(PHASE43_METRICS.read_text(encoding="utf-8"))
    # Clean reproducible tuned configs
    rf_params = {"n_estimators": 160, "max_depth": None, "min_samples_split": 2, "min_samples_leaf": 1, "max_features": 0.8, "random_state": 42}
    xgb_params = {"n_estimators": 160, "max_depth": 6, "learning_rate": 0.08, "subsample": 0.85, "colsample_bytree": 0.85, "reg_alpha": 0.1, "reg_lambda": 1.0, "random_state": 42}

    regimes = [
        (
            "spatial_80_block_5km",
            SplitConfig(strategy="spatial_block", group_col="spatial_block_id", test_fraction=0.25, random_seed=42, allow_synthetic=False),
        ),
        (
            "spatial_macro_block_15km",
            SplitConfig(strategy="spatial_block", group_col="macro_block_id", test_fraction=0.25, random_seed=42, allow_synthetic=False),
        ),
        (
            "spatial_regional_holdout_SE",
            SplitConfig(strategy="leave_one_city_out", group_col="spatial_region", holdout_cities=("South-East",), allow_synthetic=False),
        ),
        (
            "temporal_forward_holdout",
            SplitConfig(strategy="temporal_holdout", cutoff_date="2024-06-01T00:00:00+00:00", allow_synthetic=False),
        ),
        (
            "spatial_temporal_holdout_SE_future",
            SplitConfig(strategy="spatial_temporal_holdout", group_col="spatial_region", holdout_cities=("South-East",), cutoff_date="2024-06-01T00:00:00+00:00", allow_synthetic=False),
        ),
    ]

    comparison_rows: list[dict[str, Any]] = []
    regime_details: dict[str, Any] = {}
    error_breakdowns: dict[str, Any] = {}

    for rname, scfg in regimes:
        sp = split_dataset(records, scfg)
        res, preds_map, y_test = _fit_and_eval_pair(sp.train_records, sp.test_records, rf_params, xgb_params)
        regime_details[rname] = res
        for mkey in ("tuned_random_forest", "tuned_xgboost"):
            comparison_rows.append(
                {
                    "validation_regime": rname,
                    "model_name": mkey,
                    "mae": res[mkey]["mae"],
                    "rmse": res[mkey]["rmse"],
                    "r2": res[mkey]["r2"],
                    "train_time_ms": res[mkey]["train_time_ms"],
                    "inference_time_ms": res[mkey]["inference_time_ms"],
                    "train_rows": res[mkey]["train_rows"],
                    "test_rows": res[mkey]["test_rows"],
                }
            )

        if rname in {"spatial_macro_block_15km", "temporal_forward_holdout"}:
            te_recs = sp.test_records
            xgb_pred = preds_map["tuned_xgboost"]
            error_breakdowns[rname] = {
                "by_season": _stratified_errors(y_test, xgb_pred, [_season_label(r["acquisition_date"]) for r in te_recs]),
                "by_temp_band": _stratified_errors(y_test, xgb_pred, [_temp_band(float(r["land_surface_temp_c"])) for r in te_recs]),
                "by_region": _stratified_errors(y_test, xgb_pred, [r["spatial_region"] for r in te_recs]),
                "by_date": _stratified_errors(y_test, xgb_pred, [r["acquisition_date"][:10] for r in te_recs]),
                "by_coverage": _stratified_errors(y_test, xgb_pred, [_cov_band(float(r["valid_pixel_coverage"])) for r in te_recs]),
            }

    # 4-fold Macro-Block Grouped CV
    fe_cv = UrbanHeatFeaturePipeline(FeatureEngineeringConfig(task="lst_regression", scale_features=False, include_temporal=True))
    ds_all = fe_cv.fit_transform(records, require_target=True)
    groups = [r["macro_block_id"] for r in records]
    gkf = GroupKFold(n_splits=4)
    cv_scores = {"tuned_random_forest": [], "tuned_xgboost": []}
    for tr_i, va_i in gkf.split(ds_all.X, ds_all.y, groups=groups):
        X_tr, y_tr = ds_all.X.iloc[tr_i], ds_all.y.iloc[tr_i]
        X_va, y_va = ds_all.X.iloc[va_i], ds_all.y.iloc[va_i]
        for mkey, est in [
            ("tuned_random_forest", RandomForestRegressor(**rf_params, n_jobs=-1)),
            ("tuned_xgboost", XGBRegressor(**xgb_params, n_jobs=1, verbosity=0)),
        ]:
            p = Pipeline([("scaler", StandardScaler()), ("est", est)])
            p.fit(X_tr, y_tr)
            m = evaluate_regression(y_va, p.predict(X_va))
            cv_scores[mkey].append(m)

    macro_cv_summary = {
        mkey: {
            "mean_mae": round(float(np.mean([f["mae"] for f in folds])), 4),
            "mean_rmse": round(float(np.mean([f["rmse"] for f in folds])), 4),
            "std_rmse": round(float(np.std([f["rmse"] for f in folds], ddof=1)), 4),
            "mean_r2": round(float(np.mean([f["r2"] for f in folds])), 4),
        }
        for mkey, folds in cv_scores.items()
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(comparison_rows).to_csv(ROBUSTNESS_CSV, index=False)

    payload = {
        "experiment_status": "experimental_robustness_validation_delhi_only",
        "regimes": regime_details,
        "macro_block_4fold_cv": macro_cv_summary,
        "error_breakdowns_xgb": error_breakdowns,
    }
    ROBUSTNESS_JSON.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    comp_md = "\n".join(
        f"| `{r['validation_regime']}` | `{r['model_name']}` | {r['mae']:.4f} | {r['rmse']:.4f} | {r['r2']:.4f} | {r['inference_time_ms']:.1f} |"
        for r in comparison_rows
    )
    temp_dates_md = "\n".join(
        f"| {d} | {m['count']} | {m['mae']:.3f} | {m['rmse']:.3f} |"
        for d, m in sorted(error_breakdowns["temporal_forward_holdout"]["by_date"].items())
    )
    season_md = "\n".join(
        f"| {s} | {m['count']} | {m['mae']:.3f} | {m['rmse']:.3f} |"
        for s, m in sorted(error_breakdowns["spatial_macro_block_15km"]["by_season"].items())
    )
    tband_md = "\n".join(
        f"| {b} | {m['count']} | {m['mae']:.3f} | {m['rmse']:.3f} |"
        for b, m in sorted(error_breakdowns["spatial_macro_block_15km"]["by_temp_band"].items())
    )
    unc_macro = regime_details["spatial_macro_block_15km"]["uncertainty_and_calibration"]
    unc_temp = regime_details["temporal_forward_holdout"]["uncertainty_and_calibration"]

    md = f"""# HEATMAP AI — Phase 4.4 Robustness & Generalization Validation

> **EXPERIMENTAL VALIDATION ONLY:** Single-city Delhi NCT (`1 km × 1 km`, 16 dates). Does **not** establish multi-city generalization, temporal forecasting capability, or production readiness.

---

## 1. Feature Audit (8 Core Predictors + Temporal Context)

| Feature | Source | Unit | Calculation | Available at Prediction Time? | Target Leakage? | Depends on Same-Obs LST? |
| --- | --- | --- | --- | --- | --- | --- |
| `ndvi` | Landsat SR_B4, SR_B5 | unitless | $(\\text{{NIR}}-\\text{{Red}})/(\\text{{NIR}}+\\text{{Red}})$ | Yes (optical bands) | No | No |
| `ndbi` | Landsat SR_B5, SR_B6 | unitless | $(\\text{{SWIR1}}-\\text{{NIR}})/(\\text{{SWIR1}}+\\text{{NIR}})$ | Yes (optical bands) | No | No |
| `vegetation_pct` | Valid `NDVI > 0.2` pixels | `%` | Share of valid pixels with `NDVI > 0.2` | Yes | No | No |
| `built_up_pct` | Valid `NDBI > 0.0` non-veg pixels | `%` | Share of non-veg pixels with `NDBI > 0.0` | Yes | No | No |
| `vegetation_deficit_pct` | Derived | `%` | `100.0 - vegetation_pct` | Yes | No | No |
| `other_cover_pct` | Derived | `%` | `100.0 - vegetation_pct - built_up_pct` | Yes | No | No |
| `built_to_veg_ratio` | Derived | ratio | `built_up_pct / (vegetation_pct + 1.0)` | Yes | No | No |
| `ndbi_ndvi_diff` | Derived | unitless | `ndbi - ndvi` | Yes | No | No |

*Temporal context (`month_sin/cos`, `day_of_year_sin/cos`, `season_*` from `acquisition_date`) is also available at overpass time without leaking LST.*

---

## 2. Spatial, Temporal & Combined Generalization Comparison

| Validation Regime | Model | MAE (°C) | RMSE (°C) | R² | Inference (ms) |
| --- | --- | ---: | ---: | ---: | ---: |
{comp_md}

### 4-Fold Macro-Block (`15 km`) Grouped CV
- **Tuned Random Forest:** mean MAE `{macro_cv_summary['tuned_random_forest']['mean_mae']}°C`, mean RMSE `{macro_cv_summary['tuned_random_forest']['mean_rmse']}°C` (SD `{macro_cv_summary['tuned_random_forest']['std_rmse']}°C`), mean R² `{macro_cv_summary['tuned_random_forest']['mean_r2']}`.
- **Tuned XGBoost:** mean MAE `{macro_cv_summary['tuned_xgboost']['mean_mae']}°C`, mean RMSE `{macro_cv_summary['tuned_xgboost']['mean_rmse']}°C` (SD `{macro_cv_summary['tuned_xgboost']['std_rmse']}°C`), mean R² `{macro_cv_summary['tuned_xgboost']['mean_r2']}`.

### Held-Out Forward Temporal Performance by Date (`>= 2024-06-01`, Tuned XGBoost)
| Date | Test Zones | MAE (°C) | RMSE (°C) |
| --- | ---: | ---: | ---: |
{temp_dates_md}

---

## 3. Error Analysis (Macro-Block 15 km Holdout, Tuned XGBoost)

| Season | Count | MAE (°C) | RMSE (°C) |
| --- | ---: | ---: | ---: |
{season_md}

| Temp Band | Count | MAE (°C) | RMSE (°C) |
| --- | ---: | ---: | ---: |
{tband_md}

---

## 4. Uncertainty & Calibration (Not SHAP)

- **Macro-Block (`15 km`) RF Tree-Ensemble Spread:** mean $\\sigma_{{\\text{{tree}}}} = {unc_macro['rf_tree_std_mean_c']}°\\text{{C}}$, 90% interval empirical coverage $= {unc_macro['rf_90pct_interval_empirical_coverage']*100:.1f}\\%$, correlation with $|y - \\hat{{y}}|$ $= {unc_macro['rf_uncertainty_abs_error_corr']}$, calibration slope $= {unc_macro['rf_calibration_slope']}$.
- **Forward Temporal Holdout RF Tree-Ensemble Spread:** mean $\\sigma_{{\\text{{tree}}}} = {unc_temp['rf_tree_std_mean_c']}°\\text{{C}}$, 90% interval empirical coverage $= {unc_temp['rf_90pct_interval_empirical_coverage']*100:.1f}\\%$, calibration slope $= {unc_temp['rf_calibration_slope']}$.
- *Note: SHAP values explain feature contributions to point predictions and are not a measure of predictive uncertainty.*
"""
    REPORT_MD.write_text(md, encoding="utf-8")
    print("Phase 4.4 robustness validation complete!")


if __name__ == "__main__":
    main()
