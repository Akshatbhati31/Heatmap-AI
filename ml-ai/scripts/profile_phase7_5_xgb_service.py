"""Phase 7.5: Full FastAPI + Uvicorn XGBoost Shadow API memory & HTTP validation.

Measures the complete single-worker FastAPI service with `D_surface_era5_xgb.joblib`
configured via `SHADOW_MODEL_PATH` and an ephemeral `SHADOW_API_TOKEN` (never printed
or persisted), using a genuine held-out Delhi test observation.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

import httpx
import pandas as pd
import psutil

REPO_ROOT = Path(__file__).resolve().parents[2]
ML_AI_DIR = REPO_ROOT / "ml-ai"
PARQUET_PATH = ML_AI_DIR / "data" / "processed" / "delhi" / "delhi_expanded_landsat.parquet"
SPLIT_MANIFEST_PATH = ML_AI_DIR / "data" / "manifests" / "delhi_temporal_split_manifest.csv"
XGB_META_PATH = (
    ML_AI_DIR / "models" / "experimental" / "delhi_lst_v1" / "D_surface_era5_xgb.meta.json"
)
XGB_REL_PATH = "models/experimental/delhi_lst_v1/D_surface_era5_xgb.joblib"
RF_REL_PATH = "models/experimental/delhi_lst_v1/B_surface_era5_rf.joblib"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _mem_mb(proc: psutil.Process) -> dict[str, float]:
    info = proc.memory_info()
    return {
        "rss_mb": round(info.rss / (1024 * 1024), 2),
        "peak_wset_mb": round(getattr(info, "peak_wset", info.rss) / (1024 * 1024), 2),
    }


def _load_genuine_heldout_payload() -> tuple[dict[str, Any], float]:
    meta = json.loads(XGB_META_PATH.read_text(encoding="utf-8"))
    split_df = pd.read_csv(SPLIT_MANIFEST_PATH)
    test_dates = set(
        split_df.loc[split_df["split_partition"] == "test", "acquisition_date"].astype(str)
    )
    df = pd.read_parquet(PARQUET_PATH)
    test_df = df.loc[df["acquisition_date"].astype(str).isin(test_dates)]
    row = test_df.iloc[0]

    payload = {
        "city": "Delhi",
        "zones": [
            {
                "zone_id": str(row["zone_id"]),
                "acquisition_date": str(row["acquisition_date"]),
                "ndvi": float(row["ndvi"]),
                "ndbi": float(row["ndbi"]),
                "vegetation_pct": float(row["vegetation_pct"]),
                "built_up_pct": float(row["built_up_pct"]),
                "is_synthetic": False,
                "meteorology": {
                    "met_air_temp_c": float(row["met_air_temp_c"]),
                    "met_dewpoint_c": float(row["met_dewpoint_c"]),
                    "met_relative_humidity_pct": float(row["met_relative_humidity_pct"]),
                    "met_solar_rad_wm2": float(row["met_solar_rad_wm2"]),
                    "met_surface_pressure_hpa": float(row["met_surface_pressure_hpa"]),
                    "met_wind_speed_mps": float(row["met_wind_speed_mps"]),
                    "met_wind_u10_mps": float(row["met_wind_u10_mps"]),
                    "met_wind_v10_mps": float(row["met_wind_v10_mps"]),
                    "met_precip_24h_mm": float(row["met_precip_24h_mm"]),
                    "met_air_temp_24h_mean_c": float(row["met_air_temp_24h_mean_c"]),
                    "met_diurnal_temp_range_24h_c": float(row["met_diurnal_temp_range_24h_c"]),
                },
            }
        ],
    }
    observed_lst = float(row["land_surface_temp_c"])
    assert len(meta["feature_names"]) == 27
    return payload, observed_lst


def _run_server_mode(port: int, startup_metrics_path: Path) -> None:
    if str(ML_AI_DIR) not in sys.path:
        sys.path.insert(0, str(ML_AI_DIR))

    proc = psutil.Process(os.getpid())
    stage_a = _mem_mb(proc)

    t_import0 = time.perf_counter()
    import uvicorn
    from app.main import app  # noqa: WPS433

    import_time_ms = round((time.perf_counter() - t_import0) * 1000.0, 2)
    stage_b = _mem_mb(proc)

    orig_init = app.state.shadow_ml.initialize
    startup_t0 = time.perf_counter()

    def _wrapped_init(settings: Any) -> None:
        t_model0 = time.perf_counter()
        orig_init(settings)
        model_load_ms = round((time.perf_counter() - t_model0) * 1000.0, 2)
        stage_c_d = _mem_mb(proc)
        api_startup_ms = round((time.perf_counter() - startup_t0) * 1000.0, 2)
        startup_metrics_path.write_text(
            json.dumps(
                {
                    "A_before_app_startup": stage_a,
                    "B_after_fastapi_imports": stage_b,
                    "C_after_startup_and_xgb_load": stage_c_d,
                    "D_after_auth_init": stage_c_d,
                    "fastapi_import_time_ms": import_time_ms,
                    "model_load_and_auth_init_ms": model_load_ms,
                    "api_startup_time_ms": api_startup_ms,
                    "lst_model_loaded": app.state.shadow_ml.state.lst_model_loaded,
                    "auth_configured": app.state.shadow_ml.state.expected_token is not None,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    app.state.shadow_ml.initialize = _wrapped_init  # type: ignore[method-assign]
    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=port,
        workers=1,
        log_level="warning",
    )
    server = uvicorn.Server(config)
    server.run()


def _verify_rf_and_no_fallback_mode() -> None:
    if str(ML_AI_DIR) not in sys.path:
        sys.path.insert(0, str(ML_AI_DIR))

    from app.core.config import Settings
    from app.services.shadow_ml import ShadowMLService

    proc = psutil.Process(os.getpid())
    rf_svc = ShadowMLService()
    t0 = time.perf_counter()
    rf_svc.initialize(
        Settings(
            shadow_ml_enabled=True,
            shadow_model_path=RF_REL_PATH,
            shadow_api_token="ephemeral-verify-token",
        )
    )
    rf_load_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    rf_mem = _mem_mb(proc)

    missing_svc = ShadowMLService()
    missing_svc.initialize(
        Settings(
            shadow_ml_enabled=True,
            shadow_model_path="models/experimental/delhi_lst_v1/does_not_exist.joblib",
            shadow_api_token="ephemeral-verify-token",
        )
    )

    print(
        json.dumps(
            {
                "rf_loaded": rf_svc.state.lst_model_loaded,
                "rf_model_identifier": rf_svc.state.model_identifier,
                "rf_model_version": rf_svc.state.model_version,
                "rf_load_time_ms": rf_load_ms,
                "rf_rss_mb": rf_mem["rss_mb"],
                "rf_peak_wset_mb": rf_mem["peak_wset_mb"],
                "missing_model_loaded": missing_svc.state.lst_model_loaded,
                "missing_model_identifier": missing_svc.state.model_identifier,
                "no_automatic_fallback": (
                    not missing_svc.state.lst_model_loaded
                    and missing_svc.state.pipeline is None
                ),
            },
            indent=2,
        )
    )


def run_validation() -> dict[str, Any]:
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    ephemeral_token = secrets.token_urlsafe(24)

    with tempfile.TemporaryDirectory() as tmpdir:
        startup_file = Path(tmpdir) / "startup_metrics.json"
        env = os.environ.copy()
        env["SHADOW_ML_ENABLED"] = "true"
        env["SHADOW_MODEL_PATH"] = XGB_REL_PATH
        env["SHADOW_API_TOKEN"] = ephemeral_token

        proc = subprocess.Popen(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--run-server",
                "--port",
                str(port),
                "--startup-file",
                str(startup_file),
            ],
            cwd=str(ML_AI_DIR),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

        try:
            deadline = time.time() + 30.0
            ready = False
            while time.time() < deadline:
                if proc.poll() is not None:
                    raise RuntimeError(
                        f"Uvicorn exited early with code {proc.returncode}: {proc.stderr.read()}"
                    )
                try:
                    resp = httpx.get(f"{base_url}/health", timeout=1.0)
                    if resp.status_code == 200:
                        ready = True
                        break
                except httpx.HTTPError:
                    time.sleep(0.1)

            if not ready:
                raise TimeoutError("Timed out waiting for local Shadow FastAPI server.")

            startup_metrics = json.loads(startup_file.read_text(encoding="utf-8"))
            srv_ps = psutil.Process(proc.pid)

            health_prod = httpx.get(f"{base_url}/health", timeout=5.0)
            health_shadow = httpx.get(f"{base_url}/api/v1/shadow/health", timeout=5.0)

            payload, observed_lst = _load_genuine_heldout_payload()
            headers = {"Authorization": f"Bearer {ephemeral_token}"}

            # Negative auth & input validation tests
            r_no_auth = httpx.post(f"{base_url}/api/v1/shadow/lst-estimate", json=payload, timeout=5.0)
            r_bad_auth = httpx.post(
                f"{base_url}/api/v1/shadow/lst-estimate",
                json=payload,
                headers={"Authorization": "Bearer wrong-token"},
                timeout=5.0,
            )
            bad_era5_payload = json.loads(json.dumps(payload))
            del bad_era5_payload["zones"][0]["meteorology"]["met_air_temp_c"]
            r_missing_era5 = httpx.post(
                f"{base_url}/api/v1/shadow/lst-estimate",
                json=bad_era5_payload,
                headers=headers,
                timeout=5.0,
            )

            # E. Before HTTP inference
            stage_e = _mem_mb(srv_ps)

            # F. Peak RSS during actual HTTP inference
            peak_rss_during_infer = stage_e["rss_mb"]
            stop_sampling = threading.Event()

            def _sample() -> None:
                nonlocal peak_rss_during_infer
                while not stop_sampling.is_set():
                    try:
                        cur = srv_ps.memory_info().rss / (1024 * 1024)
                        if cur > peak_rss_during_infer:
                            peak_rss_during_infer = cur
                    except psutil.NoSuchProcess:
                        break
                    time.sleep(0.005)

            sampler = threading.Thread(target=_sample, daemon=True)
            sampler.start()
            t_inf0 = time.perf_counter()
            r_infer = httpx.post(
                f"{base_url}/api/v1/shadow/lst-estimate",
                json=payload,
                headers=headers,
                timeout=10.0,
            )
            first_infer_latency_ms = round((time.perf_counter() - t_inf0) * 1000.0, 2)
            stop_sampling.set()
            sampler.join(timeout=1.0)

            # G. After inference
            stage_g = _mem_mb(srv_ps)
            peak_rss_during_infer = round(max(peak_rss_during_infer, stage_g["rss_mb"]), 2)

            # H. Sequential inference (10 requests)
            seq_latencies: list[float] = []
            for _ in range(10):
                ts = time.perf_counter()
                rs = httpx.post(
                    f"{base_url}/api/v1/shadow/lst-estimate",
                    json=payload,
                    headers=headers,
                    timeout=10.0,
                )
                assert rs.status_code == 200
                seq_latencies.append((time.perf_counter() - ts) * 1000.0)
            stage_h = _mem_mb(srv_ps)

            # Heat-risk endpoint check
            hr_payload = {
                "zones": [
                    {
                        "zone_id": payload["zones"][0]["zone_id"],
                        "land_surface_temp_c": r_infer.json()["results"][0]["estimated_lst_c"],
                        "ndvi": payload["zones"][0]["ndvi"],
                        "ndbi": payload["zones"][0]["ndbi"],
                        "vegetation_pct": payload["zones"][0]["vegetation_pct"],
                        "built_up_pct": payload["zones"][0]["built_up_pct"],
                        "lst_source": "model_estimated",
                    }
                ]
            }
            r_hr = httpx.post(
                f"{base_url}/api/v1/shadow/heat-risk",
                json=hr_payload,
                headers=headers,
                timeout=10.0,
            )

            infer_body = r_infer.json()
            z0 = infer_body["results"][0]
            assert math.isfinite(z0["estimated_lst_c"])

            xgb_results = {
                "memory_stages_mb": {
                    **startup_metrics,
                    "E_before_http_inference": stage_e,
                    "F_peak_rss_during_http_inference_mb": peak_rss_during_infer,
                    "G_after_http_inference": stage_g,
                    "H_after_10_sequential_inferences": stage_h,
                },
                "inference_latency_ms": {
                    "first_http_request_ms": first_infer_latency_ms,
                    "sequential_10_min_ms": round(min(seq_latencies), 2),
                    "sequential_10_mean_ms": round(sum(seq_latencies) / len(seq_latencies), 2),
                    "sequential_10_max_ms": round(max(seq_latencies), 2),
                },
                "http_checks": {
                    "prod_health_status": health_prod.status_code,
                    "shadow_health_status": health_shadow.status_code,
                    "shadow_health_body": health_shadow.json(),
                    "missing_token_status": r_no_auth.status_code,
                    "invalid_token_status": r_bad_auth.status_code,
                    "missing_era5_status": r_missing_era5.status_code,
                    "lst_estimate_status": r_infer.status_code,
                    "lst_estimate_response": {
                        "is_experimental": infer_body["is_experimental"],
                        "eligible_for_production": infer_body["eligible_for_production"],
                        "model_version": infer_body["model_version"],
                        "model_identifier": infer_body["model_identifier"],
                        "model_type": infer_body["model_type"],
                        "zone_id": z0["zone_id"],
                        "acquisition_date": payload["zones"][0]["acquisition_date"],
                        "observed_lst_c": round(observed_lst, 4),
                        "estimated_lst_c": z0["estimated_lst_c"],
                        "is_observed_satellite": z0["is_observed_satellite"],
                        "uncertainty_90_interval_c": z0["uncertainty_90_interval_c"],
                        "uncertainty_method": z0["uncertainty_method"],
                    },
                    "heat_risk_status": r_hr.status_code,
                    "heat_risk_model_label": r_hr.json()["risk_model_label"],
                    "heat_risk_population_exposure_status": r_hr.json()["results"][0][
                        "population_exposure"
                    ]["status"],
                },
            }
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()

    rf_check = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--verify-rf"],
        capture_output=True,
        text=True,
        check=True,
    )
    return {
        "xgboost_full_service": xgb_results,
        "dual_model_rf_switch_verification": json.loads(rf_check.stdout),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-server", action="store_true")
    parser.add_argument("--port", type=int, default=8009)
    parser.add_argument("--startup-file", type=str, default="")
    parser.add_argument("--verify-rf", action="store_true")
    args = parser.parse_args()

    if args.run_server:
        _run_server_mode(args.port, Path(args.startup_file))
        return
    if args.verify_rf:
        _verify_rf_and_no_fallback_mode()
        return

    print(json.dumps(run_validation(), indent=2))


if __name__ == "__main__":
    main()
