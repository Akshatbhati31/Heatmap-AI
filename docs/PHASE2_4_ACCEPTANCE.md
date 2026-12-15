# Phase 2.4 acceptance: historical acquisition (2026-12-15)

Branch `phase2.4/historical-acquisition` from Phase 2.3 `403c8ec`.
Reproducible genuine historical archive built; frontend unchanged
(`git diff 403c8ec -- frontend` empty).

## Genuine evidence (actual runs)

- Discovery: 316 candidates (2022-2026, cloud<=40 preliminary screen),
  16 selected, 300 rejected with reasons. Selected by year
  {2022:4, 2023:3, 2024:3, 2025:3, 2026:3}, round-robin heat-season
  (Apr-Jun) preference, deduped by date. Catalogue:
  `historical-catalogue-20261215T141942Z.json`, selection:
  `historical-selected-20261215T141942Z.json`.
- Stage A smoke (`--limit 2`): 2/2 completed in 27.7 s
  (`LC09_L2SP_147040_20220403_02_T1`, `LC08_L2SP_146040_20220404_02_T1`),
  manifest `historical-acquisition-20261215T142029Z.json`.
- Resume proof: full re-run skipped both completed scenes
  (`skipped-completed`), acquired remaining 14 in 188.6 s.
  Final manifest `historical-acquisition-20261215T142348Z.json`.
- Archive: 16/16 distinct dates, 0 rejected, 0 failed,
  127,161,291 bytes (~127 MB, ~8 MB/scene) under
  `geospatial/data/historical/` (gitignored, local only).
- Sentinel-2 pairing: 16/16 Landsat scenes paired within +/-7 d
  (metadata only, signed diffs in sidecars/report).
- Independent verification (`verify_historical_archive.py`): reopened
  all GeoTIFFs — checksums, EPSG:32643 CRS, dims, physical LST range,
  mask-count agreement all pass; report
  `historical-verification-20261215T142410Z.json`; per-scene LST
  previews in `data/previews/historical/` (gitignored).

## Tests (actual runs)

- geospatial: 69 passed (53 existing + 16 new offline historical tests)
- ml-ai: 16 passed; frontend: 15 passed

## Limitations

- Clear-sky selection bias: preliminary cloud screen + 50% valid-pixel
  quality gate favour clear scenes; document this in any downstream use.
- Reproduction is by recorded permanent scene IDs in the committed
  selection file, not by re-running lowest-cloud search.
- Archive is local-only (gitignored, ~127 MB). If the machine is lost,
  re-acquire from the selection manifest IDs.
- ST native resolution is 100 m regardless of processing grid; no
  `st_qa` asset exists on Planetary Computer.
- Official USGS/ESA pages were unreachable from this machine in earlier
  phases; constants were verified against PC STAC `raster:bands`.
- Tools actually used: router subagent brief, local reads/edits, direct
  Python (httpx/rasterio) against Planetary Computer. serena, context7,
  crawl4ai, graphify and gh_grep were not used.
