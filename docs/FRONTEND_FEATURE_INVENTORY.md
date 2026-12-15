# Frontend feature inventory

Captured before the Thermal Atlas redesign, from the original Heatmap-AI repository.
Use this as the regression checklist: every item must still work after the redesign.

## Routes

| Route | Page | Purpose |
|---|---|---|
| `/` | LandingPage | Product narrative, demo launch, 3D hero |
| `/dashboard` | DashboardPage | Map-centred analysis workspace |
| `/analysis/:zoneId` | NeighborhoodPage | Zone dossier |
| `/planner` | PlannerPage | Cooling action planning workspace |
| `/methodology` | MethodologyPage | Scoring, metrics, sources, limits |
| `*` | NotFoundPage | Signal-lost 404 |

`App.jsx`: BrowserRouter > AnalysisProvider > Routes inside an AppShell layout
(sticky header, footer, outlet).

## Shared state and services

- `AnalysisProvider` (`hooks/useAnalysis.jsx`): one shared analysis across routes;
  `status` = idle | loading | ready | error; `error`; `city`;
  `analyze()` dedupes concurrent requests; `ensureAnalysis()`; `refresh()`;
  `clearError()`.
- `services/api.js`: axios client, `VITE_API_BASE_URL` or `http://localhost:8000`,
  60 s timeout; `POST /api/v1/analyze` with `{ city, data_mode }`; `GET /health`;
  `toApiErrorMessage` maps timeout, unreachable API, FastAPI `detail` (string or
  validation array), 502/504 geospatial hint and generic HTTP failures.
- No fake analysis on failure: errors surface as UI, never as invented results.

## Landing page (`/`)

- Hero: eyebrow, headline “Understand the heat. Engineer the cool.”, intro,
  primary CTA “Run demo analysis” (calls `useStartAnalysis`, spinner while
  pending), secondary CTA to methodology, inline API error banner, trust row,
  stat row (06 zones, 05 metrics, 03 services).
- HeroCity visual (CSS skyline; labelled “Synthetic visualisation / Not satellite
  data”) with illustrative chips.
- Intelligence-stack strip.
- Detect / Diagnose / Prescribe feature cards.
- Decision-questions list + illustrative zone signal card (labelled illustrative).
- Integration architecture cards for the three services with ports.
- Final CTA panel (demo analysis + planner).

## Dashboard (`/dashboard`)

- Auto-runs analysis when idle; loading, error (with retry) and refresh-failure
  states.
- Header: demo analysis chip, city/zone line, Refresh, Export JSON (full
  analysis), Cooling planner link.
- Provenance card (source, generated time, AI explanation status, analysis id,
  expandable limits/disclaimer, synthetic chip).
- Summary cards: zones analysed, critical hotspots, average LST, average
  vegetation, overall priority ring.
- Leaflet map (lazy): OSM tiles with dark filter, zone polygons from GeoJSON,
  selected-zone highlight, tooltips (LST, NDVI, built-up, priority), thermal
  glow circles, intervention markers with tooltips, Thermal toggle, Actions
  toggle, Fit-to-bounds, zoom control, attribution, legend, map tile failure
  tolerance.
- Zone ranking with All/Critical/High/Moderate filters, sorted list, selected
  state.
- Zone detail panel: priority ring, LST, metric grid, top drivers, AI insight
  badge (Gemini / Fallback / Deterministic), top actions, links to dossier and
  planner.
- AI city summary card with status badge and model/message.
- Charts (lazy): LST bar chart with priority colours and average line; NDVI vs
  LST scatter.
- Footer line: analysis id, scoring version, service pipeline.
- Shareable `?zone=<id>` selection synced with the URL (replace).

## Neighbourhood dossier (`/analysis/:zoneId`)

- Zone identity, synthetic/data-quality chips, priority ring and level.
- Three inset facts: surface temperature (explicitly “not air temperature”),
  built-up share, data quality.
- Metric grid (LST, NDVI, NDBI, vegetation, built-up).
- Heat drivers with severity and evidence chips (threshold-based, not SHAP).
- AI insight card with source distinction.
- Data lineage: source, acquisition date (null for synthetic), quality,
  disclaimer.
- Ranked interventions (rank 1 highlighted), planner entry, back to dashboard.
- Missing zone id handled gracefully.

## Cooling planner (`/planner`)

- Zone filter seeded from `?zone=`, priority filter, action-type filter.
- Recommendation cards across all zones with rank, evidence, reason,
  complexity “not estimated”.
- Shortlist toggle persisted in `localStorage` (`heatmap-ai:shortlist:v1`),
  clear action, counts.
- JSON export of the shortlist including analysis id, city, export time,
  source analysis time, data source, disclaimer and full action/zone context.
- Empty state with reset; footer with grounded / not estimated / next step.

## Methodology (`/methodology`)

- Service contract card (5173 → 8000 → 8001, API contract, local docs links).
- Pipeline steps, scoring weights, formula, priority bands, overall mean.
- “Not a trained ML model” honesty chip.
- Metric definitions, 8 intervention triggers, complexity-null warning.
- Gemini explanation, provenance card, limitations list, CTA.

## Cross-cutting behaviour

- Responsive navigation with mobile menu, route-change scroll reset.
- Reduced motion respected (CSS + Framer Motion + count-up).
- Focus-visible outlines, aria labels on map controls, `aria-pressed` toggles,
  `role="status"` loading state.
- Lazy code-split map and charts.
- Map attribution to OpenStreetMap; no bulk tile downloads.
- Honesty everywhere: synthetic demo data, LST ≠ air temperature, rule-based
  scoring, Gemini optional with deterministic fallback.

## Known gaps (baseline)

- No component or browser test suite (only `tests/utils.test.js`, 8 tests).
- `Panel` component references a `.panel` class that no longer exists in CSS.
- `.playwright-mcp` artifacts committed in the baseline commit.
