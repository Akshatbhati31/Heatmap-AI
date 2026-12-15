# HEATMAP AI

**Understand the heat. Engineer the cool.**

HEATMAP AI is an urban heat screening and cooling-action prototype built as three
independent services. It takes synthetic demo geospatial measurements, produces a
transparent heat-priority score and ranked cooling actions, and presents them in a
futuristic climate command centre.

> **Demo honesty**
>
> - The default dataset is **synthetic and illustrative**, not satellite-observed.
> - The zones do **not** describe real neighbourhoods.
> - Land-surface temperature (LST) is **not** air temperature and is not human heat
>   exposure.
> - Scoring is a **rule-based baseline**, not a trained Random Forest or other
>   supervised model.
> - Costs, guaranteed cooling outcomes, implementation complexity and land
>   availability are **not** estimated.
> - Gemini is optional. The analysis always works with deterministic explanations.

---

## Services

| Module | Directory | Port | Responsibility |
| --- | --- | --- | --- |
| Frontend | `frontend/` | `5173` | React/Vite command centre, maps, charts, planner |
| ML & AI | `ml-ai/` | `8000` | Public analysis API, scoring, drivers, actions, optional Gemini |
| Geospatial | `geospatial/` | `8001` | Synthetic demo GeoJSON provider and future live-data seam |

Call direction is strictly one-way:

```text
Browser (:5173) → ML & AI API (:8000) → Geospatial API (:8001)
```

The frontend never calls the geospatial service. The geospatial service never calls
upstream application services. There are no circular dependencies.

---

## Quick start (Windows PowerShell)

Prerequisites: **Node.js 22.12+** (Vite 8) and **Python 3.12**.

### 1. Geospatial service

```powershell
cd geospatial
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8001
```

### 2. ML & AI service

Open a second terminal:

```powershell
cd ml-ai
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend

Open a third terminal:

```powershell
cd frontend
npm install
copy .env.example .env
npm run dev
```

Open <http://localhost:5173>.

macOS/Linux equivalents: use `python3`, `source venv/bin/activate` and
`cp .env.example .env`.

### One-command Docker option

```bash
docker compose up --build
```

Then open <http://localhost:5173>. Docker Compose wires the internal
`GEOSPATIAL_API_URL` automatically.

---

## Environment variables

### Frontend — `frontend/.env`

| Variable | Default | Purpose |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://localhost:8000` | ML & AI public API base URL |

### ML & AI — `ml-ai/.env`

| Variable | Default | Purpose |
| --- | --- | --- |
| `HOST` | `0.0.0.0` | Bind host |
| `PORT` | `8000` | Service port |
| `GEOSPATIAL_API_URL` | `http://localhost:8001` | Internal geospatial base URL |
| `GEMINI_API_KEY` | empty | Optional server-side Gemini key |
| `GEMINI_MODEL` | empty | Gemini model; key **and** model are required |
| `GEOSPATIAL_TIMEOUT_SECONDS` | `15` | Upstream timeout |
| `GEMINI_TIMEOUT_SECONDS` | `25` | Gemini timeout |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Allowed browser origins |

### Geospatial — `geospatial/.env`

| Variable | Default | Purpose |
| --- | --- | --- |
| `HOST` | `0.0.0.0` | Bind host |
| `PORT` | `8001` | Service port |
| `DATA_MODE` | `demo` | `demo` only in this milestone |
| `DEMO_CITY` | `Demo City` | Demo label |
| `DEMO_DATA_FILE` | `app/data/demo_zones.json` | Synthetic dataset path |
| `DEMO_CENTER_LAT` | unset | Optional demo-grid latitude override |
| `DEMO_CENTER_LON` | unset | Optional demo-grid longitude override |

Never expose `GEMINI_API_KEY` to the browser. It is read only by the ML & AI
service.

---

## Demo flow

1. Landing page → **Run demo analysis**.
2. The frontend calls `POST http://localhost:8000/api/v1/analyze` with
   `{ "city": "Demo City", "data_mode": "demo" }`.
3. ML & AI calls `POST http://localhost:8001/internal/v1/geospatial/analyze`.
4. Geospatial returns six synthetic beveled-rectangle polygons with LST, NDVI,
   NDBI, vegetation and built-up percentages.
5. ML & AI applies the published weights, derives threshold drivers and ranks up
   to four cooling actions per zone.
6. Optional Gemini writes narrative explanations only. Scores and actions stay
   deterministic.
7. The frontend renders summary cards, a thermal map, rankings, zone dossiers,
   charts and the cooling-action planner.

Expected demo result: six zones, two critical hotspots, a top priority score of 88
and an overall priority around 58 (moderate).

---

## Screens

| Route | Screen | Purpose |
| --- | --- | --- |
| `/` | Landing | Product framing, demo entry point, architecture overview |
| `/dashboard` | Analytics dashboard | Summary KPIs, thermal map, rankings, zone panel, charts |
| `/analysis/:zoneId` | Neighbourhood analysis | Full zone dossier: metrics, drivers, actions, lineage |
| `/planner` | Cooling action planner | Filter, shortlist and export candidate actions |
| `/methodology` | Methodology / About | Metric definitions, weights, thresholds, limitations |

## Tests

```powershell
geospatial\venv\Scripts\python -m pytest geospatial -q
ml-ai\venv\Scripts\python -m pytest ml-ai -q
cd frontend
npm test
npm run build
```

Backend suites report **4 passed** (geospatial) and **11 passed** (ML & AI).
Frontend **8** utility/contract tests run with Node's built-in test runner. The
production build and a browser QA pass are the end-to-end verification gates; there
is no component or browser-automation suite yet.

---

## Repository layout

```text
HeatMap_AI/
├─ API_CONTRACT.md               # Single source of truth for HTTP shapes
├─ README.md                     # This file
├─ docker-compose.yml            # Optional three-service stack
├─ .env.example                  # Compose-level overrides
├─ docs/
│  └─ PROJECT_ARCHITECTURE.md    # Architecture, data flow, extension points
├─ frontend/                     # React 18 + Vite 8 + Tailwind + Leaflet + Recharts
├─ ml-ai/                        # FastAPI | public analysis API | :8000
└─ geospatial/                   # FastAPI | synthetic GeoJSON provider | :8001
```

Generated folders not committed: `frontend/node_modules`, `frontend/dist`,
`geospatial/venv`, `ml-ai/venv`, `__pycache__`, `.pytest_cache`.

---

## Documentation

- [`API_CONTRACT.md`](API_CONTRACT.md) — request/response schemas, errors, scoring
  contract, AI status semantics.
- [`docs/PROJECT_ARCHITECTURE.md`](docs/PROJECT_ARCHITECTURE.md) — service
  boundaries, data flow, module ownership, extension plan.
- [`frontend/README.md`](frontend/README.md) — frontend setup and structure.
- [`ml-ai/README.md`](ml-ai/README.md) — scoring, Gemini and ML service details.
- [`geospatial/README.md`](geospatial/README.md) — demo dataset and provider seam.

---

## Known gaps / next work

1. **Live satellite provider.** The geospatial provider interface exists, but no
   live dataset, acquisition dates, cloud masking or quality flags are implemented.
2. **Trained model.** No labelled dataset is included. The rule-based score must
   remain the fallback before any model is introduced and evaluated.
3. **Exposure and vulnerability.** The demo has no population, age, health or
   deprivation layers, so it cannot rank human heat risk.
4. **Cooling outcomes.** No cost, water demand, land availability, maintenance or
   measured cooling reduction is estimated.
5. **Persistence.** Analyses and planner shortlists are not stored in a database.
   The shortlist lives in browser `localStorage`.
6. **Auth / rate limiting.** No authentication, tenant model or API rate limiting.
7. **Component / browser tests.** Utility and contract tests exist, but there is no
   automated component or end-to-end browser suite.
8. **Basemap dependency.** The map uses OpenStreetMap tiles and needs network
   access; the rest of the UI works without it.
