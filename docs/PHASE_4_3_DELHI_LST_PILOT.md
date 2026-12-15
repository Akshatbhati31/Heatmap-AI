# HEATMAP AI — Phase 4.3 Genuine Delhi LST Pilot Audit & Evaluation

> **EXPERIMENTAL PILOT ONLY:** Evaluated on genuine Landsat C2 L2 Delhi NCT observations (`is_synthetic: false`), aggregated to `1 km × 1 km`. **No production model is selected from this experiment.**

---

## Part A — Grid Resolution Audit

- **Original Specification:** `100m x 100m (EPSG:32643)`
- **Current Pilot Dataset:** `1000m x 1000m (1km x 1km, EPSG:32643)` (**Matches 100 m spec:** `False`)
- **Why 1 km Was Used:** 1km x 1km (1,572 cells x 16 dates = 24,831 rows) was chosen in Phase 4.2 for fast pilot aggregation (~1,111 native 30m pixels per cell) vs ~149,000 cells/scene (~2.4M rows) at 100m x 100m.
- **30 m Raster Aggregation:** Source bands verified in `['EPSG:32643']` at `[30.0]` m resolution; aggregated consistently onto `1572` fixed `1 km` cells across all `16` dates (`1400–1572` valid cells/date depending on WRS-2 path 146/147 swath).
- **API Comparability:** Existing geospatial demo API uses 6 synthetic ~1.5km cells; live pipeline uses dynamic zoning. 1km pilot grid is coarser than the 100m x 100m target spec.

---

## Part B & C — Data & Leakage Audit (`PASS`)

- **Rows:** `24831` original → `24780` accepted (`rejected_low_coverage=51`)
- **Keys & Provenance:** `1572` unique zones, `16` dates, `80` spatial blocks, `0` duplicate `(city, zone_id, acquisition_date)` keys, `0` missing values, `24780` real rows (`0` synthetic).
- **Observed LST Distribution (°C):** mean `35.211`, SD `7.737`, min `17.893`, median `35.067`, max `57.314`.
- **Leakage Controls Verified:** `land_surface_temp_c` and rule-derived labels excluded from predictors; `StandardScaler` fit on training folds only; `spatial_block` outer split (`test_fraction=0.25`) + `spatial_group` 3-fold inner CV ensure zero spatial-block or `zone_id` overlap.

---

## Part D — Experimental Pilot Regression Comparison

| Model | MAE (°C) | RMSE (°C) | R² | Train/Tune (ms) | Inference (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `mean_regressor` | 6.1517 | 7.4168 | -0.0003 | 78.6 | 0.10 |
| `linear_regression` | 1.7954 | 2.2117 | 0.9111 | 8.6 | 1.33 |
| `random_forest_regressor` | 0.8912 | 1.2096 | 0.9734 | 7506.3 | 81.86 |
| `xgboost_regressor` | 0.8218 | 1.1126 | 0.9775 | 534.2 | 14.11 |
| `random_forest_regressor_tuned` | 0.7829 | 1.0880 | 0.9785 | 53236.2 | 71.54 |
| `xgboost_regressor_tuned` | 0.7837 | 1.0881 | 0.9785 | 7034.6 | 22.80 |

### Error Breakdown for Top Offline Candidate (`xgboost_regressor_tuned`)

#### By Acquisition Date
| Date | Test Zones | MAE (°C) | RMSE (°C) |
| --- | ---: | ---: | ---: |
| 2020-04-30 | 401 | 0.795 | 1.084 |
| 2020-09-28 | 334 | 0.578 | 0.717 |
| 2021-10-26 | 401 | 0.472 | 0.725 |
| 2022-02-07 | 401 | 0.504 | 0.673 |
| 2022-04-20 | 401 | 0.906 | 1.236 |
| 2023-02-10 | 401 | 0.657 | 0.913 |
| 2023-05-09 | 401 | 1.205 | 1.691 |
| 2023-09-30 | 401 | 1.295 | 1.563 |
| 2023-10-24 | 401 | 0.703 | 0.975 |
| 2024-02-29 | 401 | 0.717 | 0.949 |
| 2024-04-25 | 401 | 0.806 | 1.061 |
| 2024-10-18 | 401 | 0.798 | 1.096 |
| 2025-09-26 | 323 | 0.765 | 1.045 |
| 2025-10-13 | 401 | 0.508 | 0.707 |
| 2026-02-26 | 401 | 0.776 | 1.013 |
| 2026-09-30 | 401 | 1.016 | 1.299 |

#### By Spatial Block
| Spatial Block | Test Zones | MAE (°C) | RMSE (°C) |
| --- | ---: | ---: | ---: |
| `block_r00_c05` | 16 | 0.963 | 1.312 |
| `block_r01_c05` | 160 | 0.665 | 0.844 |
| `block_r01_c08` | 70 | 0.946 | 1.185 |
| `block_r02_c09` | 322 | 0.865 | 1.198 |
| `block_r02_c10` | 28 | 0.945 | 1.289 |
| `block_r03_c02` | 400 | 1.455 | 1.797 |
| `block_r03_c05` | 400 | 1.178 | 1.502 |
| `block_r03_c06` | 400 | 0.542 | 0.749 |
| `block_r03_c07` | 400 | 0.512 | 0.698 |
| `block_r03_c08` | 363 | 0.551 | 0.751 |
| `block_r03_c09` | 154 | 0.665 | 0.848 |
| `block_r04_c04` | 400 | 0.531 | 0.779 |
| `block_r04_c08` | 374 | 0.644 | 0.861 |
| `block_r05_c02` | 384 | 1.205 | 1.544 |
| `block_r05_c04` | 400 | 0.512 | 0.690 |
| `block_r06_c04` | 400 | 0.742 | 0.963 |
| `block_r06_c05` | 400 | 0.591 | 0.812 |
| `block_r07_c03` | 400 | 0.869 | 1.255 |
| `block_r07_c06` | 400 | 0.769 | 0.984 |
| `block_r07_c07` | 400 | 0.838 | 1.084 |

---

## Part E — Scientific Limitations

1. **Limited Temporal Sample:** Only **16** acquisition dates are available across 2020–2026 (clear-sky bias, minimal monsoon representation).
2. **Spatial Autocorrelation:** Adjacent `1 km` cells and repeated scenes share regional meteorological/atmospheric conditions.
3. **Single-City Pilot:** This is a **Delhi NCT** pilot only, not multi-city validation (8-city LOCO evaluation is pending).
4. **No Forecasting Capability:** Cross-sectional spectral/seasonal regression does not establish temporal forecasting capability.
5. **No Production Selection:** No production model can be selected from this experiment alone; `100 m × 100 m` resolution alignment and ERA5/DEM/WorldCover joins remain pending.
