# Historical archive schema (Phase 2.4)

## Per-observation files

`geospatial/data/historical/<scene_id>/<scene_id>.tif` — compressed
GeoTIFF, EPSG:32643, DEFLATE:

| Band | Type | Meaning |
|---|---|---|
| 1 | float32 | Land-surface temperature, degC (nodata -9999) |
| 2 | float32 | NDVI (nodata -9999) |
| 3 | float32 | NDBI (nodata -9999) |
| 4 | uint8 | thermal_valid_mask (1 = scientifically valid) |
| 5 | uint8 | optical_valid_mask (1 = valid) |

`observation.json` sidecar (written last, completion marker): schema
version, dataset/study-area ids, status (`completed` | `rejected` |
`failed` | `failed_permanent`), scene id, file name, SHA-256, bytes,
duration, Landsat acquisition datetime/cloud/platform/collection,
per-band calibration (`asset_key`, scale, offset, nodata, resolution),
science status + warnings, `quality_counts`, spatial block (CRS,
transform, dims, processing resolution, thermal native resolution),
and the optional Sentinel-2 pairing block.

## Semantics

- Calibration is applied once from STAC `raster:bands` via the validated
  Phase 2.2 processing (ST: DN*0.00341802+149 K -> degC; SR:
  DN*0.0000275-0.2, clipped [0,1] after range check). No double scaling.
- QA counts are valid-pixel counts after masking (QA_PIXEL cloud/shadow/
  snow/fill bits, QA_RADSAT saturation bit 0; SCL where S2 is processed
  in the interactive chain). `0 excluded` differs from `0 usable`;
  scenes below `min_valid_coverage_pct` are `rejected` with reasons.
  Invalid pixels are never zero/mean/synthetic filled.
- Sentinel-2 pairing is metadata only: exact S2 scene id, its timestamp,
  processing baseline, and the **signed** temporal difference in days
  (S2 minus Landsat). A positive value means the optical scene is after
  the thermal observation and must not be treated as available at
  prediction time.
- Landsat thermal analytic resolution is native 100 m (ST_B10) on the
  processing grid (10 m when S2 is the reference in the interactive
  chain; this archive processes Landsat-only). Do not claim finer
  thermal detail. There is no `st_qa` asset in Planetary Computer's
  `landsat-c2-l2`.
- Manifests/historical-*.json carry counts, config, projected bbox/grid
  origin, per-scene results, checksums and resource measurements; signed
  URLs/tokens are redacted and never committed.
