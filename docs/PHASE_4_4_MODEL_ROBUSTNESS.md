# HEATMAP AI — Phase 4.4 Robustness & Generalization Validation

> **EXPERIMENTAL VALIDATION ONLY:** Single-city Delhi NCT (`1 km × 1 km`, 16 dates). Does **not** establish multi-city generalization, temporal forecasting capability, or production readiness.

---

## 1. Feature Audit (8 Core Predictors + Temporal Context)

| Feature | Source | Unit | Calculation | Available at Prediction Time? | Target Leakage? | Depends on Same-Obs LST? |
| --- | --- | --- | --- | --- | --- | --- |
| `ndvi` | Landsat SR_B4, SR_B5 | unitless | $(\text{NIR}-\text{Red})/(\text{NIR}+\text{Red})$ | Yes (optical bands) | No | No |
| `ndbi` | Landsat SR_B5, SR_B6 | unitless | $(\text{SWIR1}-\text{NIR})/(\text{SWIR1}+\text{NIR})$ | Yes (optical bands) | No | No |
| `vegetation_pct` | Valid `NDVI > 0.2` pixels | `%` | Share of valid pixels with `NDVI > 0.2` | Yes | No | No |
| `built_up_pct` | Valid `NDBI > 0.0` non-veg pixels | `%` | Share of non-veg pixels with `NDBI > 0.0` | Yes | No | No |
| `vegetation_deficit_pct` | Derived | `%` | `100.0 - vegetation_pct` | Yes | No | No |
| `other_cover_pct` | Derived | `%` | `100.0 - vegetation_pct - built_up_pct` | Yes | No | No |
| `built_to_veg_ratio` | Derived | ratio | `built_up_pct / (vegetation_pct + 1.0)` | Yes | No | No |
| `ndbi_ndvi_diff` | Derived | unitless | `ndbi - ndvi` | Yes | No | No |

*Temporal context (`month_sin/cos`, `day_of_year_sin/cos`, `season_*` from `acquisition_date`) is also available at overpass time without leaking LST.*

---

## 2. Spatial, Temporal & Combined Generalization Comparison

| Validation Regime | Model | MAE (°C) | RMSE (°C) | R² | Inference (ms) |
| --- | --- | ---: | ---: | ---: | ---: |
| `spatial_80_block_5km` | `tuned_random_forest` | 0.7797 | 1.0889 | 0.9784 | 70.9 |
| `spatial_80_block_5km` | `tuned_xgboost` | 0.7835 | 1.0797 | 0.9788 | 25.2 |
| `spatial_macro_block_15km` | `tuned_random_forest` | 0.7145 | 0.9940 | 0.9814 | 81.5 |
| `spatial_macro_block_15km` | `tuned_xgboost` | 0.7181 | 0.9868 | 0.9817 | 29.1 |
| `spatial_regional_holdout_SE` | `tuned_random_forest` | 0.7750 | 1.0768 | 0.9749 | 72.3 |
| `spatial_regional_holdout_SE` | `tuned_xgboost` | 0.7722 | 1.0674 | 0.9754 | 24.4 |
| `temporal_forward_holdout` | `tuned_random_forest` | 2.0724 | 2.4723 | 0.6061 | 88.7 |
| `temporal_forward_holdout` | `tuned_xgboost` | 2.5502 | 3.0818 | 0.3880 | 27.7 |
| `spatial_temporal_holdout_SE_future` | `tuned_random_forest` | 2.0786 | 2.4613 | 0.1536 | 60.7 |
| `spatial_temporal_holdout_SE_future` | `tuned_xgboost` | 2.3777 | 2.8065 | -0.1005 | 9.1 |

### 4-Fold Macro-Block (`15 km`) Grouped CV
- **Tuned Random Forest:** mean MAE `0.9348°C`, mean RMSE `1.3404°C` (SD `0.2834°C`), mean R² `0.9696`.
- **Tuned XGBoost:** mean MAE `0.9274°C`, mean RMSE `1.3064°C` (SD `0.2715°C`), mean R² `0.9712`.

### Held-Out Forward Temporal Performance by Date (`>= 2024-06-01`, Tuned XGBoost)
| Date | Test Zones | MAE (°C) | RMSE (°C) |
| --- | ---: | ---: | ---: |
| 2024-10-18 | 1572 | 1.602 | 1.896 |
| 2025-09-26 | 1380 | 0.885 | 1.151 |
| 2025-10-13 | 1571 | 5.072 | 5.222 |
| 2026-02-26 | 1572 | 2.368 | 2.518 |
| 2026-09-30 | 1568 | 2.622 | 2.824 |

---

## 3. Error Analysis (Macro-Block 15 km Holdout, Tuned XGBoost)

| Season | Count | MAE (°C) | RMSE (°C) |
| --- | ---: | ---: | ---: |
| Monsoon (JAS) | 1864 | 0.902 | 1.180 |
| Post-Monsoon (ON) | 2084 | 0.555 | 0.765 |
| Summer/Pre-Monsoon (MAMJ) | 2084 | 0.875 | 1.188 |
| Winter (DJF) | 2084 | 0.559 | 0.742 |

| Temp Band | Count | MAE (°C) | RMSE (°C) |
| --- | ---: | ---: | ---: |
| 25–35°C | 3417 | 0.600 | 0.806 |
| 35–45°C | 3175 | 0.858 | 1.173 |
| <25°C | 719 | 0.449 | 0.592 |
| >=45°C | 805 | 0.908 | 1.151 |

---

## 4. Uncertainty & Calibration (Not SHAP)

- **Macro-Block (`15 km`) RF Tree-Ensemble Spread:** mean $\sigma_{\text{tree}} = 0.885°\text{C}$, 90% interval empirical coverage $= 86.2\%$, correlation with $|y - \hat{y}|$ $= 0.3868$, calibration slope $= 0.9987$.
- **Forward Temporal Holdout RF Tree-Ensemble Spread:** mean $\sigma_{\text{tree}} = 0.9406°\text{C}$, 90% interval empirical coverage $= 40.4\%$, calibration slope $= 0.7345$.
- *Note: SHAP values explain feature contributions to point predictions and are not a measure of predictive uncertainty.*
