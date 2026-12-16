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
- [x] Phase 7.7 uncertainty-aware shadow heat-risk scoring (`feature/shadow-heat-risk-uncertainty` → PR #7, commit `c2ce4f2`, merge `6ccda7a`, 2026-12-16): added optional `lst_uncertainty_90_interval_c` propagation (`score_lower_90`, `score_upper_90`, `level_lower_90`, `level_upper_90`, `classification_stability`) for `model_estimated` LST while preserving point scores, backward compatibility, `observed_satellite` rejection, and `population_exposure` safeguards; 28 targeted and 89 complete ML tests passed. See `docs/PHASE_7_7_UNCERTAINTY_AWARE_HEAT_RISK.md`.
- [x] Phase 7.8 live shadow validation on Render (`heatmap-ai-ml-shadow`, commit `6ccda7a`, 2026-12-16): verified Render Free startup (`D_surface_era5_xgb`, `210.75 MB` RSS after init) and live authenticated `POST /api/v1/shadow/heat-risk` tests for `stable` (`52.22`, `45.29–59.15`), `threshold_sensitive` (`60.26`, `53.33–67.20`, `moderate` → `high`), and backward compatibility (`200`, `uncertainty_propagated: false`, `population_exposure: unavailable`) using illustrative inputs. See `docs/PHASE_7_8_LIVE_SHADOW_VALIDATION.md`.

### In progress

- [ ] Final browser QA sweep (desktop 1440/1280/1024, mobile 390/375), accessibility pass, formal performance measurements.

### Next

- [ ] Phase 2.1: verify real satellite acquisition with controlled city/date (see `docs/PHASE2_1_HANDOFF.md`).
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
