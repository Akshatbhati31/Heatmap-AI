# PROGRESS

Living log for the THERMAL ATLAS frontend redesign. Read this first when resuming.

## Repository

- Root: `E:\Heatmap-AI-main\Heatmap-AI-main`
- Branch: `redesign/thermal-atlas` (baseline commit `e8057c3`)
- Stack: React 18, Vite 8, Tailwind 3, React Router 7, Framer Motion 11, Leaflet / React Leaflet, Recharts, Lucide, Axios
- Services: frontend `:5173`, ML & AI API `:8000`, geospatial `:8001` (the browser only calls `:8000`)

## Verification commands

```powershell
cd frontend
npm test          # node --test tests/utils.test.js
npm run build     # vite build
npm run dev       # dev server
```

Local browser QA note: another Vite app (CivicOS) owns `127.0.0.1:5173`, so Playwright
must use `http://[::1]:5173/` for this project, or this dev server can be restarted on
another port. Never kill the other project's server.

## Status

### Done

- [x] Repository audit, feature inventory (`docs/FRONTEND_FEATURE_INVENTORY.md`), git baseline, baseline build and tests (8/8).
- [x] THERMAL ATLAS design system: tokens, typography, elevation, glass rules (`docs/DESIGN_SYSTEM.md`, commit `208b424`).
- [x] Dependencies `three` and `lenis` added (lazy usage only).
- [x] Shared layer: floating glass navigation, footer, brand, reveal (MagicUI blur-fade adapted), segmented control (Cult UI halo-segmented adapted), magnetic hover, accessible drawer.
- [x] Landing page rebuilt around the isometric Three.js city hero with four scroll-driven stages (surface → thermal → signals → cooling), lazy-loaded Three.js chunk, static SVG fallback.
- [x] App shell verified in browser: no console errors, no horizontal overflow, stage changes on scroll, mobile layout at 390 px.
- [x] Dashboard workspace, neighborhood dossier, cooling planner, methodology and not-found pages built (chunks verified in the 2026-12-15 production build).
- [x] Liquid Glass refinement (2026-12-15): diagnosis, dev-only lab (`/glass-lab`, DEV only), optical material port, reduced-transparency fallback + `html[data-glass]` override, screenshots and report in `docs/FRONTEND_QA.md`; provenance in `docs/COMPONENT_PROVENANCE.md`, licences in `frontend/THIRD_PARTY_NOTICES.md`. Tests 11/11, production build green.
- [x] Frontend redesign merged to GitHub via PR #2 (`ba7e9cf` on `main`); teammate geospatial commit `0453d7e` ancestry preserved.
- [x] Phase 2.0 geospatial recovery (`recovery/geospatial-phase2`, 2026-12-15): root cause was the `-X ours` unrelated-history merge at `42384ed` reverting teammate (`d30ab04`) file contents for files present in both trees. Restored the 19 differing backend files (13 geospatial + 6 ml-ai) from `d30ab04`; frontend untouched vs `ba7e9cf`. Tests: geospatial 31 passed, ml-ai 14 passed, frontend 11/11. Cross-service smoke: demo works end-to-end, live returns explicit 501 with no synthetic fallback. See `docs/GEOSPATIAL_RECOVERY.md`, `docs/PHASE2_0_ACCEPTANCE.md`, `docs/PHASE2_1_HANDOFF.md`. Real satellite acquisition NOT yet verified.
- [x] Phase 2.1 genuine satellite acquisition (`phase2.1/live-acquisition`, 2026-12-15): public Planetary Computer STAC verified (collections 200); script `geospatial/scripts/verify_live_acquisition.py` read real COG windows for Landsat `LC08_L2SP_147040_20250521_02_T1` (2025-05-21, ST_B10 L2) and Sentinel-2 `S2B_MSIL2A_20250523T052649_R105_T43RGM_20250523T073847` (2025-05-23, +2.0d), all bands 100% valid in the Delhi Hauz Khas study area; manifest committed at `geospatial/data/manifests/phase21-20261215T124801Z.json` (hrefs redacted, no SAS in git). Live smoke through both HTTP services: geospatial live 200 (4 zones, `is_synthetic=false`, `observed_l2`, Jun 2026 pair under process-only 600d lookback) and ml-ai propagation 200 with genuine dates, no synthetic fallback. Tests: geospatial 37 passed (31 baseline + 6 new), ml-ai 14, frontend 11. See `docs/PHASE2_1_ACCEPTANCE.md` and `docs/PHASE2_2_HANDOFF.md`. Preliminary checks only; full science validation is Phase 2.2.

### In progress

- [ ] Final browser QA sweep (desktop 1440/1280/1024, mobile 390/375), accessibility pass, formal performance measurements.

### Next

- [ ] Phase 2.2: scientific raster validation (calibration, QA masking, alignment/resampling, index recomputation; see `docs/PHASE2_2_HANDOFF.md`).
- [ ] Phase 2.3: frontend live-data integration (deferred; frontend still demo-only by design).
- [ ] README refresh.
- [ ] Targeted antislop review and final fixes.

## Constraints that must not be relaxed

- Preserve the API contract (`API_CONTRACT.md`) and every existing feature in the inventory.
- Never fabricate satellite data, temperatures, ML results, costs or cooling percentages.
- Keep the synthetic demo-data disclosure and "land-surface temperature is not air temperature".
- Real Leaflet map stays interactive; no static screenshot substitutes.
- Empty / loading / error / offline states must stay honest.
- Keep `prefers-reduced-motion` support everywhere.

## Known gaps

- No component or browser test suite in the repo yet (only the 8 utility tests).
- `.playwright-mcp/` artifacts were committed in the baseline; now ignored and untracked.
