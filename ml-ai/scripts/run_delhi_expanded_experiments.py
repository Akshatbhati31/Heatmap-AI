"""Phase 4.8 — Expanded Delhi LST Model Training and Validation (72 dates, 111,626 rows).

Trains and compares 5 models across identical partitions:
  A. Surface-only Random Forest
  B. Surface + ERA5 Random Forest
  C. Surface-only XGBoost
  D. Surface + ERA5 XGBoost
  E. Linear Regression baseline (Surface + ERA5)

Performs:
  1. Pre-training data, provenance, ERA5 alignment, and split-manifest audit.
  2. Spatial macro-block (15 km), 4-fold grouped spatial CV, strict chronological
     (43 train / 14 cal / 15 test dates), and combined spatial-temporal holdout.
  3. Stratified error analysis (date, season, temp band, region, coverage).
  4. Split-Conformal 90% uncertainty evaluation using the 14 calibration dates
     only, reporting overall & seasonal coverage on the 15 test dates.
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
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

REPO_ROOT = Path(__file__).resolve().parents[2]
ML_AI_ROOT = REPO_ROOT / "ml-ai"
if str(ML_AI_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_AI_ROOT))

from app.services.dataset_splitting import SplitConfig, split_dataset  # noqa: E402
from app.services.feature_engineering import (  # noqa: E402
    FeatureEngineeringConfig,
    UrbanHeatFeaturePipeline,
)
from app.services.meteorological_features import MET_FEATURE_NAMES  # noqa: E402
from app.services.ml_evaluation import evaluate_regression  # noqa: E402

EXPANDED_PARQUET = ML_AI_ROOT / "data" / "processed" / "delhi" / "delhi_expanded_landsat.parquet"
SCENE_MANIFEST = ML_AI_ROOT / "data" / "manifests" / "delhi_expanded_scene_manifest.csv"
SPLIT_MANIFEST = ML_AI_ROOT / "data" / "manifests" / "delhi_temporal_split_manifest.csv"
ERA5_JSON = ML_AI_ROOT / "data" / "raw" / "delhi" / "era5" / "delhi_era5_multigrid.json"
P47_VAL_JSON = ML_AI_ROOT / "reports" / "real_data" / "phase_4_7_validation.json"

OUT_DIR = ML_AI_ROOT / "reports" / "real_data"
COMP_CSV = OUT_DIR / "expanded_model_comparison.csv"
METRICS_JSON = OUT_DIR / "expanded_model_metrics.json"
ERROR_JSON = OUT_DIR / "expanded_error_analysis.json"
REPORT_MD = REPO_ROOT / "docs" / "PHASE_4_8_EXPANDED_MODEL_VALIDATION.md"
LOG_MD = REPO_ROOT / "docs" / "OVERNIGHT_ML_EXECUTION_LOG.md"

MET_COLS = list(MET_FEATURE_NAMES)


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


def _enrich_spatial(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    rc = df["zone_id"].str.extract(r"_r(\d+)_c(\d+)$").astype(int)
    rows_i, cols_i = rc[0].to_numpy(), rc[1].to_numpy()
    mid_r = int(np.median(rows_i))
    mid_c = int(np.median(cols_i))
    df["macro_block_id"] = [f"macro_r{r // 15:02d}_c{c // 15:02d}" for r, c in zip(rows_i, cols_i)]
    df["spatial_region"] = [
        f"{'North' if r >= mid_r else 'South'}-{'East' if c >= mid_c else 'West'}"
        for r, c in zip(rows_i, cols_i)
    ]
    return df


def verify_expanded_dataset() -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    df = pd.read_parquet(EXPANDED_PARQUET)
    split_df = pd.read_csv(SPLIT_MANIFEST)
    scene_df = pd.read_csv(SCENE_MANIFEST)
    era5_meta = json.loads(ERA5_JSON.read_text(encoding="utf-8"))
    p47_val = json.loads(P47_VAL_JSON.read_text(encoding="utf-8"))

    assert len(df) == p47_val["total_validated_rows"], "Row count mismatch vs Phase 4.7"
    assert int(df["is_synthetic"].sum()) == 0, "Synthetic rows detected"
    assert int(df["land_surface_temp_c"].isna().sum()) == 0, "Missing LST targets"
    assert int(df.duplicated(subset=["city", "zone_id", "acquisition_date"]).sum()) == 0, "Duplicate keys"
    assert int((df["met_missing_indicator"] != 0).sum()) == 0, "Missing meteorological values"
    assert int(df[MET_COLS].isna().sum().sum()) == 0, "NaN in ERA5 features"

    tr_dates = sorted(split_df.loc[split_df["split_partition"] == "train", "acquisition_date"].tolist())
    ca_dates = sorted(split_df.loc[split_df["split_partition"] == "calibration", "acquisition_date"].tolist())
    te_dates = sorted(split_df.loc[split_df["split_partition"] == "test", "acquisition_date"].tolist())
    assert max(tr_dates) < min(ca_dates) and max(ca_dates) < min(te_dates), "Temporal split overlap"

    audit = {
        "rows": len(df),
        "unique_zones": int(df["zone_id"].nunique()),
        "unique_dates": int(df["acquisition_date"].nunique()),
        "scenes_in_manifest": len(scene_df),
        "era5_source": era5_meta["source"],
        "era5_product_note": "Copernicus ERA5 via Open-Meteo Archive (staggered 0.2109 deg reduced-Gaussian grid, 8 assigned cells)",
        "era5_cells_assigned": int(df["era5_grid_cell_id"].nunique()),
        "synthetic_rows": 0,
        "missing_lst": 0,
        "missing_weather": 0,
        "temporal_partitions": {
            "train_dates": len(tr_dates),
            "calibration_dates": len(ca_dates),
            "test_dates": len(te_dates),
        },
        "verified": True,
    }
    return _enrich_spatial(df), split_df, audit


def _prepare_Xy(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, np.ndarray]:
    """Extract surface+temporal X_surf, surface+temporal+ERA5 X_era5, and target y."""
    fe = UrbanHeatFeaturePipeline(
        FeatureEngineeringConfig(task="lst_regression", scale_features=False, include_temporal=True)
    )
    recs = df[
        ["zone_id", "name", "ndvi", "ndbi", "vegetation_pct", "built_up_pct", "land_surface_temp_c", "acquisition_date"]
    ].to_dict(orient="records")
    ds = fe.fit_transform(recs, require_target=True)
    X_surf = ds.X.reset_index(drop=True)
    X_met = df[MET_COLS].reset_index(drop=True)
    X_era5 = pd.concat([X_surf, X_met], axis=1)
    y = np.asarray(ds.y, dtype=float)
    return X_surf, X_era5, y


def _stratified(y_true: np.ndarray, y_pred: np.ndarray, labels: list[str]) -> dict[str, dict[str, float | int]]:
    out: dict[str, dict[str, float | int]] = {}
    for k in sorted(set(labels)):
        idx = [i for i, v in enumerate(labels) if v == k]
        m = evaluate_regression(y_true[idx], y_pred[idx])
        out[k] = {"count": len(idx), "mae": m["mae"], "rmse": m["rmse"]}
    return out


def main() -> None:
    df, split_df, audit = verify_expanded_dataset()
    print("Pre-training audit PASSED:", audit["rows"], "rows,", audit["unique_dates"], "dates")

    X_surf_all, X_era5_all, y_all = _prepare_Xy(df)

    rf_params = {"n_estimators": 160, "max_depth": 18, "min_samples_split": 4, "min_samples_leaf": 2, "max_features": 0.8, "random_state": 42, "n_jobs": -1}
    xgb_params = {"n_estimators": 160, "max_depth": 6, "learning_rate": 0.08, "subsample": 0.85, "colsample_bytree": 0.85, "reg_alpha": 0.1, "reg_lambda": 1.0, "random_state": 42, "n_jobs": -1, "verbosity": 0}

    model_specs = [
        ("A_surface_only_rf", False, lambda: RandomForestRegressor(**rf_params)),
        ("B_surface_era5_rf", True, lambda: RandomForestRegressor(**rf_params)),
        ("C_surface_only_xgb", False, lambda: XGBRegressor(**xgb_params)),
        ("D_surface_era5_xgb", True, lambda: XGBRegressor(**xgb_params)),
        ("E_linear_regression_era5", True, lambda: LinearRegression()),
    ]

    date_part_map = dict(zip(split_df["acquisition_date"], split_df["split_partition"]))
    df["temporal_part"] = df["acquisition_date"].map(date_part_map)

    # Build partition masks
    rng = np.random.default_rng(42)
    macro_blocks = sorted(df["macro_block_id"].unique())
    rng.shuffle(macro_blocks)
    n_test_mb = max(1, int(round(len(macro_blocks) * 0.25)))
    test_mb = set(macro_blocks[:n_test_mb])

    partitions = {
        "spatial_macro_block_15km": (
            (~df["macro_block_id"].isin(test_mb)).to_numpy(),
            df["macro_block_id"].isin(test_mb).to_numpy(),
        ),
        "strict_chronological": (
            (df["temporal_part"] == "train").to_numpy(),
            (df["temporal_part"] == "test").to_numpy(),
        ),
        "spatial_temporal_SE_future": (
            ((df["temporal_part"] == "train") & (df["spatial_region"] != "South-East")).to_numpy(),
            ((df["temporal_part"] == "test") & (df["spatial_region"] == "South-East")).to_numpy(),
        ),
    }

    comp_rows: list[dict[str, Any]] = []
    error_analysis: dict[str, Any] = {}

    for pname, (tr_mask, te_mask) in partitions.items():
        df_te = df.iloc[te_mask].reset_index(drop=True)
        y_tr, y_te = y_all[tr_mask], y_all[te_mask]

        for mname, use_era5, factory in model_specs:
            X_src = X_era5_all if use_era5 else X_surf_all
            X_tr, X_te = X_src.iloc[tr_mask], X_src.iloc[te_mask]

            pipe = Pipeline([("scaler", StandardScaler()), ("est", factory())])
            t0 = time.perf_counter()
            pipe.fit(X_tr, y_tr)
            train_ms = round((time.perf_counter() - t0) * 1000.0, 2)

            t1 = time.perf_counter()
            preds = np.asarray(pipe.predict(X_te), dtype=float)
            infer_ms = round((time.perf_counter() - t1) * 1000.0, 2)

            m = evaluate_regression(y_te, preds)
            comp_rows.append(
                {
                    "validation_regime": pname,
                    "model_name": mname,
                    "mae": m["mae"],
                    "rmse": m["rmse"],
                    "r2": m["r2"],
                    "train_time_ms": train_ms,
                    "inference_time_ms": infer_ms,
                    "train_rows": int(np.sum(tr_mask)),
                    "test_rows": int(np.sum(te_mask)),
                }
            )
            print(f"  [{pname}] {mname}: MAE={m['mae']:.4f}, RMSE={m['rmse']:.4f}, R2={m['r2']:.4f}")

            if pname == "strict_chronological" and mname in {"A_surface_only_rf", "B_surface_era5_rf", "D_surface_era5_xgb"}:
                error_analysis[mname] = {
                    "by_date": _stratified(y_te, preds, [d[:10] for d in df_te["acquisition_date"]]),
                    "by_season": _stratified(y_te, preds, [_season_label(d) for d in df_te["acquisition_date"]]),
                    "by_temp_band": _stratified(y_te, preds, [_temp_band(v) for v in y_te]),
                    "by_region": _stratified(y_te, preds, df_te["spatial_region"].tolist()),
                    "by_coverage": _stratified(y_te, preds, [_cov_band(float(c)) for c in df_te["valid_pixel_coverage"]]),
                }

    # 4-fold Macro-Block Grouped CV
    gkf = GroupKFold(n_splits=4)
    groups = df["macro_block_id"].to_numpy()
    cv_summary: dict[str, Any] = {}
    for mname, use_era5, factory in model_specs:
        X_src = X_era5_all if use_era5 else X_surf_all
        f_metrics = []
        for tr_i, va_i in gkf.split(X_src, y_all, groups=groups):
            p = Pipeline([("scaler", StandardScaler()), ("est", factory())])
            p.fit(X_src.iloc[tr_i], y_all[tr_i])
            f_metrics.append(evaluate_regression(y_all[va_i], p.predict(X_src.iloc[va_i])))
        cv_summary[mname] = {
            "mean_mae": round(float(np.mean([f["mae"] for f in f_metrics])), 4),
            "mean_rmse": round(float(np.mean([f["rmse"] for f in f_metrics])), 4),
            "std_rmse": round(float(np.std([f["rmse"] for f in f_metrics], ddof=1)), 4),
            "mean_r2": round(float(np.mean([f["r2"] for f in f_metrics])), 4),
        }

    # Spatially-varying ERA5 vs Delhi-mean ERA5 check on strict_chronological (RF)
    tr_mask = (df["temporal_part"] == "train").to_numpy()
    te_mask = (df["temporal_part"] == "test").to_numpy()
    df_mean_era5 = df.copy()
    for col in MET_COLS:
        df_mean_era5[col] = df_mean_era5.groupby("acquisition_date")[col].transform("mean")
    X_era5_mean = pd.concat([X_surf_all, df_mean_era5[MET_COLS].reset_index(drop=True)], axis=1)
    p_mean = Pipeline([("scaler", StandardScaler()), ("est", RandomForestRegressor(**rf_params))])
    p_mean.fit(X_era5_mean.iloc[tr_mask], y_all[tr_mask])
    delhi_mean_era5_rf_metrics = evaluate_regression(y_all[te_mask], p_mean.predict(X_era5_mean.iloc[te_mask]))

    # Section 5: Split-Conformal 90% Uncertainty using the 14 calibration dates ONLY
    cal_mask = (df["temporal_part"] == "calibration").to_numpy()
    df_te = df.iloc[te_mask].reset_index(drop=True)
    te_seasons = [_season_label(d) for d in df_te["acquisition_date"]]

    uncertainty: dict[str, Any] = {}
    for mname, use_era5, factory in model_specs:
        X_src = X_era5_all if use_era5 else X_surf_all
        pipe = Pipeline([("scaler", StandardScaler()), ("est", factory())])
        pipe.fit(X_src.iloc[tr_mask], y_all[tr_mask])
        cal_abs = np.abs(y_all[cal_mask] - pipe.predict(X_src.iloc[cal_mask]))
        q90 = float(np.quantile(cal_abs, 0.90))
        te_abs = np.abs(y_all[te_mask] - pipe.predict(X_src.iloc[te_mask]))
        covered = te_abs <= q90
        seasonal_cov = {
            s: round(float(np.mean([covered[i] for i, sv in enumerate(te_seasons) if sv == s])), 4)
            for s in sorted(set(te_seasons))
        }
        uncertainty[mname] = {
            "q90_halfwidth_c": round(q90, 4),
            "mean_interval_width_c": round(2.0 * q90, 4),
            "test_90pct_coverage": round(float(np.mean(covered)), 4),
            "seasonal_coverage": seasonal_cov,
        }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(comp_rows).to_csv(COMP_CSV, index=False)
    ERROR_JSON.write_text(json.dumps(error_analysis, indent=2), encoding="utf-8")
    METRICS_JSON.write_text(
        json.dumps(
            {
                "audit": audit,
                "comparison_table": comp_rows,
                "macro_block_4fold_cv": cv_summary,
                "delhi_mean_era5_rf_chronological": delhi_mean_era5_rf_metrics,
                "split_conformal_uncertainty": uncertainty,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    comp_md = "\n".join(
        f"| `{r['validation_regime']}` | `{r['model_name']}` | {r['mae']:.4f} | {r['rmse']:.4f} | {r['r2']:.4f} | {r['train_time_ms']:.1f} | {r['inference_time_ms']:.1f} |"
        for r in comp_rows
    )
    unc_md = "\n".join(
        f"| `{m}` | {u['test_90pct_coverage']*100:.1f}% | {u['mean_interval_width_c']:.2f} °C | {u['seasonal_coverage']} |"
        for m, u in uncertainty.items()
    )

    md = f"""# HEATMAP AI — Phase 4.8 Expanded Delhi LST Model Validation

**Dataset:** `ml-ai/data/processed/delhi/delhi_expanded_landsat.parquet` (**{audit['rows']}** genuine rows, **{audit['unique_dates']}** dates, **{audit['unique_zones']}** `1 km` `EPSG:32643` zones).  
**Meteorological Data:** `{audit['era5_product_note']}` (`0` missing values, `0` silent imputation).  
**Chronological Partition:** `43` train dates (`2020–2023`) / `14` calibration dates (`2024–2025`) / `15` final test dates (`2025–2026`).  
**Status:** Experimental validation only — **no production model selected**.

---

## 1. Model Comparison Across Validation Regimes

| Validation Regime | Model | MAE (°C) | RMSE (°C) | R² | Train (ms) | Inference (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
{comp_md}

### 4-Fold Macro-Block (`15 km`) Grouped CV
- `A_surface_only_rf`: MAE `{cv_summary['A_surface_only_rf']['mean_mae']}°C`, RMSE `{cv_summary['A_surface_only_rf']['mean_rmse']}°C` (SD `{cv_summary['A_surface_only_rf']['std_rmse']}`), R² `{cv_summary['A_surface_only_rf']['mean_r2']}`
- `B_surface_era5_rf`: MAE `{cv_summary['B_surface_era5_rf']['mean_mae']}°C`, RMSE `{cv_summary['B_surface_era5_rf']['mean_rmse']}°C` (SD `{cv_summary['B_surface_era5_rf']['std_rmse']}`), R² `{cv_summary['B_surface_era5_rf']['mean_r2']}`
- `C_surface_only_xgb`: MAE `{cv_summary['C_surface_only_xgb']['mean_mae']}°C`, RMSE `{cv_summary['C_surface_only_xgb']['mean_rmse']}°C` (SD `{cv_summary['C_surface_only_xgb']['std_rmse']}`), R² `{cv_summary['C_surface_only_xgb']['mean_r2']}`
- `D_surface_era5_xgb`: MAE `{cv_summary['D_surface_era5_xgb']['mean_mae']}°C`, RMSE `{cv_summary['D_surface_era5_xgb']['mean_rmse']}°C` (SD `{cv_summary['D_surface_era5_xgb']['std_rmse']}`), R² `{cv_summary['D_surface_era5_xgb']['mean_r2']}`
- `E_linear_regression_era5`: MAE `{cv_summary['E_linear_regression_era5']['mean_mae']}°C`, RMSE `{cv_summary['E_linear_regression_era5']['mean_rmse']}°C` (SD `{cv_summary['E_linear_regression_era5']['std_rmse']}`), R² `{cv_summary['E_linear_regression_era5']['mean_r2']}`

### Spatially Varying ERA5 vs. Delhi-Mean ERA5 (`strict_chronological`, RF)
- `B_surface_era5_rf` (8 snapped cells): RMSE `{next(r['rmse'] for r in comp_rows if r['validation_regime']=='strict_chronological' and r['model_name']=='B_surface_era5_rf'):.4f}°C`, R² `{next(r['r2'] for r in comp_rows if r['validation_regime']=='strict_chronological' and r['model_name']=='B_surface_era5_rf'):.4f}`
- Delhi-mean ERA5 RF: RMSE `{delhi_mean_era5_rf_metrics['rmse']:.4f}°C`, R² `{delhi_mean_era5_rf_metrics['r2']:.4f}`

---

## 2. Split-Conformal 90% Uncertainty (Calibrated on 14 Dates Only)

| Model | Test 90% Coverage | Mean Width | Seasonal Coverage |
| --- | ---: | ---: | --- |
{unc_md}
"""
    REPORT_MD.write_text(md, encoding="utf-8")

    # Update OVERNIGHT_ML_EXECUTION_LOG.md
    log_entry = f"""# HEATMAP AI — ML Execution Log

- **Phase 4.8 Completed:** Evaluated 5 models (`A_surface_only_rf`, `B_surface_era5_rf`, `C_surface_only_xgb`, `D_surface_era5_xgb`, `E_linear_regression_era5`) on `{audit['rows']}` genuine Delhi NCT observations (`72` dates, `1,572` `1 km` zones, `8` ERA5 cells).
- **Outputs:** `docs/PHASE_4_8_EXPANDED_MODEL_VALIDATION.md`, `ml-ai/reports/real_data/expanded_model_comparison.csv`, `ml-ai/reports/real_data/expanded_model_metrics.json`, `ml-ai/reports/real_data/expanded_error_analysis.json`.
"""
    LOG_MD.write_text(log_entry, encoding="utf-8")
    print("Phase 4.8 complete!")


if __name__ == "__main__":
    main()
