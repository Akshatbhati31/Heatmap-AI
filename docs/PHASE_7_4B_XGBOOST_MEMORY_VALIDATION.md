# HEATMAP AI — Phase 7.4B XGBoost Low-Memory Model Feasibility

**Conclusion:** **`D. Inconclusive`** *(Blocker: no serialized `D_surface_era5_xgb` artifact exists on disk, and retraining is disallowed in this phase.)*

---

## 1. Artifact Discovery & Blocker

Inspected `ml-ai/models/` recursively:
- `ml-ai/models/experimental/delhi_lst_v1/B_surface_era5_rf.joblib` (`99,867,855` bytes = `95.241 MB`)
- `ml-ai/models/experimental/delhi_lst_v1/B_surface_era5_rf.meta.json` (`2,627` bytes)

**Blocker Identified:** No `D_surface_era5_xgb.joblib` or metadata file exists on disk. In Phase 4.9 ([run_phase4_9_final_selection.py](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/ml-ai/scripts/run_phase4_9_final_selection.py)), `D_surface_era5_xgb` was written only to a temporary file (`_tmp_xgb_size_check.joblib`) to measure its `0.239 MB` compressed size and then deleted (`unlink()`). Because retraining is prohibited in Phase 7.4B, actual `joblib.load()` RSS, peak working set, and live Shadow API inference latency for `D_surface_era5_xgb` **could not be measured**.

---

## 2. Phase 4.8 & 4.9 Comparison (`D_surface_era5_xgb` vs. `B_surface_era5_rf`)

From [PHASE_4_8_EXPANDED_MODEL_VALIDATION.md](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/docs/PHASE_4_8_EXPANDED_MODEL_VALIDATION.md) and [PHASE_4_9_FINAL_LST_MODEL.md](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/docs/PHASE_4_9_FINAL_LST_MODEL.md):

| Criterion | `D_surface_era5_xgb` | `B_surface_era5_rf` |
| --- | --- | --- |
| Chronological RMSE / R² | `2.9009 °C` / `0.8634` | **`2.7481 °C`** / **`0.8774`** |
| Spatial Macro-Block RMSE / R² | `1.0016 °C` / `0.9867` | **`0.9789 °C`** / **`0.9873`** |
| Spatial-Temporal RMSE / R² | `2.4119 °C` / `0.8783` | **`2.3818 °C`** / **`0.8813`** |
| Chronological Inference Latency | **`12.8 ms`** | `97.4 ms` |
| Compressed Artifact Size | **`0.239 MB`** (measured in P4.9) | `95.241 MB` |
| Global Split-Conformal 90% Coverage | `93.2%` (`10.38 °C` width) | `96.0%` (`11.77 °C` width) |

---

## 3. Shadow API Compatibility & Next Step

- **Shadow API Compatibility:** `ShadowMLService` ([shadow_ml.py](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/ml-ai/app/services/shadow_ml.py)) is estimator-agnostic and only requires a `.joblib` bundle containing `model_version`, `pipeline`, `feature_names`, and `conformal_calibration`. It can load an XGBoost bundle via `SHADOW_MODEL_PATH` without modifying or breaking `B_surface_era5_rf`.
- **512 MB Feasibility:** Baseline FastAPI RSS (`SHADOW_ML_ENABLED=false`) is `108.40 MB` (leaving `~403.6 MB` headroom). While a `0.239 MB` XGBoost artifact is expected to fit well within `512 MB`, this remains **unverified** until an authorized training/export step saves `D_surface_era5_xgb.joblib` and runs `psutil` RSS profiling.
