# HEATMAP AI — ML & AI Service

Developer 3 owns this folder. It is an independent FastAPI service on **port 8000**
and is the only backend the frontend calls.

## What it does

- `GET /health`
- `POST /api/v1/analyze`
- Calls the geospatial service at `GEOSPATIAL_API_URL`.
- Computes a transparent, configurable heat priority score.
- Identifies threshold-based heat drivers.
- Ranks candidate cooling interventions from the supplied measurements.
- Optionally enriches explanations with Gemini.
- Falls back to deterministic explanations if Gemini is not configured or fails.

> **No fake model claims:** this milestone uses a **rule-based baseline**, not a
> trained Random Forest or other supervised model. No labelled training data is
> included.

> **Demo honesty:** the default geospatial provider returns synthetic demo data,
> not satellite observations. LST is land-surface temperature, not air temperature.

## Setup (Windows PowerShell)

```powershell
cd ml-ai
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8000
```

macOS/Linux:

```bash
cd ml-ai
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

API docs: <http://localhost:8000/docs>.

The ML service needs the geospatial service running on port 8001 for analysis
requests, but `GET /health` works independently.

## Environment

| Variable | Default | Purpose |
| --- | --- | --- |
| `HOST` | `0.0.0.0` | Bind host |
| `PORT` | `8000` | Service port |
| `GEOSPATIAL_API_URL` | `http://localhost:8001` | Internal geospatial base URL |
| `GEMINI_API_KEY` | empty | Optional Gemini API key; server-side only |
| `GEMINI_MODEL` | empty | Gemini model name; both key and model are required |
| `GEOSPATIAL_TIMEOUT_SECONDS` | `15` | Upstream timeout |
| `GEMINI_TIMEOUT_SECONDS` | `25` | Gemini timeout |
| `CORS_ORIGINS` | localhost:5173 variants | Allowed frontend origins |

Never expose `GEMINI_API_KEY` to the frontend. The browser only talks to this API.

## Scoring (v1.0.0)

The score is a weighted rule-based index from 0 to 100:

| Signal | Weight | Normalisation |
| --- | --- | --- |
| Land-surface temperature | 35% | 28–45°C, higher is hotter |
| NDVI deficit | 20% | 0–0.60, lower is hotter |
| NDBI | 15% | -0.20–0.60, higher is hotter |
| Vegetation deficit | 15% | 0–100%, lower is hotter |
| Built-up cover | 15% | 0–100%, higher is hotter |

Priority levels: **critical ≥ 75**, **high ≥ 60**, **moderate ≥ 40**, otherwise
**low**. The full configuration is returned in `scoring_config` on every response.

Candidate interventions are ranked by rule-based suitability scores derived from
the same measurements. Current action IDs:

`tree_plantation`, `urban_parks`, `green_roofs`, `cool_roofs`,
`reflective_roads`, `shaded_corridors`, `permeable_surfaces`, `preserve_canopy`.

Implementation complexity, costs, land availability and guaranteed temperature
reductions are intentionally **not** estimated without grounded site data.

## Gemini enrichment

Gemini receives only the computed analysis (metrics, drivers, candidate actions).
It writes a city summary and zone insights. It is instructed not to invent
measurements, costs, cooling percentages or land availability. Scores and ranked
actions remain deterministic.

If `GEMINI_API_KEY` / `GEMINI_MODEL` are missing, or the call times out / returns
invalid JSON, the API returns the deterministic analysis with `ai.status` set to
`not_configured` or `fallback`. Core analysis never fails because of Gemini.

Enable it:

```powershell
# .env
GEMINI_API_KEY=your-key
GEMINI_MODEL=gemini-2.5-flash
```

## Tests

```powershell
cd ml-ai
pytest -q
```

## Structure

| Path | Purpose |
| --- | --- |
| `app/routes/analyze.py` | Public analysis endpoint and upstream error mapping |
| `app/services/geospatial_client.py` | HTTP client for port 8001 |
| `app/services/analysis.py` | GeoJSON validation and response assembly |
| `app/services/scoring.py` | Transparent score, drivers, intervention ranking |
| `app/services/gemini.py` | Optional Gemini enrichment + fallback |
| `app/services/narrative.py` | Deterministic explanations |
| `app/prompts/zone_insight.py` | Grounded Gemini prompt |
| `app/schemas/analysis.py` | Public request/response contract |

## Next work for Developer 3

1. Add a real labelled dataset before claiming any trained model. Keep the
   rule-based baseline as the fallback.
2. Add configurable scoring profiles per city/climate, with tests and contract
   documentation.
3. Add intervention suitability evidence (land cover, roof inventory, deprivation
   data) rather than qualitative complexity notes.
4. Add caching/rate limits for Gemini and upstream calls.
5. Add evaluation fixtures and contract tests against the geospatial service.
