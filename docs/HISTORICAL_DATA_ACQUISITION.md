# Historical data acquisition (Phase 2.4)

Reproducible genuine Landsat archive for later phases. This workflow is
separate from the interactive frontend API and never runs through it.

## Layout

- Config: `geospatial/configs/historical_acquisition.json`
  (dataset `delhi-historical-landsat-v1`)
- Scripts: `geospatial/scripts/historical_common.py` (shared logic),
  `discover_historical_scenes.py`, `acquire_historical_dataset.py`,
  `verify_historical_archive.py`
- Archive (local, gitignored): `geospatial/data/historical/<scene_id>/`
  (`<scene_id>.tif` + `observation.json` sidecar)
- Committed manifests: `geospatial/data/manifests/historical-*.json`
- Previews (gitignored): `geospatial/data/previews/historical/*.png`

## Study area

Delhi core bbox W77.05 S28.47 E77.32 N28.73 (EPSG:4326), projected to
EPSG:32643. Five geographic strata subregions (central, south, west,
north, east) are sampling strata only — not land-cover classes or labels.
Stable Phase 2.6 grid origin: projected bbox snapped outward to a 100 m
grid in EPSG:32643 (computed in manifests via
`projected_bbox_and_grid`).

## Catalogue and selection policy

Discovery searches `landsat-c2-l2` for the configured period
(2022-01-01..2026-12-15) with STAC pagination and a preliminary
cloud-cover screen (<=40%). Selection dedupes by acquisition date (same
date overlapping scenes are not independent observations), requires
>=0.95 bbox overlap and required assets (`lwir11/red/nir08/swir16`),
then round-robins years preferring heat-season months (Apr-Jun).
Selection is never by resulting temperature. Usability is decided at
acquisition by actual QA masks (`min_valid_coverage_pct=50`), not by the
scene cloud percentage. Clear-sky bias is inherent: only relatively
clear scenes pass, and this must be remembered in any later modelling.

## Storage, resume, resources

Per scene: compressed DEFLATE GeoTIFF (5 bands, see
`HISTORICAL_DATA_SCHEMA.md`) written to a temp file then atomically
replaced; `observation.json` sidecar (with SHA-256) written last is the
completion marker. Re-runs skip checksum-valid completed scenes, treat
checksum mismatches as corrupt and re-acquire only those scenes.
Transient failures (timeout/5xx) retry with backoff; permanent failures
(404, missing assets, processing rejection) are recorded, never hidden.
Limits come from config (`max_scenes`, `window_max_dim`, retries, disk
budget); one scene at a time, no archive held in memory.

## Commands (Windows, geospatial venv)

```powershell
cd E:\Heatmap-AI-main\Heatmap-AI-main\geospatial
# Discovery only (STAC metadata, no raster downloads):
$env:TEMP\opencode\phase2geo\Scripts\python.exe scripts/discover_historical_scenes.py
# Dry-run acquisition plan (no downloads):
$env:TEMP\opencode\phase2geo\Scripts\python.exe scripts/acquire_historical_dataset.py --selection data/manifests/historical-selected-<ts>.json --dry-run
# Stage A smoke (first 2 selected scenes):
$env:TEMP\opencode\phase2geo\Scripts\python.exe scripts/acquire_historical_dataset.py --selection data/manifests/historical-selected-<ts>.json --limit 2
# Resume/full acquisition (skips completed):
$env:TEMP\opencode\phase2geo\Scripts\python.exe scripts/acquire_historical_dataset.py --selection data/manifests/historical-selected-<ts>.json
# Independent verification + coverage report + previews:
$env:TEMP\opencode\phase2geo\Scripts\python.exe scripts/verify_historical_archive.py
```

Teammate reproduction: run discovery to regenerate a catalogue, or reuse
the committed selection file's permanent scene IDs directly with the
acquire script — acquisition is by recorded scene IDs, never by a new
lowest-cloud search.
