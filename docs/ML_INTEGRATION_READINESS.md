# HEATMAP AI — ML Environment & Integration Readiness Report (Phase 3.10)

**Scope:** AI/ML workstream (`ml-ai/`) readiness for genuine historical Delhi satellite data (`EPSG:32643`, `100 × 100 m`, 16 Landsat dates 2022–2026).  
**Status:** Environment & test recovery complete (**65/65 tests passing**); awaiting real sample Parquet delivery from the geospatial team before any model training or production integration.

---

## 1. Verified Dependencies & Versions (Python 3.12)

Updated [ml-ai/requirements.txt](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/ml-ai/requirements.txt) and verified imports on Python 3.12:

| Package | Requirement Spec | Verified Installed Version | Purpose |
| --- | --- | --- | --- |
| `fastapi` | `>=0.115,<1.0` | `0.168.0` | ML & AI HTTP API |
| `pydantic` | `>=2.9,<3.0` | `2.14.4` | Request/response schemas |
| `pydantic-settings` | `>=2.6,<3.0` | `2.16.4` | Env-backed settings (recovered `test_api.py`) |
| `httpx` | `>=0.27,<1.0` | `0.29.0` | Async client & FastAPI `TestClient` |
| `numpy` | `>=1.26,<3.0` | `2.5.5` | Numerical arrays |
| `pandas` | `>=2.2,<4.0` | `3.1.2` | Tabular preprocessing & CSV/Parquet I/O |
| `pyarrow` | `>=18.0` | `26.0.1` | Native Parquet ingestion |
| `scikit-learn` | `>=1.5,<2.0` | `1.10.0` | Baselines, CV, pipelines, metrics |
| `xgboost` | `>=2.1,<4.0` | `3.4.1` | Gradient boosted regression & classification |
| `shap` | `>=0.46,<1.0` | `0.54.1` | `TreeExplainer` attributions |
| `joblib` | (via `scikit-learn`) | `1.6.0` | Artifact serialization |
| `pytest` | `>=8.3,<9.0` | `8.4.2` | Test runner |

---

## 2. Complete Test Suite Results

Command executed in `ml-ai/`: `pytest -v`  
Result: **65 passed, 11 warnings in 22.84s** (0 failures, 0 skipped).

| Test File | Passed | Scope |
| --- | ---: | --- |
| `tests/test_api.py` | 6 | `/health`, `/api/v1/analyze`, upstream `501`/`502`, Gemini fallback, validation |
| `tests/test_dataset_ingestion.py` | 16 | CSV/Parquet ingestion, `ColumnMapping`, coverage filter, bounds, repeated zones |
| `tests/test_dataset_splitting.py` | 6 | `grouped_spatial`, `leave_one_city_out`, `temporal_holdout`, `spatial_temporal_holdout` |
| `tests/test_feature_engineering.py` | 13 | Bounds, missing policies, leakage guards, provenance, determinism |
| `tests/test_ml_baselines.py` | 3 | Mean/Linear/RF regression, Dummy/RF classification, serialization |
| `tests/test_xgboost.py` | 3 | `XGBRegressor`, `EncodedXGBClassifier`, comparison table, determinism |
| `tests/test_ml_tuning.py` | 4 | `RandomizedSearchCV` (`spatial_group`, `temporal_expanding`), provenance |
| `tests/test_ml_final_evaluation.py` | 4 | 6-model regression, 5-model classification, multi-strategy, synthetic guard |
| `tests/test_scoring.py` | 5 | Existing `weighted_rule_based` v1.0.0 production scoring |
| `tests/test_ml_explainability.py` | 5 | `TreeExplainer` RF/XGBoost/Pipeline, SVG/JSON outputs, scientific warnings |

---

## 3. Supported Input Formats & Canonical Schema

Implemented in [dataset_ingestion.py](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/ml-ai/app/services/dataset_ingestion.py):
- **Supported formats:** `.parquet` / `.pq` (via `pyarrow 26.0.1`), `.csv`, and `pd.DataFrame`.
- **Repeated observations:** Supports multiple rows per `zone_id` across distinct `acquisition_date` values while rejecting duplicate `(zone_id, acquisition_date)` pairs.
- **Canonical validated fields:**
  - `zone_id` (non-empty `str`)
  - `geometry` (GeoJSON mapping, WKB `bytes`, or WKT `str`)
  - `acquisition_date` (valid ISO-8601 UTC timestamp)
  - `land_surface_temp_c` (`float` in `[-30.0, 80.0]` °C)
  - `ndvi`, `ndbi` (`float` in `[-1.0, 1.0]`)
  - `vegetation_pct`, `built_up_pct` (`float` in `[0.0, 100.0]`, sum `<= 100.0%`)
  - `valid_pixel_coverage` (`float` in `[0, 1]` or `[0, 100]`, filtered by `min_valid_pixel_coverage`)
  - `is_synthetic` (`bool`; rejected when `allow_synthetic=False`)
  - `data_source` (non-empty `str`)
  - `scene_id` (non-empty `str`)

Incoming datasets with different column names can be mapped explicitly via `ColumnMapping(aliases=...)` without assuming or inventing schema names.

---

## 4. Missing Requirements & Remaining Blockers

1. **Sample Parquet Schema Unconfirmed:** No real Delhi sample file has been delivered yet; exact column names, geometry encoding, and units remain unconfirmed.
2. **UTM `EPSG:32643` Spatial Feature Adaptation:** If `include_spatial=True` is enabled in `feature_engineering.py` on metric `EPSG:32643` polygons (rather than `EPSG:4326` lon/lat), `_ring_area_and_perimeter_km()` must be extended with an explicit CRS-aware branch so meters are not treated as degrees.
3. **Pre-existing Merge Regression (`42384ed`) in `ml-ai` Serving Layer:** As documented in the initial repository audit, `d30ab04` updates to `ml-ai/app/core/config.py` (`geospatial_timeout_seconds = 40.0`), `ml-ai/app/services/narrative.py`, and `ml-ai/app/prompts/zone_insight.py` were dropped during merge `42384ed` and have not yet been restored (deferred from this offline ML preparation phase so production API behaviour remained untouched).

---

## 5. Exact Information Needed from the Geospatial Teammate

Before running Phase 3.10+ genuine dataset validation, confirm:
1. Exact Parquet/CSV column names for `zone_id`, `scene_id`, `valid_pixel_coverage`, `spatial_block_id`, Sentinel-2 matching fields, ERA5 variables, Copernicus DEM, and ESA WorldCover 2021.
2. `geometry` encoding (WKB vs. WKT vs. GeoJSON) and CRS (`EPSG:32643` vs. `EPSG:4326`).
3. `valid_pixel_coverage` scale (`[0.0, 1.0]` fraction vs. `[0.0, 100.0]` percentage) and recommended minimum coverage threshold.
4. Exact ERA5 timestamp alignment rule (UTC overpass hour vs. nearest-prior 3-hourly record) and temperature unit (K vs. °C).
5. Whether `spatial_block_id` is precomputed in the Parquet export or should be derived from `100 m` grid `(row, col)` indices.

---

## 6. Recommended Next Steps for Genuine Dataset Validation

1. Obtain one small sample Parquet + JSON manifest from the Delhi pipeline and populate `ColumnMapping` in `dataset_ingestion.py`.
2. Run `ingest_zone_observations(..., IngestionConfig(allow_synthetic=False))` to verify 0 schema/bounds errors and inspect `rejected_low_coverage`.
3. Run Phase 3.2-style EDA on the genuine Delhi sample (checking missingness, cloud-cover distribution, and multi-date coverage across the 16 dates).
4. Run `evaluate_regression_suite(..., real_training_only=True)` across `spatial_block`, `temporal_holdout`, and `spatial_temporal_holdout` before any model selection or API integration.
