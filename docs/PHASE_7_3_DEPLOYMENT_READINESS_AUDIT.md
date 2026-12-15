# HEATMAP AI — Phase 7.3 Shadow ML Deployment Readiness Audit

**Verdict:** **`READY AFTER SPECIFIC FIXES`**  
*(Safe to deploy with `SHADOW_ML_ENABLED=false` once repository/Docker packaging is aligned; enabling `SHADOW_ML_ENABLED=true` on Render requires the specific fixes in Section 5.)*

---

## 1. Production Regression Check

- **Local Geospatial Service (`http://localhost:8001/health`):** **Unavailable** (`ConnectError [WinError 10061]`). Live end-to-end `:8000 → :8001` HTTP call was not executed because `:8001` is not running locally.
- **Automated Regression Suite (`pytest tests/test_api.py tests/test_scoring.py tests/test_shadow_api.py -v`):** **15 passed, 0 failed** in `2.12 s`:
  - `GET /health` and `POST /api/v1/analyze` contract verified (`tests/test_api.py`).
  - Deterministic Gemini fallback verified (`test_gemini_not_configured_uses_deterministic_fallback`).
  - `weighted_rule_based` v1.0.0 production scoring verified (`tests/test_scoring.py`, 5/5).
  - Shadow API isolation and disabled-by-default verified (`tests/test_shadow_api.py`, 4/4).

---

## 2. Render Compatibility Audit

- **Render Config & Plan:** No `render.yaml` exists in the repository; the active Render instance plan/RAM tier **cannot be verified from code and must be checked in the Render dashboard** (Render Free/Starter instances are typically `512 MB` RAM).
- **Start Command & Python Version:** `ml-ai/Dockerfile` uses `python:3.12-slim` and `CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]` (single worker by default).
- **Artifact Availability in Deployment:**
  - `ml-ai/Dockerfile` only runs `COPY app ./app` — **`ml-ai/models/` is NOT copied into the container image**.
  - `.gitignore` does not ignore `ml-ai/data/` or `ml-ai/models/`; the `95.241 MB` `.joblib` artifact is near GitHub's `100 MB` file limit and raw Landsat GeoTIFFs should not be committed to Git.
- **Memory, Startup Time & Workers:**
  - Measured cold startup + `95.241 MB` RF artifact load: **`7,008.69 ms` (`~7.01 s`)** locally.
  - Uncompressed RF model + `scikit-learn`/`xgboost`/`pyarrow`/`shap` stack requires substantial RAM (~250–400 MB+ total process RSS). **Multiple Uvicorn workers (`--workers > 1`) would duplicate the 95 MB model per process** and risk OOM on `512 MB` instances.
- **Dependency Footprint:** `ml-ai/requirements.txt` includes `pyarrow`, `xgboost`, `shap`, `scikit-learn`, `pandas`, `numpy` (increases Render image build time and size even when `SHADOW_ML_ENABLED=false`).

---

## 3. Environment Configuration Audit

- `SHADOW_ML_ENABLED` defaults to `false` in [config.py](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/ml-ai/app/core/config.py) and [.env.example](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/ml-ai/.env.example).
- `SHADOW_MODEL_PATH` (`models/experimental/delhi_lst_v1/B_surface_era5_rf.joblib`) resolves relative to `ML_AI_ROOT` (no hardcoded local Windows paths).
- No production secrets are exposed in `.env.example` or shadow responses.

---

## 4. Reliability & Security Audit

- **Verified Safe:** Strict Pydantic `extra="forbid"`, `allow_inf_nan=False`, `max_length=200` zones/request, `is_synthetic=true` rejection, sanitized `503` errors (no filesystem paths or stack traces), and PII-free structured logging.
- **Security Gap if Enabled Publicly:** `/api/v1/shadow/*` endpoints have **no authentication or rate limiting**. Leaving `SHADOW_ML_ENABLED=false` in public production prevents unauthorized CPU-bound RF inference; enabling it publicly without an auth header/API key or rate limit risks abuse.

---

## 5. Blockers & Exact Recommended Fixes

1. **Confirm Render RAM Tier & Pin `--workers 1`:** Verify Render plan has `>= 1 GB` RAM before enabling `SHADOW_ML_ENABLED=true`, and keep `uvicorn` at 1 worker.
2. **Artifact Distribution:** Do not commit `ml-ai/data/` or `95 MB` `.joblib` files to Git; add them to `.gitignore` and either mount a Render Persistent Disk or fetch the versioned artifact from private object storage with SHA-256 verification at startup (or update `Dockerfile` if using a private registry).
3. **Protect Shadow Endpoints:** Add a shared-secret header / bearer check (e.g. `SHADOW_API_TOKEN`) and rate limiting before ever setting `SHADOW_ML_ENABLED=true` on a public Render service.
4. **Split Offline Training vs. Serving Dependencies (Optional Optimization):** Move training/EDA/explainability-only packages (`shap`, `xgboost`, `pyarrow` if unused at runtime) to `requirements-ml-dev.txt` to keep the Render serving image lean.
