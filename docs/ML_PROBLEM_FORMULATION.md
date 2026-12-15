# HEATMAP AI — ML Problem Formulation (Phase 3.1)

**Status:** Specification (no model training implemented yet)  
**Contract alignment:** `API_CONTRACT.md` v1.0.0, `ml-ai/app/schemas/analysis.py`, `ml-ai/app/services/scoring.py`

This document defines the supervised machine-learning formulation for HEATMAP AI's urban heat screening engine. It bridges the current transparent rule-based baseline (`weighted_rule_based` v1.0.0 in `ml-ai/app/services/scoring.py`) and future trained regression/classification models with SHAP explainability, while preserving strict API contract compatibility and scientific honesty.

---

## 1. LST Regression Problem Definition

### Objective
Predict continuous zone-level **Land Surface Temperature (`land_surface_temp_c`)** or **intra-urban LST anomaly ($\Delta\text{LST}_z$)** from non-thermal spectral indices, land-cover fractions, and spatial/seasonal context:

- **Direct target:** $\hat{y}_{\text{LST}} \in \mathbb{R}$ in degrees Celsius ($^\circ\text{C}$), bounded operationally to `[-30.0, 80.0]` per `API_CONTRACT.md` and `ml-ai/app/services/analysis.py`.
- **Anomaly target (preferred for cross-city generalization):**
  $$\Delta\text{LST}_z = \text{LST}_z - \mu_{\text{city, scene}}(\text{LST})$$
  where $\mu_{\text{city, scene}}(\text{LST})$ is the city/scene-wide valid-pixel mean LST. Predicting $\Delta\text{LST}_z$ decouples intra-urban surface-heating drivers (vegetation deficit, impervious built-up density) from macro-climatic background temperature and season.

### Use Cases
1. **Thermal gap-filling / downscaling:** Estimate zone-level surface heat when thermal bands are missing, cloud-masked, or coarser than optical bands (e.g., Landsat TIRS 100 m vs. Sentinel-2 10 m).
2. **Counterfactual intervention simulation (future):** Estimate expected $\Delta\text{LST}$ under hypothetical changes in `ndvi` / `vegetation_pct` / `built_up_pct` (subject to causal/site-verification caveats).

### Mathematical Formulation
Given zone $z$ in city $c$ at acquisition timestamp $t$:
$$\hat{y}_{z,c,t} = f_{\theta}(\mathbf{x}_{z,c,t}) \quad \text{where } \mathbf{x}_{z,c,t} \in \mathbb{R}^d$$
Note: When `land_surface_temp_c` is the regression target, thermal features must be strictly excluded from $\mathbf{x}_{z,c,t}$ to avoid target leakage.

---

## 2. Heat-Category Classification Problem Definition

### Objective
Classify each urban zone into a discrete **heat priority tier (`priority_level`)** aligned with the existing 4-class ordinal taxonomy in `ml-ai/app/schemas/analysis.py`:

| Class (`PriorityLevel`) | Baseline Score Band (`priority_score`) | Operational Meaning |
| --- | --- | --- |
| `critical` | `75 – 100` | Highest relative surface-heat priority; immediate candidate for screening |
| `high` | `60 – 74` | Elevated surface-heat priority |
| `moderate` | `40 – 59` | Moderate surface-heat priority |
| `low` | `0 – 39` | Lower relative surface-heat priority |

### Formulation Options
- **Ordinal / Multi-class classification:** Predict class probabilities $\mathbf{p}_z = (p_{\text{low}}, p_{\text{moderate}}, p_{\text{high}}, p_{\text{critical}})$ with $\sum p_k = 1$, deriving both `priority_level = argmax(p_z)` and a calibrated continuous `priority_score` $\in [0, 100]$ (integer).
- **Labeling strategy (phased):**
  - *Phase A (distillation / baseline alignment):* Weakly supervised labels derived from observed satellite metrics via the published rule-based scoring formula (`SCORING_CONFIG` v1.0.0) or city-specific LST percentile + vegetation-deficit quantiles.
  - *Phase B (empirical heat-risk labels):* Externally validated labels (e.g., multi-season persistent hotspot frequency, urban canopy/surface-energy benchmarks) once curated ground truth is available.

### Class Imbalance Consideration
In urban screening grids, `critical` zones are typically a minority tail compared to `moderate`/`high` zones. Training must use class-weighted or focal loss / stratified sampling and evaluate per-class recall and PR-AUC rather than accuracy alone.

---

## 3. Feature and Target Definitions with Units

### Core Input Features (Current Contract `ZoneMetrics`)
All 5 core features are defined in `ml-ai/app/schemas/analysis.py` (`ZoneMetrics`) and `API_CONTRACT.md`:

| Feature Key | Definition | Unit | Valid Range | Role in Baseline (`SCORING_CONFIG`) |
| --- | --- | --- | --- | --- |
| `land_surface_temp_c` | Zone mean Land Surface Temperature (satellite-derived or synthetic) | $^\circ\text{C}$ | `[-30.0, 80.0]` | Weight `0.35` (`higher_is_hotter`, norm `[28.0, 45.0]`); **excluded as input for LST regression** |
| `ndvi` | Normalized Difference Vegetation Index: $(\text{NIR} - \text{Red})/(\text{NIR} + \text{Red})$ | dimensionless | `[-1.0, 1.0]` | Weight `0.20` (`lower_is_hotter`, norm `[0.0, 0.60]`) |
| `ndbi` | Normalized Difference Built-up Index: $(\text{SWIR} - \text{NIR})/(\text{SWIR} + \text{NIR})$ | dimensionless | `[-1.0, 1.0]` | Weight `0.15` (`higher_is_hotter`, norm `[-0.20, 0.60]`) |
| `vegetation_pct` | Percentage of valid zone pixels exceeding vegetation threshold | `%` | `[0.0, 100.0]` | Weight `0.15` (`lower_is_hotter`, norm `[0.0, 100.0]`) |
| `built_up_pct` | Percentage of valid zone pixels exceeding built-up threshold | `%` | `[0.0, 100.0]` | Weight `0.15` (`higher_is_hotter`, norm `[0.0, 100.0]`) |

### Planned Auxiliary Features (Future Live-Pipeline Extensions)
These are **not** yet in `ZoneMetrics` and require schema/contract versioning if exposed, or internal computation inside `geospatial` / `ml-ai`:
- `valid_pixel_ratio` (dimensionless, `[0, 1]`): fraction of unmasked pixels in zone.
- `zone_area_km2` ($\text{km}^2$): polygon area from GeoJSON geometry.
- `centroid_lat`, `centroid_lon` (degrees, EPSG:4326): **used for spatial splitting/diagnostics only**, never as direct predictive features in global models to avoid geographic memorization.
- `acquisition_month` / `day_of_year` (cyclical $\sin/\cos$ encoding) and `solar_elevation_deg` (degrees): seasonal/solar normalization for multi-date training.

### Targets
| Task | Target | Type & Unit | Range / Classes |
| --- | --- | --- | --- |
| Regression | `land_surface_temp_c` (or $\Delta\text{LST}_z$) | `float`, $^\circ\text{C}$ | `[-30.0, 80.0]` (or $\mathbb{R}$ for $\Delta\text{LST}$) |
| Classification | `priority_level` | `Literal` ordinal class | `low`, `moderate`, `high`, `critical` |
| API Score | `priority_score` | `int`, dimensionless | `[0, 100]` |

---

## 4. Geographic and Temporal Scope

- **Demo Scope (Current Baseline):**
  - `geospatial/app/data/demo_zones.json` defines 6 synthetic zones (`zone_001`–`zone_006`) in a `2 × 3` grid centered near Delhi (`28.6139° N, 77.2090° E`, `0.016° × 0.013°` cells).
  - Synthetic data is strictly for pipeline/UI demonstration (`is_synthetic: true`, `acquisition_date: null`) and **must never be included in ML training or evaluation datasets**.
- **Target Live Scope:**
  - **Geographic:** Multi-city urban areas resolved via geocoding + clamped AOI bounding boxes (currently bounded by `max_aoi_span_deg = 0.25°` in live geospatial config), spanning diverse climate zones (arid, tropical, temperate, coastal) to prevent single-city overfitting.
  - **Temporal:** Multi-season, multi-year satellite acquisitions (Landsat Collection 2 Level-2 thermal + optical, optionally supplemented by Sentinel-2 L2A), with explicit UTC `acquisition_date` metadata.
  - **Minimum Training Corpus Requirement:** Models must not be promoted to production until trained and evaluated across multiple geographically distinct cities and multiple seasons/dates.

---

## 5. Data Quality and Provenance Requirements

Every training and inference sample must carry verifiable provenance matching `ZoneAnalysis` / `ZoneProperties`:
1. **No Synthetic Contamination:** Enforce `is_synthetic == False` and `data_quality != "synthetic_demo"` for all training/validation/test rows.
2. **Required Provenance Fields:**
   - `data_source` (non-empty string identifying sensor/provider, e.g., Landsat C2 L2 via Planetary Computer)
   - `acquisition_date` (non-null ISO-8601 date/timestamp for live observations)
   - `data_quality` (explicit quality tier; reject `unknown` or unmasked cloud-contaminated scenes)
3. **Pixel & Cloud Masking Gates:**
   - Landsat `QA_PIXEL` bits 0–4 (fill, dilated cloud, cirrus, cloud, cloud shadow) and Sentinel-2 `SCL` invalid/cloud classes (`0, 1, 3, 8, 9, 10`) must be masked prior to zone aggregation.
   - Zones with insufficient valid-pixel coverage (e.g., `< 50%` unmasked pixels) or `NaN`/`Inf` metrics must be flagged or excluded from training.
4. **Physical Bounds Validation:** Enforce `land_surface_temp_c ∈ [-30, 80]`, `ndvi ∈ [-1, 1]`, `ndbi ∈ [-1, 1]`, `vegetation_pct ∈ [0, 100]`, `built_up_pct ∈ [0, 100]`.

---

## 6. Spatial and Temporal Leakage Prevention

Urban geospatial data exhibits strong **spatial autocorrelation** (adjacent zones share microclimate, land cover, and atmospheric state) and **temporal/scene correlation** (zones from the same satellite overpass share solar geometry and atmospheric haze). Random row-level train/test splits will severely overestimate generalization.

Mandatory splitting rules:
1. **Spatial Group Splitting (Leave-City-Out / Spatial Block CV):**
   - Primary generalization benchmark: **GroupKFold by `city`** (a city in test/validation must never appear in training).
   - Intra-city evaluation: **Spatial block cross-validation** with buffer zones between train and test blocks so neighboring grid cells do not leak into both sets.
2. **Temporal Splitting (Out-of-Time Validation):**
   - When evaluating across multiple dates for the same cities, use **strict forward temporal splits** (train on earlier dates/seasons, test on later dates/seasons) — never leak future scenes into past predictions.
3. **Preprocessing Isolation:**
   - All scalers, imputers, target encoders, and class-threshold calibrators must be fit **exclusively on the training fold** and applied to validation/test folds.
4. **No Coordinate Memorization:**
   - Raw `zone_id`, `lat`/`lon`, and city names must be excluded from model features.

---

## 7. Evaluation Metrics

### Regression (`land_surface_temp_c` / $\Delta\text{LST}_z$)
- **Primary:** **RMSE** ($^\circ\text{C}$) and **MAE** ($^\circ\text{C}$) computed on held-out cities/dates.
- **Secondary:** **$R^2$** (coefficient of determination) and **Spearman rank correlation ($\rho$)** to verify spatial hotspot ordering within each city.
- **Residual diagnostics:** Error stratified by `built_up_class`, `vegetation_class`, and climate zone.

### Classification (`priority_level`)
- **Primary:** **Macro-F1** (treats `critical`, `high`, `moderate`, `low` equally despite class imbalance) and **Quadratic Weighted Kappa** (penalizes ordinal misclassifications proportionally, e.g., `critical` vs. `low` worse than `critical` vs. `high`).
- **Secondary:** Per-class **Precision / Recall / PR-AUC** (specifically tracking `critical` recall to avoid missed hotspots) and **Expected Calibration Error (ECE)** / **Brier score** for predicted probabilities.

### Baseline Comparison Gate
Every candidate ML model must be benchmarked against the existing `weighted_rule_based` baseline (`ml-ai/app/services/scoring.py`) on the exact same held-out spatial/temporal test folds. A model is only eligible for promotion if it demonstrably outperforms the baseline on the primary metrics without degrading calibration or explainability.

---

## 8. Scientific Limitations of LST-Based Risk Classification

These limitations are core to HEATMAP AI and must remain surfaced in API responses (`scoring_config.notes`, `disclaimer`) and UI copy:
1. **LST $\neq$ Air Temperature:** Satellite-derived Land Surface Temperature measures radiative skin temperature of roofs, pavement, and canopy, not 2 m ambient air temperature or human thermal comfort (Wet-Bulb Globe Temperature, Heat Index).
2. **Daytime Overpass Bias:** Polar-orbiting sun-synchronous sensors (e.g., Landsat ~10:00–10:30 local solar time) miss afternoon peak air temperatures and nocturnal Urban Heat Island retention, which strongly affect nighttime heat stress.
3. **Clear-Sky Selection Bias:** Optical/thermal satellite observations require mostly cloud-free scenes; cloudy/humid heatwave periods are systematically underrepresented.
4. **Surface Emissivity & 3D Urban Geometry:** Roof materials, metallic surfaces, and urban canyon shading/anisotropy introduce emissivity errors and viewing-angle bias in single-channel LST retrievals.
5. **No Socio-Demographic or Exposure Data:** Spectral indices (`NDVI`, `NDBI`) and `LST` do not capture population density, age/vulnerability, indoor cooling access, or land-ownership/engineering feasibility of interventions.
6. **Correlation $\neq$ Causal Cooling Guarantee:** Statistical associations between `NDVI`/`vegetation_pct` and lower `LST` do not guarantee exact temperature reductions from tree planting at a specific site without hydrological and microclimatic engineering assessment.

---

## 9. Future Model Architecture

### Recommended Model Family
- **Primary Tabular Models:** **Gradient Boosted Decision Trees (LightGBM / XGBoost / CatBoost)** for both regression ($\Delta\text{LST}_z$) and ordinal/multi-class classification (`priority_level`), as zone-level features are low-dimensional tabular aggregates (`5–15` features) with nonlinear threshold interactions and potential missing values.
- **Explainability Layer:** **TreeSHAP** (`shap.TreeExplainer`) providing exact, deterministic per-zone feature attributions ($\phi_j$ per feature $j$) in milliseconds.
- **Inference & Fallback Design:**
  - Load serialized model artifacts at FastAPI startup (`ml-ai` service) if configured and validated.
  - **Mandatory Fallback:** If model artifacts are absent, disabled, or fail validation, `ml-ai` seamlessly falls back to `weighted_rule_based` (`SCORING_CONFIG` v1.0.0) so availability is never compromised.

---

## 10. Integration Contract with the Existing ML API

Future ML models must integrate behind the existing `POST /api/v1/analyze` contract (`API_CONTRACT.md` v1.0.0 and `ml-ai/app/schemas/analysis.py`) without breaking downstream frontend consumers:

1. **Input:** Continues to consume `AnalyzeRequest` (`city`, `data_mode`) and upstream GeoJSON `FeatureCollection` from `geospatial` (`/internal/v1/geospatial/analyze`).
2. **Zone Outputs (`ZoneAnalysis`):**
   - `priority_score` (`int`, `0–100`) and `priority_level` (`"critical" | "high" | "moderate" | "low"`): produced by the trained model (or rule-based fallback).
   - `drivers` (`list[Driver]`): populated from top SHAP attributions (mapped to `key`, `label`, `severity`, `detail`, `evidence`) when ML inference is active, or threshold drivers in fallback mode.
   - `recommendations` (`list[Recommendation]`): continues to rank candidate cooling actions with `implementation_complexity: null` unless empirically costed.
   - `data_source`, `data_quality`, `acquisition_date`, `is_synthetic`: passed through untouched from `geospatial` provenance.
3. **Response Metadata (`AnalyzeResponse.scoring_config`):**
   - `scoring_config["method"]`: `"weighted_rule_based"` in fallback mode; explicit model identifier (e.g., `"lightgbm_uh_v1"`) when trained model inference is active.
   - `scoring_config["version"]`, `scoring_config["description"]`, and `scoring_config["notes"]`: must remain populated so every response is auditable.
4. **AI Narrative Layer (`ml-ai/app/services/gemini.py` & `narrative.py`):**
   - Gemini receives only structured zone metrics, scores, drivers (including SHAP attributions), and provenance; it must never invent measurements or override model scores, and deterministic narrative fallback must remain intact.
