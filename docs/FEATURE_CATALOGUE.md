# Feature catalogue (Phase 2.5)

Registry roles: `candidate_predictor`, `target`, `geo_identifier`,
`temporal_grouping`, `qc`, `provenance`. Validated by
`validate_registry` in `geospatial/scripts/auxiliary_common.py`.
Initial target: observed land-surface temperature (degC) from the
Phase 2.4 archive. No training is done in this phase.

## Candidate predictors (time-varying weather, ERA5 via Open-Meteo)

| name | units | resolution | notes |
|---|---|---|---|
| air_temp_2m_c | degC | ~31 km, hourly | 2 m air temperature (not LST) |
| dew_point_2m_c | degC | ~31 km, hourly | |
| relative_humidity_2m_pct | % | ~31 km, hourly | provider RH (Magnus fallback documented) |
| wind_speed_10m_ms | m/s | ~31 km, hourly | converted km/h ÷ 3.6 |
| wind_direction_10m_deg | degrees | ~31 km, hourly | circular; use sin/cos in Phase 3 |
| shortwave_radiation_wm2 | W/m2 | ~31 km, hourly | mean flux over matched hour |
| precipitation_mm | mm | ~31 km, hourly | accumulation over matched hour |
| surface_pressure_hpa | hPa | ~31 km, hourly | |
| cloud_cover_pct | % | ~31 km, hourly | |
| precip_prev_24h_mm / precip_prev_72h_mm | mm | derived | preceding windows only, ending at matched hour |
| temp_prev_24h_mean_c / radiation_prev_24h_mean_wm2 | degC / W/m2 | derived | preceding windows only |

## Candidate predictors (static)

| name | source | units/resolution | notes |
|---|---|---|---|
| elevation_m | Copernicus DEM GLO-30 (DSM) | m, 30 m EPSG:32643 | surface incl. buildings/vegetation; never bare-earth |
| slope_deg | derived from DEM | degrees, 30 m | projected metres |
| aspect_deg | derived from DEM | degrees, 30 m | circular; flat = nodata |
| relief_m | derived from DEM | m, 5x5 local std | local relief variation |
| landcover_class_2021 | ESA WorldCover 2021 v200 | categorical 10 m | baseline only; not per-date truth |
| tree_frac_100m / green_frac_100m / built_frac_100m / water_frac_100m / bare_frac_100m | WorldCover area aggregation | fraction, 100 m | never average class codes |
| water_distance_m | chamfer distance to class-80 cells | m, 100 m | edge effects: water just outside study bounds missed |

Spectral proxies persisted in the satellite archive (NDVI, NDBI) are
distinct from classified fractions above and are not interchangeable
with them or with building-footprint density.

## Target / identifiers / grouping / QC / provenance (not predictors)

- `target_lst_c` (role: target) — observed LST band 1 degC. Forbidden as
  a predictor in every form.
- `scene_id`, `study_area_id` (geo_identifier/provenance) — grouping and
  leakage-safe split keys only.
- `latitude`, `longitude`, grid cell ids (geo_identifier).
- Year/month/day-of-year/hour/season + sin/cos DOY (temporal_grouping);
  raw timestamps documented, not numeric features.
- `thermal_valid_mask`, `optical_valid_mask`, quality counts (qc).
- Scene ids, sensor timestamps, signed S2 diffs, baselines,
  checksums (provenance).

## Leakage rules

Never predictors: observed LST (or anything encoding it), same-raster
target statistics, heat-priority scores derived from target temperature,
target-based intervention rankings, future satellite observations, or
weather aggregated after the acquisition timestamp. Static 2021
landcover must be flagged as a 2021 baseline for 2022-2026 scenes.
