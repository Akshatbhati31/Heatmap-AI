# Phase 2.3 handoff: frontend live-data integration (deferred)

Phase 2.2 made the geospatial science layer honest and observable.
Phase 2.3 is the first frontend-facing phase; nothing in 2.2 changed
the frontend (`git diff 407d791 -- frontend` empty).

## Current state

- The browser talks only to ml-ai (`:8000`); geospatial (`:8001`) is
  server-to-server. ml-ai already propagates `data_mode=live`,
  genuine `data_source`, `is_synthetic=false`, and
  `data_quality=observed_l2` (verified in the 2.2 smoke).
- The frontend is demo-only by design: `AnalysisProvider` hardcodes
  demo mode and `DataProvenance` labels assume synthetic data
  (noted in `docs/PHASE2_1_HANDOFF.md`). Those are the two seams
  2.3 touches.

## Newly available to surface (additive, optional)

Geospatial live responses now carry, per zone: `valid_pixel_pct`,
`lst_median_c`, `lst_std_c`, `lst_min_c`, `lst_max_c`, `lst_p10_c`,
`lst_p90_c`, pixel counts (`valid_pixel_count`,
`thermal_valid_count`, `optical_valid_count`, `zone_pixel_count`),
`optical_acquisition_date`, `temporal_diff_days`,
`science_quality_status`; and at collection level
`metadata.scientific_metadata` (scene ids/dates, temporal
difference, quality counts, resolutions, zones excluded, S2
baseline, warnings). ml-ai's schema ignores unknown zone keys, so
2.3 must decide what ml-ai passes through vs. what the frontend
shows — additive fields are safe either way. Demo responses omit
all of them; every new UI element must handle their absence.

## Suggested 2.3 scope

1. Replace the demo hardcode with an explicit data-mode choice
   (demo default; live opt-in), keeping demo behaviour byte-stable.
2. Honest provenance UI: live mode shows `observed_l2`, acquisition
   dates per sensor, temporal difference, and science status
   (`landsat_optical_only` / `degraded_optical_fallback` labelled,
   not hidden); demo keeps its synthetic disclosure.
3. Surface uncertainty where it matters: zone valid-pixel % and
   LST spread (std/p10-p90) in the dossier; excluded-zone count
   from metadata if present.
4. Preserve the disclaimer that satellite LST is not air
   temperature, and the 100 m native thermal resolution wherever a
   grid finer than 100 m is displayed (`processing_resolution_m`
   vs `thermal_native_resolution_m`).

## Out of scope for 2.3

Backend changes (2.4+ bulk acquisition), ML training, weather data.
No frontend change should be needed to keep consuming today's
ml-ai contract.

## Acceptance sketch

Demo default unchanged (existing 11 frontend tests green); live
toggle produces an ml-ai live response with genuine dates/status
rendered; no synthetic-as-genuine labelling anywhere; browser QA
per `docs/FRONTEND_QA.md` conventions.
