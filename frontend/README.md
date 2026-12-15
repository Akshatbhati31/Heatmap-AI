# Frontend — HEATMAP AI Command Centre

React 18 + Vite 8 single-page application. It calls **only** the ML & AI API on
port 8000. Port **5173**.

## Setup

Requires **Node.js 22.12+** (Vite 8).

```powershell
cd frontend
npm install
copy .env.example .env
npm run dev
```

Open <http://localhost:5173>.

Production build:

```powershell
npm run build
npm run preview
```

Tests (Node's built-in test runner, no extra dependencies):

```powershell
npm test
```

The suite covers formatting fallbacks, priority metadata, GeoJSON conversion,
scoring-weight totals, threshold bands and the limitation copy.

## Environment

| Variable | Default | Purpose |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://localhost:8000` | ML & AI API base URL |

There is no offline fake-analysis fallback. If the ML service is unreachable the
UI shows an actionable error with retry and a local startup checklist.

## Dependencies

| Package | Version | Role |
| --- | --- | --- |
| `react`, `react-dom` | 18.3 | UI runtime |
| `react-router-dom` | 7.18 | Client-side routes |
| `vite`, `@vitejs/plugin-react` | 8.4 / 6.3 | Dev server and build |
| `tailwindcss`, `postcss`, `autoprefixer` | 3.4 | Design system |
| `framer-motion` | 11 | Page/section motion, reduced-motion aware |
| `leaflet`, `react-leaflet` | 1.9 / 4.2 | Thermal polygon map (lazy-loaded) |
| `recharts` | 2.15 | Zone charts (lazy-loaded) |
| `lucide-react` | 0.468 | Icon set |
| `axios` | 1.22 | API client |

## Routes

| Route | Page | Notes |
| --- | --- | --- |
| `/` | `LandingPage` | Hero city scene, platform story, service pipeline |
| `/dashboard` | `DashboardPage` | Summary, map, ranking, zone panel, charts |
| `/analysis/:zoneId` | `NeighborhoodPage` | Full zone dossier |
| `/planner` | `PlannerPage` | Filter, shortlist, export |
| `/methodology` | `MethodologyPage` | Definitions, weights, limits |
| `*` | `NotFoundPage` | Signal-lost page |

## Source layout

```text
src/
├─ animations/variants.js       # Shared motion variants
├─ assets/brand-mark.svg
├─ components/
│  ├─ analysis/MetricGrid.jsx   # Five-metric grid
│  ├─ common/                   # Brand, ambient background, reveal, animated value
│  ├─ dashboard/                # Summary, provenance, map, charts, ranking, detail
│  ├─ landing/                  # Hero city scene + particles
│  ├─ layout/AppShell.jsx       # Header, nav, footer, disclaimer
│  ├─ planner/RecommendationCard.jsx
│  └─ ui/                       # Glass card, badges, states
├─ data/methodology.js          # Copy mirrored from the scoring contract
├─ hooks/
│  ├─ useAnalysis.jsx           # Analysis context/provider
│  ├─ useStartAnalysis.js       # Trigger + navigate
│  ├─ useShortlist.js           # localStorage shortlist
│  └─ useCountUp.js
├─ pages/
├─ services/api.js              # Axios client and error mapping
└─ utils/                       # cn, format, geo, priority
```

## Behaviour

- One analysis is shared through `AnalysisProvider` across all screens.
- The dashboard and planner trigger `ensureAnalysis()` if the store is empty.
- `?zone=<id>` keeps the selected zone shareable on the dashboard and planner.
- The map and charts are `React.lazy` code-split; map controls support thermal and
  intervention layers plus fit-to-bounds.
- The planner shortlist is stored in `localStorage` and exported as JSON with the
  source analysis ID, provenance and disclaimer.
- `prefers-reduced-motion` disables or shortens animated transitions.

## Honesty in the UI

- Every data view labels the dataset as synthetic and not satellite-observed.
- LST is always labelled land-surface temperature, never air temperature.
- Recommendation cards show `implementation_complexity: null` as
  “not estimated”, never invented costs or cooling percentages.
- Gemini vs deterministic explanation source is shown on the dashboard and zone
  dossier.
- The footer and methodology page repeat the limitations.

## Styling

Dark navy/black command-centre surfaces, thermal orange/red hotspots, cyan data
accents, emerald intervention accents, glassmorphism panels, grid/noise ambient
background, and restrained animation. Fonts: Space Grotesk (display), Inter (body),
JetBrains Mono (data). Map tiles come from OpenStreetMap, filtered into a dark
basemap; if the tile network is unavailable, polygons and controls still render on
the dark map surface.

## Current gaps

- No component or browser test suite; utility/contract tests plus `npm run build`
  are the current verification gates.
- No authentication or backend persistence.
- No real-time updates; analyses are refreshed on demand.
- No internationalisation or light theme (intentionally dark-only).
