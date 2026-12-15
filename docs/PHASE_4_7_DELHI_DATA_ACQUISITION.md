# HEATMAP AI — Phase 4.7 Expanded Delhi Dataset Acquisition & Validation

**Status:** **72** scenes succeeded (`16` pilot + `56` expansion, `0` failed) across **72** unique acquisition dates.  
**Combined Parquet:** `ml-ai/data/processed/delhi/delhi_expanded_landsat.parquet` (**111626** validated rows)  
**Scene Manifest:** `ml-ai/data/manifests/delhi_expanded_scene_manifest.csv`  
**Temporal Split Manifest:** `ml-ai/data/manifests/delhi_temporal_split_manifest.csv`  
**Multi-Grid ERA5 Cache:** `ml-ai/data/raw/delhi/era5/delhi_era5_multigrid.json` (**8** snapped cells)

---

## 1. Pre-Acquisition & ERA5 Spacing Investigation

- All 56 proposed scene IDs passed pre-acquisition checks (`0` duplicates, `0` pilot overlaps, `6/6` required assets).
- **ERA5 Spacing Explanation:** Open-Meteo's `/v1/archive` endpoint snaps Delhi queries onto a staggered reduced-Gaussian reanalysis grid (`0.2109°` latitude step ≈ `23.4 km`, staggered longitudes per latitude row), yielding **9 distinct grid cells** over Delhi NCT rather than a uniform `0.1°` grid.

---

## 2. Dataset & Alignment Validation (`PASS`)

- **Total Validated Rows:** `111626` (`rejected_low_coverage=342`)
- **Unique Zones (`1 km` `EPSG:32643`):** `1572`
- **Duplicate `(city, zone_id, acquisition_date)` Keys:** `0`
- **Synthetic Rows:** `0`
- **Missing Target (`land_surface_temp_c`) Values:** `0`
- **Missing Meteorological Values:** `0` (strict `weather_ts <= acquisition_date`, 24 h antecedent window)

---

## 3. Strict Date-Level Temporal Split Partition

- **Train (`43` dates):** `2020-03-13` to `2023-11-09`
- **Calibration (`14` dates):** `2024-02-29` to `2025-09-11`
- **Final Test (`15` dates):** `2025-09-26` to `2026-11-01`
