# Frontend live integration (Phase 2.3)

How the existing premium frontend talks to the validated backend chain:
browser -> ml-ai `:8000` only. The browser never calls geospatial `:8001`
directly; ml-ai calls it server-side.

## Modes (explicit, never silent fallback)

- Default is demo (`Demo City`, synthetic). Landing configure panel offers
  Segmented Demo / Real satellite plus a Study area input (Delhi default in
  live mode; `Hauz Khas, New Delhi` also works unmodified).
- `buildAnalyzeRequest` (`frontend/src/utils/liveAnalysis.js`) validates:
  unknown mode throws; live with empty/`Demo City` city throws; any city
  over 120 chars throws. Landing shows the message inline (`role=alert`).
- A failed live request surfaces the backend error (e.g. `504` geospatial
  timeout) and keeps any previous result labelled — it never falls back
  to demo data.
- Backend geocodes the place and bounds the study area
  (`max_aoi_span_deg=0.25` on the geospatial service).

## Analysis state

`useAnalysis` provides abortable requests (AbortController), a request
identity sequence with a stale-response guard (`isStaleIdentity`), per-mode
timeouts in `services/api.js` (demo 60 s, live 180 s; cancelled taxonomy
`Request cancelled.`), retain-previous-analysis on refresh error, and
sessionStorage retention (`heatmap-ai:last-analysis:v1`) restored on reload
with an explicit "Restored from previous session — refresh to update"
label. `useStartAnalysis(selection)` re-runs only when requested
mode/city differ from the current analysis.

## Map layers

HeatMap layer modes: Priority (default), LST, NDVI, NDBI, Vegetation,
Built-up. Non-priority layers use equal-interval bins derived from the
actual zone values (`layerBins`) with a flat 5-step palette and their own
legends (desktop + mobile). Polygons are zone aggregates choropleths —
captions state "zone aggregates, not raster pixels". Missing metric
values render grey, never zero-filled.

## Provenance and quality UI

`parseProvenance(analysis)` builds rows only from fields actually present
(per-sensor scene ids/dates, temporal difference, thermal native
resolution vs processing grid, S2 baseline, valid-pixel counts, zones
excluded/returned). Demo analyses have `scientific_metadata: null` and
show synthetic labels; live analyses show "Observed satellite" with
`data_quality=observed_l2`. Summary averages are labelled mean of zone
means (not area-weighted citywide means). Independent recomputation
deltas from Phase 2.2 validation are not accuracy claims and are not
shown as uncertainty in the UI.

## Planner

Shortlist storage is namespaced by analysis context
(`heatmap-ai:shortlist:v1:<plannerNamespaceKey>`), so demo and live zone
ids never leak into each other. JSON export carries `data_mode` and
`scientific_metadata`; the text footer states the observed source in live
mode and synthetic demo in demo mode.

## Startup

- `scripts/run_server.py <port>` — uvicorn with explicit
  `SelectorEventLoop` + `loop='none'` (Windows/Python 3.14 proactor
  WinError 10014 workaround; committed, no Temp paths).
- `scripts/start-dev.ps1 [-GeoPython][module] [-MlPython][module]
  [-FrontendPort 5175] [-Live] [-Stop]` — discovers service venvs or
  `GEO_PYTHON`/`ML_PYTHON` env vars, otherwise `python` on PATH with a
  warning. `-Live` sets `SATELLITE_PROVIDER=planetary_computer`,
  `STAC_TIMEOUT_SECONDS=30`. Logs under `%TEMP%\heatmap-ai\`.

See `docs/PHASE2_3_ACCEPTANCE.md` for the genuine browser E2E evidence.
