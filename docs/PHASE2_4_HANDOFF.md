# Phase 2.4 handoff

Phase 2.3 wired the validated backend to the existing frontend with
explicit demo/live modes, real provenance, map layers and planner export
(see `docs/PHASE2_3_ACCEPTANCE.md`). Demo remains the default and is
byte-stable apart from additive `null` scientific metadata.

## Phase 2.4 candidate scope: bulk historical download

- Bounded, reproducible scene-set downloads (explicit scene ids/dates,
  not moving lookback windows) with the Phase 2.2 validation script
  patterns (`geospatial/scripts/validate_raster_processing.py`).
- Exact-scene pinning decision: the live chain currently selects the
  lowest-cloud scene in the lookback window (90 d default geospatial,
  600 d only in validation scripts). Pinning requires an explicit
  scene/date selection API — decide before any dataset build.
- Reproducibility notes to preserve: QA counts are valid-pixel counts
  after masking; per-sensor acquisition dates are independent;
  S2 baseline offset applies only with no explicit STAC offset;
  Landsat thermal analytic resolution is native 100 m on any finer
  processing grid.

## Deferred beyond 2.4

- ML training (dataset build, XGBoost, evaluation): Phase 3+. Current
  scoring is rule-based only; no trained model is claimed anywhere.
- Weather/time-series layers: later phases per roadmap.

## Operational decisions already made (keep unless revisited)

- ml-ai -> geospatial timeout default 120 s (`GEOSPATIAL_TIMEOUT_SECONDS`);
  cold genuine Delhi processing exceeded the old 40 s (E2E evidence).
- Frontend timeouts: demo 60 s, live 180 s, with abort/cancel support.
- CORS defaults allow `:5173`; other Vite ports need process env
  `CORS_ORIGINS` (E2E used `:5175`; `scripts/start-dev.ps1` documents it).
- Windows local serving uses `scripts/run_server.py`
  (SelectorEventLoop + uvicorn `loop='none'`).
