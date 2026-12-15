# Phase 2.5 acceptance: auxiliary features (2026-12-15)

Branch `phase2.5/auxiliary-features` from Phase 2.4 `0bb79c7`.
Satellite archive re-verified intact before acquisition
(16/16, all_checks_passed=True). Frontend diff vs `0bb79c7`: empty.

## Genuine evidence (actual runs)

- Weather probe (1 scene): matched row verified —
  satellite 2022-04-03T05:24:58Z, weather 05:00Z (diff -24.98 min),
  temp 34.5 degC, RH 22%, wind 6.1 km/h = 1.69 m/s, shortwave 777 W/m2,
  `future_info_used=false`.
- Weather full run: 16 scenes x 3 unique ERA5 grid cells = 48 matched
  rows, 26.4 s elapsed (first scene cached), manifest
  `auxiliary-weather-20261215T144326Z.json`; observations + matching CSV
  under gitignored `data/auxiliary/weather/`.
- Provider choice evidence: ERA5-Land returned nulls for
  precipitation/shortwave/wind/pressure/cloud (0/72 hourly rows in the
  probe window) and was rejected; explicit `models=era5` returned all
  9 variables non-null (72/72).
- Elevation: Copernicus DEM GLO-30 tile
  `Copernicus_DSM_COG_10_N28_00_E077_00_DEM`, reprojected 30 m
  EPSG:32643; elevation range 191.5-291.6 m, 96.206% valid; slope/
  aspect/relief derivatives persisted. DSM — not bare-earth.
- Land cover: ESA WorldCover 2021 v200
  (`ESA_WorldCover_10m_2021_v200_N27E075`, asset `map`), classes present
  [10,20,30,40,50,60,80,90]; 100 m fractions + chamfer water distance
  persisted. Static run manifest
  `auxiliary-static-20261215T144634Z.json`, 27.4 s.
- Independent verification: 19/19 checks passed (weather matching
  integrity, DEM/landcover CRS/bounds/ranges/checksums, class validity);
  report `auxiliary-verification-20261215T144703Z.json`.
  Previews in `data/previews/auxiliary/` (gitignored).

## Bugs found and fixed during execution

- Static-feature window transform bug (full-dataset transform used
  instead of window transform) produced all-nodata outputs; detected by
  inspecting outputs, fixed, outputs deleted and re-acquired cleanly.
- Verification script band-read misuse fixed before the passing run.

## Tests (actual runs)

- geospatial: 80 passed (69 prior + 11 auxiliary offline)
- ml-ai: 16 passed; frontend: 15 passed

## Limitations

- ERA5 is ~0.25° hourly reanalysis: regional weather only, never
  street-level; matched-hour method is retrospective, not an
  operational forecast input.
- WorldCover is a 2021 baseline; it does not verify 2022-2026 land cover.
- Copernicus DEM is a DSM (buildings/vegetation included).
- NDWI and raw spectral bands were not persisted in Phase 2.4 and are
  not fabricated here; S2 reflectance was not persisted either.
- Auxiliary rasters (~small) are local-only under gitignored
  `data/auxiliary/`; reproduce via the acquire scripts + manifests.
- Tools actually used: router subagent brief, local reads/edits, direct
  Python HTTPS (Open-Meteo archive + Planetary Computer STAC). Serena
  and context7 were not used.
