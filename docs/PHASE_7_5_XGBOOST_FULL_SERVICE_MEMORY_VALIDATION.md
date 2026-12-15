# Phase 7.5 — Full XGBoost Shadow API Memory Validation (512 MB Render Feasibility)

**Date:** 2026-12-15  
**Scope:** ML/AI workstream only (`ml-ai/` and `docs/`). No `frontend/`, `geospatial/`, production `weighted_rule_based` scoring, `/api/v1/analyze` contract, or model artifacts (`B_surface_era5_rf.joblib`, `D_surface_era5_xgb.joblib`) were modified.

---

## 1. Local Configuration Tested

Executed via [profile_phase7_5_xgb_service.py](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/ml-ai/scripts/profile_phase7_5_xgb_service.py) against a live single-worker Uvicorn (`workers=1`) FastAPI process using an in-memory ephemeral `SHADOW_API_TOKEN` (never printed or persisted):

- `SHADOW_ML_ENABLED=true`
- `SHADOW_MODEL_PATH=models/experimental/delhi_lst_v1/D_surface_era5_xgb.joblib`
- `SHADOW_API_TOKEN=<ephemeral local token>`

---

## 2. Full-Service Process Memory Measurements (`psutil`)

Measured on the live single-worker FastAPI + Uvicorn server process:

| Stage | Description | RSS (MB) | Peak Working Set (MB) |
| :--- | :--- | :---: | :---: |
| **A** | Before application startup (Python + `psutil`) | `87.62` | `87.62` |
| **B** | After FastAPI imports (`import app.main`, `874.21 ms`) | `110.12` | `110.12` |
| **C** | After application startup and XGBoost model loading | `301.54` | `302.26` |
| **D** | After authentication initialization (`SHADOW_API_TOKEN`) | `301.54` | `302.26` |
| **E** | Before HTTP inference request | `301.89` | `302.26` |
| **F** | Peak RSS during actual HTTP inference (5 ms sampler) | `305.11` | `305.11` |
| **G** | RSS after HTTP inference | `305.11` | `305.11` |
| **H** | After 10 sequential HTTP inference requests | `305.20` | `305.20` |

### Startup & Inference Timings

| Metric | Measured Value |
| :--- | :---: |
| FastAPI import time | `874.21 ms` |
| Model load + auth initialization time | `1,952.78 ms` |
| Total API lifespan startup time | `2,020.56 ms` |
| First HTTP `POST /api/v1/shadow/lst-estimate` latency | `392.75 ms` |
| Sequential 10-request latency (min / mean / max) | `338.61 ms` / `354.43 ms` / `362.32 ms` |

Memory growth across 10 sequential inference requests was `+0.09 MB` (`305.11 MB` -> `305.20 MB`).

---

## 3. Live HTTP Endpoint, Auth, and Genuine Prediction Verification

### Endpoint & Authentication Checks

| Check | HTTP Status | Verified Behavior |
| :--- | :---: | :--- |
| `GET /health` | `200` | Production health endpoint unaffected |
| `GET /api/v1/shadow/health` | `200` | `enabled=true`, `lst_model_loaded=true`, `model_identifier="D_surface_era5_xgb"`, `model_version="delhi_lst_xgb_era5_v1_experimental"`, `selected_model_path="models/experimental/delhi_lst_v1/D_surface_era5_xgb.joblib"` |
| `POST /api/v1/shadow/lst-estimate` (missing token) | `401` | Rejected unauthenticated request |
| `POST /api/v1/shadow/lst-estimate` (invalid token) | `401` | Rejected invalid bearer token |
| `POST /api/v1/shadow/lst-estimate` (missing `met_air_temp_c`) | `422` | Rejected incomplete ERA5 meteorology |
| `POST /api/v1/shadow/lst-estimate` (valid token + 27 features) | `200` | Returned finite LST + conformal interval |
| `POST /api/v1/shadow/heat-risk` (valid token) | `200` | `risk_model_label="experimental_surface_heat_proxy"`, `population_exposure.status="unavailable"` |

### Genuine Held-Out Observation Prediction

- **Zone / Date:** `delhi_1km_r001_c033` at `2025-09-26T05:25:16.186764Z` (from `delhi_expanded_landsat.parquet`, `test` partition)
- **Observed Landsat LST:** `34.861 °C`
- **Predicted LST (`D_surface_era5_xgb`):** `35.914 °C` (finite, `is_observed_satellite=false`, `is_experimental=true`, `eligible_for_production=false`)
- **90% Conformal Interval:** `[30.723, 41.105] °C` (`uncertainty_method="global_split_conformal"`)

---

## 4. Dual-Model Preservation Verification

Switching `SHADOW_MODEL_PATH` back to `models/experimental/delhi_lst_v1/B_surface_era5_rf.joblib` in a separate process confirmed:

- **Random Forest (`B_surface_era5_rf`):** Loaded cleanly (`lst_model_loaded=true`, `model_version="delhi_lst_rf_era5_v1_experimental"`, load time `4,065.97 ms`), with `616.76 MB` settled RSS and `1,054.16 MB` peak working set (exceeds 512 MB).
- **No automatic fallback:** Pointing `SHADOW_MODEL_PATH` to a nonexistent path resulted in `lst_model_loaded=false`, `model_identifier=null`, and `pipeline=null`.

---

## 5. 512 MB Hard-Limit Feasibility & Remaining Risks

- **Hard-limit simulation status:** Docker is not installed on this Windows host, and no Linux cgroup memory limit was enforced. All measurements above are ordinary Windows `psutil` RSS and `peak_wset` observations.
- **Estimated Render Free headroom (512 MB, `--workers 1`):**
  - Peak working set observed across startup + 10 sequential inferences: `305.20 MB` (`59.6%` of `512 MB`).
  - Estimated headroom: **`206.80 MB`** (`40.4%` of `512 MB`).
- **Remaining risks:**
  1. Linux glibc/allocator RSS inside the Python 3.12 Docker container may differ slightly from Windows `psutil` working set; multi-zone batch requests (`up to 200 zones`) will add transient DataFrame/array allocation overhead.
  2. Live geospatial service integration (`geospatial_api_url`) was not exercised here because the local geospatial service is not running in this ML-only validation.
  3. `D_surface_era5_xgb` has slightly lower chronological accuracy (`RMSE 2.9009 °C`, `R² 0.8634`) than `B_surface_era5_rf` (`RMSE 2.7481 °C`, `R² 0.8774`) and remains experimental only.

---

## 6. Production Regression & Full Test Suite Results

- **Targeted API, scoring, and shadow tests** (`pytest tests/test_api.py tests/test_scoring.py tests/test_shadow_api.py -q`): **`17 passed`**, `0 failed` (`4.09s`).
- **Full `ml-ai` pytest suite** (`pytest -q`): **`82 passed`**, `0 failed` (`23.26s`).
- Production `/api/v1/analyze` and `weighted_rule_based` remain unchanged; live geospatial service calls remain unverified locally without a running geospatial instance.

---

## 7. Final Verdict

**A. FITS COMFORTABLY — suitable for controlled Render Free deployment testing.**

With a single Uvicorn worker (`--workers 1`), `SHADOW_MODEL_PATH=models/experimental/delhi_lst_v1/D_surface_era5_xgb.joblib`, and `SHADOW_API_TOKEN` configured, the complete FastAPI service peaked at `305.20 MB` (`206.80 MB` below the `512 MB` limit) with `+0.09 MB` growth over 10 sequential inferences. Controlled Render Free testing should still verify container memory behavior under Linux cgroup enforcement once deployed.
