# Phase 2.2 handoff: scientific raster validation

Phase 2.1 proved genuine acquisition (see docs/PHASE2_1_ACCEPTANCE.md).
Phase 2.2 owns the science that 2.1 deliberately did not claim.

## Scope for 2.2

1. Calibration validation
   - Landsat L2 ST_B10: DN * 0.00341802 + 149.0 -> Kelvin, then -273.15
     -> Celsius. Validate against ST_QA ranges; never emit raw DN.
   - Landsat SR: DN * 0.0000275 - 0.2, clamp to [0,1] only where the
     product guide allows; record out-of-range fractions.
   - Sentinel-2 L2A SR: DN * 0.0001 (BOA reflectance, offset 0 in L2A).
   - Cross-check scale/offset from actual STAC `raster:bands` metadata
     per scene instead of trusting hardcoded defaults.
2. Quality masking
   - Landsat QA_PIXEL bits (fill, dilated cloud, cirrus, cloud, shadow,
     snow) and ST_QA scaling validity; saturation QA where present.
   - Sentinel-2 SCL classes (vegetation, bare soil, water, cloud
     shadows, medium/high cloud, snow) as invalid masks.
   - Report masked fraction per zone; no silent zero-filling.
3. Alignment and resampling
   - Reference grid decision: Landsat 30 m grid as analysis grid;
     aggregate Sentinel-2 10/20 m bands to it (mean/median) rather than
     nearest-neighbour upsampling of thermal.
   - Landsat ST band is 100 m native on a 30 m grid: thermal values
     must not be presented or processed as 30 m detail.
   - Verify CRS/transform agreement (all Phase 2.1 scenes EPSG:32643);
     assert window intersection alignment before any combine.
4. Index recomputation checks
   - Recompute NDVI (NIR-Red)/(NIR+Red) and NDBI (SWIR1-NIR)/(SWIR1+NIR)
     from both sensors; compare distributions and zone means.
   - Decide the provider's temporal pairing policy: independent
     lowest-cloud selection (current `acquire()`, smoke pair 8 days
     apart) vs enforced ±7d matching (verification script). Enforce or
     document before any dataset build.
5. Coverage and aggregation proxies
   - Vegetation/built-up/water fractions per zone from masked indices;
     check against the heuristic zone splitter in zoning.py.
   - Zone-mean LST uncertainty from valid-pixel count and within-zone
     standard deviation; surface the counts in API metadata.

## Known starting points

- Existing processing: `geospatial/app/services/processing.py`
  (`build_quality_mask`, `calibrate_surface_reflectance`,
  `_process_optical_scene`, `process_acquired_data`),
  `temperature.py`, `ndvi.py`, `ndbi.py`, `zoning.py`.
- Genuine reference scenes: Landsat
  `LC08_L2SP_147040_20250521_02_T1` + Sentinel-2
  `S2B_MSIL2A_20250523T052649_R105_T43RGM_20250523T073847`
  (manifest `phase21-20261215T124801Z.json`), plus the June 2026 smoke
  pair recorded in PHASE2_1_ACCEPTANCE.md.
- Window reads are cheap (161-4118 ms/band for the 4.4 km study area),
  so 2.2 validation can stay on small areas before any scaling.

## Out of scope for 2.2

Frontend live-data integration (Phase 2.3), bulk historical download
(2.4), weather (2.5), training dataset (2.6/2.7), XGBoost (Phase 3).
