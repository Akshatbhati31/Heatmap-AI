# Data quality policy (Phase 2.2, 2026-12-15)

How the recovered geospatial pipeline calibrates, masks, pairs, and
aggregates genuine Planetary Computer scenes. Audit background:
`docs/RASTER_PROCESSING.md`. Constants were checked against the
provider's STAC `raster:bands` metadata (the official USGS/ESA pages
were unreachable from the dev box; see PHASE2_2_ACCEPTANCE.md).

## Calibration — never double-scale

- Landsat Collection 2 Level-2 ST (`lwir11`/ST_B10):
  `K = DN * 0.00341802 + 149.0`, then `°C = K - 273.15`. DN 0 (fill)
  is invalid. Valid LST range enforced at **-30..80 °C** (processing,
  response schema, and ml-ai all enforce it).
- Landsat SR (`red`/`nir08`/`swir16`): `DN * 0.0000275 - 0.2`, clipped
  to [0, 1] after calibration.
- Sentinel-2 L2A SR (`B04`/`B08`/`B11`): `DN * 0.0001`, **plus the
  -0.1 BOA offset when `s2:processing_baseline >= 4.00`**, applied
  only when the STAC `raster:bands` carry no explicit `offset`
  (Planetary Computer S2 items carry no `raster:bands`, so the offset
  cannot double-apply there). The baseline value found on the scene
  is preserved in provenance (`s2_processing_baseline`).
- Rule: when STAC `raster:bands` provide scale/offset, those win;
  coded defaults are only fallbacks. Scale/offset are never applied
  twice.

## Masks (invalid pixels are excluded, never zero-filled)

- **Landsat QA_PIXEL**: bits 0-5 invalid (fill, dilated cloud,
  cirrus, cloud, cloud shadow, **snow**). Bit 7 (water) stays valid.
- **Landsat QA_RADSAT**: bit 0 (saturated detector) invalid. The
  clear value 0 is legitimate data, so this mask uses finiteness of
  the aligned values, not the band's nodata mask (a nodata of 0 must
  not erase clear pixels; QA_PIXEL fill still masks true fill).
  `st_qa` is not distributed by Planetary Computer `landsat-c2-l2`,
  so ST_QA uncertainty masking is unavailable and not claimed.
- **Sentinel-2 SCL**: classes 0 (no data), 1 (saturated/defective),
  3 (cloud shadows), 8 (medium-probability cloud), 9 (high-
  probability cloud), 10 (thin cirrus), **11 (snow)** are invalid.
- NDVI/NDBI are computed only on pixels valid in all contributing
  bands; zero/near-zero denominators are masked, not forced.
- Masked fractions are reported (`quality_counts`, QA fractions in
  the validation manifest), never silently averaged away.

## Temporal pairing

Acquisition is now sequential: Landsat is selected first (lowest
cloud in the lookback window), then Sentinel-2 is searched within
**±`stac_temporal_match_days` (default 7 days)** of the Landsat
scene, intersected with the requested window. An empty intersection
skips the supplement instead of searching an inverted window. If no
Sentinel-2 scene qualifies, optical indices come from Landsat alone
and the result is flagged (below) rather than silently paired with a
scene from a different date (the Phase 2.1 smoke paired scenes
8 days apart; this policy prevents that).

## Science status (`science_quality_status`, per dataset and zone)

- `ok` — Sentinel-2 supplement acquired and processed.
- `landsat_optical_only` — no supplement in the temporal window;
  optical indices are Landsat-derived.
- `degraded_optical_fallback` — supplement processing failed and
  Landsat optical was used instead; the failure reason is recorded
  in `warnings`.

`data_quality` stays `observed_l2` for genuine scenes; demo data
remains `is_synthetic=true` with no `scientific_metadata`.

## Alignment and analytic resolution

The optical scene defines the processing grid (Sentinel-2 10 m when
the supplement is used, otherwise Landsat 30 m). SWIR (20 m) and
thermal are aligned to it (bilinear; categorical QA nearest;
downscaling reads use area-average resampling). Metadata records
both `processing_resolution_m` (grid) and
`thermal_native_resolution_m` (100 m): Landsat ST_B10 is a genuine
100 m thermal measurement distributed on a finer grid — results
must never be presented as 10 m thermal detail.

## Zones

- A zone needs at least **`min_zone_valid_coverage_pct` (default
  10%)** of its pixels valid in both thermal and optical masks.
  Below-threshold zones are **excluded and counted**
  (`zones_excluded`), never zero-filled or silently dropped; if
  every zone fails, the request errors.
- Per-zone stats now shipped (additive, optional in the schema):
  `valid_pixel_pct`, `lst_median_c`, `lst_std_c`, `lst_min_c`,
  `lst_max_c`, `lst_p10_c`, `lst_p90_c`, and pixel counts
  (`valid_pixel_count`, `thermal_valid_count`,
  `optical_valid_count`, `zone_pixel_count`), plus per-zone
  `optical_acquisition_date`, `temporal_diff_days`,
  `science_quality_status`. Demo zones omit these keys.

## Provenance (`metadata.scientific_metadata`, live only)

Scene ids/dates/cloud cover for both sensors, temporal difference,
science status, warnings, `quality_counts`, processing/thermal
native resolutions, zones requested/returned/excluded, S2 baseline,
and the two policy settings. Signed URLs are never stored.

## NDVI/NDBI are proxies, not land-cover truth

Vegetation/built-up percentages are threshold fractions of valid
pixels (NDVI/NDBI screening indices). They support screening-level
comparison between zones/dates; they are not a land-cover
classification, and water/shadow/snow handling follows the masks
above. Satellite LST is land-surface temperature, not air
temperature — the API disclaimer stays on every response.
