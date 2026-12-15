# HEATMAP AI — Phase 5 Delhi Urban Heat-Risk Modelling

**Module:** `ml-ai/app/services/heat_risk.py`  
**Tests:** `ml-ai/tests/test_heat_risk.py`  
**Evaluation JSON:** `ml-ai/reports/real_data/heat_risk_assessment.json`  
**Model Label:** **`experimental_surface_heat_proxy`** (separate from production `weighted_rule_based` in `ml-ai/app/services/scoring.py`)

---

## 1. Data Availability Audit

| Indicator | Availability | Source / Resolution / Date | Units & Coverage |
| --- | --- | --- | --- |
| Observed LST | **Available** | USGS Landsat 8/9 C2 L2 (`30 m` → `1 km`, 72 dates 2020–2026) | `°C`, `111,626` rows |
| Predicted LST | **Available** | `delhi_lst_rf_era5_v1_experimental` (`1 km`, shadow-only) | `°C`, `15` test dates |
| NDVI / NDBI / Veg % / Built-up % / Veg Deficit | **Available** | Landsat C2 L2 `SR_B4`, `SR_B5`, `SR_B6` (`1 km`) | `unitless` / `%`, `111,626` rows |
| Population Density | **Unavailable** | None in workspace | Not invented |
| Population Vulnerability / Health Outcomes | **Unavailable** | None in workspace | Not invented |
| Independent Exposure Indicators | **Unavailable** | None in workspace | Not invented |

---

## 2. Three Distinct Outputs

1. **`surface_heat_intensity`:** Observed or model-estimated `lst_c` (°C), `intra_urban_anomaly_c`, and `[0, 100]` normalized intensity score (`[20, 50]°C`). Explicitly states LST is radiative skin temperature, not air temperature or human health risk.
2. **`urban_heat_vulnerability_proxy` (`experimental_surface_heat_proxy`):**
   - `surface_heat_intensity` (`0.40`, `20–50°C`)
   - `vegetation_deficit` (`0.25`, `100 - vegetation_pct`, `0–100%`)
   - `built_up_intensity` (`0.20`, `built_up_pct`, `0–100%`)
   - `ndbi_ndvi_contrast` (`0.15`, `ndbi - ndvi`, `-0.60–0.80`)
   - Explicit missing-data handling (`missing_policy="raise"` or `"flag_incomplete"` re-weighting over `>=3` available components).
3. **`population_exposure`:** Marked **`status: "unavailable"`** (`exposure_index: null`) unless validated `population_density_per_km2` and `population_data_source` are explicitly supplied.

---

## 3. Spatial & Temporal Evaluation (`111,626` Rows, `72` Dates, `1,572` Zones)

- **Overall Proxy Score:** mean `30.40` (SD `18.83`, range `0.00–91.30`).
- **By Delhi Quadrant:** `North-East` (`33.46`) > `South-West` (`32.72`) > `North-West` (`32.05`) > `South-East` (`24.09`, greener Yamuna/southern ridge belt).
- **By Season:** `Summer/Pre-Monsoon (MAMJ)` (`47.34`) > `Monsoon (JAS)` (`29.33`) > `Post-Monsoon (ON)` (`24.00`) > `Winter (DJF)` (`16.23`).
- **Temporal Rank Stability:** Pairwise Spearman $\rho$ across the 72 dates has mean `0.6272` and median `0.6546` (min `-0.1006` between contrasting winter/monsoon cloud-edge scenes).
- **Weight Sensitivity (`±0.10` perturbations on Summer snapshot):** Mean absolute score shift `1.68–3.52` points; Spearman rank correlation `>= 0.998` across all perturbations.
- **Missing-Data Sensitivity:** Dropping `ndbi` shifts scores by `5.13` points on average; dropping `vegetation_pct` shifts scores by `6.16` points.

---

## 4. What It Can & Cannot Conclude

- **Can conclude:** Relative surface thermal & impervious-vs-vegetation patterns across Delhi NCT's `1 km` grid and seasons.
- **Cannot conclude:** Human heat exposure, morbidity/mortality, indoor thermal stress, or socio-economic vulnerability — because population and vulnerability data are absent.
- **Integration Readiness:** Suitable only for **controlled offline/shadow evaluation** as a clearly labeled `experimental_surface_heat_proxy` alongside `weighted_rule_based`; not a production replacement.
