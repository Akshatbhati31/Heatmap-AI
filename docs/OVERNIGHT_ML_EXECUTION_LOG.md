# HEATMAP AI — ML Execution Log

- **Phase 4.8 Completed:** Evaluated 5 models (`A_surface_only_rf`, `B_surface_era5_rf`, `C_surface_only_xgb`, `D_surface_era5_xgb`, `E_linear_regression_era5`) on `111626` genuine Delhi NCT observations (`72` dates, `1,572` `1 km` zones, `8` ERA5 cells).
- **Outputs:** `docs/PHASE_4_8_EXPANDED_MODEL_VALIDATION.md`, `ml-ai/reports/real_data/expanded_model_comparison.csv`, `ml-ai/reports/real_data/expanded_model_metrics.json`, `ml-ai/reports/real_data/expanded_error_analysis.json`.

- **Phase 4.9 Completed:** Audited Phase 4.8, compared Global/Seasonal/Residual-Normalized Split-Conformal calibration, selected experimental `B_surface_era5_rf` (`95.241 MB`) under `ml-ai/models/experimental/delhi_lst_v1/`, and documented recommendation in `docs/PHASE_4_9_FINAL_LST_MODEL.md`.
- **Phase 5 Completed:** Implemented `ml-ai/app/services/heat_risk.py` (`experimental_surface_heat_proxy`, `population_exposure=unavailable`), verified `4/4` unit tests, and evaluated across `111,626` Delhi rows (`docs/PHASE_5_HEAT_RISK_MODEL.md`).
- **Phase 6 Completed:** Implemented leakage-free forecasting baselines (`ml-ai/app/services/forecasting.py`) for Targets A (`24h` ERA5 air temp), B (`7–90+` day lagged LST without NWP), and C (deseasonalized trend), documented in `docs/PHASE_6_FORECASTING_RESEARCH.md`.
