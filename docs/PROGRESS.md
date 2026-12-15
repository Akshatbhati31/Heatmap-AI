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

### In progress

- [ ] Dashboard workspace redesign (map-first layout, inspector drawer on mobile).

### Next

- [ ] Neighborhood analysis dossier.
- [ ] Cooling planner workspace.
- [ ] Methodology page.
- [ ] Not found page.
- [ ] Full browser QA (desktop 1440/1280/1024, mobile 390/375), accessibility pass, performance measurements.
- [ ] Docs: `COMPONENT_PROVENANCE.md`, `FRONTEND_QA.md`, README refresh.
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
