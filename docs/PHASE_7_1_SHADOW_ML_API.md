# HEATMAP AI — Phase 7.1 Isolated Experimental ML Shadow API

**Scope:** Isolated experimental endpoints under `/api/v1/shadow/*` (`ml-ai/` only).  
**Production Impact:** **Zero** changes to `/api/v1/analyze`, `weighted_rule_based` scoring, Gemini fallback, `frontend/`, or `geospatial/`.

---

## 1. Configuration & Startup Lifecycle

Configured via [config.py](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/ml-ai/app/core/config.py) and `.env`:
- `SHADOW_ML_ENABLED=false` (**disabled by default** — no artifact is loaded on startup when `false`).
- `SHADOW_MODEL_PATH=models/experimental/delhi_lst_v1/B_surface_era5_rf.joblib`
- `SHADOW_MAX_ZONES_PER_REQUEST=200`

At FastAPI `lifespan` startup (`ml-ai/app/main.py`), `ShadowMLService.initialize()` loads the `.joblib` bundle **once** when `SHADOW_ML_ENABLED=true`. Missing, corrupt, or incompatible artifacts are caught gracefully with sanitized status messages (never exposing filesystem paths or stack traces) and never block production API startup.

---

## 2. Endpoints & Schemas (`ml-ai/app/routes/shadow.py`, `ml-ai/app/schemas/shadow.py`)

### A. `GET /api/v1/shadow/health`
Always reachable; reports `{ "enabled", "lst_model_loaded", "model_version", "experimental": true, "heat_risk_available", "reason" }`.

### B. `POST /api/v1/shadow/lst-estimate`
- Returns `503` when `SHADOW_ML_ENABLED=false` or the LST model artifact is unavailable.
- Rejects unexpected fields (`extra="forbid"`), `NaN`/`Inf`, missing ERA5 inputs, `vegetation_pct + built_up_pct > 100%`, and `is_synthetic=true` (`422`).
- Computes all 27 features in the exact `bundle["feature_names"]` order and returns `estimated_lst_c` (`°C`), `is_observed_satellite: false`, `is_experimental: true`, `eligible_for_production: false`, and Global Split-Conformal `uncertainty_90_interval_c` (`q90_global_c` from artifact metadata).

### C. `POST /api/v1/shadow/heat-risk`
- Returns `503` when `SHADOW_ML_ENABLED=false`.
- Calls `assess_zone_heat_risk()` (`ml-ai/app/services/heat_risk.py`), returning `risk_model_label: "experimental_surface_heat_proxy"` and separated `surface_heat_intensity`, `urban_heat_vulnerability_proxy`, and `population_exposure` (`status: "unavailable"` when population data is absent).

---

## 3. Verification & Limitations

- **Complete `ml-ai` pytest suite (`pytest -q`):** **80 passed, 0 failed, 0 skipped** (including `tests/test_shadow_api.py`, `tests/test_api.py`, and `tests/test_scoring.py`).
- **Known Limitations:** Experimental Delhi `1 km` RF+ERA5 model only; `global_split_conformal` interval (`±5.89°C`) is used when `residual_normalized_conformal` scale estimator is not bundled; forecasting (`Phase 6`) remains unexposed.
