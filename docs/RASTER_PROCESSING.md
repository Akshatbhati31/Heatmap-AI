# Raster processing audit (Phase 2.2 baseline, 2026-12-15)

Pipeline: `PlanetaryComputerClient.acquire` (STAC search + SAS signing)
→ `read_band_window` (bounded COG reads) / `align_to_reference`
→ `process_acquired_data` (calibration, QA masks, NDVI/NDBI, LST)
→ `aggregate_zones_from_processed` → `SatelliteDataset` → GeoJSON.

## Genuine provider contract (probed 2026-12-15, no signed URLs stored)

- Landsat `LC08_L2SP_147040_20250521_02_T1`: `raster:bands` present and
  matches code defaults — `lwir11` scale 0.00341802 offset 149 nodata 0
  uint16, gsd 100 (native thermal resolution; 30 m grid distribution);
  SR bands 2.75e-05 / −0.2 / nodata 0. `qa_radsat` asset exists (uint16);
  `qa_pixel` nodata 1. No `st_qa` asset in `landsat-c2-l2`.
- Sentinel-2 `S2B_MSIL2A_20250523T052649_R105_T43RGM_20250523T073847`:
  no `raster:bands` on any asset, `s2:processing_baseline='05.11'`.
  Defaults 0.0001 / 0 therefore apply — but baseline ≥ 04.00 requires
  the ESA BOA reflectance offset of −0.1 (×0.0001 + (−1000)×0.0001).
  Safe to apply because no encoded offset exists on PC assets; guard
  skips the adjustment when `raster:bands` already carries an offset.
- Official USGS/ESA pages were unreachable from this machine during
  2.2 (empty/timeout/HTTP 402); constants above are verified against
  PC STAC `raster:bands` instead. Docs URLs in PHASE2_2_ACCEPTANCE.

## Findings and decisions

| # | Area | Finding | Phase 2.2 decision |
|---|------|---------|--------------------|
| A | Landsat ST scale | STAC scale/offset carried through; DN 0 masked; range −30..80 °C | Keep; guard tests pin DN 48025 → ~40.0 °C; no double-apply (single scale site) |
| B | Landsat SR scale | 2.75e-05/−0.2; plausible range [−0.1, 1.5], clip [0,1] | Keep; document clipping is minor-overshoot only |
| C | S2 scale | Baseline ≥4.0 offset missing (was 0) | Apply −0.1 when baseline ≥4.0 and no encoded offset; preserve baseline/product ids in scene properties |
| D | QA_PIXEL | Bits 0–4 masked; snow (bit 5) not masked; water (bit 7) correctly valid | Add bit 5; keep water valid |
| E | QA_RADSAT / ST_QA | Asset exists, unused; ST_QA absent on PC | Mask saturated bit 0 (optional band); ST_QA documented unavailable |
| F | SCL | Classes 0,1,3,8,9,10 invalid; snow 11 not masked | Add 11 |
| G | Alignment | Optical ref grid (S2 10 m when supplement); thermal bilinear onto it; downscale read used bilinear | Keep ref-grid behaviour (existing tests/smoke depend on it); document analytic thermal resolution = 100 m native regardless of grid; reads that downscale use area-average |
| H | Temporal pairing | Landsat/S2 chosen independently (smoke pair 8 d apart) | Sequential acquire: S2 searched within ±`stac_temporal_match_days` (default 7) of Landsat date; outside → Landsat-optical-only, flagged, never silent |
| I | Zone coverage | Zones with zero valid pixels silently dropped; stats = means only | Zones below `min_zone_valid_coverage_pct` (default 10%) excluded, never zero-filled; excluded count surfaced in metadata; all-excluded raises; per-zone median/std/min/max/p10/p90 + pixel counts added |
| J | Provenance | Dates/source strings only at zone level | `scientific_metadata` in GeoJSON metadata: scene ids/dates/cloud, baseline, temporal diff, quality status, quality counts, resolutions, warnings, zone counts |
| K | NDVI/NDBI | Formulae correct; zero-denominator masked | Keep; documented as vegetation/built-up proxies, not land-cover truth |
| L | Degraded paths | S2 processing failure → Landsat optical fallback (logged only) | Keep fallback; flag `science_quality_status=degraded_optical_fallback` + warnings in metadata |
| M | Cache key | Key lacked temporal/coverage settings | Include both settings in live dataset key |

ml-ai parses zone properties with `extra='ignore'`, so additive
optional zone fields are safe downstream.

## Validation results (Phase 2.2, 2026-12-15)

Implemented per the findings above; policy detail in
`docs/DATA_QUALITY_POLICY.md`, evidence in
`docs/PHASE2_2_ACCEPTANCE.md`.

- Genuine script run (`geospatial/scripts/validate_raster_processing.py`,
  manifest `phase22-20261215T131817Z.json`): Landsat
  `LC08_L2SP_147040_20260609_02_T1` + Sentinel-2
  `S2B_MSIL2A_20260607T052639_R105_T43RGM_20260607T091704`
  (baseline 05.12, -0.1 offsets applied), temporal diff 1.998d,
  independent recomputation deltas LST 0.001C / NDVI 0.0 / NDBI 0.0,
  QA invalid fractions 0.0%, 6 zones / 0 excluded with full stats.
- Live smoke (90d lookback): Oct 2026 pair, temporal diff 5.997d,
  `science_quality_status=ok`, `scientific_metadata` present;
  ml-ai propagates live correctly; demo payload unchanged.
- Tests: geospatial 53 passed, ml-ai 14, frontend 11.
