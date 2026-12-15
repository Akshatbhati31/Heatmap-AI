# HEATMAP AI — Feature Engineering Specification (Phase 3.3)

**Module:** `ml-ai/app/services/feature_engineering.py`  
**Unit Tests:** `ml-ai/tests/test_feature_engineering.py`  
**Related Docs:** `docs/ML_PROBLEM_FORMULATION.md`, `ml-ai/reports/eda/eda_report.md`

---

## 1. Overview

`UrbanHeatFeaturePipeline` provides a deterministic, leakage-safe preprocessing and feature extraction layer for tabular urban-heat modeling. It separates **model predictors (`X`)**, **targets (`y`)**, and **provenance/identifiers (`metadata`)** into distinct outputs (`EngineeredDataset`), while leaving the production rule-based scoring fallback (`ml-ai/app/services/scoring.py`) untouched.

> **Important:** The six records in `geospatial/app/data/demo_zones.json` are synthetic demo fixtures (`is_synthetic: true`). No models are trained in Phase 3.3, and no real-world predictive performance is claimed.

---

## 2. Core & Engineered Features

### Base Spectral & Land-Cover Predictors

| Feature | Formula / Source | Unit | Valid Bounds | Used in `lst_regression` | Used in `heat_classification` |
| --- | --- | --- | --- | --- | --- |
| `ndvi` | $(\text{NIR} - \text{Red})/(\text{NIR} + \text{Red})$ | dimensionless | `[-1.0, 1.0]` | Yes | Yes |
| `ndbi` | $(\text{SWIR} - \text{NIR})/(\text{SWIR} + \text{NIR})$ | dimensionless | `[-1.0, 1.0]` | Yes | Yes |
| `vegetation_pct` | Valid vegetated pixel share | `%` | `[0.0, 100.0]` | Yes | Yes |
| `built_up_pct` | Valid built-up pixel share | `%` | `[0.0, 100.0]` | Yes | Yes |
| `land_surface_temp_c` | Satellite/demo LST | $^\circ\text{C}$ | `[-30.0, 80.0]` | **Never (target)** | Optional (`allow_lst_in_classification=True`) |

### Derived Physical & Land-Cover Features

| Feature | Formula | Unit | Rationale |
| --- | --- | --- | --- |
| `vegetation_deficit_pct` | $100.0 - \text{vegetation\_pct}$ | `%` | Quantifies non-vegetated surface exposure directly aligned with canopy deficit. |
| `other_cover_pct` | $\max(0,\; 100.0 - \text{vegetation\_pct} - \text{built\_up\_pct})$ | `%` | Captures residual land cover (bare soil, water, roads) identified in Phase 3.2 EDA. |
| `built_to_veg_ratio` | $\text{built\_up\_pct} / (\text{vegetation\_pct} + 1.0)$ | dimensionless | Smoothly captures urban imperviousness dominance over vegetation without divide-by-zero. |
| `ndbi_ndvi_diff` | $\text{ndbi} - \text{ndvi}$ | dimensionless | Built-up vs. vegetation spectral contrast index. |

---

## 3. Optional Features (Disabled by Default)

### A. Temporal Features (`include_temporal=True`)
Requires a valid ISO-8601 `acquisition_date` (raises `FeatureValidationError` if missing, e.g., on synthetic demo records):
- `month_sin`, `month_cos` (dimensionless, `[-1, 1]`): cyclical month encoding $\sin / \cos\left(\frac{2\pi(\text{month}-1)}{12}\right)$.
- `day_of_year_sin`, `day_of_year_cos` (dimensionless, `[-1, 1]`): cyclical day-of-year encoding $\sin / \cos\left(\frac{2\pi(\text{doy}-1)}{365.25}\right)$.
- `season_winter`, `season_spring`, `season_summer`, `season_autumn` (`0.0` or `1.0`): meteorological season indicators.

### B. Spatial Geometry Features (`include_spatial=True`)
Requires valid GeoJSON `Polygon` or `MultiPolygon` `geometry`:
- `zone_area_km2` ($\text{km}^2$): planar-approximated zone area scaled by $\cos(\text{mean\_lat})$.
- `zone_perimeter_km` ($\text{km}$): outer ring perimeter.
- `zone_compactness` (dimensionless, `[0, 1]`): isoperimetric quotient $4\pi A / P^2$.
- **Raw coordinates (`lat`, `lon`, `centroid_lat`, `centroid_lon`) are excluded by default** (`include_raw_coordinates=False`).

### C. Weather Features (`include_weather=True`)
Permitted **only** when `is_synthetic == False` (raises `FeatureLeakageError` on synthetic data):
- `air_temp_c` ($^\circ\text{C}$, `[-50, 60]`)
- `relative_humidity_pct` (`%`, `[0, 100]`)
- `wind_speed_mps` ($\text{m/s}$, `[0, 75]`)

---

## 4. Validation, Missing Values & Leakage Prevention

1. **Explicit Missingness (`missing_policy`):**
   - `"raise"` (default): never invents missing observations; raises `FeatureValidationError`.
   - `"drop"`: drops incomplete rows explicitly.
   - `"impute_with_indicator"`: fits medians **only** during `fit(train_records)` and emits `<metric>_is_missing` (`0.0`/`1.0`) indicator flags.
2. **Physical Bounds & Consistency:**
   - Rejects `NaN`, `Inf`, non-numeric values, out-of-range metrics, and `vegetation_pct + built_up_pct > 100%`.
3. **Leakage Guards:**
   - `land_surface_temp_c` is strictly blocked from `lst_regression` features (`FeatureLeakageError`).
   - Target-derived fields (`priority_score`, `priority_level`, `drivers`, `recommendations`, `ai_insight`, `insight_source`) are strictly blocked from `X`.
   - Identifiers and provenance (`zone_id`, `name`, `city`, `data_source`, `data_quality`, `acquisition_date`, `is_synthetic`) are isolated in `EngineeredDataset.metadata`.
   - `transform()` raises `RuntimeError` if called before `fit()` when imputation or scaling is enabled; scaling (`scale_features=True`) uses training mean/std only.
