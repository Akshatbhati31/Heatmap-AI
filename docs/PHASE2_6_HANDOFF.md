# Phase 2.6 handoff: fixed-grid tabular dataset

Inputs available (all local, gitignored data dirs; manifests committed):

- Satellite archive: `geospatial/data/historical/<scene_id>/`
  (5-band GeoTIFFs: LST degC, NDVI, NDBI, thermal/optical valid masks;
  EPSG:32643; per-scene `observation.json` sidecars with exact
  acquisition timestamps, calibration, quality counts, signed S2 diffs).
  16 scenes, 2022-2026, heat-season weighted.
- Weather table: `geospatial/data/auxiliary/weather/`
  (`weather-observations.json`, `weather-matching.csv`) — 48 matched
  rows (16 scenes × 3 unique ERA5 cells), floor-hour matching,
  antecedent 24/72 h precipitation and 24 h temperature/radiation means.
- Static rasters: `geospatial/data/auxiliary/elevation/`
  (elevation/slope/aspect/relief, 30 m EPSG:32643) and
  `.../landcover/` (2021 categorical 10 m + 100 m fractions and
  water-distance GeoTIFFs, EPSG:32643).

## Keys and conventions for 2.6

- Temporal join key: `scene_id` (+ exact Landsat UTC timestamp);
  weather rows key by `(scene_id, returned_lat, returned_lon)` with
  signed diff minutes <= 0 and `future_info_used=false` guaranteed by
  construction. Never join on date alone.
- Candidate feature names/units/roles: `docs/FEATURE_CATALOGUE.md`.
  Target is observed LST (degC). Forbidden predictors: LST itself and
  anything derived from it (see catalogue leakage rules).
- Nodata: satellite float bands use their stored nodata; auxiliary
  rasters use -9999 with sidecar validity fractions. Missing weather
  values are `null` — never fill.
- Stable grid: EPSG:32643, 100 m cells snapped from the study bbox
  (origin recorded in Phase 2.4 manifests); static fractions already
  aggregated by area, not code averaging.
- QA cautions: clear-sky selection bias in the satellite archive;
  WorldCover is a 2021 baseline; DEM is a DSM; ERA5 is regional
  (~31 km), shared by many cells.
