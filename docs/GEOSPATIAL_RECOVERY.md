# Geospatial recovery (Phase 2.0, 2026-12-15)

## Root cause

Commit `42384ed` merged `origin/main` (tip `0453d7e`, which contains teammate
commit `d30ab04` "feat(geospatial): implement live satellite processing
pipeline", merged via PR #1) into `redesign/thermal-atlas` with `-X ours`.
The two histories were unrelated, so for every file present in both trees the
redesign side won. Files that existed only on the teammate side
(`acquisition.py`, `planetary_computer.py`, `raster.py`, `processing.py`,
`geocoding.py`, `cache.py`) survived as additions, but implementations of
files present in both trees reverted to the older redesign-tree versions.
Result: the teammate modules were present but not wired up (missing
`GeospatialFeatureCollection`, `compute_ndbi_array`, `compute_ndvi_array`,
`compute_lst_celsius_array`, dynamic zoning, live route/health behavior).

`0453d7e` was never removed from history; only its file contents lost the
merge. Recovery therefore restored file contents from `d30ab04`, not history.

## Recovery method

- Branch `recovery/geospatial-phase2` from `main` (`ba7e9cf`, PR #2 merge).
- `git diff HEAD d30ab04 -- geospatial ml-ai` inspected first: 19 modified
  files, 828 insertions / 65 deletions, identical with `--ignore-cr-at-eol`
  (not line-ending noise). Small diffs spot-checked; all changes were
  teammate-side improvements, and the 65 removed lines are superseded
  versions. No legitimate newer HEAD changes existed to lose.
- Restored exactly those 19 files:
  `git restore --source=d30ab04 --staged --worktree -- <files>`.
- No whole-directory restore, no reset, frontend untouched.

## Files recovered

Geospatial (13): `.env.example`, `app/core/config.py`, `app/routes/geospatial.py`,
`app/routes/health.py`, `app/schemas/geospatial.py`, `app/services/geojson.py`,
`app/services/ndbi.py`, `app/services/ndvi.py`, `app/services/satellite.py`,
`app/services/temperature.py`, `app/services/zoning.py`, `requirements.txt`
(rasterio restored), `tests/test_geospatial_api.py`.

ML-AI (6): `.env.example` (`GEOSPATIAL_TIMEOUT_SECONDS` 15 → 40),
`app/core/config.py`, `app/prompts/zone_insight.py`,
`app/services/analysis.py`, `app/services/narrative.py`, `tests/test_api.py`.
These propagate `data_mode`, synthetic flags, acquisition dates, sources,
data quality and LST limitations so narratives/prompts distinguish synthetic
demo data from observed satellite data. Rule-based scores are still labelled
as rule-based screening, not trained ML.

## Test results (actual, 2026-12-15)

Fresh venvs outside the repo (system Python 3.14.10; no repo-local venvs):

- geospatial: `pytest tests -q` → **31 passed**, 1 warning (starlette/httpx deprecation).
- ml-ai: `pytest tests -q` → **14 passed**, 1 warning.
- frontend: `npm test` → **11 pass / 0 fail**.

## Cross-service smoke (actual)

Both services started locally (geospatial `:8001`, ml-ai `:8000`), then stopped.

- `GET geospatial /health` → ok, `data_mode: demo`, providers
  `{demo: available, live: not_configured}`.
- `POST geospatial /internal/v1/geospatial/analyze {city, data_mode: demo}`
  → 200, GeoJSON FeatureCollection, 6 features, `is_synthetic: true`,
  `data_quality: synthetic_demo`, synthetic disclaimer.
- `POST geospatial ... {data_mode: live}` → **501** with explicit
  "Live satellite data is not configured" detail. No synthetic fallback.
- `POST ml-ai /api/v1/analyze {city: Demo City, data_mode: demo}` → 200,
  6 zones via the geospatial service, per-zone `is_synthetic: true`,
  `data_source` synthetic, deterministic insight text that labels the data
  synthetic and states LST is not a measurement of human heat exposure.
- `POST ml-ai ... {data_mode: live}` → **501** propagated from geospatial,
  no synthetic zones returned.

## Configuration notes

- Demo is the explicit default; live mode requires a configured satellite
  provider (Planetary Computer STAC settings in `geospatial/.env.example`,
  no credentials committed).
- Live mode never silently falls back to synthetic data; failure is an
  explicit 501/error.

## Limitations

- Real satellite acquisition is **not verified**. "Configured live" paths are
  covered by tests with generated/mocked rasters only; no STAC call was made
  and no large datasets were downloaded in this phase.
- Frontend still requests demo mode only (Phase 2.3 scope; see handoff).
