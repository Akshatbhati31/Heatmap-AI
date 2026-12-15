# HEATMAP AI — Dual-Model Experimental LST Architecture

**Date:** 2026-12-15  
**Scope:** ML/AI workstream (`ml-ai/` and `docs/`). Production `weighted_rule_based` scoring and `/api/v1/analyze` remain completely unchanged.

---

## 1. Architecture Decision

HEATMAP AI retains **both** experimental Delhi NCT 1 km Land Surface Temperature (LST) models as independent, selectable artifacts:

- **Model A (Preferred Experimental Model):** Random Forest + ERA5 (`B_surface_era5_rf.joblib`)
- **Model B (Low-Memory Experimental Candidate):** XGBoost + ERA5 (`D_surface_era5_xgb.joblib`)

Neither artifact replaces the other, and the Shadow ML service **never** silently falls back from one model to the other if loading fails.

---

## 2. Artifact Locations and Metadata

Both models and their metadata files are preserved under `ml-ai/models/experimental/delhi_lst_v1/`:

| Model | Artifact Path | Metadata Path | Compressed Size | Model Version |
| :--- | :--- | :--- | :--- | :--- |
| **Model A (RF + ERA5)** | `ml-ai/models/experimental/delhi_lst_v1/B_surface_era5_rf.joblib` | `ml-ai/models/experimental/delhi_lst_v1/B_surface_era5_rf.meta.json` | `95.241 MB` (`99,867,855` bytes) | `delhi_lst_rf_era5_v1_experimental` |
| **Model B (XGBoost + ERA5)** | `ml-ai/models/experimental/delhi_lst_v1/D_surface_era5_xgb.joblib` | `ml-ai/models/experimental/delhi_lst_v1/D_surface_era5_xgb.meta.json` | `0.2397 MB` (`251,301` bytes) | `delhi_lst_xgb_era5_v1_experimental` |

Both models share the exact same `27` ordered input features (`16` surface/temporal features + `11` ERA5 meteorological features) trained on the `43`-date chronological training split (`66,735` rows) and calibrated on the `14`-date calibration split (`21,969` rows) from `ml-ai/data/processed/delhi/delhi_expanded_landsat.parquet`.

---

## 3. Configurable Model Selection (`SHADOW_MODEL_PATH`)

Model selection is controlled exclusively by `SHADOW_MODEL_PATH` (with `SHADOW_ML_ENABLED=false` by default):

- **Default (`SHADOW_MODEL_PATH` unset):** `models/experimental/delhi_lst_v1/B_surface_era5_rf.joblib` (Random Forest).
- **Select XGBoost:** `SHADOW_MODEL_PATH=models/experimental/delhi_lst_v1/D_surface_era5_xgb.joblib`

### Validation and Fail-Closed Guarantees
1. **Exact Feature & Metadata Validation:** At startup (when `SHADOW_ML_ENABLED=true`), `ShadowMLService.initialize()` validates that the `.joblib` bundle contains `pipeline`, `feature_names`, and `model_version`. When the sibling `.meta.json` exists, it verifies that `meta["model_version"]` and `meta["feature_names"]` match the bundle identically.
2. **No Silent Fallback:** If the configured artifact is missing, corrupt, or fails metadata validation, `lst_model_loaded` is set to `false` and `unavailable_reason` is reported. The service **never** switches to the other model.
3. **Explicit Identification in Responses:** Both `GET /api/v1/shadow/health` and `POST /api/v1/shadow/lst-estimate` return `model_version`, `model_identifier` (`B_surface_era5_rf` or `D_surface_era5_xgb`), and `model_type`. Health responses expose only safe relative/filename `selected_model_path` values (never full host filesystem paths).

---

## 4. Memory and Validation Differences

XGBoost is **not** scientifically equivalent to Random Forest. Their preserved Phase 4.9 validation metrics and measured memory footprints differ substantially:

| Dimension | Model A: `B_surface_era5_rf` | Model B: `D_surface_era5_xgb` |
| :--- | :--- | :--- |
| **Chronological Test MAE (15 dates)** | `2.2105 °C` | `2.3028 °C` |
| **Chronological Test RMSE (15 dates)** | `2.7481 °C` | `2.9009 °C` |
| **Chronological Test R² (15 dates)** | `0.8774` | `0.8634` |
| **90% Split-Conformal Width** | `~11.77 °C` (`96.0%` coverage) | `10.3830 °C` (`q90 = 5.1915 °C`, Phase 4.9 coverage `93.2%`) |
| **Measured Peak Working Set** | `1,062.01 MB` (full FastAPI + RF, Phase 7.4A) | `281.84 MB` (standalone Python + XGBoost load & infer, Phase 7.4C) |
| **Preferred Role** | Preferred experimental model (local research / >1.5 GB RAM) | Low-memory candidate for 512 MB Render Free testing |

---

## 5. Deployment Behavior and Limitations

- **Local Research:** Both `B_surface_era5_rf.joblib` and `D_surface_era5_xgb.joblib` remain available for side-by-side comparison by setting `SHADOW_MODEL_PATH`.
- **Production API:** `SHADOW_ML_ENABLED=false` remains the default; `weighted_rule_based` scoring and `/api/v1/analyze` are completely unaffected.
- **Render Free (512 MB RAM):**
  - `B_surface_era5_rf.joblib` exceeds 512 MB RAM (`1,062.01 MB` peak working set) and must **not** be enabled on Render Free.
  - `D_surface_era5_xgb.joblib` is the **only** Render Free candidate, and must still undergo full-service FastAPI + Uvicorn memory validation (and container cgroup limit testing if deployed) before enabling shadow mode in a 512 MB environment.
- **Scientific Limitations:** Both models remain experimental Delhi NCT 1 km estimators trained on historical Landsat + ERA5 data; neither is an operational forecasting model or a replacement for observed satellite LST.
