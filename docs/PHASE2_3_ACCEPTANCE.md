# Phase 2.3 acceptance: frontend live integration (2026-12-15)

Branch `phase2.3/live-integration` from Phase 2.2 `54cce63`. The existing
premium frontend now drives the validated chain
(geospatial Planetary Computer -> ml-ai -> browser) with explicit
demo/live modes. No frontend redesign, no ML, no bulk download.

## Genuine browser E2E (Playwright MCP, real servers)

Servers: geospatial `:8001` (cache-warm), ml-ai `:8000`
(`CORS_ORIGINS` process env incl. `:5175`), Vite `:5175`.
Flow executed in a real browser: Landing -> "Real satellite" -> Study
area `Delhi` -> "Run satellite analysis" -> `/dashboard` (Observed
satellite) -> NDVI layer switch -> zone dossier -> planner shortlist +
JSON export -> demo return -> mobile viewport.

Screenshots (docs/qa/):
- `phase23-live-desktop.png` (323759 B)
- `phase23-layer-ndvi.png` (324311 B)
- `phase23-dossier-desktop.png` (335941 B)
- `phase23-live-mobile.png` 390x844 (149971 B)

Planner export (`docs/qa/phase23-planner-export.json`) verified:
`data_mode=live`, `scientific_metadata.thermal_scene_id=
LC08_L2SP_147040_20261031_02_T1`, `science_quality_status=ok`, 2 actions.
Demo return verified ("Synthetic demo" label, 2616 ms). Final segment:
console errors `[]`, page errors `[]`.

Honest gaps: the first E2E script threw after completing steps (stray
line), so browser cached-live timing was not captured. Cold timing
evidence is the earlier aborted attempt (below); cached geo direct
Delhi live measured 0.2 s.

## Bugs found by E2E and fixed

1. ml-ai -> geospatial timeout: cold genuine Delhi processing exceeded
   the 40 s default (browser attempt aborted at 42.6 s with `504`).
   Default raised to 120 s (`GEOSPATIAL_TIMEOUT_SECONDS`); frontend
   already budgets 180 s for live. Exact cold duration unknown — the
   geospatial service finished and cached server-side.
2. HeatMap white-screen crash: `ReferenceError: isSynthetic is not
   defined`. Root cause: HeatMap core definitions (layer state, bins,
   fill function, imports) had never landed; later edits referenced
   them. Fixed by adding the missing definitions; re-verified by the
   E2E above plus `npm test` + production build.

## Backend change (minimal, additive)

ml-ai passthrough so provenance reaches the browser (which only calls
`:8000`): `ZoneAnalysis` gained the 14 optional Phase 2.2 zone fields
(default `null`) and `AnalyzeResponse.scientific_metadata`
(`dict | None`, `null` in demo). Demo payloads otherwise unchanged.

## Tests (actual runs)

- geospatial: 53 passed (unchanged)
- ml-ai: 16 passed (14 existing + 2 passthrough)
- frontend: 15 passed (11 existing + 4 new live-mode helper tests)
- `npm run build`: success

## Scene reproducibility notes (todo8 folded in)

Different phases picked different scenes because selection is
lowest-cloud within a lookback window, forever moving with "now":
Phase 2.1 script 600 d lookback (May 2025 pair), Phase 2.2 validation
600 d (Jun 2026 pair), Phase 2.2 smoke / Phase 2.3 E2E 90 d (Oct 2026
pair, temporal diff 5.997 d, baseline 05.13). Exact-scene pinning is a
Phase 2.4 decision (see `docs/PHASE2_4_HANDOFF.md`). QA counts are
valid-pixel counts after masking; per-sensor dates are independent
acquisitions; the S2 baseline offset applies only when no explicit
STAC offset exists (no double-scale); Landsat thermal analytic
resolution is native 100 m regardless of the processing grid
(10 m Hauz Khas S2 reference grid, 55.05 m Delhi in E2E).

## Limitations

- Previews from Phase 2.2 are gitignored; regenerate with
  `geospatial/scripts/validate_raster_processing.py`.
- No `st_qa` asset exists in Planetary Computer's landsat-c2-l2;
  QA_RADSAT saturation masking is used instead.
- Official USGS/ESA pages were unreachable from this machine; constants
  were verified against Planetary Computer STAC `raster:bands`.
- Windows/Python 3.14 uvicorn needs the committed SelectorEventLoop
  runner (`scripts/run_server.py`) for local serving.
- Tools actually used: router subagent brief, local reads/edits,
  Playwright MCP E2E, genuine Planetary Computer smoke. context7,
  serena, graphify and gh_grep were not used.
