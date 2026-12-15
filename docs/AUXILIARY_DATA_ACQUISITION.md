# Auxiliary data acquisition (Phase 2.5)

Genuine weather, elevation/terrain and land-cover features matched to the
Phase 2.4 historical satellite archive (16 Landsat scenes, Delhi core,
EPSG:32643). No training, no final tabular dataset, no frontend change.

## Layout

- Config: `geospatial/configs/auxiliary_features.json`
  (dataset `delhi-auxiliary-v1`)
- Scripts: `geospatial/scripts/auxiliary_common.py` (pure logic),
  `acquire_historical_weather.py`, `acquire_static_features.py`,
  `verify_auxiliary_features.py`
- Data (local, gitignored): `geospatial/data/auxiliary/weather/`,
  `.../elevation/`, `.../landcover/`
- Manifests (committed): `geospatial/data/manifests/auxiliary-*.json`
- Previews (gitignored): `geospatial/data/previews/auxiliary/`

## Weather

Open-Meteo Historical Weather API, explicit `models=era5` (ERA5-Land was
probed and rejected: precipitation/shortwave/wind were null for the
tested windows; ERA5 returned all 9 variables). Requested points are the
study centre plus 5 subregion centres, deduped by provider-returned
coordinates (6 requested -> 3 unique ERA5 cells). Matching is
most-recent-hourly-floor against the exact Landsat timestamp (UTC);
antecedent aggregates use only preceding hours. See
`docs/WEATHER_DATA_POLICY.md`.

## Static features

- Copernicus DEM GLO-30 (`cop-dem-glo-30`, tile
  `Copernicus_DSM_COG_10_N28_00_E077_00_DEM`, asset `data`): reprojected
  to EPSG:32643 at 30 m. Elevation 191.5-291.6 m, 96.2% valid. DSM —
  never bare-earth. Slope/aspect/relief derived in metres.
- ESA WorldCover 2021 v200 (`esa-worldcover`, asset `map`, item
  `ESA_WorldCover_10m_2021_v200_N27E075`): categorical 10 m persisted
  as-is plus 100 m area fractions (tree/green/built/water/bare) and a
  chamfer water-distance raster. 2021 baseline only — not contemporary
  land cover for 2022-2026 scenes.

## Commands (Windows, geospatial venv)

```powershell
cd E:\Heatmap-AI-main\Heatmap-AI-main\geospatial
$env:TEMP\opencode\phase2geo\Scripts\python.exe scripts/acquire_historical_weather.py --limit 1
$env:TEMP\opencode\phase2geo\Scripts\python.exe scripts/acquire_historical_weather.py
$env:TEMP\opencode\phase2geo\Scripts\python.exe scripts/acquire_static_features.py
$env:TEMP\opencode\phase2geo\Scripts\python.exe scripts/verify_auxiliary_features.py
```

Weather responses are cached per request parameters and static outputs
carry sidecar checksums; re-runs reuse cache and skip verified files.
