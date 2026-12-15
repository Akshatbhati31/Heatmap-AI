# HEATMAP AI — Project Architecture

**Status:** initial demo milestone, implemented and runnable
**Contract version:** 1.0.0
**See also:** [`../API_CONTRACT.md`](../API_CONTRACT.md)

---

## 1. Purpose and scope

HEATMAP AI is a **screening prototype** for urban heat. It converts a small set of
environmental measurements into an explainable heat-priority score and a ranked set
of candidate cooling actions.

It is deliberately **not**:

- a source of live satellite observations (the demo data is synthetic);
- an air-temperature or human heat-exposure model (it uses land-surface
  temperature);
- a trained machine-learning model (scoring is rule-based);
- a costed, engineered or community-validated intervention plan.

Those boundaries are enforced in code, in the API response fields, and in the UI
copy.

---

## 2. Service boundaries

```text
┌──────────────────────────┐        ┌──────────────────────────┐        ┌──────────────────────────┐
│ Frontend                 │  HTTP  │ ML & AI                  │  HTTP  │ Geospatial               │
│ React + Vite             │ ─────▶ │ FastAPI                  │ ─────▶ │ FastAPI                  │
│ :5173                    │        │ :8000                    │        │ :8001                    │
│                          │        │                          │        │                          │
│ - routes & visualisation │        │ - public analysis API    │        │ - demo/synthetic GeoJSON │
│ - shared analysis state  │        │ - validation + scoring   │        │ - LST/NDVI/NDBI metrics  │
│ - shortlist persistence  │        │ - drivers + actions      │        │ - provenance metadata    │
│                          │        │ - optional Gemini        │        │ - future live provider   │
└──────────────────────────┘        └──────────────────────────┘        └──────────────────────────┘
             │                                   │
             └──── browser CORS ─────────────────┘
                    only :8000 is public
```

Rules:

1. The browser calls only the ML & AI service.
2. The ML & AI service is the only caller of the geospatial service.
3. The geospatial service is a leaf: no application-service dependencies.
4. Gemini is called server-side by ML & AI only, never by the browser.
5. Every module can be started, tested and deployed independently.

---

## 3. Request lifecycle

```text
User clicks “Run demo analysis”
        │
        ▼
Frontend AnalysisProvider
  POST /api/v1/analyze  { city: "Demo City", data_mode: "demo" }
        │
        ▼
ML & AI route
  ├─ validates request with Pydantic
  ├─ POST /internal/v1/geospatial/analyze
  │       │
  │       ▼
  │   Geospatial service
  │     ├─ selects provider (demo)
  │     ├─ loads synthetic zone specs
  │     ├─ generates beveled polygons in a grid near Delhi
  │     ├─ assigns illustrative LST/NDVI/NDBI/cover values
  │     └─ returns GeoJSON FeatureCollection + metadata
  │
  ├─ validates GeoJSON and feature properties
  ├─ computes weighted priority score per zone
  ├─ derives threshold drivers and ranked actions
  ├─ optionally calls Gemini for narrative text
  │     └─ on any failure: deterministic fallback text
  ├─ assembles summary + scoring_config + provenance
  └─ returns AnalyzeResponse
        │
        ▼
Frontend renders summary, map, ranking, dossier, charts, planner
```

Failure handling:

| Failure | Behaviour |
| --- | --- |
| Geospatial unreachable | ML returns `502` with an actionable detail; frontend shows retry UI |
| Geospatial timeout | ML returns `504`; frontend shows retry UI |
| Invalid geospatial payload | ML returns `502`; no partial score is fabricated |
| Gemini missing | `ai.status = "not_configured"`, deterministic text |
| Gemini timeout/invalid JSON | `ai.status = "fallback"`, deterministic text |
| Browser cannot reach ML | Frontend shows connection guidance and never fakes an analysis |

---

## 4. Module details

### 4.1 Geospatial (`geospatial/`, port 8001)

**Ownership:** Developer 2 (see module README).

```text
app/
├─ main.py                 # FastAPI app, CORS, router mounting
├─ core/config.py          # Environment settings
├─ routes/
│  ├─ health.py            # GET /health
│  └─ geospatial.py        # POST /internal/v1/geospatial/analyze
├─ schemas/geospatial.py   # Request/response Pydantic models
├─ services/
│  ├─ satellite.py         # Provider interface, demo provider, live placeholder
│  ├─ zoning.py            # Demo config load, beveled polygon generation
│  ├─ temperature.py       # LST classification + conversion helper
│  ├─ ndvi.py              # NDVI classification + helper
│  ├─ ndbi.py              # NDBI classification + helper
│  └─ geojson.py           # FeatureCollection assembly, bbox
└─ data/demo_zones.json    # Six synthetic zone specs + test-area config
```

Key decisions:

- The demo provider returns **six** zones in a configurable grid centred near
  Delhi, purely for map context. The zones are not real neighbourhoods.
- Every feature carries `data_source`, `acquisition_date: null`,
  `data_quality: "synthetic_demo"` and `is_synthetic: true`.
- `data_mode: "live"` returns `501` rather than fabricating observations.
- The provider interface is the seam for real satellite work: real
  implementations must return actual acquisition dates, sensor names, cloud
  masking and quality flags.

### 4.2 ML & AI (`ml-ai/`, port 8000)

**Ownership:** Developer 3 (see module README).

```text
app/
├─ main.py                     # FastAPI app, CORS, routers
├─ core/config.py              # Env settings incl. Gemini
├─ routes/
│  ├─ health.py                # GET /health
│  └─ analyze.py               # POST /api/v1/analyze + upstream error mapping
├─ schemas/analysis.py         # Public request/response models
├─ services/
│  ├─ geospatial_client.py     # HTTP client for :8001
│  ├─ analysis.py              # GeoJSON validation, response assembly
│  ├─ scoring.py               # Weights, priority bands, drivers, actions
│  ├─ narrative.py             # Deterministic explanations
│  └─ gemini.py                # Optional enrichment + fallback policy
└─ prompts/zone_insight.py     # Grounded Gemini prompt
```

Scoring (contract v1.0.0):

| Signal | Weight | Direction |
| --- | --- | --- |
| `land_surface_temp_c` | 35% | higher is hotter |
| `ndvi` | 20% | lower is hotter (deficit) |
| `ndbi` | 15% | higher is hotter |
| `vegetation_pct` | 15% | lower is hotter (deficit) |
| `built_up_pct` | 15% | higher is hotter |

Bands: critical ≥ 75, high ≥ 60, moderate ≥ 40, low < 40.

The complete configuration is returned in `scoring_config` on every response so a
reviewer can reproduce each score.

Action ranking is rule-based: trigger thresholds select a subset of the eight
supported action types, and a suitability score derived from the same metrics
orders them. Complexity, cost and cooling reduction remain `null`/not estimated.

### 4.3 Frontend (`frontend/`, port 5173)

**Ownership:** Developer 1 (see module README).

```text
src/
├─ App.jsx                     # Router + provider
├─ main.jsx                    # React entry, Leaflet CSS
├─ index.css                   # Design system, hero/map styles
├─ animations/variants.js
├─ assets/brand-mark.svg
├─ components/
│  ├─ analysis/MetricGrid.jsx
│  ├─ common/                  # Brand, AmbientBackground, Reveal, AnimatedValue
│  ├─ dashboard/               # SummaryCards, DataProvenance, HeatMap, Charts,
│  │                           # ZoneRanking, ZoneDetailPanel
│  ├─ landing/                 # HeroCity, ParticleField
│  ├─ layout/AppShell.jsx
│  ├─ planner/RecommendationCard.jsx
│  └─ ui/                      # GlassCard, PriorityBadge, MetricCard,
│                              # LoadingState, ErrorState, EmptyState
├─ data/methodology.js
├─ hooks/                      # useAnalysis, useStartAnalysis, useShortlist,
│                              # useCountUp
├─ pages/                      # Landing, Dashboard, Neighborhood, Planner,
│                              # Methodology, NotFound
├─ services/api.js
└─ utils/                      # cn, format, geo, priority
```

Key decisions:

- **One shared analysis** in `AnalysisProvider`; navigating between screens does
  not re-run the pipeline.
- **No offline fake analysis.** A backend failure produces an explicit error state
  with retry and startup instructions.
- **Code splitting** for Leaflet (`HeatMap`) and Recharts (`DashboardCharts`), so
  the landing page does not download map/chart libraries.
- **Shareable selection** via `?zone=<id>` on dashboard and planner.
- **Planner shortlist** in `localStorage`, exported as a JSON evidence package that
  retains the analysis ID, provenance and disclaimer.
- **Reduced motion** support through `useReducedMotion` and CSS media queries.
- **Honesty labels** repeated in provenance, map, zone dossier, planner and footer;
  LST is never called air temperature.

---

## 5. Contract and compatibility

`API_CONTRACT.md` is authoritative. Compatibility rules:

1. Update the contract before changing payloads.
2. Pydantic schemas and tests change with the owning service.
3. Additive fields are backward-compatible; renames/removals are not.
4. Frontend adapters change only after the backend contract is deployed.
5. Enums must be extended defensively in the UI (unknown priorities/actions must
   degrade gracefully rather than crash).

Versioned surfaces:

- `metadata.schema_version` in geospatial responses (`"1.0"`).
- `scoring_config.version` in ML responses (`"1.0.0"`).

---

## 6. Data honesty and provenance

Provenance travels with the data rather than being reconstructed in the UI:

```text
demo_zones.json
  → GeoJSON feature properties (data_source, data_quality, is_synthetic,
    acquisition_date)
  → ML zone fields (same values, preserved)
  → UI provenance strip, zone dossier, map badge, footer
```

The synthetic label cannot be lost silently. If a real provider is added, it must
set `is_synthetic: false`, a real `data_source`, a real acquisition date and a
quality label, and the UI will display those values without pretending they are
demo data.

---

## 7. Configuration

| Service | Source | Important values |
| --- | --- | --- |
| Frontend | `frontend/.env` | `VITE_API_BASE_URL` |
| ML & AI | `ml-ai/.env` | `GEOSPATIAL_API_URL`, `GEMINI_*`, `CORS_ORIGINS` |
| Geospatial | `geospatial/.env` | `DATA_MODE`, demo file/centre overrides |
| Compose | root `.env` (optional) | host ports, Gemini key/model |

Defaults are designed so `copy .env.example .env` in each module works without
edits.

---

## 8. Testing strategy

Current:

- `geospatial/tests/test_geospatial_api.py` — health, GeoJSON shape, synthetic
  labelling, invalid requests, live-mode refusal, deterministic zone count.
- `ml-ai/tests/test_scoring.py` — weight maths, clamping, priority bands, driver and
  action logic.
- `ml-ai/tests/test_api.py` — end-to-end analysis with mocked geospatial upstream,
  Gemini fallback paths, upstream error mapping.
- `frontend/tests/utils.test.js` — formatter fallbacks, priority metadata, GeoJSON
  conversion, scoring-weight totals, threshold bands, disclaimer copy. Run with
  `npm test` (Node `node:test`).

Recommended next:

- Contract tests running both real services together.
- Snapshot tests for the analysis payload.
- Frontend component tests (Vitest + Testing Library) for loading/error/empty
  states, provenance labels and planner persistence.
- Visual regression for the command-centre screens.
- A11y checks (axe) and keyboard navigation for map/ranking interactions.

---

## 9. Deployment shape

Local development uses three processes. Docker Compose reproduces the same
topology:

- `frontend` (Node/Vite dev server) → published `5173`
- `ml-ai` (uvicorn) → published `8000`
- `geospatial` (uvicorn) → published `8001`
- internal network name `geospatial` resolved by ML via `GEOSPATIAL_API_URL`
- health checks gate startup order

The frontend container intentionally runs the Vite dev server for this milestone.
A production deployment should build static assets and serve them behind a reverse
proxy, with the ML API on a protected origin and Gemini restricted to server-side
egress.

---

## 10. Extension roadmap

| Priority | Work | Owner |
| --- | --- | --- |
| 1 | Real satellite provider with acquisition dates, cloud masking, quality flags | Geospatial |
| 2 | AOI import (GeoJSON/GeoPackage) and real neighbourhood boundaries | Geospatial |
| 3 | Population/vulnerability layers for heat **risk**, not just heat signal | Geospatial + ML |
| 4 | Intervention feasibility data (land cover, roof inventory, water, budgets) | ML |
| 5 | Labelled dataset + evaluated model, keeping rule-based fallback | ML |
| 6 | Persistence, auth, rate limits, audit trail | Platform |
| 7 | Component/browser E2E tests and automated accessibility checks | Frontend |

Each extension must preserve the contract, keep synthetic/live provenance explicit,
and avoid claiming outcomes the data cannot support.
