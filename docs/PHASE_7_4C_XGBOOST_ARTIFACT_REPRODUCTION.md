# Phase 7.4C — XGBoost Model Artifact Reproduction

**Date:** 2026-12-15  
**Scope:** ML/AI workstream only (`ml-ai/` and `docs/`). No `frontend/`, `geospatial/`, production scoring (`/api/v1/analyze`, `weighted_rule_based`), or `B_surface_era5_rf.*` artifacts were modified.

---

## 1. Objective

Reproduce the previously evaluated Phase 4.9 experimental XGBoost + ERA5 estimator (`D_surface_era5_xgb`) as a separate serialized artifact without altering training methodology, feature engineering, hyperparameters, split manifests, or production scoring, and verify deserialization, feature schema, and held-out inference in a fresh Python process.

---

## 2. Source Data and Manifest Availability

All required Phase 4.8/4.9 source files and manifests were confirmed present on disk before training:

- **Combined dataset:** `ml-ai/data/processed/delhi/delhi_expanded_landsat.parquet` (`111,626` rows, `0` synthetic rows)
- **Temporal split manifest:** `ml-ai/data/manifests/delhi_temporal_split_manifest.csv` (`72` acquisition dates partitioned into `43` train / `14` calibration / `15` test dates)
- **Reference feature schema:** `ml-ai/models/experimental/delhi_lst_v1/B_surface_era5_rf.meta.json` (`27` ordered features)

Existing `B_surface_era5_rf.joblib` and `B_surface_era5_rf.meta.json` were left untouched.

---

## 3. Exact Reproduction Procedure

Implemented in [reproduce_phase7_4c_xgb.py](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/ml-ai/scripts/reproduce_phase7_4c_xgb.py):

1. Loaded and verified the expanded dataset and split manifest using `run_delhi_expanded_experiments.verify_expanded_dataset()` and `_prepare_Xy(df)`.
2. Verified that the `27` feature columns match `B_surface_era5_rf.meta.json` in exact name and order.
3. Applied the exact chronological split from `delhi_temporal_split_manifest.csv`:
   - **Train:** `43` dates (`2020-03-13` to `2023-11-09`, `66,735` rows)
   - **Calibration:** `14` dates (`21,969` rows)
   - **Test:** `15` dates (`22,922` rows)
4. Constructed the exact Phase 4.9 pipeline:
   - `sklearn.pipeline.Pipeline([("scaler", StandardScaler()), ("est", XGBRegressor(**XGB_PARAMS))])`
   - `XGB_PARAMS`: `n_estimators=160`, `max_depth=6`, `learning_rate=0.08`, `subsample=0.85`, `colsample_bytree=0.85`, `reg_alpha=0.1`, `reg_lambda=1.0`, `random_state=42`, `n_jobs=-1`, `verbosity=0`.
5. Fitted on `train` rows (`721.45 ms`) and computed the `90%` global split-conformal quantile on `calibration` absolute residuals (`q90_global_c = 5.1915 °C`, full interval width `10.3830 °C`).
6. Exported the bundle with `joblib.dump(..., compress=3)` to:
   - `ml-ai/models/experimental/delhi_lst_v1/D_surface_era5_xgb.joblib`
   - `ml-ai/models/experimental/delhi_lst_v1/D_surface_era5_xgb.meta.json`

---

## 4. Artifact Size and Metadata Validation

| Property | Value |
| :--- | :--- |
| Artifact path | `ml-ai/models/experimental/delhi_lst_v1/D_surface_era5_xgb.joblib` |
| Metadata path | `ml-ai/models/experimental/delhi_lst_v1/D_surface_era5_xgb.meta.json` |
| Model identifier | `D_surface_era5_xgb` (`delhi_lst_xgb_era5_v1_experimental`) |
| Artifact size | `251,301` bytes (`0.2397 MB`) |
| Feature count | `27` (exact match with `B_surface_era5_rf.meta.json`) |
| Conformal `q90_global_c` | `5.1915 °C` (mean width `10.3830 °C`) |

The metadata records:
- `model_version`, `model_identifier`, `model_type`, `experimental_status`
- Exact `27` `feature_names` in order and `required_units`
- `training_data_provenance` (`111,626` total rows, `0` synthetic rows, Delhi NCT EPSG:32643 1 km grid)
- `training_split_info` (`43` train / `14` calibration / `15` test dates)
- `hyperparameters`
- Preserved `original_phase_4_9_metrics` (`MAE: 2.3028 °C`, `RMSE: 2.9009 °C`, `R²: 0.8634`)
- Explicit `validation_disclaimer` stating that reproducing the artifact does not independently validate or establish new accuracy claims beyond the preserved Phase 4.8/4.9 evaluation
- `known_limitations`

---

## 5. Fresh-Process Load and Prediction Verification

Executed in a separate Python subprocess (`--verify-only`) with `psutil`:

| Check / Measurement | Observed Result |
| :--- | :--- |
| Deserialization status | Success (`joblib.load`) |
| Load time | `139.67 ms` |
| Feature count | `27` |
| Feature order exact match | `True` (matches both `D_surface_era5_xgb.meta.json` and `B_surface_era5_rf.meta.json`) |
| Held-out test row | `zone_id = delhi_1km_r001_c033`, `acquisition_date = 2025-09-26T05:25:16.186764Z` |
| Observed LST | `34.861 °C` |
| Predicted LST | `35.9137 °C` (finite) |
| 90% conformal interval | `[30.7222, 41.1052] °C` (`±5.1915 °C`) |
| Single-row inference time | `77.37 ms` |
| Baseline RSS | `152.80 MB` |
| RSS after `joblib.load` | `278.87 MB` |
| RSS after inference | `281.84 MB` |
| Peak working set (`peak_wset`) | `281.84 MB` |

---

## 6. Reproducibility Notes and Differences

- **Artifact size:** `251,301` bytes (`0.2397 MB`) matches the `0.239 MB` compressed size reported in Phase 4.9.
- **Conformal interval width:** `2 × 5.1915 = 10.3830 °C`, matching the `10.38 °C` global split-conformal width reported in Phase 4.9.
- **Evaluation metrics:** No new accuracy metrics were computed or claimed; the preserved Phase 4.9 metrics (`MAE: 2.3028 °C`, `RMSE: 2.9009 °C`, `R²: 0.8634`) are carried as historical reference only.
- **Memory footprint:** Peak working set of `281.84 MB` in a standalone Python process is ~`780 MB` lower than the `1,062.01 MB` peak measured for `B_surface_era5_rf` in Phase 7.4A, making `D_surface_era5_xgb` a viable candidate for further 512 MB FastAPI Shadow API memory profiling if desired.
