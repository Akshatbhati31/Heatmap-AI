"""Phase 7.4C: Reproduce the Phase 4.9 experimental XGBoost + ERA5 artifact.

Reproduces ``D_surface_era5_xgb`` using the exact Phase 4.9 training procedure,
hyperparameters, 27-feature schema, and chronological split manifest, without
modifying ``B_surface_era5_rf.*`` or production scoring.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import psutil
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

REPO_ROOT = Path(__file__).resolve().parents[2]
ML_AI_DIR = REPO_ROOT / "ml-ai"
SCRIPTS_DIR = ML_AI_DIR / "scripts"
MODELS_DIR = ML_AI_DIR / "models" / "experimental" / "delhi_lst_v1"
DATA_DIR = ML_AI_DIR / "data"

PARQUET_PATH = DATA_DIR / "processed" / "delhi" / "delhi_expanded_landsat.parquet"
SPLIT_MANIFEST_PATH = DATA_DIR / "manifests" / "delhi_temporal_split_manifest.csv"
RF_META_PATH = MODELS_DIR / "B_surface_era5_rf.meta.json"

XGB_ARTIFACT_PATH = MODELS_DIR / "D_surface_era5_xgb.joblib"
XGB_META_PATH = MODELS_DIR / "D_surface_era5_xgb.meta.json"
SAMPLE_ROW_PATH = MODELS_DIR / "D_surface_era5_xgb.verify_row.json"

MODEL_VERSION = "delhi_lst_xgb_era5_v1_experimental"

XGB_PARAMS: dict[str, Any] = {
    "n_estimators": 160,
    "max_depth": 6,
    "learning_rate": 0.08,
    "subsample": 0.85,
    "colsample_bytree": 0.85,
    "reg_alpha": 0.1,
    "reg_lambda": 1.0,
    "random_state": 42,
    "n_jobs": -1,
    "verbosity": 0,
}


def _ensure_imports() -> Any:
    for p in (str(ML_AI_DIR), str(SCRIPTS_DIR)):
        if p not in sys.path:
            sys.path.insert(0, p)
    import run_delhi_expanded_experiments as p48  # type: ignore

    return p48


def _verify_sources() -> dict[str, Any]:
    missing = [
        str(p)
        for p in (PARQUET_PATH, SPLIT_MANIFEST_PATH, RF_META_PATH)
        if not p.exists()
    ]
    if missing:
        raise FileNotFoundError(f"Missing required source files: {missing}")
    rf_meta = json.loads(RF_META_PATH.read_text(encoding="utf-8"))
    return rf_meta


def reproduce_and_export() -> dict[str, Any]:
    rf_meta = _verify_sources()
    p48 = _ensure_imports()

    df, split_df, audit = p48.verify_expanded_dataset()
    _, X_era5_all, y_all = p48._prepare_Xy(df)

    expected_features = list(rf_meta["feature_names"])
    actual_features = list(X_era5_all.columns)
    if actual_features != expected_features:
        raise ValueError(
            f"Feature order mismatch: expected {expected_features}, got {actual_features}"
        )

    date_to_part = dict(
        zip(
            split_df["acquisition_date"].astype(str),
            split_df["split_partition"].astype(str),
        )
    )
    part_series = df["acquisition_date"].astype(str).map(date_to_part)
    if part_series.isna().any():
        raise ValueError("Some rows in df have acquisition_date missing from split_df")

    tr_mask = (part_series == "train").to_numpy()
    cal_mask = (part_series == "calibration").to_numpy()
    te_mask = (part_series == "test").to_numpy()

    X_train = X_era5_all.loc[tr_mask]
    y_train = y_all[tr_mask]
    X_cal = X_era5_all.loc[cal_mask]
    y_cal = y_all[cal_mask]
    X_test = X_era5_all.loc[te_mask]
    y_test = y_all[te_mask]

    xgb_pipe = Pipeline(
        [("scaler", StandardScaler()), ("est", XGBRegressor(**XGB_PARAMS))]
    )

    t0 = time.perf_counter()
    xgb_pipe.fit(X_train, y_train)
    train_time_ms = (time.perf_counter() - t0) * 1000.0

    cal_preds = xgb_pipe.predict(X_cal)
    abs_res_cal = np.abs(np.asarray(y_cal, dtype=float) - cal_preds)
    n_cal = len(abs_res_cal)
    q_level = min(1.0, math.ceil(0.90 * (n_cal + 1)) / n_cal)
    q90_global = float(np.quantile(abs_res_cal, q_level, method="higher"))

    bundle = {
        "model_version": MODEL_VERSION,
        "pipeline": xgb_pipe,
        "feature_names": actual_features,
        "conformal_calibration": {
            "q90_global_c": round(q90_global, 4),
        },
    }

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, XGB_ARTIFACT_PATH, compress=3)
    artifact_bytes = XGB_ARTIFACT_PATH.stat().st_size

    train_dates = sorted(df.loc[tr_mask, "acquisition_date"].astype(str).unique().tolist())
    cal_dates = sorted(df.loc[cal_mask, "acquisition_date"].astype(str).unique().tolist())
    test_dates = sorted(df.loc[te_mask, "acquisition_date"].astype(str).unique().tolist())

    meta: dict[str, Any] = {
        "model_version": MODEL_VERSION,
        "model_identifier": "D_surface_era5_xgb",
        "model_type": "sklearn.pipeline.Pipeline(StandardScaler + xgboost.XGBRegressor)",
        "experimental_status": "experimental_low_memory_reproduction",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "artifact_filename": XGB_ARTIFACT_PATH.name,
        "artifact_size_bytes": artifact_bytes,
        "artifact_size_mb": round(artifact_bytes / (1024 * 1024), 4),
        "feature_count": len(actual_features),
        "feature_names": actual_features,
        "required_units": rf_meta.get("required_units", {}),
        "training_data_provenance": {
            "dataset": str(PARQUET_PATH.relative_to(REPO_ROOT)).replace("\\", "/"),
            "split_manifest": str(SPLIT_MANIFEST_PATH.relative_to(REPO_ROOT)).replace("\\", "/"),
            "total_rows": int(len(df)),
            "train_rows": int(tr_mask.sum()),
            "calibration_rows": int(cal_mask.sum()),
            "test_rows": int(te_mask.sum()),
            "synthetic_rows": int((df["is_synthetic"] == True).sum()) if "is_synthetic" in df.columns else 0,  # noqa: E712
            "study_area": "Delhi NCT (EPSG:32643, 1 km analytical grid)",
        },
        "training_split_info": {
            "strategy": "strict_chronological_date_split",
            "train_dates_count": len(train_dates),
            "train_date_range": [train_dates[0], train_dates[-1]],
            "calibration_dates_count": len(cal_dates),
            "calibration_date_range": [cal_dates[0], cal_dates[-1]],
            "test_dates_count": len(test_dates),
            "test_date_range": [test_dates[0], test_dates[-1]],
            "conformal_q90_global_c": round(q90_global, 4),
            "conformal_mean_interval_width_c": round(2.0 * q90_global, 4),
        },
        "hyperparameters": XGB_PARAMS,
        "reproduction_train_time_ms": round(train_time_ms, 2),
        "original_phase_4_9_metrics": rf_meta.get("validation_metrics", {}).get(
            "chronological_xgb", {}
        ),
        "validation_disclaimer": (
            "Artifact reproduction only: re-exporting D_surface_era5_xgb using the Phase 4.9 "
            "procedure does not independently validate or establish new accuracy claims beyond "
            "the preserved Phase 4.8/4.9 evaluation."
        ),
        "known_limitations": rf_meta.get("known_limitations", [])
        + [
            "Chronological RMSE (2.9009 C) is higher than B_surface_era5_rf (2.7481 C) in Phase 4.9.",
            "Split-conformal interval width is global (+/- q90_global_c), not conditional per zone.",
        ],
    }

    XGB_META_PATH.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    # Save first genuine held-out test row for fresh-process verification
    first_test_idx = X_test.index[0]
    row_meta = df.loc[first_test_idx]
    sample_payload = {
        "zone_id": str(row_meta.get("zone_id", "")),
        "acquisition_date": str(row_meta.get("acquisition_date", "")),
        "observed_lst_c": float(y_test[0]),
        "features": {col: float(X_test.loc[first_test_idx, col]) for col in actual_features},
    }
    SAMPLE_ROW_PATH.write_text(json.dumps(sample_payload, indent=2), encoding="utf-8")

    return {
        "artifact_path": str(XGB_ARTIFACT_PATH),
        "meta_path": str(XGB_META_PATH),
        "artifact_size_bytes": artifact_bytes,
        "artifact_size_mb": round(artifact_bytes / (1024 * 1024), 4),
        "train_rows": int(tr_mask.sum()),
        "calibration_rows": int(cal_mask.sum()),
        "test_rows": int(te_mask.sum()),
        "train_time_ms": round(train_time_ms, 2),
        "q90_global_c": round(q90_global, 4),
    }


def verify_fresh_process() -> dict[str, Any]:
    proc = psutil.Process(os.getpid())
    baseline_rss_mb = proc.memory_info().rss / (1024 * 1024)

    t0 = time.perf_counter()
    bundle = joblib.load(XGB_ARTIFACT_PATH)
    load_time_ms = (time.perf_counter() - t0) * 1000.0
    after_load_rss_mb = proc.memory_info().rss / (1024 * 1024)

    meta = json.loads(XGB_META_PATH.read_text(encoding="utf-8"))
    rf_meta = json.loads(RF_META_PATH.read_text(encoding="utf-8"))
    sample = json.loads(SAMPLE_ROW_PATH.read_text(encoding="utf-8"))

    bundle_features = list(bundle["feature_names"])
    expected_features = list(rf_meta["feature_names"])
    if len(bundle_features) != 27:
        raise AssertionError(f"Expected 27 features, got {len(bundle_features)}")
    if bundle_features != expected_features:
        raise AssertionError("Feature ordering mismatch against B_surface_era5_rf.meta.json")
    if list(meta["feature_names"]) != bundle_features:
        raise AssertionError("Feature ordering mismatch against D_surface_era5_xgb.meta.json")

    X_row = pd.DataFrame([sample["features"]], columns=bundle_features)
    t1 = time.perf_counter()
    pred = float(bundle["pipeline"].predict(X_row)[0])
    infer_time_ms = (time.perf_counter() - t1) * 1000.0

    if not math.isfinite(pred):
        raise AssertionError(f"Non-finite prediction: {pred}")

    mem = proc.memory_info()
    after_infer_rss_mb = mem.rss / (1024 * 1024)
    peak_wset_mb = getattr(mem, "peak_wset", mem.rss) / (1024 * 1024)

    q90 = float(bundle["conformal_calibration"]["q90_global_c"])
    return {
        "model_version": bundle["model_version"],
        "feature_count": len(bundle_features),
        "feature_order_exact_match": True,
        "load_time_ms": round(load_time_ms, 2),
        "infer_time_ms": round(infer_time_ms, 2),
        "baseline_rss_mb": round(baseline_rss_mb, 2),
        "after_load_rss_mb": round(after_load_rss_mb, 2),
        "after_infer_rss_mb": round(after_infer_rss_mb, 2),
        "peak_wset_mb": round(peak_wset_mb, 2),
        "sample_zone_id": sample["zone_id"],
        "sample_acquisition_date": sample["acquisition_date"],
        "observed_lst_c": round(sample["observed_lst_c"], 4),
        "predicted_lst_c": round(pred, 4),
        "q90_global_c": q90,
        "interval_90_c": [round(pred - q90, 4), round(pred + q90, 4)],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()

    if args.verify_only:
        print(json.dumps(verify_fresh_process(), indent=2))
        return

    repro = reproduce_and_export()
    proc_res = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--verify-only"],
        capture_output=True,
        text=True,
        check=True,
    )
    verify = json.loads(proc_res.stdout)
    # Clean up temporary sample row file after verification
    if SAMPLE_ROW_PATH.exists():
        SAMPLE_ROW_PATH.unlink()

    print(json.dumps({"reproduction": repro, "fresh_process_verification": verify}, indent=2))


if __name__ == "__main__":
    main()
