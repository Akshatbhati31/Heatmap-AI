# HEATMAP AI — Phase 7.4 Render Deployment Preparation & Safety Fixes

**Status:** Deployment preparation complete; **not deployed, not committed, not pushed**.

---

## 1. Artifact Packaging Decision

Evaluated three distribution options for `B_surface_era5_rf.joblib` (`95.241 MB`):
- **A. Package ONLY the required model directory in the Docker image (`COPY models/experimental/delhi_lst_v1 ./models/experimental/delhi_lst_v1`):** Zero external network dependencies at startup, deterministic `~4–7 s` cold load when `SHADOW_ML_ENABLED=true`, and `ml-ai/data/` (`raw/` + `processed/`) is excluded via `ml-ai/.dockerignore`.
- **B. Remote object storage download at startup:** Adds cloud credentials, cold-start network failure modes, and slower boots.
- **C. Render Persistent Disk:** Requires paid disk add-on and manual/CI sync.

**Decision:** **Option A** implemented in [Dockerfile](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/ml-ai/Dockerfile) and [.dockerignore](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/ml-ai/.dockerignore).

---

## 2. Docker Build & Worker Configuration

- `ml-ai/Dockerfile` sets `WORKDIR /app`, `SHADOW_ML_ENABLED=false`, `SHADOW_MODEL_PATH=models/experimental/delhi_lst_v1/B_surface_era5_rf.joblib`, and `CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]` to avoid duplicating the `95 MB` model across multiple worker processes.
- **Local Docker Build Status:** `docker` CLI is not installed in this local Windows environment (`docker --version` returned command not found), so the image was not built locally and must be built by Render / Docker CI.

---

## 3. Shadow API Security & Rate-Limiting Assessment

- **Optional Token Authentication (`SHADOW_API_TOKEN`):**
  - Implemented in [shadow.py](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/ml-ai/app/routes/shadow.py) using constant-time `hmac.compare_digest` on `Authorization: Bearer <token>` or `X-Shadow-Token`.
  - **Fail-Closed Guarantee:** If `SHADOW_ML_ENABLED=true` while `SHADOW_API_TOKEN` is empty, shadow inference endpoints return `503` (never silently exposing enabled shadow endpoints publicly without authentication). Missing or invalid tokens return `401 Unauthorized`.
  - Production `/health` and `/api/v1/analyze` remain completely separate and unaffected.
- **Rate Limiting:** No fragile in-memory per-process limiter was added (in-memory counters do not protect multi-instance deployments). If shadow mode is enabled on Render, apply Render/Cloudflare/reverse-proxy rate limiting at the edge.

---

## 4. Git Hygiene Findings

Updated [.gitignore](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/.gitignore) to ignore:
- `ml-ai/data/raw/` (large Landsat GeoTIFFs & ERA5 caches)
- `ml-ai/data/processed/` (multi-MB Parquet datasets & processed GeoTIFFs)
- `*.joblib` (prevents accidentally pushing `95 MB` model binaries near GitHub's `100 MB` limit)

All existing local research datasets and artifacts were preserved untouched on disk.

---

## 5. Verification & Remaining Render Dashboard Checks

- **Complete `ml-ai` pytest suite (`pytest -q`):** Executed after all Phase 7.4 edits (see test summary below).
- **Remaining Render Dashboard Checks Before Deployment:**
  1. Confirm Render service RAM tier (`>= 1 GB` recommended before ever enabling `SHADOW_ML_ENABLED=true`).
  2. Keep `SHADOW_ML_ENABLED=false` in production; if enabling in a staging/shadow Render service, set both `SHADOW_ML_ENABLED=true` and a strong `SHADOW_API_TOKEN` in Render Environment Variables.
  3. Trigger Docker build on Render and verify `GET /health` + `GET /api/v1/shadow/health`.
