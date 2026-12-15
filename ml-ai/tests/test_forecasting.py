from __future__ import annotations

import pandas as pd
import pytest

from app.services.forecasting import (
    ForecastLeakageError,
    estimate_historical_lst_trend,
    run_target_a_air_temp_24h_baseline,
    run_target_b_future_lst_lagged_baseline,
)


def _sample_era5_pairs() -> list[dict]:
    dates = [
        ("2024-01-10", 18.0, 19.0),
        ("2024-02-10", 21.0, 22.0),
        ("2024-03-10", 27.0, 28.0),
        ("2024-04-10", 33.0, 34.0),
        ("2024-05-10", 38.0, 39.0),
    ]
    rows = []
    for d, t_prev, t_curr in dates:
        rows.append(
            {
                "target_date": d,
                "input_timestamp_utc": f"{d}T00:00:00+00:00",
                "target_timestamp_utc": f"{d}T05:00:00+00:00",
                "lag_24h_air_temp_c": t_prev,
                "lag_24h_dewpoint_c": t_prev - 10.0,
                "lag_24h_solar_rad_wm2": 600.0,
                "lag_24h_surface_pressure_hpa": 985.0,
                "lag_24h_wind_speed_mps": 2.5,
                "month_sin": 0.5,
                "month_cos": 0.5,
                "target_air_temp_c": t_curr,
            }
        )
    return rows


def test_target_a_leakage_guard_and_baseline() -> None:
    samples = _sample_era5_pairs()
    res = run_target_a_air_temp_24h_baseline(
        samples,
        train_dates={"2024-01-10", "2024-02-10", "2024-03-10"},
        test_dates={"2024-04-10", "2024-05-10"},
    )
    assert "persistence_24h" in res["models"]
    assert "ridge_24h" in res["models"]

    bad = [dict(samples[0], input_timestamp_utc="2024-01-10T06:00:00+00:00")]
    with pytest.raises(ForecastLeakageError):
        run_target_a_air_temp_24h_baseline(bad, train_dates={"2024-01-10"}, test_dates={"2024-02-10"})


def test_target_b_and_c_chronological() -> None:
    dates = [
        "2023-02-10T05:00:00+00:00",
        "2023-05-10T05:00:00+00:00",
        "2024-02-10T05:00:00+00:00",
        "2024-05-10T05:00:00+00:00",
    ]
    rows = []
    for zid, offset in [("z1", 0.0), ("z2", 3.0)]:
        for i, dt in enumerate(dates):
            lst = 24.0 + (15.0 if "05-10" in dt else 0.0) + offset
            rows.append(
                {
                    "zone_id": zid,
                    "acquisition_date": dt,
                    "land_surface_temp_c": lst,
                    "ndvi": 0.2,
                    "ndbi": 0.3,
                    "vegetation_pct": 25.0,
                    "built_up_pct": 60.0,
                }
            )
    df = pd.DataFrame(rows)
    res_b = run_target_b_future_lst_lagged_baseline(
        df,
        train_dates={dates[0], dates[1], dates[2]},
        test_dates={dates[3]},
    )
    assert "persistence_last_lst" in res_b["models"]
    assert "rf_lagged_lst" in res_b["models"]
    assert res_b["models"]["rf_lagged_lst"]["rmse"] <= res_b["models"]["persistence_last_lst"]["rmse"]

    trend = estimate_historical_lst_trend(df)
    assert trend["unique_dates"] == 4
