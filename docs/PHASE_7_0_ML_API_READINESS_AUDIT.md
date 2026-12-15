# HEATMAP AI — Phase 7.0 ML API Readiness & Shadow Integration Audit

**Scope:** `ml-ai/` FastAPI service and experimental ML artifacts (read-only audit; **no endpoints implemented yet**).  
**Production Scoring Status:** `weighted_rule_based` v1.0.0 (`ml-ai/app/services/scoring.py`) remains completely intact and unchanged.

---

## 1. Current API Architecture

`ml-ai/app/main.py` exposes a FastAPI service (`heatmap-ml-ai`, port `8000`) with:
- **CORS (`CORSMiddleware`):** `allow_origins=settings.cors_origin_list` (default `http://localhost:5173,http://127.0.0.1:5173`), `allow_credentials=False`, `allow_methods=["GET", "POST", "OPTIONS"]`, `allow_headers=["*"]`.
- **Configuration (`app/core/config.py`):** Pydantic `BaseSettings` reading `.env` (`host`, `port`, `geospatial_api_url`, `geospatial_timeout_seconds=15.0`, `gemini_api_key`, `gemini_model`, `gemini_timeout_seconds=25.0`, `cors_origins`).
- **Auth / Rate Limiting:** None currently implemented on `ml-ai` routes.
- **Logging:** Standard Python `logging.getLogger(__name__)` warnings/exceptions for upstream errors, contract errors, and Gemini fallbacks (no request-body PII logging).
- **Model Artifact Loading:** **None** in `ml-ai/app/main.py` or `routes/`; production scoring is stateless and purely deterministic.

---

## 2. Endpoint & Schema Inventory

| Endpoint | Method | Handler | Request Schema | Response Schema | Purpose |
| --- | --- | --- | --- | --- | --- |
| `/` | `GET` | `app.main.root` | — | `dict` (hidden from OpenAPI) | Service discovery links |
| `/health` | `GET` | `routes.health.health` | — | `dict` | Service + Gemini config status |
| `/api/v1/analyze` | `POST` | `routes.analyze.analyze` | `AnalyzeRequest` | `AnalyzeResponse` | Public urban heat screening |

### Production Schemas (`app/schemas/analysis.py`)
- `AnalyzeRequest`: `city` (`str`, `1–120` chars, default `"Demo City"`), `data_mode` (`"demo" | "live"`, default `"demo"`).
- `AnalyzeResponse`: `analysis_id`, `city`, `data_mode`, `generated_at`, `data_source`, `disclaimer`, `summary` (`AnalysisSummary`), `zones` (`list[ZoneAnalysis]`), `ai` (`AIInfo`), `scoring_config` (`dict`), `test_area` (`dict | None`).
- `ZoneAnalysis`: `id`, `name`, `geometry`, `metrics` (`ZoneMetrics`), `priority_score` (`0–100`), `priority_level`, `drivers` (`list[Driver]`), `recommendations` (`list[Recommendation]`), `ai_insight`, `insight_source`, `data_source`, `data_quality`, `acquisition_date`, `is_synthetic`.

---

## 3. Production Scoring Flow

1. `routes/analyze.py` calls `fetch_geospatial_analysis(city, data_mode)` (`services/geospatial_client.py` → `POST :8001/internal/v1/geospatial/analyze`).
2. `services/analysis.py:build_analysis()` validates GeoJSON `FeatureCollection` + `FeatureProperties` (`land_surface_temp_c`, `ndvi`, `ndbi`, `vegetation_pct`, `built_up_pct`, provenance).
3. `services/scoring.py` computes deterministic `priority_score` (`0.35` LST + `0.20` NDVI + `0.15` NDBI + `0.15` Veg% + `0.15` Built%), `priority_level` (`critical >= 75`, `high >= 60`, `moderate >= 40`, `low < 40`), threshold `drivers`, and ranked `recommendations`.
4. `services/gemini.py:enrich_with_gemini()` optionally enriches narratives (timeout `25.0 s`), falling back to `services/narrative.py` on any error.

---

## 4. Experimental Model & Capability Inventory

| Capability | Module / Artifact | Status | Validation Summary & Limitations |
| --- | --- | --- | --- |
| **A. LST Estimation** | `ml-ai/models/experimental/delhi_lst_v1/B_surface_era5_rf.joblib` (`delhi_lst_rf_era5_v1_experimental`) | **Experimental / Shadow-Only** | Delhi NCT `1 km` (`111,626` rows, 72 dates). Chronological RMSE `2.7481°C` (`R² 0.8774`); Spatial-Temporal RMSE `2.3818°C` (`R² 0.8813`). Residual-normalized conformal 90% coverage `96.9%` (`11.23°C` mean width). **Not** validated at `100 m` or outside Delhi. |
| **B. Heat-Risk Proxy** | `ml-ai/app/services/heat_risk.py` (`experimental_surface_heat_proxy`) | **Experimental / Shadow-Only** | Separates `surface_heat_intensity`, `urban_heat_vulnerability_proxy` (`0.40/0.25/0.20/0.15`), and `population_exposure` (**`unavailable`**). Must **never** be represented as human health risk. |
| **C. Forecasting** | `ml-ai/app/services/forecasting.py` | **Research Baseline Only (Do Not Expose as Live Forecast)** | `24 h` ERA5 air-temp lag (`1.39°C` persistence RMSE) and `7–90+` day satellite revisit lag (`4.52°C` RF RMSE). **Not** operational daily forecasting (archived NWP forecasts and ground stations are unavailable). |

---

## 5. Required Input Features & Artifact Loading Feasibility

- **`delhi_lst_rf_era5_v1_experimental` (`27` features in exact order):**
  - 8 surface/derived: `ndvi` (`[-1,1]`), `ndbi` (`[-1,1]`), `vegetation_pct` (`%`), `built_up_pct` (`%`), `vegetation_deficit_pct` (`%`), `other_cover_pct` (`%`), `built_to_veg_ratio` (`ratio`), `ndbi_ndvi_diff` (`unitless`).
  - 8 overpass temporal: `month_sin`, `month_cos`, `day_of_year_sin`, `day_of_year_cos`, `season_winter`, `season_spring`, `season_summer`, `season_autumn`.
  - 11 ERA5 meteorological (strictly `weather_ts <= acquisition_date`): `met_air_temp_c` (`°C`), `met_dewpoint_c` (`°C`), `met_relative_humidity_pct` (`%`), `met_solar_rad_wm2` (`W/m²`), `met_surface_pressure_hpa` (`hPa`), `met_wind_speed_mps` (`m/s`), `met_wind_u10_mps` (`m/s`), `met_wind_v10_mps` (`m/s`), `met_precip_24h_mm` (`mm`), `met_air_temp_24h_mean_c` (`°C`), `met_diurnal_temp_range_24h_c` (`°C`).
- **Loading Feasibility (Verified Read-Only):**
  - `B_surface_era5_rf.joblib` (`95.241 MB`) loaded via `joblib.load()` in **`4,069.74 ms` (~4.1 s)**.
  - **Constraint:** Must be loaded once at FastAPI lifespan/startup (or lazy singleton) ONLY when `SHADOW_ML_ENABLED=true`, never per request; memory footprint (~150–250 MB RAM uncompressed) may exceed 512 MB free-tier container limits if co-hosted with other heavy dependencies.

---

## 6. Security, Reliability & Integration Safety Risks

1. **Missing Features / Invalid Inputs:** Shadow LST inference requires all 27 features (including historical ERA5). Missing ERA5 inputs must return `422` / `status: "unavailable"` rather than silent imputation.
2. **Preventing Production Confusion:** Shadow outputs must never be injected into `/api/v1/analyze` responses unless explicitly isolated under a `shadow` field or separate `/api/v1/shadow/*` endpoints with `is_experimental: true`, `eligible_for_production: false`, and `model_version` metadata.
3. **Pre-existing Merge Regression (`42384ed`) in `ml-ai`:** `geospatial_timeout_seconds` is still `15.0 s` in `app/core/config.py`, and `narrative.py` / `zone_insight.py` still contain demo-only wording from the `42384ed` merge.
4. **No Auth / Rate Limiting & Privacy:** Public endpoints lack rate-limiting; shadow inference logging must log only `request_id`, `model_version`, `zone_count`, `latency_ms`, and `status` — never client IPs, raw coordinates, or user identifiers.

---

## 7. Shadow Integration Proposal (**PROPOSAL ONLY — NOT IMPLEMENTED**)

### Proposed Environment Variables
- `SHADOW_ML_ENABLED`: `false` (default `false`; kill-switch to disable model loading and shadow routes)
- `SHADOW_MODEL_PATH`: `models/experimental/delhi_lst_v1/B_surface_era5_rf.joblib`
- `SHADOW_ALLOW_SYNTHETIC_INPUTS`: `false` (block `is_synthetic=true` inputs from shadow real-data models)
- `SHADOW_LOG_ENABLED`: `true` (structured PII-free latency/status logging)

### Proposed Isolated Endpoints & Schemas (Do Not Modify `/api/v1/analyze`)
1. **`GET /api/v1/shadow/health`** *(Proposal)*
   - Returns `{ "shadow_enabled": bool, "models_loaded": ["delhi_lst_rf_era5_v1_experimental"], "heat_risk_proxy_available": true, "forecasting_exposed": false }`.
2. **`POST /api/v1/shadow/lst-estimate`** *(Proposal)*
   - Request: `{ "city": "Delhi", "zones": [ { "zone_id", "acquisition_date", "ndvi", "ndbi", "vegetation_pct", "built_up_pct", "meteorology": {...}, "is_synthetic": false } ] }`
   - Response: `{ "is_experimental": true, "eligible_for_production": false, "model_version": "delhi_lst_rf_era5_v1_experimental", "results": [ { "zone_id", "estimated_lst_c", "conformal_90_interval_c": [low, high], "status" } ], "limitations": [...] }`
3. **`POST /api/v1/shadow/heat-risk`** *(Proposal)*
   - Calls `app.services.heat_risk.assess_zone_heat_risk()`.
   - Response: `{ "is_experimental": true, "risk_model_label": "experimental_surface_heat_proxy", "surface_heat_intensity": {...}, "urban_heat_vulnerability_proxy": {...}, "population_exposure": { "status": "unavailable", ... } }`.
4. **Forecasting (`Phase 6`):** **Not proposed for HTTP exposure** until archived NWP weather forecasts and daily thermal observations are acquired.

---

## 8. Test Results & Blockers

- **Complete `ml-ai` pytest suite (`pytest -q`):** **76 passed, 0 failed, 0 skipped** (covers `test_api.py`, `test_scoring.py`, `test_dataset_ingestion.py`, `test_dataset_splitting.py`, `test_feature_engineering.py`, `test_meteorological_features.py`, `test_ml_baselines.py`, `test_xgboost.py`, `test_ml_tuning.py`, `test_ml_final_evaluation.py`, `test_ml_explainability.py`, `test_heat_risk.py`, `test_forecasting.py`).
- **Key Blockers Before Production Promotion:**
  1. `100 m × 100 m` resolution validation (current experimental model is `1 km`).
  2. Multi-city Leave-One-City-Out validation across the other 7 Indian cities.
  3. Independent population/vulnerability dataset for `population_exposure`.
  4. `95.2 MB` RF artifact memory/startup footprint vs. `0.24 MB` XGBoost trade-off on constrained hosting.
