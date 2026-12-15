# HEATMAP AI — Geospatial Service

Developer 2 owns this folder. It is an independent FastAPI service on **port 8001**.
It has no dependency on the frontend or the ML service.

## What it does

- Exposes `GET /health`.
- Exposes `POST /internal/v1/geospatial/analyze`.
- Returns a GeoJSON `FeatureCollection` with one polygon per zone.
- Provides LST, NDVI, NDBI, vegetation percentage and built-up percentage.
- Uses a **clearly labelled synthetic demo dataset** by default.
- Provides a provider interface for future real satellite data.

> **Demo honesty:** the sample polygons and measurements are illustrative, not
> satellite observations. They do not describe real neighbourhoods. Land-surface
> temperature is not human-level air temperature.

## Setup (Windows PowerShell)

```powershell
cd geospatial
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8001
```

macOS/Linux:

```bash
cd geospatial
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8001
```

Open API docs at <http://localhost:8001/docs>.

## Endpoints

### `GET /health`

```json
{
  "status": "ok",
  "service": "heatmap-geospatial",
  "version": "0.1.0",
  "data_mode": "demo",
  "providers": {"demo": "available", "live": "not_configured"}
}
```

### `POST /internal/v1/geospatial/analyze`

Request:

```json
{"city": "Demo City", "data_mode": "demo"}
```

Response: a GeoJSON `FeatureCollection`. See `../API_CONTRACT.md` for the full
schema. Each feature has:

- `zone_id`, `name`
- `land_surface_temp_c`
- `ndvi`, `ndbi`
- `vegetation_pct`, `built_up_pct`
- `data_source`, `acquisition_date`, `data_quality`, `is_synthetic`
- derived classes: `thermal_class`, `vegetation_class`, `built_up_class`

Top-level `metadata` repeats the city, data mode, provenance, disclaimer and
synthetic test-area information.

`data_mode: "live"` returns HTTP `501` with an explicit message. No fake live
results are generated.

## Service modules

| Module | Responsibility |
| --- | --- |
| `services/satellite.py` | Provider interface, demo provider, live provider placeholder |
| `services/zoning.py` | Loads/validates demo config, generates polygons |
| `services/temperature.py` | LST conversion helper and classification |
| `services/ndvi.py` | NDVI calculation and classification |
| `services/ndbi.py` | NDBI calculation and classification |
| `services/geojson.py` | GeoJSON assembly and bbox |
| `routes/geospatial.py` | HTTP endpoint and error handling |

## Demo data

Edit `app/data/demo_zones.json` to change the synthetic test area. You can also
override the centre with `DEMO_CENTER_LAT` / `DEMO_CENTER_LON`. Keep the dataset
clearly labelled as synthetic.

## Tests

```powershell
cd geospatial
pytest -q
```

## Next work for Developer 2

1. Implement a real provider behind the existing interface, with actual
   acquisition dates, sensor names, cloud masking and quality flags.
2. Add a configurable AOI/neighbourhood boundary import (GeoJSON/GeoPackage).
3. Add raster processing (Rasterio optional extras) for LST/NDVI/NDBI mosaics.
4. Add caching and request limits.
5. Add provenance and methodology metadata for every real observation.
