# HEATMAP AI — Phase 4.9 Final Delhi LST Model Selection & Uncertainty Calibration

**Status:** Experimental artifact saved (`delhi_lst_rf_era5_v1_experimental`); **recommended for controlled offline/shadow integration only, NOT autonomous production forecasting**.

---

## 1. Phase 4.8 Audit (`PASS`)

- Identical test rows verified across all 5 Phase 4.8 models (`43` train / `14` calibration / `15` test dates, zero overlap).
- Zero synthetic observations, zero target leakage, consistent `°C` LST units, and verified ERA5 UTC alignment.

---

## 2. Uncertainty Calibration Comparison (14 Calibration Dates -> 15 Test Dates)

| Model | Method | Overall 90% Cov | Mean Width | Summer | Monsoon | Post-Monsoon | Winter |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `B_surface_era5_rf` | `global_split_conformal` | 96.0% | 11.77 °C | 0.9955 | 0.9162 | 0.9712 | 1.0 |
| `B_surface_era5_rf` | `seasonal_split_conformal` | 83.8% | 9.15 °C | 0.9997 | 0.8042 | 0.973 | 0.7031 |
| `B_surface_era5_rf` | `residual_normalized_conformal` | 96.9% | 11.23 °C | 1.0 | 0.9503 | 0.9559 | 0.9916 |
| `D_surface_era5_xgb` | `global_split_conformal` | 93.2% | 10.38 °C | 0.9959 | 0.8405 | 0.978 | 1.0 |
| `D_surface_era5_xgb` | `seasonal_split_conformal` | 84.2% | 9.03 °C | 0.9997 | 0.7892 | 0.9789 | 0.737 |
| `D_surface_era5_xgb` | `residual_normalized_conformal` | 90.2% | 10.41 °C | 1.0 | 0.8924 | 0.9763 | 0.8109 |

---

## 3. RF vs. XGBoost Multi-Criteria Comparison

| Criterion | `B_surface_era5_rf` | `D_surface_era5_xgb` |
| --- | --- | --- |
| Chronological RMSE / R² | **2.7481 °C** / **0.8774** | 2.9009 °C / 0.8634 |
| Spatial Macro-Block RMSE / R² | **0.9789 °C** / **0.9873** | 1.0016 °C / 0.9867 |
| Spatial-Temporal RMSE / R² | **2.3818 °C** / **0.8813** | 2.4119 °C / 0.8783 |
| Inference Latency (Chronological) | 97.4 ms | **12.8 ms** |
| Compressed Artifact Size | 95.241 MB | **0.239 MB** |
| Complexity | 160 trees, `max_depth=18` | 160 trees, `max_depth=6` |

**Selection:** `B_surface_era5_rf` is selected as the **experimental** Delhi LST candidate (`delhi_lst_rf_era5_v1_experimental`) due to superior temporal, spatial, and spatial-temporal accuracy and better conformal calibration, while noting XGBoost's ~7.6× faster inference and smaller footprint.

---

## 4. Recommendation

**Controlled offline/shadow integration only — requires further research before production:**
1. Ready for **controlled shadow-mode evaluation** on Delhi NCT at `1 km` when historical ERA5 inputs are available.
2. **Not ready for production replacement** of `weighted_rule_based` scoring until: (a) validated at `100 m × 100 m`, (b) seasonal/monsoon calibration sample size is expanded, and (c) multi-city Leave-One-City-Out validation is completed across the remaining 7 Indian cities.
