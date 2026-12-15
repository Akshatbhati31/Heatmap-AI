# HEATMAP AI — Phase 4.6 Temporal Dataset Expansion & Meteorological Spatial Alignment

**Status:** Audit & selection plan complete (**no new imagery downloaded**).  
**Proposed Expansion CSV:** `ml-ai/reports/real_data/phase_4_6_scene_selection.csv` (**56** additional scenes)  
**Weather Spatial Audit JSON:** `ml-ai/reports/real_data/phase_4_6_weather_alignment_audit.json`

---

## 1. Existing Dataset Audit

- **Total Usable Scenes in Quality Manifest (`high_quality` + `acceptable`):** **244 / 668** (`126` `high_quality`, `118` `acceptable`).
- **Existing Pilot:** `16` scenes (`24,780` accepted rows).
- **Remaining Eligible Usable Scenes:** `228` (`110` `high_quality`, `118` `acceptable`).
- **Phase 4.5 ERA5 Cache Audit:** Confirmed that `ml-ai/data/raw/delhi/era5/delhi_era5_16dates.json` was queried at a single centroid (`28.644° N, 77.093° E`), so all `1,572` Delhi zones received **date-level constant** meteorological values on each date.

---

## 2. Proposed Expanded Scene Selection (56 Additional Scenes)

Selected without lowering quality thresholds (`high_quality`: **40**, `acceptable`: **16**; `landsat-8`: **38**, `landsat-9`: **18**):

### By Year
| Year | Total Usable | Proposed Additional |
| --- | ---: | ---: |
| 2020 | 23 | 8 |
| 2021 | 18 | 8 |
| 2022 | 40 | 9 |
| 2023 | 41 | 9 |
| 2024 | 38 | 7 |
| 2025 | 40 | 6 |
| 2026 | 44 | 9 |

### By Season
| Season | Total Usable | Proposed Additional |
| --- | ---: | ---: |
| Monsoon (JAS) | 16 | 12 |
| Post-Monsoon (ON) | 50 | 12 |
| Summer/Pre-Monsoon (MAMJ) | 119 | 18 |
| Winter (DJF) | 59 | 14 |

---

## 3. Meteorological Spatial Alignment Audit

Probed Open-Meteo ERA5 Archive across a 3×3 grid spanning Delhi NCT (`2024-04-25T05:00Z`):
- **Distinct snapped grid cells over Delhi NCT:** **9** cells.
- **Measured spatial spread across Delhi cells:** `temp_2m` range = **2.2 °C**, `solar_rad` range = **7.0 W/m²**.
- **Alignment Rule:** Assign each `1 km` zone to its nearest snapped ERA5 grid cell (`era5_grid_id`, `snapped_lat`, `snapped_lon`) with strict `weather_ts <= acquisition_date`. Do **not** claim `1 km` weather detail from a coarse reanalysis grid.

---

## 4. Temporal Calibration Design (72 Total Unique Dates)

Using **acquisition dates** (never individual zone rows) as the unit for chronological splitting:
- **Training Block (`~60%`, ~43 dates):** Earliest chronological dates (e.g., 2020–2023) for model fitting & inner grouped CV.
- **Temporal Calibration Block (`~20%`, ~14 dates):** Subsequent independent dates (e.g., 2024) strictly after training dates, used solely for Split-Conformal quantile calibration (`q_90`).
- **Final Chronological Test Block (`~20%`, ~15 dates):** Latest dates (2025–2026) held out untouched for final temporal generalization reporting.
