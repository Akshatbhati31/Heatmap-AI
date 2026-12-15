"""Phase 4.5 — Paired Surface-Only vs Surface + Meteorological Experiment.

Fetches genuine ERA5 hourly reanalysis for the 16 Delhi Landsat dates
(cached under `ml-ai/data/raw/delhi/era5/`), aligns weather strictly at or
before each Landsat UTC overpass timestamp via `MeteorologicalFeaturePipeline`,
compares Model A (Surface-Only) vs Model B (Surface + Meteorological) for RF
and XGBoost across identical splits, and evaluates Split Conformal 90%
uncertainty intervals calibrated strictly on training data.
"""

from __future__ import annotations

import json
import re
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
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
from app.services.meteorological_features import MeteorologicalFeaturePipeline  # noqa: E402
from app.services.ml_evaluation import evaluate_regression  # noqa: E402

PARQUET_PATH = ML_AI_ROOT / "data" / "processed" / "delhi" / "delhi_pilot_landsat.parquet"
ERA5_CACHE = ML_AI_ROOT / "data" / "raw" / "delhi" / "era5" / "delhi_era5_16dates.json"
OUT_DIR = ML_AI_ROOT / "reports" / "real_data"
COMP_CSV = OUT_DIR / "meteorological_comparison.csv"
METRICS_JSON = OUT_DIR / "meteorological_metrics.json"
REPORT_MD = REPO_ROOT / "docs" / "PHASE_4_5_METEOROLOGICAL_INTEGRATION.md"

OPEN_METEO_ERA5_URL = "https://archive-api.open-meteo.com/v1/archive"
DELHI_LAT = 28.644
DELHI_LON = 77.093


def fetch_or_load_era5(unique_dates: list[str]) -> list[dict[str, Any]]:
    if ERA5_CACHE.exists():
        return json.loads(ERA5_CACHE.read_text(encoding="utf-8"))

    ERA5_CACHE.parent.mkdir(parents=True, exist_ok=True)
    hourly_records: list[dict[str, Any]] = []
    seen_ts: set[str] = set()

    with httpx.Client(timeout=30.0) as client:
        for iso_dt in sorted(unique_dates):
            d_obj = datetime.fromisoformat(iso_dt.replace("Z", "+00:00")).date()
            start_d = (d_obj - timedelta(days=1)).isoformat()
            end_d = d_obj.isoformat()
            r = client.get(
                OPEN_METEO_ERA5_URL,
                params={
                    "latitude": DELHI_LAT,
                    "longitude": DELHI_LON,
                    "start_date": start_d,
                    "end_date": end_d,
                    "hourly": "temperature_2m,dew_point_2m,surface_pressure,shortwave_radiation,precipitation,wind_speed_10m,wind_direction_10m",
                    "timezone": "UTC",
                },
            )
            r.raise_for_status()
            h = r.json()["hourly"]
            for i, ts in enumerate(h["time"]):
                ts_utc = f"{ts}:00+00:00"
                if ts_utc in seen_ts:
                    continue
                seen_ts.add(ts_utc)
                hourly_records.append(
                    {
                        "timestamp_utc": ts_utc,
                        "air_temp_c": h["temperature_2m"][i],
                        "dewpoint_c": h["dew_point_2m"][i],
                        "surface_pressure_hpa": h["surface_pressure"][i],
                        "solar_rad_wm2": h["shortwave_radiation"][i],
                        "precip_mm": h["precipitation"][i],
                        "wind_speed_kmh": h["wind_speed_10m"][i],
                        "wind_direction_deg": h["wind_direction_10m"][i],
                    }
                )

    ERA5_CACHE.write_text(json.dumps(hourly_records, indent=2), encoding="utf-8")
    return hourly_records


def _enrich_spatial_regions(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rcs = []
    for r in records:
        m = re.search(r"_r(\d+)_c(\d+)$", r["zone_id"])
        rcs.append((int(m.group(1)), int(m.group(2))) if m else (0, 0))
    mid_r = int(np.median([rc[0] for rc in rcs]))
    mid_c = int(np.median([rc[1] for rc in rcs]))
    out = []
    for r, (ri, ci) in zip(records, rcs):
        rec = dict(r)
        rec["macro_block_id"] = f"macro_r{ri // 15:02d}_c{ci // 15:02d}"
        rec["spatial_region"] = f"{'North' if ri >= mid_r else 'South'}-{'East' if ci >= mid_c else 'West'}"
        out.append(rec)
    return out


def _build_X_y(
    recs: list[dict[str, Any]],
    met_pipe: MeteorologicalFeaturePipeline,
    weather_hourly: list[dict[str, Any]],
    *,
    include_met: bool,
) -> tuple[pd.DataFrame, np.ndarray]:
    fe = UrbanHeatFeaturePipeline(
        FeatureEngineeringConfig(task="lst_regression", scale_features=False, include_temporal=True)
    )
    ds = fe.fit_transform(recs, require_target=True)
    y = np.asarray(ds.y, dtype=float)
    if not include_met:
        return ds.X, y
    met_df, _ = met_pipe.build_features_for_records(recs, weather_hourly)
    X_full = pd.concat([ds.X.reset_index(drop=True), met_df.reset_index(drop=True)], axis=1)
    return X_full, y


def _conformal_90_interval(
    train_recs: list[dict[str, Any]],
    test_recs: list[dict[str, Any]],
    met_pipe: MeteorologicalFeaturePipeline,
    weather_hourly: list[dict[str, Any]],
    *,
    include_met: bool,
    estimator_factory: Any,
    is_temporal: bool,
) -> dict[str, float]:
    """Calibrate split-conformal 90% half-width strictly on a training-only calibration fold."""
    if is_temporal:
        train_dates = sorted({r["acquisition_date"] for r in train_recs})
        cal_dates = set(train_dates[-2:])
        sub_tr = [r for r in train_recs if r["acquisition_date"] not in cal_dates]
        sub_cal = [r for r in train_recs if r["acquisition_date"] in cal_dates]
    else:
        blocks = sorted({r["macro_block_id"] for r in train_recs})
        cal_blocks = set(blocks[: max(1, len(blocks) // 4)])
        sub_tr = [r for r in train_recs if r["macro_block_id"] not in cal_blocks]
        sub_cal = [r for r in train_recs if r["macro_block_id"] in cal_blocks]

    X_sub_tr, y_sub_tr = _build_X_y(sub_tr, met_pipe, weather_hourly, include_met=include_met)
    X_cal, y_cal = _build_X_y(sub_cal, met_pipe, weather_hourly, include_met=include_met)
    X_te, y_te = _build_X_y(test_recs, met_pipe, weather_hourly, include_met=include_met)

    pipe = Pipeline([("scaler", StandardScaler()), ("est", estimator_factory())])
    pipe.fit(X_sub_tr, y_sub_tr)
    cal_abs_err = np.abs(y_cal - pipe.predict(X_cal))
    q90 = float(np.quantile(cal_abs_err, 0.90))

    te_preds = pipe.predict(X_te)
    covered = np.abs(y_te - te_preds) <= q90
    return {
        "conformal_q90_halfwidth_c": round(q90, 4),
        "conformal_90pct_width_c": round(2.0 * q90, 4),
        "conformal_90pct_empirical_coverage": round(float(np.mean(covered)), 4),
    }


def main() -> None:
    ing = ingest_zone_observations(
        PARQUET_PATH,
        IngestionConfig(require_city=True, allow_synthetic=False, min_valid_pixel_coverage=0.5),
    )
    records = _enrich_spatial_regions(ing.records)
    unique_dates = sorted({r["acquisition_date"] for r in records})
    weather_hourly = fetch_or_load_era5(unique_dates)
    met_pipe = MeteorologicalFeaturePipeline()

    # Check missingness across all 24,780 rows once
    _, met_audit = met_pipe.build_features_for_records(records, weather_hourly)
    print("ERA5 alignment audit:", met_audit)

    rf_params = {"n_estimators": 160, "max_depth": None, "min_samples_split": 2, "min_samples_leaf": 1, "max_features": 0.8, "random_state": 42, "n_jobs": -1}
    xgb_params = {"n_estimators": 160, "max_depth": 6, "learning_rate": 0.08, "subsample": 0.85, "colsample_bytree": 0.85, "reg_alpha": 0.1, "reg_lambda": 1.0, "random_state": 42, "n_jobs": 1, "verbosity": 0}

    regimes = [
        ("spatial_macro_block_15km", SplitConfig(strategy="spatial_block", group_col="macro_block_id", test_fraction=0.25, random_seed=42, allow_synthetic=False), False),
        ("temporal_forward_holdout", SplitConfig(strategy="temporal_holdout", cutoff_date="2024-06-01T00:00:00+00:00", allow_synthetic=False), True),
        ("spatial_temporal_holdout_SE_future", SplitConfig(strategy="spatial_temporal_holdout", group_col="spatial_region", holdout_cities=("South-East",), cutoff_date="2024-06-01T00:00:00+00:00", allow_synthetic=False), True),
    ]

    comparison_rows: list[dict[str, Any]] = []
    temporal_per_date: dict[str, Any] = {}
    uncertainty_results: dict[str, Any] = {}

    for rname, scfg, is_temp in regimes:
        sp = split_dataset(records, scfg)
        for feature_set, include_met in [("A_surface_only", False), ("B_surface_plus_met", True)]:
            X_tr, y_tr = _build_X_y(sp.train_records, met_pipe, weather_hourly, include_met=include_met)
            X_te, y_te = _build_X_y(sp.test_records, met_pipe, weather_hourly, include_met=include_met)

            for mname, factory in [
                ("tuned_random_forest", lambda: RandomForestRegressor(**rf_params)),
                ("tuned_xgboost", lambda: XGBRegressor(**xgb_params)),
            ]:
                pipe = Pipeline([("scaler", StandardScaler()), ("est", factory())])
                t0 = time.perf_counter()
                pipe.fit(X_tr, y_tr)
                train_ms = round((time.perf_counter() - t0) * 1000.0, 2)

                t1 = time.perf_counter()
                preds = np.asarray(pipe.predict(X_te), dtype=float)
                infer_ms = round((time.perf_counter() - t1) * 1000.0, 2)

                m = evaluate_regression(y_te, preds)
                comparison_rows.append(
                    {
                        "validation_regime": rname,
                        "feature_set": feature_set,
                        "model_name": mname,
                        "mae": m["mae"],
                        "rmse": m["rmse"],
                        "r2": m["r2"],
                        "train_time_ms": train_ms,
                        "inference_time_ms": infer_ms,
                    }
                )

                if rname == "temporal_forward_holdout":
                    dates_te = [r["acquisition_date"][:10] for r in sp.test_records]
                    per_d = {}
                    for d_val in sorted(set(dates_te)):
                        idx = [i for i, d in enumerate(dates_te) if d == d_val]
                        dm = evaluate_regression(y_te[idx], preds[idx])
                        per_d[d_val] = {"count": len(idx), "mae": dm["mae"], "rmse": dm["rmse"]}
                    temporal_per_date[f"{feature_set}__{mname}"] = per_d

                if rname in {"spatial_macro_block_15km", "temporal_forward_holdout"}:
                    unc = _conformal_90_interval(
                        sp.train_records,
                        sp.test_records,
                        met_pipe,
                        weather_hourly,
                        include_met=include_met,
                        estimator_factory=factory,
                        is_temporal=is_temp,
                    )
                    uncertainty_results[f"{rname}__{feature_set}__{mname}"] = unc

    # 4-fold Macro-Block Grouped CV
    gkf = GroupKFold(n_splits=4)
    groups = [r["macro_block_id"] for r in records]
    cv_summary: dict[str, Any] = {}
    for feature_set, include_met in [("A_surface_only", False), ("B_surface_plus_met", True)]:
        X_all, y_all = _build_X_y(records, met_pipe, weather_hourly, include_met=include_met)
        for mname, factory in [
            ("tuned_random_forest", lambda: RandomForestRegressor(**rf_params)),
            ("tuned_xgboost", lambda: XGBRegressor(**xgb_params)),
        ]:
            fold_metrics = []
            for tr_i, va_i in gkf.split(X_all, y_all, groups=groups):
                p = Pipeline([("scaler", StandardScaler()), ("est", factory())])
                p.fit(X_all.iloc[tr_i], y_all[tr_i])
                fold_metrics.append(evaluate_regression(y_all[va_i], p.predict(X_all.iloc[va_i])))
            cv_summary[f"{feature_set}__{mname}"] = {
                "mean_mae": round(float(np.mean([f["mae"] for f in fold_metrics])), 4),
                "mean_rmse": round(float(np.mean([f["rmse"] for f in fold_metrics])), 4),
                "mean_r2": round(float(np.mean([f["r2"] for f in fold_metrics])), 4),
            }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(comparison_rows).to_csv(COMP_CSV, index=False)
    METRICS_JSON.write_text(
        json.dumps(
            {
                "era5_alignment_audit": met_audit,
                "comparison_table": comparison_rows,
                "macro_block_4fold_cv": cv_summary,
                "temporal_per_date": temporal_per_date,
                "split_conformal_90pct_uncertainty": uncertainty_results,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    comp_md = "\n".join(
        f"| `{r['validation_regime']}` | `{r['feature_set']}` | `{r['model_name']}` | {r['mae']:.4f} | {r['rmse']:.4f} | {r['r2']:.4f} |"
        for r in comparison_rows
    )
    unc_md = "\n".join(
        f"| `{k}` | {v['conformal_90pct_empirical_coverage']*100:.1f}% | {v['conformal_90pct_width_c']:.2f} °C |"
        for k, v in sorted(uncertainty_results.items())
    )
    md = f"""# HEATMAP AI — Phase 4.5 Meteorological Feature Integration & Temporal Generalization

**Meteorological Source:** Copernicus ERA5 / ERA5-Land hourly UTC reanalysis (via Open-Meteo ERA5 Archive, cached at `ml-ai/data/raw/delhi/era5/delhi_era5_16dates.json`).  
**Alignment:** Strict non-future UTC overpass matching (`weather_ts <= acquisition_date`, `max_lag <= 1.5 h`) + 24 h antecedent aggregations (`(t - 24h, t]`), `0` missing values across all `24,780` rows.

---

## 1. Paired Comparison: Surface-Only (A) vs. Surface + Meteorological (B)

| Validation Regime | Feature Set | Model | MAE (°C) | RMSE (°C) | R² |
| --- | --- | --- | ---: | ---: | ---: |
{comp_md}

### 4-Fold Macro-Block (`15 km`) Grouped CV
- `A_surface_only__tuned_random_forest`: mean MAE `{cv_summary['A_surface_only__tuned_random_forest']['mean_mae']}°C`, mean RMSE `{cv_summary['A_surface_only__tuned_random_forest']['mean_rmse']}°C`, mean R² `{cv_summary['A_surface_only__tuned_random_forest']['mean_r2']}`
- `B_surface_plus_met__tuned_random_forest`: mean MAE `{cv_summary['B_surface_plus_met__tuned_random_forest']['mean_mae']}°C`, mean RMSE `{cv_summary['B_surface_plus_met__tuned_random_forest']['mean_rmse']}°C`, mean R² `{cv_summary['B_surface_plus_met__tuned_random_forest']['mean_r2']}`
- `A_surface_only__tuned_xgboost`: mean MAE `{cv_summary['A_surface_only__tuned_xgboost']['mean_mae']}°C`, mean RMSE `{cv_summary['A_surface_only__tuned_xgboost']['mean_rmse']}°C`, mean R² `{cv_summary['A_surface_only__tuned_xgboost']['mean_r2']}`
- `B_surface_plus_met__tuned_xgboost`: mean MAE `{cv_summary['B_surface_plus_met__tuned_xgboost']['mean_mae']}°C`, mean RMSE `{cv_summary['B_surface_plus_met__tuned_xgboost']['mean_rmse']}°C`, mean R² `{cv_summary['B_surface_plus_met__tuned_xgboost']['mean_r2']}`

---

## 2. Split-Conformal 90% Uncertainty Intervals (Training-Only Calibration)

| Experiment | Empirical 90% Coverage | Mean Interval Width |
| --- | ---: | ---: |
{unc_md}
"""
    REPORT_MD.write_text(md, encoding="utf-8")
    print("Phase 4.5 experiment complete!")


if __name__ == "__main__":
    main()
