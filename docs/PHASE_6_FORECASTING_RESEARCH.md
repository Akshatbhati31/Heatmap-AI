# HEATMAP AI — Phase 6 Forecasting Research

**Module:** `ml-ai/app/services/forecasting.py`  
**Tests:** `ml-ai/tests/test_forecasting.py`  
**Experiment JSON:** `ml-ai/reports/real_data/forecasting_experiment.json`  
**Status:** Experimental research baselines only — **not operational forecasting**.

---

## 1. Data Availability Audit

| Data Type | Available? | Source / Resolution | Limitations |
| --- | --- | --- | --- |
| Historical Landsat LST | **Yes** | 72 dates (`2020–2026`), `1 km` Delhi NCT (`111,626` rows) | Irregular clear-sky revisit (`7–120+` day gaps); not daily |
| Historical ERA5 Reanalysis | **Yes** | 48h UTC windows (`0.2109°`, 9 snapped cells) | Realized reanalysis, **not** forecast-issuance NWP |
| Archived NWP Weather Forecasts | **No** | Unavailable | Blocks operational forecast-driven LST validation |
| Ground-Station Air Temperature | **No** | Unavailable | Only ERA5 2m reanalysis exists |

---

## 2. Experimental Baseline Results (`57` Prior Dates → `15` Chronological Test Dates)

### Target A: Next-Day (`24 h`) ERA5 2m Air-Temperature Baseline (`t - 24h` inputs only)
- `persistence_24h`: MAE `1.0593°C`, RMSE `1.3904°C`, R² `0.9563`
- `ridge_24h`: MAE `0.9951°C`, RMSE `1.4300°C`, R² `0.9538`
- `rf_24h`: MAE `1.1887°C`, RMSE `1.5626°C`, R² `0.9448`

### Target B: Future Landsat LST Estimation Without NWP Forecasts (`t_prev < t` only)
- `persistence_last_lst`: MAE `5.5725°C`, RMSE `7.0068°C`, R² `0.2032`
- `ridge_lagged_lst`: MAE `3.6029°C`, RMSE `5.0566°C`, R² `0.5850`
- `rf_lagged_lst`: MAE `3.5211°C`, RMSE `4.5187°C`, R² `0.6686`
  - Horizon `07–30d` (`13,302` rows): MAE `3.4394°C`, RMSE `4.4754°C`
  - Horizon `31–90d` (`9,582` rows): MAE `3.6402°C`, RMSE `4.5838°C`
  - Horizon `>90d` (`38` rows): MAE `2.1120°C`, RMSE `2.7117°C`

### Target C: Historical Deseasonalized LST Trend
- Linear slope across `72` irregular clear-sky dates (`6.637` years): `-0.1291 °C/year` (non-conclusive due to clear-sky bias and low temporal sample size).

---

## 3. Assessment & Requirements for Operational Forecasting

1. **Valid Experimental Baseline:** Yes — `forecasting.py` provides leakage-free persistence and Ridge/RF baselines for Targets A, B, and C.
2. **Supported Horizons:** Currently only `24 h` ERA5 air-temperature persistence/lag (`Target A`) and irregular `7–90+` day satellite revisit lag (`Target B`, `4.52°C` RMSE).
3. **Additional Data Required for Operational Forecasting:**
   - **Archived NWP weather forecasts** (e.g., ECMWF IFS / NOAA GFS / IMD forecast runs with issuance timestamps) so `B_surface_era5_rf` can be evaluated on genuine forecast-time meteorological inputs.
   - **Daily gap-filled thermal observations** (e.g., geostationary/MODIS fusion) and **ground-station 2 m air temperature** for human heat-stress forecasting.
