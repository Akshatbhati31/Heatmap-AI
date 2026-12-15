# Phase 2.5 handoff: weather integration

Phase 2.4 delivered a reproducible genuine archive
(`geospatial/data/historical/`, gitignored) with committed manifests
under `geospatial/data/manifests/historical-*.json`. See
`docs/HISTORICAL_DATA_SCHEMA.md` for sidecar/GeoTIFF semantics.

## Join keys for weather (Phase 2.5)

- Landsat `scene_id` + acquisition datetime per observation (sidecar).
- Sentinel-2 pairing: exact scene id, its datetime, processing
  baseline, and **signed** temporal difference (S2 minus Landsat, days).
  Positive diffs are post-observation optical data — never treat them as
  available at the Landsat prediction time.
- Study area id `delhi-core-v1`, EPSG:32643 projected bbox and 100 m
  snapped grid origin are recorded in every manifest.

## Cautions for 2.5/2.6

- Quality counts are valid-pixel counts after QA masking; scenes below
  the 50% thermal-valid gate are `rejected` sidecars, not observations.
- Selection has clear-sky bias (cloud<=40 preliminary screen + quality
  gate). Do not present coverage as random sampling.
- Thermal analytic resolution is native 100 m; finer processing grids
  do not add thermal detail.
- Reproduce the archive from committed selection-file scene IDs, not by
  re-searching lowest-cloud scenes.
