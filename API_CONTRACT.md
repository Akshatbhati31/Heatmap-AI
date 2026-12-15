# HEATMAP AI — API Contract

**Contract version:** 1.0.0  
**Status:** implemented in the initial demo milestone; extended in Phase 2.3 with genuine live satellite mode (see `docs/PHASE2_3_ACCEPTANCE.md`)  
**Scope:** communication between the frontend, ML & AI service and geospatial service.

This file is the single source of truth for HTTP shapes. Frontend and backend
developers must not invent independent response structures. Any change must update
this file and all affected tests.

All example values below are **illustrative** synthetic demo values. They are not
satellite observations.

---

## 1. Service topology

| Module | Port | Public? | Calls |
| --- | --- | --- | --- |
| Frontend (Vite/React) | `5173` | user-facing | ML & AI only |
| ML & AI (FastAPI) | `8000` | browser-facing with CORS | Geospatial |
| Geospatial (FastAPI) | `8001` | internal | no application services |

Rules:

- The frontend calls only `http://localhost:8000`.
- The ML & AI service calls `GEOSPATIAL_API_URL` (default
  `http://localhost:8001`).
- The geospatial service never calls the frontend or ML service.
- No circular dependencies.
- Gemini is called server-side only. The browser never receives the API key.

Request flow:

```text
Browser
  └─ POST /api/v1/analyze              (ML & AI :8000)
       └─ POST /internal/v1/geospatial/analyze (Geospatial :8001)
       └─ rule-based scoring + drivers + action ranking
       └─ optional Gemini explanation enrichment
  ← AnalyzeResponse
```

---

## 2. Geospatial API

### `GET /health`

`200 OK`

```json
{
  "status": "ok",
  "service": "heatmap-geospatial",
  "version": "0.1.0",
  "data_mode": "demo",
  "providers": {
    "demo": "available",
    "live": "not_configured"
  },
  "timestamp": "2026-01-01T12:00:00+00:00"
}
```

### `POST /internal/v1/geospatial/analyze`

Request:

```json
{
  "city": "Demo City",
  "data_mode": "demo"
}
```

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `city` | string (1–120 chars) | no | Label echoed in response metadata. Default `Demo City`. |
| `data_mode` | `"demo"` \| `"live"` | no | Default `demo`. `live` runs genuine Microsoft Planetary Computer acquisition when the geospatial service has `SATELLITE_PROVIDER=planetary_computer`; it returns `501` only when that provider is not configured. Live never falls back silently to demo. |

Success: `200 OK`, GeoJSON `FeatureCollection`.

```json
{
  "type": "FeatureCollection",
  "bbox": [77.1835, 28.59965, 77.2365, 28.62815],
  "features": [
    {
      "type": "Feature",
      "id": "zone_001",
      "geometry": {
        "type": "Polygon",
        "coordinates": [
          [
            [77.18562, 28.59965],
            [77.19838, 28.59965],
            [77.1995, 28.60077],
            [77.1995, 28.61123],
            [77.19838, 28.61235],
            [77.18562, 28.61235],
            [77.1845, 28.61123],
            [77.1845, 28.60077],
            [77.18562, 28.59965]
          ]
        ]
      },
      "properties": {
        "zone_id": "zone_001",
        "name": "Sample Zone 01 · North-West",
        "land_surface_temp_c": 42.3,
        "ndvi": 0.08,
        "ndbi": 0.58,
        "vegetation_pct": 8.0,
        "built_up_pct": 86.0,
        "thermal_class": "very_high",
        "vegetation_class": "very_sparse",
        "built_up_class": "very_high",
        "data_source": "Synthetic demo dataset (illustrative; not satellite-observed)",
        "acquisition_date": null,
        "data_quality": "synthetic_demo",
        "is_synthetic": true
      }
    }
  ],
  "metadata": {
    "city": "Demo City",
    "data_mode": "demo",
    "data_source": "Synthetic demo dataset (illustrative; not satellite-observed)",
    "provider": "demo",
    "generated_at": "2026-01-01T12:00:00+00:00",
    "zone_count": 6,
    "is_synthetic": true,
    "test_area": {
      "name": "Synthetic Demo Grid",
      "city_label": "Demo City",
      "description": "Synthetic grid centred near Delhi for map context only.",
      "center": { "lat": 28.6139, "lon": 77.209 },
      "is_synthetic": true,
      "requested_city": "Demo City",
      "location_note": "Synthetic grid centred near Delhi, India for map context only. The zones are not real neighbourhoods."
    },
    "disclaimer": "All polygons and measurements in this dataset are synthetic and illustrative. They are not satellite observations, do not describe real neighbourhoods, and must not be used for real planning decisions.",
    "schema_version": "1.0"
  }
}
```

Feature property definitions:

| Property | Type | Range / values | Meaning |
| --- | --- | --- | --- |
| `zone_id` | string | unique | Stable zone identifier. |
| `name` | string | non-empty | Display name. Demo names are clearly fictional. |
| `land_surface_temp_c` | number | -30–80 | Land-surface temperature in Celsius. **Not air temperature.** |
| `ndvi` | number | -1–1 | Normalized Difference Vegetation Index. |
| `ndbi` | number | -1–1 | Normalized Difference Built-up Index. |
| `vegetation_pct` | number | 0–100 | Illustrative vegetation cover percentage. |
| `built_up_pct` | number | 0–100 | Illustrative built-up cover percentage. |
| `thermal_class` | string | `very_high`, `high`, `moderate`, `lower` | Geospatial screening class for LST. |
| `vegetation_class` | string | `very_sparse`, `sparse`, `moderate`, `dense` | NDVI class. |
| `built_up_class` | string | `very_high`, `high`, `moderate`, `low` | NDBI class. |
| `data_source` | string | non-empty | Provenance label. |
| `acquisition_date` | string \| null | ISO date or null | Null for synthetic demo data. |
| `data_quality` | string | e.g. `synthetic_demo` | Quality label. |
| `is_synthetic` | boolean | `true` in demo | Must be surfaced in the UI. |
| Optional live fields (Phase 2.2+) | number/string \| null | Absent in demo | `valid_pixel_pct`, `lst_median_c`, `lst_std_c`, `lst_min_c`, `lst_max_c`, `lst_p10_c`, `lst_p90_c`, `thermal_valid_count`, `optical_valid_count`, `valid_pixel_count`, `zone_pixel_count`, `optical_acquisition_date`, `temporal_diff_days`, `science_quality_status`. Present only in `observed_l2` responses; never invent zeros when absent. |

Geometry must be a GeoJSON `Polygon` (the ML service accepts `MultiPolygon` as an
input extension). Coordinates are `[longitude, latitude]`.

Geospatial errors:

| Status | Meaning |
| --- | --- |
| `422` | Request failed Pydantic validation (e.g. empty city, invalid mode). |
| `500` | Packaged demo dataset is missing or invalid. |
| `501` | `data_mode: "live"` requested while the geospatial live provider is not configured (no synthetic fallback). |
| `503` | Configured provider unavailable. |

Error body:

```json
{ "detail": "Live satellite data is not configured in this milestone. Use data_mode='demo' for clearly labelled synthetic data." }
```

---

## 3. ML & AI API

### `GET /health`

`200 OK`

```json
{
  "status": "ok",
  "service": "heatmap-ml-ai",
  "version": "0.1.0",
  "geospatial_api_url": "http://localhost:8001",
  "gemini": {
    "configured": false,
    "model": null,
    "fallback": "deterministic"
  },
  "timestamp": "2026-01-01T12:00:00+00:00"
}
```

### `POST /api/v1/analyze`

Request:

```json
{
  "city": "Demo City",
  "data_mode": "demo"
}
```

`data_mode: "live"` is accepted by the schema and forwarded upstream to the geospatial service, which returns genuine Planetary Computer observations when `SATELLITE_PROVIDER=planetary_computer`. It returns `501` only when the geospatial live provider is not configured; ml-ai passes that through and never substitutes demo data.

Success: `200 OK`.

```json
{
  "analysis_id": "analysis_4122e9a7b24f",
  "city": "Demo City",
  "data_mode": "demo",
  "generated_at": "2026-01-01T12:00:00+00:00",
  "data_source": "Synthetic demo dataset (illustrative; not satellite-observed)",
  "disclaimer": "All polygons and measurements in this dataset are synthetic and illustrative...",
  "summary": {
    "zones_analyzed": 6,
    "critical_hotspots": 2,
    "average_land_surface_temp_c": 37.8,
    "average_vegetation_pct": 31.3,
    "overall_priority_score": 58,
    "overall_priority_level": "moderate"
  },
  "zones": [
    {
      "id": "zone_001",
      "name": "Sample Zone 01 · North-West",
      "geometry": { "type": "Polygon", "coordinates": [] },
      "metrics": {
        "land_surface_temp_c": 42.3,
        "ndvi": 0.08,
        "ndbi": 0.58,
        "vegetation_pct": 8.0,
        "built_up_pct": 86.0
      },
      "priority_score": 88,
      "priority_level": "critical",
      "drivers": [
        {
          "key": "very_high_surface_heat",
          "label": "Very high land-surface temperature",
          "severity": "high",
          "detail": "Land-surface temperature is 42.3°C in this snapshot, above the 40°C high-heat screening threshold.",
          "evidence": ["LST 42.3°C ≥ 40°C"]
        }
      ],
      "recommendations": [
        {
          "id": "tree_plantation",
          "action": "Increase tree cover and shaded canopy",
          "reason": "Vegetation covers only 8.0% of the zone and NDVI is 0.08...",
          "priority": "high",
          "evidence": ["NDVI 0.08", "Vegetation coverage 8.0%", "LST 42.3°C"],
          "rank": 1,
          "implementation_complexity": null,
          "complexity_note": "Not estimated. Requires a site survey, land/structural assessment and local planning review."
        }
      ],
      "ai_insight": "Sample Zone 01 is classified critical priority...",
      "insight_source": "deterministic_fallback",
      "data_source": "Synthetic demo dataset (illustrative; not satellite-observed)",
      "data_quality": "synthetic_demo",
      "acquisition_date": null,
      "is_synthetic": true
    }
  ],
  "ai": {
    "provider": "none",
    "model": null,
    "status": "not_configured",
    "message": "Gemini is not configured (GEMINI_API_KEY and GEMINI_MODEL). Deterministic explanations are used.",
    "city_summary": "6 zones were screened for Demo City using synthetic demo data...",
    "summary_source": "deterministic"
  },
  "scoring_config": {
    "method": "weighted_rule_based",
    "version": "1.0.0",
    "weights": {
      "land_surface_temp_c": 0.35,
      "ndvi": 0.2,
      "ndbi": 0.15,
      "vegetation_pct": 0.15,
      "built_up_pct": 0.15
    },
    "normalization": {},
    "priority_levels": [],
    "notes": []
  },
  "test_area": {
    "name": "Synthetic Demo Grid",
    "is_synthetic": true
  }
}
```

The example omits most zones and truncates strings. Arrays are not truncated by the
real API. `geometry` contains the full polygon.

Top-level field definitions:

| Field | Type | Notes |
| --- | --- | --- |
| `analysis_id` | string | `analysis_` + 12 hex characters. New on each request. |
| `city` | string | Echo of request. |
| `data_mode` | string | `demo` or `live`. |
| `generated_at` | string | ISO 8601 timestamp, UTC. |
| `data_source` | string | Upstream provenance. |
| `disclaimer` | string | Must be displayed or accessible in the UI. |
| `summary` | object | See below. |
| `zones` | array | Sorted by `priority_score` descending. |
| `ai` | object | Gemini status and city summary. |
| `scoring_config` | object | Reproducibility metadata from scoring service. |
| `test_area` | object \| null | Synthetic test-area description, when supplied. |
| `scientific_metadata` | object \| null | Live only (Phase 2.2 provenance): per-sensor scene ids/dates, temporal difference, resolutions, quality counts, zones excluded, S2 processing baseline, warnings. `null` in demo responses. |

`summary`:

| Field | Type | Notes |
| --- | --- | --- |
| `zones_analyzed` | integer | Number of zones. |
| `critical_hotspots` | integer | Zones with `priority_level = "critical"`. |
| `average_land_surface_temp_c` | number | Mean LST, 1 decimal (mean of zone means — not an area-weighted citywide mean). |
| `average_vegetation_pct` | number | Mean vegetation cover, 1 decimal (mean of zone means — not an area-weighted citywide mean). |
| `overall_priority_score` | integer | Mean of zone scores, 0–100. |
| `overall_priority_level` | enum | `critical` \| `high` \| `moderate` \| `low`. |

Zone:

| Field | Type | Notes |
| --- | --- | --- |
| `id` | string | From geospatial `zone_id`. |
| `name` | string | Display name. |
| `geometry` | object | GeoJSON geometry, unchanged. |
| `metrics` | object | `land_surface_temp_c`, `ndvi`, `ndbi`, `vegetation_pct`, `built_up_pct`. |
| `priority_score` | integer | 0–100. |
| `priority_level` | enum | `critical` ≥ 75, `high` ≥ 60, `moderate` ≥ 40, `low` < 40. |
| `drivers` | array | Threshold-based contributing factors, max 5. |
| `recommendations` | array | Ranked candidate actions, max 4. |
| `ai_insight` | string \| null | Gemini or deterministic explanation. |
| `insight_source` | enum | `gemini` \| `deterministic_fallback`. |
| `data_source` | string | Provenance for this zone. |
| `data_quality` | string | Quality label from geospatial service. |
| `acquisition_date` | string \| null | Null for synthetic data. |
| `is_synthetic` | boolean | Must remain visible in the product. |
| optional live fields | object | `valid_pixel_pct`, `lst_median_c`, `lst_std_c`, `lst_min_c`, `lst_max_c`, `lst_p10_c`, `lst_p90_c`, `thermal_valid_count`, `optical_valid_count`, `valid_pixel_count`, `zone_pixel_count`, `optical_acquisition_date`, `temporal_diff_days`, `science_quality_status` — present only in live `observed_l2` responses; absent/`null` in demo. Never invent zeros for missing values. |

Driver:

```json
{
  "key": "low_vegetation_cover",
  "label": "Low vegetation coverage",
  "severity": "high",
  "detail": "Vegetation covers an estimated 8.0% of the zone...",
  "evidence": ["Vegetation 8.0% < 20%"]
}
```

`severity`: `high` | `moderate` | `low`.

Recommendation:

```json
{
  "id": "cool_roofs",
  "action": "Pilot reflective cool roofs",
  "reason": "The zone is 86.0% built-up with a land-surface temperature of 42.3°C...",
  "priority": "high",
  "evidence": ["LST 42.3°C", "Built-up coverage 86.0%"],
  "rank": 1,
  "implementation_complexity": null,
  "complexity_note": "Not estimated. Requires a site survey, land/structural assessment and local planning review."
}
```

Allowed `id` values:

`tree_plantation`, `urban_parks`, `green_roofs`, `cool_roofs`,
`reflective_roads`, `shaded_corridors`, `permeable_surfaces`, `preserve_canopy`.

`priority`: `high` | `medium` | `low`. `rank` is 1-based within a zone.  
`implementation_complexity` is deliberately `null` until grounded site data exists.
Do not invent costs, guaranteed temperature reductions or land availability.

AI object:

| Field | Type | Values |
| --- | --- | --- |
| `provider` | enum | `gemini` \| `none` |
| `model` | string \| null | Configured model name when Gemini is enabled. |
| `status` | enum | `used` \| `not_configured` \| `fallback` |
| `message` | string | Human-readable status. Never contains the API key. |
| `city_summary` | string | Gemini or deterministic summary. |
| `summary_source` | enum | `gemini` \| `deterministic` |

AI failure policy:

- Missing key/model → `status: "not_configured"`, deterministic text.
- Timeout, SDK error or invalid JSON → `status: "fallback"`, deterministic text.
- Partial valid zone insights → apply the valid ones; scores and actions never change.
- The endpoint must never fail solely because Gemini failed.

ML error mapping:

| Status | Meaning |
| --- | --- |
| `422` | Invalid request body. |
| `501` | Upstream geospatial `live` mode not configured. |
| `502` | Geospatial service unreachable, invalid JSON or contract violation. |
| `504` | Geospatial request timed out. |

Error body: `{ "detail": "..." }`.

---

## 4. Frontend integration

Environment:

```dotenv
VITE_API_BASE_URL=http://localhost:8000
```

The frontend must:

- call only the ML & AI API;
- display `data_source`, `data_quality`, `disclaimer` and `is_synthetic`;
- show `ai.status` / `insight_source` so users know whether text came from Gemini or
  the fallback;
- never display LST as air temperature;
- never present complexity, cost or cooling reductions that the API did not supply;
- handle `error.response.data.detail` and offer retry.
- Mode is explicit opt-in only: demo is the default, live must be selected by the user, and a failed live request must never silently fall back to demo data.
- Timeouts: frontend demo 60 s / live 180 s; ml-ai to geospatial 120 s by default (`GEOSPATIAL_TIMEOUT_SECONDS`). Cold genuine processing can exceed 40 s (measured in Phase 2.3 E2E) — `504` remains the honest timeout error when exceeded.
- CORS: ml-ai defaults allow `:5173` origins only. For other Vite ports (e.g. `:5175` E2E), set process env `CORS_ORIGINS` including that origin; `scripts/start-dev.ps1` documents this.

---

## 5. Scoring contract (v1.0.0)

Weights:

| Signal | Weight | Normalisation |
| --- | --- | --- |
| `land_surface_temp_c` | 0.35 | 28–45°C, higher is hotter |
| `ndvi` | 0.20 | 0–0.60, lower is hotter (deficit) |
| `ndbi` | 0.15 | -0.20–0.60, higher is hotter |
| `vegetation_pct` | 0.15 | 0–100%, lower is hotter (deficit) |
| `built_up_pct` | 0.15 | 0–100%, higher is hotter |

```text
score = round(clamp(sum(normalised_metric * weight)) * 100)
```

Priority bands: `critical ≥ 75`, `high ≥ 60`, `moderate ≥ 40`, `low < 40`.

This is a rule-based baseline. **No trained Random Forest or other supervised model
is implemented or claimed.** A future trained model must be introduced only with
labelled training data, evaluation results and a documented fallback.

---

## 6. Contract evolution

1. Update this file first, including request/response fields and compatibility notes.
2. Update Pydantic schemas and tests in the owning service.
3. Update frontend adapters only after the backend contract is deployed.
4. Additive fields are backward-compatible; renaming or removing fields is not.
5. Never introduce undocumented endpoint-to-endpoint calls or circular dependencies.
