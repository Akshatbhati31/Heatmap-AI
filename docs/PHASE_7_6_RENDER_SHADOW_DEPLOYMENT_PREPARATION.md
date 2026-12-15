# Phase 7.6 — Controlled Render Free Deployment Preparation

**Date:** 2026-12-15  
**Scope:** ML/AI workstream only (`ml-ai/`, `render.shadow.yaml`, and `docs/`). No `frontend/`, `geospatial/`, production `weighted_rule_based` scoring, `/api/v1/analyze` contract, or model artifacts (`B_surface_era5_rf.joblib`, `D_surface_era5_xgb.joblib`) were modified or deployed.

---

## 1. Strategy: Separate Shadow Service Without Disturbing Production

To test the low-memory experimental XGBoost Shadow API on Render Free (`512 MB` RAM) without touching any existing production ML service:

- **Existing production configuration (`ml-ai/Dockerfile`)** remains untouched, with `SHADOW_ML_ENABLED=false` and no shadow endpoints exposed.
- **Dedicated Shadow Render Blueprint ([render.shadow.yaml](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/render.shadow.yaml))** and **Shadow Dockerfile ([Dockerfile.shadow](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/ml-ai/Dockerfile.shadow))** define a completely separate Render web service (`heatmap-ai-ml-shadow`).

---

## 2. Exact Render Configuration & Docker Build Context

| Setting | Value |
| :--- | :--- |
| Service name | `heatmap-ai-ml-shadow` |
| Plan / RAM | `free` (`512 MB` RAM) |
| Runtime | `docker` |
| Docker build context (`rootDir`) | `ml-ai` |
| Dockerfile path | `./Dockerfile.shadow` |
| Health check path | `/health` |
| Auto-deploy | `false` (manual controlled deploy only) |
| Start command | `sh -c "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"` |

Using `--workers 1` is mandatory on Render Free so the model and Python/FastAPI runtime are never duplicated across worker processes.

---

## 3. Environment Variables

| Variable | Template Default | Notes |
| :--- | :--- | :--- |
| `SHADOW_ML_ENABLED` | `"false"` | Kept `false` in the template until `SHADOW_API_TOKEN` and all Render settings are manually verified |
| `SHADOW_MODEL_PATH` | `"models/experimental/delhi_lst_v1/D_surface_era5_xgb.joblib"` | Explicitly selects XGBoost + ERA5 (`0.2397 MB`) |
| `SHADOW_API_TOKEN` | `sync: false` (manual secret) | Must be set to a strong random secret in Render Dashboard before setting `SHADOW_ML_ENABLED=true` |
| `SHADOW_MAX_ZONES_PER_REQUEST` | `"200"` | Caps per-request batch size to bound transient DataFrame memory |
| `CORS_ORIGINS` | `"http://localhost:5173,http://127.0.0.1:5173"` | Restricts browser origins |

---

## 4. Artifact Packaging & Dual-Model Preservation

- `ml-ai/Dockerfile.shadow` copies **only**:
  - `requirements.txt`
  - `app/`
  - `models/experimental/delhi_lst_v1/D_surface_era5_xgb.joblib` (`251,301` bytes)
  - `models/experimental/delhi_lst_v1/D_surface_era5_xgb.meta.json` (`3,929` bytes)
- `ml-ai/.dockerignore` excludes `data/`, `reports/`, `scripts/`, `tests/`, `.env`, `.venv/`, and `__pycache__/`.
- `B_surface_era5_rf.joblib` (`99,867,855` bytes) and `B_surface_era5_rf.meta.json` (`2,627` bytes) are **excluded** from the shadow Docker image to keep the image lean, while remaining **preserved locally** on disk for research.
- **Important Git-build note:** `.gitignore` ignores `*.joblib` files. Therefore, if deploying via Render's Git-connected Docker build (rather than pushing a pre-built Docker image to a container registry), `D_surface_era5_xgb.joblib` will not be present in the Git checkout unless explicitly staged or fetched in an authenticated build/startup step.

---

## 5. Security, Startup, Health Checks & Memory Constraints

- **Fail-closed authentication:** When `SHADOW_ML_ENABLED=true` and `SHADOW_API_TOKEN` is unset, `/api/v1/shadow/lst-estimate` and `/api/v1/shadow/heat-risk` return `503`. With `SHADOW_API_TOKEN` set, missing or invalid tokens return `401` using constant-time `hmac.compare_digest`.
- **Startup & health checks:**
  - `GET /health` returns `200` regardless of shadow state, keeping Render's health check passing even if shadow mode is disabled or an artifact fails to load.
  - `GET /api/v1/shadow/health` reports `enabled`, `lst_model_loaded`, `model_identifier`, `model_version`, `model_type`, and safe `selected_model_path`.
  - No silent fallback: if `D_surface_era5_xgb.joblib` or its `.meta.json` is missing or mismatched, `lst_model_loaded` remains `false`.
- **Memory budget (`512 MB`):**
  - Phase 7.5 measured `305.20 MB` peak working set across FastAPI startup + 10 sequential HTTP inferences on Windows (`206.80 MB` headroom under `512 MB`).
  - Linux container RSS under Render Free cgroups must still be verified after manual deployment.

---

## 6. Manual Deployment Instructions (Not Executed)

1. Confirm `B_surface_era5_rf.joblib` and `D_surface_era5_xgb.joblib` remain untouched locally.
2. Build and verify the shadow image locally (or in a container registry) from `ml-ai/` using `Dockerfile.shadow` so `D_surface_era5_xgb.joblib` is included in the image layer.
3. Create a **new** Render Web Service (`heatmap-ai-ml-shadow`) on the **Free** plan (`512 MB`) using `render.shadow.yaml` (or matching settings: `rootDir: ml-ai`, `dockerfilePath: ./Dockerfile.shadow`, `healthCheckPath: /health`). Do **not** modify the existing production Render service.
4. Confirm `SHADOW_ML_ENABLED=false` on first deploy and verify `GET /health` returns `200` and `GET /api/v1/shadow/health` returns `enabled: false`.
5. In the Render Dashboard for `heatmap-ai-ml-shadow`, add a strong `SHADOW_API_TOKEN` secret, confirm `SHADOW_MODEL_PATH=models/experimental/delhi_lst_v1/D_surface_era5_xgb.joblib`, and then set `SHADOW_ML_ENABLED=true`.
6. Verify `GET /api/v1/shadow/health` reports `model_identifier: "D_surface_era5_xgb"` and `lst_model_loaded: true`, and test authenticated `POST /api/v1/shadow/lst-estimate`.

---

## 7. Rollback Procedure

1. **Immediate disable (no redeploy required):** Set `SHADOW_ML_ENABLED=false` in the Render Dashboard for `heatmap-ai-ml-shadow`. Shadow endpoints immediately return `503` and no model is loaded on restart.
2. **Full teardown:** Suspend or delete the `heatmap-ai-ml-shadow` service in Render. Because it is completely separate, the existing production ML service, `/api/v1/analyze`, and `weighted_rule_based` scoring remain unaffected throughout.
