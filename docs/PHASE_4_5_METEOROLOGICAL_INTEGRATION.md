# HEATMAP AI — Phase 4.5 Meteorological Feature Integration & Temporal Generalization

**Meteorological Source:** Copernicus ERA5 / ERA5-Land hourly UTC reanalysis (via Open-Meteo ERA5 Archive, cached at `ml-ai/data/raw/delhi/era5/delhi_era5_16dates.json`).  
**Alignment:** Strict non-future UTC overpass matching (`weather_ts <= acquisition_date`, `max_lag <= 1.5 h`) + 24 h antecedent aggregations (`(t - 24h, t]`), `0` missing values across all `24,780` rows.

---

## 1. Paired Comparison: Surface-Only (A) vs. Surface + Meteorological (B)

| Validation Regime | Feature Set | Model | MAE (°C) | RMSE (°C) | R² |
| --- | --- | --- | ---: | ---: | ---: |
| `spatial_macro_block_15km` | `A_surface_only` | `tuned_random_forest` | 0.7145 | 0.9940 | 0.9814 |
| `spatial_macro_block_15km` | `A_surface_only` | `tuned_xgboost` | 0.7181 | 0.9868 | 0.9817 |
| `spatial_macro_block_15km` | `B_surface_plus_met` | `tuned_random_forest` | 0.6501 | 0.9029 | 0.9847 |
| `spatial_macro_block_15km` | `B_surface_plus_met` | `tuned_xgboost` | 0.6382 | 0.8807 | 0.9854 |
| `temporal_forward_holdout` | `A_surface_only` | `tuned_random_forest` | 2.0724 | 2.4723 | 0.6061 |
| `temporal_forward_holdout` | `A_surface_only` | `tuned_xgboost` | 2.5502 | 3.0818 | 0.3880 |
| `temporal_forward_holdout` | `B_surface_plus_met` | `tuned_random_forest` | 1.4310 | 1.7905 | 0.7934 |
| `temporal_forward_holdout` | `B_surface_plus_met` | `tuned_xgboost` | 2.5431 | 3.1982 | 0.3409 |
| `spatial_temporal_holdout_SE_future` | `A_surface_only` | `tuned_random_forest` | 2.0786 | 2.4613 | 0.1536 |
| `spatial_temporal_holdout_SE_future` | `A_surface_only` | `tuned_xgboost` | 2.3777 | 2.8065 | -0.1005 |
| `spatial_temporal_holdout_SE_future` | `B_surface_plus_met` | `tuned_random_forest` | 1.1744 | 1.5118 | 0.6807 |
| `spatial_temporal_holdout_SE_future` | `B_surface_plus_met` | `tuned_xgboost` | 2.3115 | 2.9299 | -0.1994 |

### 4-Fold Macro-Block (`15 km`) Grouped CV
- `A_surface_only__tuned_random_forest`: mean MAE `0.9348°C`, mean RMSE `1.3404°C`, mean R² `0.9696`
- `B_surface_plus_met__tuned_random_forest`: mean MAE `0.876°C`, mean RMSE `1.2589°C`, mean R² `0.9732`
- `A_surface_only__tuned_xgboost`: mean MAE `0.9274°C`, mean RMSE `1.3064°C`, mean R² `0.9712`
- `B_surface_plus_met__tuned_xgboost`: mean MAE `0.8598°C`, mean RMSE `1.2233°C`, mean R² `0.9747`

---

## 2. Split-Conformal 90% Uncertainty Intervals (Training-Only Calibration)

| Experiment | Empirical 90% Coverage | Mean Interval Width |
| --- | ---: | ---: |
| `spatial_macro_block_15km__A_surface_only__tuned_random_forest` | 91.1% | 3.36 °C |
| `spatial_macro_block_15km__A_surface_only__tuned_xgboost` | 91.4% | 3.36 °C |
| `spatial_macro_block_15km__B_surface_plus_met__tuned_random_forest` | 92.8% | 3.21 °C |
| `spatial_macro_block_15km__B_surface_plus_met__tuned_xgboost` | 92.6% | 3.05 °C |
| `temporal_forward_holdout__A_surface_only__tuned_random_forest` | 81.3% | 6.15 °C |
| `temporal_forward_holdout__A_surface_only__tuned_xgboost` | 60.8% | 6.09 °C |
| `temporal_forward_holdout__B_surface_plus_met__tuned_random_forest` | 91.4% | 5.91 °C |
| `temporal_forward_holdout__B_surface_plus_met__tuned_xgboost` | 61.6% | 6.11 °C |
