# HEATMAP AI — Phase 4.8 Expanded Delhi LST Model Validation

**Dataset:** `ml-ai/data/processed/delhi/delhi_expanded_landsat.parquet` (**111626** genuine rows, **72** dates, **1572** `1 km` `EPSG:32643` zones).  
**Meteorological Data:** `Copernicus ERA5 via Open-Meteo Archive (staggered 0.2109 deg reduced-Gaussian grid, 8 assigned cells)` (`0` missing values, `0` silent imputation).  
**Chronological Partition:** `43` train dates (`2020–2023`) / `14` calibration dates (`2024–2025`) / `15` final test dates (`2025–2026`).  
**Status:** Experimental validation only — **no production model selected**.

---

## 1. Model Comparison Across Validation Regimes

| Validation Regime | Model | MAE (°C) | RMSE (°C) | R² | Train (ms) | Inference (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `spatial_macro_block_15km` | `A_surface_only_rf` | 0.8622 | 1.2645 | 0.9789 | 3497.4 | 107.8 |
| `spatial_macro_block_15km` | `B_surface_era5_rf` | 0.6911 | 0.9789 | 0.9873 | 5369.0 | 123.7 |
| `spatial_macro_block_15km` | `C_surface_only_xgb` | 0.8828 | 1.2564 | 0.9791 | 593.4 | 13.9 |
| `spatial_macro_block_15km` | `D_surface_era5_xgb` | 0.7194 | 1.0016 | 0.9867 | 565.7 | 19.2 |
| `spatial_macro_block_15km` | `E_linear_regression_era5` | 1.4849 | 1.9804 | 0.9482 | 98.7 | 10.3 |
| `strict_chronological` | `A_surface_only_rf` | 2.6913 | 3.4071 | 0.8116 | 3133.6 | 95.0 |
| `strict_chronological` | `B_surface_era5_rf` | 2.2105 | 2.7481 | 0.8774 | 4308.8 | 97.4 |
| `strict_chronological` | `C_surface_only_xgb` | 2.5919 | 3.3114 | 0.8220 | 396.7 | 9.9 |
| `strict_chronological` | `D_surface_era5_xgb` | 2.3028 | 2.9009 | 0.8634 | 581.5 | 12.8 |
| `strict_chronological` | `E_linear_regression_era5` | 3.3546 | 5.6052 | 0.4901 | 65.5 | 5.7 |
| `spatial_temporal_SE_future` | `A_surface_only_rf` | 2.5039 | 3.0878 | 0.8005 | 2303.5 | 89.3 |
| `spatial_temporal_SE_future` | `B_surface_era5_rf` | 1.8945 | 2.3818 | 0.8813 | 3139.2 | 86.2 |
| `spatial_temporal_SE_future` | `C_surface_only_xgb` | 2.3810 | 2.9732 | 0.8150 | 348.4 | 4.9 |
| `spatial_temporal_SE_future` | `D_surface_era5_xgb` | 1.8904 | 2.4119 | 0.8783 | 434.8 | 5.8 |
| `spatial_temporal_SE_future` | `E_linear_regression_era5` | 3.4831 | 4.8924 | 0.4991 | 62.4 | 3.4 |

### 4-Fold Macro-Block (`15 km`) Grouped CV
- `A_surface_only_rf`: MAE `1.0084°C`, RMSE `1.4767°C` (SD `0.1882`), R² `0.9738`
- `B_surface_era5_rf`: MAE `0.7771°C`, RMSE `1.1205°C` (SD `0.1256`), R² `0.985`
- `C_surface_only_xgb`: MAE `1.0271°C`, RMSE `1.4716°C` (SD `0.1763`), R² `0.974`
- `D_surface_era5_xgb`: MAE `0.8114°C`, RMSE `1.1399°C` (SD `0.1306`), R² `0.9844`
- `E_linear_regression_era5`: MAE `1.678°C`, RMSE `2.2229°C` (SD `0.1822`), R² `0.9407`

### Spatially Varying ERA5 vs. Delhi-Mean ERA5 (`strict_chronological`, RF)
- `B_surface_era5_rf` (8 snapped cells): RMSE `2.7481°C`, R² `0.8774`
- Delhi-mean ERA5 RF: RMSE `2.7292°C`, R² `0.8791`

---

## 2. Split-Conformal 90% Uncertainty (Calibrated on 14 Dates Only)

| Model | Test 90% Coverage | Mean Width | Seasonal Coverage |
| --- | ---: | ---: | --- |
| `A_surface_only_rf` | 93.0% | 12.84 °C | {'Monsoon (JAS)': 0.845, 'Post-Monsoon (ON)': 0.9636, 'Summer/Pre-Monsoon (MAMJ)': 0.9959, 'Winter (DJF)': 1.0} |
| `B_surface_era5_rf` | 96.0% | 11.77 °C | {'Monsoon (JAS)': 0.9162, 'Post-Monsoon (ON)': 0.9712, 'Summer/Pre-Monsoon (MAMJ)': 0.9955, 'Winter (DJF)': 1.0} |
| `C_surface_only_xgb` | 93.2% | 12.73 °C | {'Monsoon (JAS)': 0.8471, 'Post-Monsoon (ON)': 0.964, 'Summer/Pre-Monsoon (MAMJ)': 0.9968, 'Winter (DJF)': 1.0} |
| `D_surface_era5_xgb` | 93.2% | 10.38 °C | {'Monsoon (JAS)': 0.8405, 'Post-Monsoon (ON)': 0.978, 'Summer/Pre-Monsoon (MAMJ)': 0.9959, 'Winter (DJF)': 1.0} |
| `E_linear_regression_era5` | 89.1% | 11.34 °C | {'Monsoon (JAS)': 0.8951, 'Post-Monsoon (ON)': 0.9734, 'Summer/Pre-Monsoon (MAMJ)': 0.9917, 'Winter (DJF)': 0.7707} |
