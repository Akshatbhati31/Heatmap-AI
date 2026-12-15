# Phase 2.2 acceptance: scientific raster validation (2026-12-15)

Branch `phase2.2/scientific-validation` from Phase 2.1 (`407d791`).
Local checkpoint only — not pushed. Frontend untouched
(`git diff 407d791 -- frontend` empty).

## What changed

- **Calibration**: Landsat ST/SR unchanged (already correct against
  STAC `raster:bands`); Sentinel-2 BOA offset -0.1 for baseline
  >= 4.00 with a no-double-scale guard; S2 baseline/product ids
  preserved in scene provenance.
- **Masks**: QA_PIXEL bit 5 (snow) added (water bit 7 stays valid);
  SCL class 11 (snow) added; QA_RADSAT bit 0 (saturated) now masks
  thermal, using finiteness instead of the nodata mask so clear 0
  pixels survive. `st_qa` does not exist on Planetary Computer
  `landsat-c2-l2` — documented, not claimed.
- **Temporal pairing**: sequential Landsat-first acquisition with
  Sentinel-2 searched within ±7 days (`stac_temporal_match_days`),
  inverted-window guard, and explicit `science_quality_status`
  (`ok` / `landsat_optical_only` / `degraded_optical_fallback`).
- **Zones**: stats (median/std/min/max/p10/p90 + pixel counts) and a
  10% minimum both-valid coverage threshold
  (`min_zone_valid_coverage_pct`); excluded zones are counted in
  metadata, never zero-filled; all-excluded errors.
- **Provenance**: `metadata.scientific_metadata` on live responses
  (schema stays 1.0; ml-ai `extra="ignore"` verified safe); demo
  payload unchanged. Downscaling window reads use area-average
  resampling. Policy detail: `docs/DATA_QUALITY_POLICY.md`.

## Genuine validation (script, exit 0, all checks pass)

`geospatial/scripts/validate_raster_processing.py` (genuine mode;
600-day lookback, ±7-day pairing) produced
`geospatial/data/manifests/phase22-20261215T131817Z.json`:

- Landsat `LC08_L2SP_147040_20260609_02_T1` (2026-06-09, cloud 0.0%):
  ST scale/offset per STAC contract; `qa_radsat` validated present.
- Sentinel-2 `S2B_MSIL2A_20260607T052639_R105_T43RGM_20260607T091704`
  (2026-06-07, cloud 0.028%, baseline `05.12`): band offsets -0.1
  applied from the baseline rule — the fix is exercised genuinely.
- Temporal difference 1.998 days; independent manual recomputation
  deltas: LST 0.001 °C, NDVI 0.0, NDBI 0.0 (tolerances 0.6 °C /
  0.05). QA invalid fractions 0.0% (qa_pixel, radsat, SCL).
  6 zones returned, 0 excluded, all 100% valid, stats present
  (e.g. hottest zone mean 44.0 °C / NDVI 0.28 vs vegetated zone
  41.1 °C / NDVI 0.47). Previews in `geospatial/data/previews/`
  (gitignored).
- Note: with a 600-day lookback the script selects the
  lowest-cloud scenes (June 2026), not the May 2025 Phase 2.1 pair.

Offline fixture mode (labelled, `genuine_data=false`) also passes
all checks (`phase22-20261215T131810Z.json`), including 33.3%
QA_RADSAT saturation masking and zone exclusion behaviour.

## Live + demo smoke (both HTTP services)

Via the Temp SelectorEventLoop runner (Windows/Python 3.14 proactor
workaround from Phase 2.1), `SATELLITE_PROVIDER=planetary_computer`:

- Geospatial live: 200 in 10.0 s — Landsat
  `LC08_L2SP_147040_20261031_02_T1` (2026-10-31) + Sentinel-2
  `S2B_MSIL2A_20261025T052909_R105_T43RGM_20261025T073719`
  (2026-10-25), `temporal_diff_days` 5.997 (within ±7),
  `science_quality_status=ok`, baseline `05.13`, 4 zones,
  `scientific_metadata` present, new zone fields serialize.
- ml-ai live: 200, `data_mode=live`, `is_synthetic=false`, genuine
  source propagated.
- Demo: unchanged (`is_synthetic=true`, no `scientific_metadata`).

## Tests (actual runs)

- geospatial: **53 passed** (37 existing + 16 new
  `tests/test_phase22_science.py`; two pre-existing tests needed
  fixture dates made relative to now because the temporal guard
  correctly rejects their stale-window scenes).
- ml-ai: **14 passed**. Frontend: **11 passed**.

## Limitations

- June/October 2026 scenes in these runs (lowest-cloud selection),
  not the May 2025 Phase 2.1 pair; scenes are observations of their
  dates, never current temperature.
- Thermal analytic resolution is Landsat-native 100 m even when the
  processing grid is 10 m (`thermal_native_resolution_m` metadata).
- No ST_QA uncertainty masking (asset absent on Planetary Computer).
- Official USGS/ESA doc pages were unreachable from this box
  (empty/error/HTTP 402); constants were verified against the
  provider STAC `raster:bands` contract instead.
- Previews are local-only (gitignored); manifests are committed
  redacted (no signed URLs).

## Tooling actually used

Router subagent brief, local file reads/edits, genuine Planetary
Computer STAC probing, the validation script, and HTTP smokes.
context7/serena/graphify/gh_grep were **not** used despite being
 in the brief — not claimed as evidence.
