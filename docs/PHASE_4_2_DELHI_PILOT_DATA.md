# HEATMAP AI — Phase 4.2 Delhi Genuine Landsat Pilot Data Acquisition

**Status:** 16/16 pilot scenes acquired and processed (0 failures).  
**Raw Source Data (Preserved DN + Metadata):** `ml-ai/data/raw/delhi/landsat/<scene_id>/`  
**Processed Per-Scene Data:** `ml-ai/data/processed/delhi/landsat/<scene_id>/`  
**Combined Pilot Parquet:** `ml-ai/data/processed/delhi/delhi_pilot_landsat.parquet` (**24831** zone-date rows)  
**Scene Manifest:** `ml-ai/data/processed/delhi/pilot_scene_manifest.csv`

---

## 1. Official Landsat C2 L2 Calibration Applied

- **LST (°C):** `0.00341802 * ST_B10 + 149.0 - 273.15`
- **Surface Reflectance (`SR_B4`, `SR_B5`, `SR_B6`):** `0.0000275 * DN - 0.2` (clamped `[0, 1]`)
- **Valid-Pixel Mask:** `QA_PIXEL` bits 0–4 clear (`Fill`, `Dilated Cloud`, `Cirrus`, `Cloud`, `Cloud Shadow`), `ST_QA != -9999`, positive DN, physical `LST ∈ [-30, 80]°C`, and inside Delhi NCT polygon.

---

## 2. Per-Scene Quality Control Summary

| `scene_id` | Date | Season | Platform | CRS / Res | P4.1 Valid % | P4.2 Valid % | Mean LST | 1 km Zones |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| `LC08_L2SP_146040_20200430_02_T1` | 2020-04-30 | Summer/Pre-Monsoon (MAMJ) | `landsat-8` | `EPSG:32643` (30.0 m) | 100.0% | 100.0% | 46.97 °C | 1572 |
| `LC08_L2SP_147040_20200928_02_T1` | 2020-09-28 | Monsoon (JAS) | `landsat-8` | `EPSG:32643` (30.0 m) | 90.9% | 90.66% | 38.68 °C | 1435 |
| `LC08_L2SP_146040_20211026_02_T1` | 2021-10-26 | Post-Monsoon (ON) | `landsat-8` | `EPSG:32643` (30.0 m) | 99.72% | 99.72% | 28.72 °C | 1570 |
| `LC09_L2SP_146040_20220207_02_T1` | 2022-02-07 | Winter (DJF) | `landsat-9` | `EPSG:32643` (30.0 m) | 99.9% | 99.92% | 21.52 °C | 1571 |
| `LC08_L2SP_146040_20220420_02_T1` | 2022-04-20 | Summer/Pre-Monsoon (MAMJ) | `landsat-8` | `EPSG:32643` (30.0 m) | 100.0% | 100.0% | 46.58 °C | 1572 |
| `LC09_L2SP_146040_20230210_02_T1` | 2023-02-10 | Winter (DJF) | `landsat-9` | `EPSG:32643` (30.0 m) | 99.99% | 99.99% | 25.46 °C | 1572 |
| `LC08_L2SP_146040_20230509_02_T1` | 2023-05-09 | Summer/Pre-Monsoon (MAMJ) | `landsat-8` | `EPSG:32643` (30.0 m) | 100.0% | 100.0% | 40.79 °C | 1572 |
| `LC08_L2SP_146040_20230930_02_T1` | 2023-09-30 | Monsoon (JAS) | `landsat-8` | `EPSG:32643` (30.0 m) | 99.43% | 99.47% | 37.44 °C | 1566 |
| `LC09_L2SP_146040_20231024_02_T1` | 2023-10-24 | Post-Monsoon (ON) | `landsat-9` | `EPSG:32643` (30.0 m) | 99.87% | 99.9% | 33.74 °C | 1571 |
| `LC09_L2SP_146040_20240229_02_T1` | 2024-02-29 | Winter (DJF) | `landsat-9` | `EPSG:32643` (30.0 m) | 99.95% | 99.93% | 27.33 °C | 1572 |
| `LC08_L2SP_146040_20240425_02_T1` | 2024-04-25 | Summer/Pre-Monsoon (MAMJ) | `landsat-8` | `EPSG:32643` (30.0 m) | 100.0% | 100.0% | 44.98 °C | 1572 |
| `LC08_L2SP_146040_20241018_02_T1` | 2024-10-18 | Post-Monsoon (ON) | `landsat-8` | `EPSG:32643` (30.0 m) | 99.98% | 99.99% | 37.07 °C | 1572 |
| `LC08_L2SP_147040_20250926_02_T1` | 2025-09-26 | Monsoon (JAS) | `landsat-8` | `EPSG:32643` (30.0 m) | 88.65% | 88.36% | 38.64 °C | 1400 |
| `LC09_L2SP_146040_20251013_02_T1` | 2025-10-13 | Post-Monsoon (ON) | `landsat-9` | `EPSG:32643` (30.0 m) | 99.76% | 99.77% | 32.32 °C | 1572 |
| `LC08_L2SP_146040_20260226_02_T1` | 2026-02-26 | Winter (DJF) | `landsat-8` | `EPSG:32643` (30.0 m) | 99.96% | 99.97% | 29.35 °C | 1572 |
| `LC09_L2SP_146040_20260930_02_T1` | 2026-09-30 | Monsoon (JAS) | `landsat-9` | `EPSG:32643` (30.0 m) | 99.73% | 99.8% | 34.7 °C | 1570 |

---

## 3. ML Pipeline Compatibility Verification

- **`dataset_ingestion.py`:** `PASS` — ingested `24831` rows, accepted `24780` rows (`rejected_low_coverage=51`), `1572` unique `1 km` zones across `16` dates, `24780` real rows (`0` synthetic).
- **`feature_engineering.py`:** `PASS` — `UrbanHeatFeaturePipeline(task='lst_regression')` produced `X` shape `[24780, 8]` with `is_synthetic_only=False`.
- **Disclaimer:** 16 pilot scenes establish pipeline readiness and genuine data quality only; they do not establish model generalization or real-world predictive accuracy.
