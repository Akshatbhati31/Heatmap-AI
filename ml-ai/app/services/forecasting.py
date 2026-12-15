"""Phase 6 — Experimental Forecasting Research Pipeline (Strictly Leakage-Free).

Separates three distinct temporal targets:
  A. Next-day (24h) ERA5 2m air-temperature baseline using ONLY `t - 24h` inputs.
  B. Future Landsat LST estimation using ONLY prior observed zone state
     (`t_prev < t_target`) + target calendar encoding + `horizon_days`
     (archived NWP weather forecasts are NOT available; realized future ERA5
     is strictly excluded to prevent future-weather leakage).
  C. Historical deseasonalized LST trend estimation (°C / year).

Not an operational forecasting system; no LSTM/Transformers are used given the
72 irregular clear-sky satellite dates.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.services.ml_evaluation import evaluate_regression


class ForecastLeakageError(ValueError):
    """Raised when an input timestamp is >= target timestamp."""


def _parse_iso(ts: str) -> datetime:
    return datetime.fromisoformat(ts.strip().replace("Z", "+00:00"))


def _season_label(iso_date: str) -> str:
    m = int(iso_date[5:7])
    if m in (12, 1, 2):
        return "Winter (DJF)"
    if m in (3, 4, 5, 6):
        return "Summer/Pre-Monsoon (MAMJ)"
    if m in (7, 8, 9):
        return "Monsoon (JAS)"
    return "Post-Monsoon (ON)"


def _horizon_bucket(days: float) -> str:
    if days <= 30.0:
        return "07-30d"
    if days <= 90.0:
        return "31-90d"
    return ">90d"


def run_target_a_air_temp_24h_baseline(
    samples: Sequence[Mapping[str, Any]],
    *,
    train_dates: set[str],
    test_dates: set[str],
) -> dict[str, Any]:
    """Target A: 24h-ahead ERA5 2m air-temp persistence vs Ridge/RF using t-24h inputs only."""
    if train_dates & test_dates:
        raise ForecastLeakageError("train_dates and test_dates must not overlap.")

    feat_cols = [
        "lag_24h_air_temp_c",
        "lag_24h_dewpoint_c",
        "lag_24h_solar_rad_wm2",
        "lag_24h_surface_pressure_hpa",
        "lag_24h_wind_speed_mps",
        "month_sin",
        "month_cos",
    ]

    for s in samples:
        if _parse_iso(s["input_timestamp_utc"]) >= _parse_iso(s["target_timestamp_utc"]):
            raise ForecastLeakageError("Target A input timestamp must be strictly < target timestamp.")

    df = pd.DataFrame(samples)
    tr_df = df[df["target_date"].isin(train_dates)].reset_index(drop=True)
    te_df = df[df["target_date"].isin(test_dates)].reset_index(drop=True)
    if tr_df.empty or te_df.empty:
        raise ValueError("Target A requires non-empty train and test splits.")

    y_tr = tr_df["target_air_temp_c"].to_numpy(dtype=float)
    y_te = te_df["target_air_temp_c"].to_numpy(dtype=float)

    # 24h persistence baseline: predict target_air_temp_c == lag_24h_air_temp_c
    pers_pred = te_df["lag_24h_air_temp_c"].to_numpy(dtype=float)
    results: dict[str, Any] = {
        "persistence_24h": evaluate_regression(y_te, pers_pred),
    }

    for name, est in [
        ("ridge_24h", Ridge(alpha=1.0)),
        ("rf_24h", RandomForestRegressor(n_estimators=100, max_depth=8, random_state=42)),
    ]:
        pipe = Pipeline([("scaler", StandardScaler()), ("est", est)])
        pipe.fit(tr_df[feat_cols], y_tr)
        preds = np.asarray(pipe.predict(te_df[feat_cols]), dtype=float)
        results[name] = evaluate_regression(y_te, preds)

    return {
        "target": "era5_2m_air_temp_c_24h_ahead",
        "train_samples": int(len(tr_df)),
        "test_samples": int(len(te_df)),
        "models": results,
    }


def build_lagged_lst_pairs(df: pd.DataFrame) -> pd.DataFrame:
    """Pair each zone observation (t) with its strictly prior observation (t_prev < t)."""
    ordered = df.sort_values(["zone_id", "acquisition_date"]).copy()
    ordered["prev_date"] = ordered.groupby("zone_id")["acquisition_date"].shift(1)
    ordered["prev_lst_c"] = ordered.groupby("zone_id")["land_surface_temp_c"].shift(1)
    ordered["prev_ndvi"] = ordered.groupby("zone_id")["ndvi"].shift(1)
    ordered["prev_ndbi"] = ordered.groupby("zone_id")["ndbi"].shift(1)
    ordered["prev_veg_pct"] = ordered.groupby("zone_id")["vegetation_pct"].shift(1)
    ordered["prev_built_pct"] = ordered.groupby("zone_id")["built_up_pct"].shift(1)

    paired = ordered.dropna(subset=["prev_date", "prev_lst_c"]).copy()
    dt_curr = pd.to_datetime(paired["acquisition_date"], utc=True)
    dt_prev = pd.to_datetime(paired["prev_date"], utc=True)
    paired["horizon_days"] = (dt_curr - dt_prev).dt.total_seconds() / 86400.0
    if (paired["horizon_days"] <= 0).any():
        raise ForecastLeakageError("Found non-positive horizon_days in lagged LST pairs.")

    month = dt_curr.dt.month
    angle = 2.0 * math.pi * (month - 1) / 12.0
    paired["target_month_sin"] = np.sin(angle)
    paired["target_month_cos"] = np.cos(angle)
    return paired.reset_index(drop=True)


def run_target_b_future_lst_lagged_baseline(
    df: pd.DataFrame,
    *,
    train_dates: set[str],
    test_dates: set[str],
) -> dict[str, Any]:
    """Target B: Future LST estimation using ONLY prior satellite state (no future ERA5)."""
    if train_dates & test_dates:
        raise ForecastLeakageError("train_dates and test_dates must not overlap.")

    paired = build_lagged_lst_pairs(df)
    tr_df = paired[paired["acquisition_date"].isin(train_dates)].reset_index(drop=True)
    te_df = paired[paired["acquisition_date"].isin(test_dates)].reset_index(drop=True)
    if tr_df.empty or te_df.empty:
        raise ValueError("Target B requires non-empty lagged train and test splits.")

    feat_cols = [
        "prev_lst_c",
        "prev_ndvi",
        "prev_ndbi",
        "prev_veg_pct",
        "prev_built_pct",
        "horizon_days",
        "target_month_sin",
        "target_month_cos",
    ]
    y_tr = tr_df["land_surface_temp_c"].to_numpy(dtype=float)
    y_te = te_df["land_surface_temp_c"].to_numpy(dtype=float)

    preds_map: dict[str, np.ndarray] = {
        "persistence_last_lst": te_df["prev_lst_c"].to_numpy(dtype=float),
    }
    for name, est in [
        ("ridge_lagged_lst", Ridge(alpha=1.0)),
        ("rf_lagged_lst", RandomForestRegressor(n_estimators=100, max_depth=12, random_state=42, n_jobs=-1)),
    ]:
        pipe = Pipeline([("scaler", StandardScaler()), ("est", est)])
        pipe.fit(tr_df[feat_cols], y_tr)
        preds_map[name] = np.asarray(pipe.predict(te_df[feat_cols]), dtype=float)

    models_summary = {name: evaluate_regression(y_te, pr) for name, pr in preds_map.items()}

    # Breakdowns for Ridge/RF vs Persistence
    te_horizons = [_horizon_bucket(float(h)) for h in te_df["horizon_days"]]
    te_seasons = [_season_label(d) for d in te_df["acquisition_date"]]
    te_dates = [d[:10] for d in te_df["acquisition_date"]]

    def _grp(keys: list[str], pr: np.ndarray) -> dict[str, dict[str, float | int]]:
        out: dict[str, dict[str, float | int]] = {}
        for k in sorted(set(keys)):
            idx = [i for i, v in enumerate(keys) if v == k]
            m = evaluate_regression(y_te[idx], pr[idx])
            out[k] = {"count": len(idx), "mae": m["mae"], "rmse": m["rmse"]}
        return out

    return {
        "target": "future_land_surface_temp_c_without_nwp_forecasts",
        "train_rows": int(len(tr_df)),
        "test_rows": int(len(te_df)),
        "models": models_summary,
        "by_horizon_rf": _grp(te_horizons, preds_map["rf_lagged_lst"]),
        "by_horizon_persistence": _grp(te_horizons, preds_map["persistence_last_lst"]),
        "by_season_rf": _grp(te_seasons, preds_map["rf_lagged_lst"]),
        "by_date_rf": _grp(te_dates, preds_map["rf_lagged_lst"]),
    }


def estimate_historical_lst_trend(df: pd.DataFrame) -> dict[str, Any]:
    """Target C: Deseasonalized historical LST trend (°C/year) across sampled dates."""
    work = df[["acquisition_date", "land_surface_temp_c"]].copy()
    work["season"] = [_season_label(d) for d in work["acquisition_date"]]
    season_means = work.groupby("season")["land_surface_temp_c"].transform("mean")
    work["deseasonalized_anomaly_c"] = work["land_surface_temp_c"] - season_means

    daily = work.groupby("acquisition_date", as_index=False)["deseasonalized_anomaly_c"].mean()
    dts = pd.to_datetime(daily["acquisition_date"], utc=True)
    years_since_start = ((dts - dts.min()).dt.total_seconds() / (86400.0 * 365.25)).to_numpy(dtype=float)
    anoms = daily["deseasonalized_anomaly_c"].to_numpy(dtype=float)

    slope_c_per_yr, intercept = np.polyfit(years_since_start, anoms, 1)
    return {
        "target": "historical_deseasonalized_lst_trend",
        "unique_dates": int(len(daily)),
        "span_years": round(float(years_since_start.max()), 3),
        "slope_c_per_year": round(float(slope_c_per_yr), 4),
        "caveat": (
            "Computed on irregular clear-sky Landsat scenes only; low statistical power "
            "and clear-sky selection bias preclude definitive climate-trend claims."
        ),
    }
