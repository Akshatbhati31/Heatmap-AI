# HEATMAP AI — Phase 4.1 Delhi Historical Landsat Data Quality Assessment

**Study Area:** Delhi NCT (`ml-ai/data/boundaries/normalized/delhi_nct_epsg4326.geojson`, `1,490.53 km²`)  
**Source Inventory:** `ml-ai/data/manifests/delhi_landsat_c2_l2_inventory.csv` (**668** scenes, 0 duplicates, 0 missing assets)  
**Quality Manifest:** `ml-ai/data/manifests/delhi_landsat_quality_manifest.csv`  
**Method:** Decimated (~240 px) COG windowed reads of `qa_pixel` and `qa` (`ST_QA`, scale `0.01 K`) masked strictly to the Delhi NCT polygon.

---

## 1. Overall Usable Observation Count & Quality Distribution

Out of **668** intersecting scenes (`2020-01-01` to `2026-12-15`), **244** scenes are usable (`high_quality` + `acceptable`):

| Quality Category | Scene Count | Share | Threshold Criteria |
| --- | ---: | ---: | --- |
| `high_quality` | 126 | 18.9% | Valid LST $\ge 80\%$, Delhi cloud $\le 10\%$, shadow $\le 5\%$, mean `ST_QA` $\le 2.5\text{ K}$ |
| `acceptable` | 118 | 17.7% | Valid LST $\ge 50\%$, Delhi cloud $\le 25\%$, mean `ST_QA` $\le 3.5\text{ K}$ |
| `poor` | 175 | 26.2% | Valid LST $\ge 20\%$ (partial footprint or heavy cloud/haze) |
| `rejected` | 249 | 37.3% | Valid LST $< 20\%$ or raster/STAC access failure |
| **Total Usable (`high_quality` + `acceptable`)** | **244** | **36.5%** | |

- **STAC / Raster access failures:** `0` out of `668` scenes.

---

## 2. Coverage by Year, Season, Month & Satellite

### By Year
| Year | Total | High | Acceptable | Poor | Rejected | Usable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2020 | 65 | 12 | 11 | 22 | 20 | 23 |
| 2021 | 71 | 11 | 7 | 20 | 33 | 18 |
| 2022 | 99 | 21 | 19 | 28 | 31 | 40 |
| 2023 | 111 | 19 | 22 | 27 | 43 | 41 |
| 2024 | 104 | 23 | 15 | 26 | 40 | 38 |
| 2025 | 112 | 23 | 17 | 29 | 43 | 40 |
| 2026 | 106 | 17 | 27 | 23 | 39 | 44 |

### By Season
| Season | Total | High | Acceptable | Poor | Rejected | Usable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Winter (DJF) | 161 | 27 | 32 | 41 | 61 | 59 |
| Summer/Pre-Monsoon (MAMJ) | 205 | 74 | 45 | 34 | 52 | 119 |
| Monsoon (JAS) | 186 | 5 | 11 | 73 | 97 | 16 |
| Post-Monsoon (ON) | 116 | 20 | 30 | 27 | 39 | 50 |

### By Satellite
| Platform | Total | High | Acceptable | Poor | Rejected | Usable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `landsat-8` | 412 | 74 | 68 | 113 | 157 | 142 |
| `landsat-9` | 256 | 52 | 50 | 62 | 92 | 102 |

### By Month
| Month | Total | High | Acceptable | Poor | Rejected | Usable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 01 | 59 | 8 | 4 | 14 | 33 | 12 |
| 02 | 52 | 14 | 16 | 8 | 14 | 30 |
| 03 | 52 | 16 | 9 | 10 | 17 | 25 |
| 04 | 46 | 26 | 10 | 6 | 4 | 36 |
| 05 | 52 | 22 | 13 | 4 | 13 | 35 |
| 06 | 55 | 10 | 13 | 14 | 18 | 23 |
| 07 | 63 | 0 | 2 | 25 | 36 | 2 |
| 08 | 62 | 0 | 3 | 21 | 38 | 3 |
| 09 | 61 | 5 | 6 | 27 | 23 | 11 |
| 10 | 59 | 11 | 19 | 17 | 12 | 30 |
| 11 | 57 | 9 | 11 | 10 | 27 | 20 |
| 12 | 50 | 5 | 12 | 19 | 14 | 17 |

---

## 3. Recommended Initial Pilot Download List (16 Scenes)

Balanced across seasons, multiple years, and both Landsat 8 & 9 without downloading all 668 scenes:

| `scene_id` | Date | Season | Platform | Valid LST % | Delhi Cloud % | Mean `ST_QA` | Category |
| --- | --- | --- | --- | ---: | ---: | ---: | --- |
| `LC08_L2SP_146040_20200430_02_T1` | 2020-04-30 | Summer/Pre-Monsoon (MAMJ) | `landsat-8` | 100.0% | 0.0% | 2.362 K | `high_quality` |
| `LC08_L2SP_146040_20220420_02_T1` | 2022-04-20 | Summer/Pre-Monsoon (MAMJ) | `landsat-8` | 100.0% | 0.0% | 1.617 K | `high_quality` |
| `LC08_L2SP_146040_20230509_02_T1` | 2023-05-09 | Summer/Pre-Monsoon (MAMJ) | `landsat-8` | 100.0% | 0.0% | 1.68 K | `high_quality` |
| `LC08_L2SP_146040_20240425_02_T1` | 2024-04-25 | Summer/Pre-Monsoon (MAMJ) | `landsat-8` | 100.0% | 0.0% | 1.625 K | `high_quality` |
| `LC09_L2SP_146040_20230210_02_T1` | 2023-02-10 | Winter (DJF) | `landsat-9` | 99.99% | 0.0% | 2.1 K | `high_quality` |
| `LC08_L2SP_146040_20260226_02_T1` | 2026-02-26 | Winter (DJF) | `landsat-8` | 99.96% | 0.03% | 2.236 K | `high_quality` |
| `LC09_L2SP_146040_20240229_02_T1` | 2024-02-29 | Winter (DJF) | `landsat-9` | 99.95% | 0.03% | 2.346 K | `high_quality` |
| `LC09_L2SP_146040_20220207_02_T1` | 2022-02-07 | Winter (DJF) | `landsat-9` | 99.9% | 0.02% | 1.94 K | `high_quality` |
| `LC09_L2SP_146040_20260930_02_T1` | 2026-09-30 | Monsoon (JAS) | `landsat-9` | 99.73% | 0.03% | 2.349 K | `high_quality` |
| `LC08_L2SP_146040_20230930_02_T1` | 2023-09-30 | Monsoon (JAS) | `landsat-8` | 99.43% | 0.12% | 2.139 K | `high_quality` |
| `LC08_L2SP_147040_20200928_02_T1` | 2020-09-28 | Monsoon (JAS) | `landsat-8` | 90.9% | 0.0% | 1.878 K | `high_quality` |
| `LC08_L2SP_147040_20250926_02_T1` | 2025-09-26 | Monsoon (JAS) | `landsat-8` | 88.65% | 0.0% | 2.369 K | `high_quality` |
| `LC08_L2SP_146040_20241018_02_T1` | 2024-10-18 | Post-Monsoon (ON) | `landsat-8` | 99.98% | 0.0% | 1.967 K | `high_quality` |
| `LC09_L2SP_146040_20231024_02_T1` | 2023-10-24 | Post-Monsoon (ON) | `landsat-9` | 99.87% | 0.04% | 2.266 K | `high_quality` |
| `LC09_L2SP_146040_20251013_02_T1` | 2025-10-13 | Post-Monsoon (ON) | `landsat-9` | 99.76% | 0.12% | 2.354 K | `high_quality` |
| `LC08_L2SP_146040_20211026_02_T1` | 2021-10-26 | Post-Monsoon (ON) | `landsat-8` | 99.72% | 0.04% | 2.289 K | `high_quality` |
