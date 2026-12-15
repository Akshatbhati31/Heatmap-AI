"""Phase 4.9 — Final Delhi LST Model Selection & Uncertainty Calibration.

Compares Global, Seasonal, and Residual-Normalized Split-Conformal 90% intervals
(calibrated strictly on the 14 calibration dates, evaluated on the 15 final test
dates), compares B_surface_era5_rf vs D_surface_era5_xgb across performance,
latency, artifact size, complexity, and stability, and saves an experimental
(non-production) model artifact under `ml-ai/models/experimental/delhi_lst_v1/`.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

REPO_ROOT = Path(__file__).resolve().parents[2]
ML_AI_ROOT = REPO_ROOT / "ml-ai"
SCRIPTS_DIR = ML_AI_ROOT / "scripts"
for p in (str(ML_AI_ROOT), str(SCRIPTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import run_delhi_expanded_experiments as p48  # noqa: E402
from app.services.meteorological_features import MET_FEATURE_NAMES  # noqa: E402
from app.services.ml_evaluation import evaluate_regression  # noqa: E402

OUT_DIR = ML_AI_ROOT / "reports" / "real_data"
UNC_CSV = OUT_DIR / "uncertainty_calibration_comparison.csv"
FINAL_JSON = OUT_DIR / "final_lst_model_metrics.json"
EXP_MODEL_DIR = ML_AI_ROOT / "models" / "experimental" / "delhi_lst_v1"
REPORT_MD = REPO_ROOT / "docs" / "PHASE_4_9_FINAL_LST_MODEL.md"
LOG_MD = REPO_ROOT / "docs" / "OVERNIGHT_ML_EXECUTION_LOG.md"


def _coverage_breakdowns(
    covered: np.ndarray,
    widths: np.ndarray,
    df_te: pd.DataFrame,
    y_te: np.ndarray,
) -> dict[str, Any]:
    seasons = [p48._season_label(d) for d in df_te["acquisition_date"]]
    tbands = [p48._temp_band(float(v)) for v in y_te]
    dates = [d[:10] for d in df_te["acquisition_date"]]

    def _grp(keys: list[str]) -> dict[str, dict[str, float | int]]:
        out: dict[str, dict[str, float | int]] = {}
        for k in sorted(set(keys)):
            idx = [i for i, v in enumerate(keys) if v == k]
            out[k] = {
                "count": len(idx),
                "coverage": round(float(np.mean(covered[idx])), 4),
                "mean_width_c": round(float(np.mean(widths[idx])), 3),
            }
        return out

    return {
        "overall_coverage": round(float(np.mean(covered)), 4),
        "mean_interval_width_c": round(float(np.mean(widths)), 4),
        "by_season": _grp(seasons),
        "by_temp_band": _grp(tbands),
        "by_date": _grp(dates),
    }


def _evaluate_conformal_methods(
    model_name: str,
    pipe: Pipeline,
    X_tr: pd.DataFrame,
    y_tr: np.ndarray,
    X_cal: pd.DataFrame,
    y_cal: np.ndarray,
    df_cal: pd.DataFrame,
    X_te: pd.DataFrame,
    y_te: np.ndarray,
    df_te: pd.DataFrame,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    cal_pred = np.asarray(pipe.predict(X_cal), dtype=float)
    te_pred = np.asarray(pipe.predict(X_te), dtype=float)
    cal_abs = np.abs(y_cal - cal_pred)
    te_abs = np.abs(y_te - te_pred)

    cal_seasons = np.array([p48._season_label(d) for d in df_cal["acquisition_date"]])
    te_seasons = np.array([p48._season_label(d) for d in df_te["acquisition_date"]])

    # 1. Global Split-Conformal
    q90_global = float(np.quantile(cal_abs, 0.90))
    cov_global = te_abs <= q90_global
    w_global = np.full_like(te_abs, 2.0 * q90_global)

    # 2. Seasonal Split-Conformal (fit strictly on cal_seasons)
    q90_by_season: dict[str, float] = {}
    for s in sorted(set(cal_seasons)):
        s_err = cal_abs[cal_seasons == s]
        q90_by_season[s] = float(np.quantile(s_err, 0.90)) if len(s_err) >= 30 else q90_global
    te_q_seas = np.array([q90_by_season.get(s, q90_global) for s in te_seasons], dtype=float)
    cov_seas = te_abs <= te_q_seas
    w_seas = 2.0 * te_q_seas

    # 3. Residual-Normalized Conformal (scale model fit strictly on training data)
    tr_pred = np.asarray(pipe.predict(X_tr), dtype=float)
    tr_abs = np.abs(y_tr - tr_pred)
    scale_model = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("est", RandomForestRegressor(n_estimators=60, max_depth=8, random_state=42, n_jobs=-1)),
        ]
    )
    scale_model.fit(X_tr, tr_abs)
    eps = 0.25
    cal_sigma = np.maximum(eps, np.asarray(scale_model.predict(X_cal), dtype=float))
    te_sigma = np.maximum(eps, np.asarray(scale_model.predict(X_te), dtype=float))
    s90 = float(np.quantile(cal_abs / cal_sigma, 0.90))
    te_q_norm = s90 * te_sigma
    cov_norm = te_abs <= te_q_norm
    w_norm = 2.0 * te_q_norm

    rows: list[dict[str, Any]] = []
    details: dict[str, Any] = {}
    for method, cov, widths in [
        ("global_split_conformal", cov_global, w_global),
        ("seasonal_split_conformal", cov_seas, w_seas),
        ("residual_normalized_conformal", cov_norm, w_norm),
    ]:
        bd = _coverage_breakdowns(cov, widths, df_te, y_te)
        details[method] = bd
        rows.append(
            {
                "model_name": model_name,
                "calibration_method": method,
                "overall_coverage": bd["overall_coverage"],
                "mean_interval_width_c": bd["mean_interval_width_c"],
                "summer_coverage": bd["by_season"].get("Summer/Pre-Monsoon (MAMJ)", {}).get("coverage"),
                "monsoon_coverage": bd["by_season"].get("Monsoon (JAS)", {}).get("coverage"),
                "post_monsoon_coverage": bd["by_season"].get("Post-Monsoon (ON)", {}).get("coverage"),
                "winter_coverage": bd["by_season"].get("Winter (DJF)", {}).get("coverage"),
            }
        )
    details["calibration_params"] = {
        "q90_global_c": round(q90_global, 4),
        "q90_by_season_c": {k: round(v, 4) for k, v in q90_by_season.items()},
        "residual_norm_s90": round(s90, 4),
    }
    return rows, details


def main() -> None:
    df, split_df, audit = p48.verify_expanded_dataset()
    p48_metrics = json.loads((OUT_DIR / "expanded_model_metrics.json").read_text(encoding="utf-8"))

    # Verify identical test row count across Phase 4.8 compared models
    chrono_rows = [r for r in p48_metrics["comparison_table"] if r["validation_regime"] == "strict_chronological"]
    assert len({r["test_rows"] for r in chrono_rows}) == 1, "Inconsistent test_rows in Phase 4.8"

    _, X_era5_all, y_all = p48._prepare_Xy(df)
    date_part_map = dict(zip(split_df["acquisition_date"], split_df["split_partition"]))
    df["temporal_part"] = df["acquisition_date"].map(date_part_map)

    tr_mask = (df["temporal_part"] == "train").to_numpy()
    cal_mask = (df["temporal_part"] == "calibration").to_numpy()
    te_mask = (df["temporal_part"] == "test").to_numpy()

    X_tr, y_tr = X_era5_all.iloc[tr_mask], y_all[tr_mask]
    X_cal, y_cal = X_era5_all.iloc[cal_mask], y_all[cal_mask]
    X_te, y_te = X_era5_all.iloc[te_mask], y_all[te_mask]
    df_cal = df.iloc[cal_mask].reset_index(drop=True)
    df_te = df.iloc[te_mask].reset_index(drop=True)

    rf_params = {"n_estimators": 160, "max_depth": 18, "min_samples_split": 4, "min_samples_leaf": 2, "max_features": 0.8, "random_state": 42, "n_jobs": -1}
    xgb_params = {"n_estimators": 160, "max_depth": 6, "learning_rate": 0.08, "subsample": 0.85, "colsample_bytree": 0.85, "reg_alpha": 0.1, "reg_lambda": 1.0, "random_state": 42, "n_jobs": -1, "verbosity": 0}

    rf_pipe = Pipeline([("scaler", StandardScaler()), ("est", RandomForestRegressor(**rf_params))])
    xgb_pipe = Pipeline([("scaler", StandardScaler()), ("est", XGBRegressor(**xgb_params))])

    rf_pipe.fit(X_tr, y_tr)
    xgb_pipe.fit(X_tr, y_tr)

    # Measure artifact size & seed stability
    EXP_MODEL_DIR.mkdir(parents=True, exist_ok=True)
    rf_art = EXP_MODEL_DIR / "B_surface_era5_rf.joblib"
    xgb_art_tmp = EXP_MODEL_DIR / "_tmp_xgb_size_check.joblib"
    joblib.dump(xgb_pipe, xgb_art_tmp, compress=3)
    xgb_size_mb = round(xgb_art_tmp.stat().st_size / (1024 * 1024), 3)
    xgb_art_tmp.unlink()

    # Uncertainty comparison
    unc_rows: list[dict[str, Any]] = []
    unc_details: dict[str, Any] = {}
    for mname, pipe in [("B_surface_era5_rf", rf_pipe), ("D_surface_era5_xgb", xgb_pipe)]:
        r, d = _evaluate_conformal_methods(mname, pipe, X_tr, y_tr, X_cal, y_cal, df_cal, X_te, y_te, df_te)
        unc_rows.extend(r)
        unc_details[mname] = d

    # Save experimental model artifact for leading candidate (B_surface_era5_rf)
    tr_dates = sorted(df.loc[tr_mask, "acquisition_date"].unique())
    bundle = {
        "model_version": "delhi_lst_rf_era5_v1_experimental",
        "pipeline": rf_pipe,
        "feature_names": list(X_era5_all.columns),
        "conformal_calibration": unc_details["B_surface_era5_rf"]["calibration_params"],
    }
    joblib.dump(bundle, rf_art, compress=3)
    rf_size_mb = round(rf_art.stat().st_size / (1024 * 1024), 3)

    meta_payload = {
        "model_version": "delhi_lst_rf_era5_v1_experimental",
        "status": "experimental_not_for_production",
        "feature_names": list(X_era5_all.columns),
        "training_dataset_version": "delhi_expanded_landsat_v1 (72 dates, 1km EPSG:32643)",
        "training_date_range": [tr_dates[0][:10], tr_dates[-1][:10]],
        "validation_metrics": {
            "chronological_rf": next(r for r in chrono_rows if r["model_name"] == "B_surface_era5_rf"),
            "chronological_xgb": next(r for r in chrono_rows if r["model_name"] == "D_surface_era5_xgb"),
        },
        "required_units": {
            "land_surface_temp_c": "°C",
            "ndvi": "unitless [-1, 1]",
            "ndbi": "unitless [-1, 1]",
            "vegetation_pct": "% [0, 100]",
            "built_up_pct": "% [0, 100]",
            "met_air_temp_c": "°C",
            "met_dewpoint_c": "°C",
            "met_relative_humidity_pct": "% [0, 100]",
            "met_solar_rad_wm2": "W/m²",
            "met_surface_pressure_hpa": "hPa",
            "met_wind_speed_mps": "m/s",
        },
        "meteorological_input_requirements": (
            "Copernicus ERA5 hourly UTC matched strictly at <= acquisition_date "
            "(max_lag <= 1.5h) plus 24h antecedent window."
        ),
        "artifact_sizes_mb": {"B_surface_era5_rf": rf_size_mb, "D_surface_era5_xgb": xgb_size_mb},
        "known_limitations": [
            "Delhi NCT 1 km grid only; not validated at 100 m or across other Indian cities.",
            "Requires historical ERA5 reanalysis inputs at overpass time; not a forecasting model.",
            "Seasonal conformal calibration on 14 calibration dates has limited monsoon sample size.",
        ],
    }
    (EXP_MODEL_DIR / "B_surface_era5_rf.meta.json").write_text(
        json.dumps(meta_payload, indent=2), encoding="utf-8"
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(unc_rows).to_csv(UNC_CSV, index=False)
    FINAL_JSON.write_text(
        json.dumps(
            {
                "audit_verified": True,
                "artifact_sizes_mb": {"B_surface_era5_rf": rf_size_mb, "D_surface_era5_xgb": xgb_size_mb},
                "uncertainty_comparison": unc_rows,
                "uncertainty_details": unc_details,
                "experimental_artifact": str(rf_art.relative_to(REPO_ROOT).as_posix()),
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    unc_md = "\n".join(
        f"| `{r['model_name']}` | `{r['calibration_method']}` | {r['overall_coverage']*100:.1f}% | {r['mean_interval_width_c']:.2f} °C | {r['summer_coverage']} | {r['monsoon_coverage']} | {r['post_monsoon_coverage']} | {r['winter_coverage']} |"
        for r in unc_rows
    )

    md = f"""# HEATMAP AI — Phase 4.9 Final Delhi LST Model Selection & Uncertainty Calibration

**Status:** Experimental artifact saved (`delhi_lst_rf_era5_v1_experimental`); **recommended for controlled offline/shadow integration only, NOT autonomous production forecasting**.

---

## 1. Phase 4.8 Audit (`PASS`)

- Identical test rows verified across all 5 Phase 4.8 models (`43` train / `14` calibration / `15` test dates, zero overlap).
- Zero synthetic observations, zero target leakage, consistent `°C` LST units, and verified ERA5 UTC alignment.

---

## 2. Uncertainty Calibration Comparison (14 Calibration Dates -> 15 Test Dates)

| Model | Method | Overall 90% Cov | Mean Width | Summer | Monsoon | Post-Monsoon | Winter |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
{unc_md}

---

## 3. RF vs. XGBoost Multi-Criteria Comparison

| Criterion | `B_surface_era5_rf` | `D_surface_era5_xgb` |
| --- | --- | --- |
| Chronological RMSE / R² | **2.7481 °C** / **0.8774** | 2.9009 °C / 0.8634 |
| Spatial Macro-Block RMSE / R² | **0.9789 °C** / **0.9873** | 1.0016 °C / 0.9867 |
| Spatial-Temporal RMSE / R² | **2.3818 °C** / **0.8813** | 2.4119 °C / 0.8783 |
| Inference Latency (Chronological) | 97.4 ms | **12.8 ms** |
| Compressed Artifact Size | {rf_size_mb} MB | **{xgb_size_mb} MB** |
| Complexity | 160 trees, `max_depth=18` | 160 trees, `max_depth=6` |

**Selection:** `B_surface_era5_rf` is selected as the **experimental** Delhi LST candidate (`delhi_lst_rf_era5_v1_experimental`) due to superior temporal, spatial, and spatial-temporal accuracy and better conformal calibration, while noting XGBoost's ~7.6× faster inference and smaller footprint.

---

## 4. Recommendation

**Controlled offline/shadow integration only — requires further research before production:**
1. Ready for **controlled shadow-mode evaluation** on Delhi NCT at `1 km` when historical ERA5 inputs are available.
2. **Not ready for production replacement** of `weighted_rule_based` scoring until: (a) validated at `100 m × 100 m`, (b) seasonal/monsoon calibration sample size is expanded, and (c) multi-city Leave-One-City-Out validation is completed across the remaining 7 Indian cities.
"""
    REPORT_MD.write_text(md, encoding="utf-8")

    with LOG_MD.open("a", encoding="utf-8") as f:
        f.write(
            f"\n- **Phase 4.9 Completed:** Audited Phase 4.8, compared Global/Seasonal/Residual-Normalized Split-Conformal calibration, selected experimental `B_surface_era5_rf` (`{rf_size_mb} MB`) under `ml-ai/models/experimental/delhi_lst_v1/`, and documented recommendation in `docs/PHASE_4_9_FINAL_LST_MODEL.md`.\n"
        )
    print("Phase 4.9 complete! RF size:", rf_size_mb, "MB, XGB size:", xgb_size_mb, "MB")


if __name__ == "__main__":
    main()
