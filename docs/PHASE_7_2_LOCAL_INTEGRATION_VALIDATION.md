# HEATMAP AI — Phase 7.2 Local Shadow API Integration Validation

**Artifact Validated:** `ml-ai/models/experimental/delhi_lst_v1/B_surface_era5_rf.joblib` (`95.241 MB`, `delhi_lst_rf_era5_v1_experimental`)  
**Genuine Test Row Used:** `delhi_1km_r001_c033` (`2025-09-26T05:25:16.186764Z`, `is_synthetic: false`, held-out test split, observed LST `34.861 °C`)

---

## 1. Startup & Environment Command

Launched `uvicorn` locally with `SHADOW_ML_ENABLED=true` and `SHADOW_MODEL_PATH=models/experimental/delhi_lst_v1/B_surface_era5_rf.joblib` in process environment (leaving `.env` and production config untouched):

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

- **Cold Startup + 95.2 MB Artifact Load Time:** **`7,008.69 ms`** (`~7.01 s`) until `GET /api/v1/shadow/health` returned `200 OK`.
- **Real Model Loaded:** `true` (`model_version: "delhi_lst_rf_era5_v1_experimental"`).

---

## 2. Live HTTP Validation Results

| Endpoint / Check | HTTP Status | Latency | Verified Result |
| --- | :---: | ---: | --- |
| `GET /api/v1/shadow/health` | `200` | — | `enabled: true`, `lst_model_loaded: true`, `experimental: true`, `heat_risk_available: true`, `reason: null` |
| `POST /api/v1/shadow/lst-estimate` (genuine row) | `200` | `141.8 ms` | `estimated_lst_c: 34.248 °C` (observed: `34.861 °C`), `uncertainty_90_interval_c: [28.361, 40.135]` (`global_split_conformal`), `is_observed_satellite: false`, `is_experimental: true`, `eligible_for_production: false` |
| `POST /api/v1/shadow/lst-estimate` (missing ERA5) | `422` | — | Rejected missing `meteorology` |
| `POST /api/v1/shadow/lst-estimate` (`ndvi=1.5`) | `422` | — | Rejected out-of-range NDVI |
| `POST /api/v1/shadow/lst-estimate` (`ndbi="NaN"`) | `422` | — | Rejected non-finite input |
| `POST /api/v1/shadow/lst-estimate` (`201` zones) | `422` | — | Rejected oversized batch (`max_length=200`) |
| `POST /api/v1/shadow/heat-risk` (genuine row) | `200` | `2.13 ms` | `risk_model_label: "experimental_surface_heat_proxy"`, `surface_heat_intensity.intensity_score: 49.54`, `urban_heat_vulnerability_proxy.score: 19.81` (`"low"`), `population_exposure.status: "unavailable"` |
| `GET /health` (production) | `200` | — | `status: "ok"`, `service: "heatmap-ml-ai"`, `gemini.fallback: "deterministic"` |
| `POST /api/v1/analyze` (`:8001` stopped) | `502` | — | `"Geospatial service is unreachable."` (unchanged upstream handling; full mocked API tests pass in `pytest`: `80/80`) |

---

## 3. Unresolved Blockers & Limitations

1. **Startup / Memory Footprint:** `~7.0 s` startup and `95.2 MB` artifact size require dedicated memory when `SHADOW_ML_ENABLED=true`.
2. **Global Conformal Interval:** Only `global_split_conformal` (`±5.89 °C`) is bundled in the artifact; `residual_normalized_conformal` requires bundling the auxiliary scale estimator.
3. **Production Scope:** Single-city Delhi `1 km` experimental validation only; `100 m` resolution, multi-city LOCO validation, and population/vulnerability data remain pending.
