# HEATMAP AI — Incoming Historical Delhi Dataset Compatibility & Ingestion Plan

**Ingestion Module:** `ml-ai/app/services/dataset_ingestion.py`  
**Splitting Module:** `ml-ai/app/services/dataset_splitting.py`  
**Tests:** `ml-ai/tests/test_dataset_ingestion.py`  
**Related Docs:** `docs/ML_PROBLEM_FORMULATION.md`, `docs/FEATURE_ENGINEERING.md`, `docs/DATASET_SPLITTING.md`

---

## 1. Incoming Dataset Profile (Geospatial Team Update)

- **Study Area:** Delhi, India
- **CRS:** `EPSG:32643` (UTM Zone 43N, metric)
- **Analytical Grid:** `100 × 100 m` cells
- **Observations:** 16 Landsat observation dates (2022–2026) + Sentinel-2 matching metadata
- **Auxiliary Layers:** 48 ERA5 weather records, Copernicus elevation (DEM), ESA WorldCover 2021
- **Expected Formats:** GeoJSON, Parquet, CSV, GeoTIFF, JSON manifests

---

## 2. Compatibility Requirements & Confirmation Checklist

Our existing `ml-ai` pipeline (`feature_engineering.py`, `dataset_splitting.py`) expects flat or `ZoneAnalysis`-shaped dictionaries with canonical metric names and `EPSG:4326` GeoJSON geometries if spatial features are enabled. The following items **MUST BE CONFIRMED** against the first delivered sample file (no schema assumptions are hardcoded):

| Item | Requirement / Potential Gap | Status |
| --- | --- | --- |
| Parquet runtime dependency | `pyarrow` or `fastparquet` is not yet in `ml-ai/requirements.txt` (needed for `.parquet` reads) | **Pending Parquet env** |
| `geometry` encoding & CRS | Confirm WKB vs. WKT vs. GeoJSON and whether `geometry` is in `EPSG:32643` (meters) or `EPSG:4326` (degrees). Current `feature_engineering.py` planar area helper expects lon/lat degrees unless adapted for metric UTM. | **Needs Sample Confirmation** |
| `valid_pixel_coverage` | Confirm exact column name and scale (`[0.0, 1.0]` fraction vs. `[0.0, 100.0]` %) | **Needs Sample Confirmation** |
| `scene_id` | Confirm exact Landsat scene column name (e.g., `scene_id`, `landsat_scene_id`, `stac_item_id`) | **Needs Sample Confirmation** |
| `spatial_block_id` | Confirm whether spatial CV block IDs are precomputed or must be derived from `100 m` grid `(row, col)` indices | **Needs Sample Confirmation** |
| Sentinel-2 matching | Confirm exact column names (`s2_scene_id`, `s2_acquisition_date`, `s2_cloud_cover_pct`, time delta) | **Needs Sample Confirmation** |
| ERA5 weather (48 records) | Confirm UTC timestamp column, variable names/units (e.g. `2m_temperature` in K vs. °C), and spatial aggregation | **Needs Sample Confirmation** |
| Copernicus DEM | Confirm column names (`elevation_m`, `slope_deg`, `aspect_deg`) | **Needs Sample Confirmation** |
| ESA WorldCover 2021 | Confirm class-fraction column names and whether percentages sum to 100% | **Needs Sample Confirmation** |

`ColumnMapping` in `ml-ai/app/services/dataset_ingestion.py` allows mapping confirmed incoming column names to canonical names without modifying production API routes or schemas.

---

## 3. Ingestion Validation Rules

`ingest_zone_observations()` validates every row before passing records to `UrbanHeatFeaturePipeline`:
1. **`zone_id`**: non-empty string; repeated `zone_id` across different `acquisition_date` values is **allowed**, while duplicate `(zone_id, acquisition_date)` pairs are **rejected**.
2. **`geometry`**: non-null GeoJSON mapping, WKT string, or WKB bytes.
3. **`acquisition_date`**: valid ISO-8601 timestamp.
4. **`land_surface_temp_c`**: finite float in `[-30.0, 80.0]` °C.
5. **`ndvi`, `ndbi`**: finite floats in `[-1.0, 1.0]`.
6. **`vegetation_pct`, `built_up_pct`**: finite floats in `[0.0, 100.0]`, with `vegetation_pct + built_up_pct <= 100.0`.
7. **`valid_pixel_coverage`**: finite float in `[0, 1]` (or `[0, 100]` if `coverage_scale="percent"`); rows below `min_valid_pixel_coverage` (default `0.5`) are filtered out and counted in `IngestionReport.rejected_low_coverage`.
8. **`is_synthetic`**: strict boolean; rejected when `allow_synthetic=False`.
9. **`data_source`**: non-empty string.
10. **`scene_id`**: non-empty string identifying the source satellite scene.

---

## 4. Repeated Observations & Leakage-Safe Validation Design

Because the Delhi dataset contains **16 repeated observations per `100 × 100 m` zone** across 2022–2026 (all within one city, `city="Delhi"`):
1. **Spatial-Block Validation (`strategy="spatial_block"`):**
   - Groups zones into contiguous spatial blocks (`spatial_block_id`, sized >> 100 m with buffer margins) rather than grouping by `city` (which has only 1 value) or randomizing rows.
   - All 16 dates for any `zone_id` stay in the same split; `dataset_splitting.py` explicitly verifies zero `zone_id` overlap between `train` and `test`.
2. **Temporal Holdout (`strategy="temporal_holdout"`):**
   - Splits strictly by `acquisition_date < cutoff_date` vs. `>= cutoff_date` across the 16 dates (e.g., 2022–2024 train, 2025–2026 test).
3. **Combined Spatial-Temporal Holdout (`strategy="spatial_temporal_holdout"`):**
   - Evaluates on **unseen spatial blocks AND future dates** (`spatial_block_id not in holdout and date < cutoff` vs. `spatial_block_id in holdout and date >= cutoff`), preventing both spatial autocorrelation leakage and future-scene leakage.

---

## 5. Auxiliary Dataset Join Rules (ERA5, DEM, WorldCover, Sentinel-2)

To prevent spatial or temporal mismatch when joining auxiliary datasets to Landsat zone observations:

1. **48 ERA5 Weather Records (Temporal + Coarse-Grid Join):**
   - **Rule:** Join on `UTC` timestamp using a **backward / nearest-prior tolerance window** (e.g., `era5_time <= acquisition_date` within `≤ 3 hours`, or bracketed interpolation between the two surrounding ERA5 hours) matching the Landsat overpass time (~05:00 UTC in Delhi).
   - **Never** join daily means or future-hour ERA5 records, and **never** use ERA5 grid cells to infer sub-kilometer spatial variation within Delhi (treat ERA5 as scene-level/coarse-tile meteorological context).
2. **Copernicus Elevation (Static Spatial Join):**
   - **Rule:** Aggregate DEM pixels strictly within each `100 × 100 m` `EPSG:32643` zone polygon (`zone_id` exact grid alignment). Do not reproject/resample via mismatched CRS or nearest-neighbor across different grid origins.
3. **ESA WorldCover 2021 (Static Spatial Join + Temporal Caveat):**
   - **Rule:** Compute per-class land-cover fractions inside each `100 × 100 m` `EPSG:32643` zone polygon (`zone_id` join).
   - **Caveat:** WorldCover 2021 is a static 2021 baseline joined to 2022–2026 scenes; flag rapid urban land-use change as a potential label/feature drift source in 2024–2026 scenes.
4. **Sentinel-2 Matching Metadata (Temporal Proximity Join):**
   - **Rule:** Join Sentinel-2 scenes to Landsat observations within a strict symmetric or prior date tolerance (e.g., `|s2_date - landsat_date| <= 5 days`) and record `s2_time_delta_hours` + `s2_cloud_cover_pct` so stale optical matches can be filtered.
