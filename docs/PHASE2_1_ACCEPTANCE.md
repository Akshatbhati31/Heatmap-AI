# Phase 2.1 acceptance: genuine satellite acquisition (2026-12-15)

Branch `phase2.1/live-acquisition` from Phase 2.0 checkpoint `fcc92a8`.
Real external acquisition was performed and verified. This is not a mock.

## Study area

Delhi Hauz Khas smoke area, explicit bbox (lon/lat, EPSG:4326):
west 77.185, south 28.535, east 77.225, north 28.575 (~4.4 x 4.4 km,
~17 km2). Contains dense urban fabric, Deer Park vegetation, Hauz Khas
lake water, roads and open land. Geocoding cross-checked with Nominatim
for "Hauz Khas, New Delhi" (point inside the bbox).

## STAC verification (genuine requests)

Endpoint `https://planetarycomputer.microsoft.com/api/stac/v1`:

- `GET /collections` -> 200, 1852 ms, 141 collections; both
  `landsat-c2-l2` and `sentinel-2-l2a` present.
- `GET /collections/landsat-c2-l2` -> 200, 331 ms. Item assets include
  `lwir11`, `red`, `nir08`, `swir16`, `qa_pixel`.
- `GET /collections/sentinel-2-l2a` -> 200, 306 ms. Item assets include
  `B04`, `B08`, `B11`, `SCL`.

Signing uses the public Planetary Computer SAS token endpoint
(`GET /api/sas/v1/token/{collection}`). No API key, no paid tier.
No signed URLs or tokens are stored in git (manifest hrefs redacted;
offline test asserts redaction).

## Verification script pair (historical, ±7d matched)

`geospatial/scripts/verify_live_acquisition.py` (exit 0, genuine run
2026-12-15T12:48:01Z; manifest
`geospatial/data/manifests/phase21-20261215T124801Z.json`):

- Landsat `LC08_L2SP_147040_20250521_02_T1`, Landsat 8 Collection 2
  Level-2, acquired 2025-05-21T05:24:28Z, cloud cover 0.0%,
  EPSG:32643. Assets read: `lwir11` (ST_B10, genuine L2 surface
  temperature product), `red`, `nir08`, `swir16`, `qa_pixel` present.
- Sentinel-2 `S2B_MSIL2A_20250523T052649_R105_T43RGM_20250523T073847`,
  acquired 2025-05-23T05:26:49Z, cloud 0.002837%, 2.0 days after the
  Landsat scene (inside the ±7d window). Assets: `B04`, `B08`, `B11`,
  `SCL`.
- Bounded COG window reads (`read_band_window`, max_dim 512): all bands
  100% valid pixels in the study area, 0 nodata encountered. Durations
  0.9-4.1 s per band. Landsat windows 134x151 (30 m grid), Sentinel-2
  B04/B08 400x451 (10 m), B11 200x226 (20 m).
- tracemalloc peak ~11 MB counts Python allocations only (rasterio C
  reads are largely untracked); per-band durations are the honest
  resource evidence. No psutil on this Windows venv.

These are historical May 2025 observations, not current temperature.

## Live-provider smoke (genuine, through both HTTP services)

Process-only config for the smoke (not committed as defaults):
`SATELLITE_PROVIDER=planetary_computer`, `STAC_TIMEOUT_SECONDS=30`,
`STAC_LOOKBACK_DAYS=600` (from Dec 2026 the window reaches May 2025
onward; the provider picked the newest low-cloud scenes).

- Geospatial `POST /internal/v1/geospatial/analyze`
  `{city: "Hauz Khas, New Delhi", data_mode: "live"}` -> 200 in 10.1 s,
  GeoJSON with 4 zones. Metadata: `data_mode=live`,
  `provider=planetary_computer`, `is_synthetic=false`,
  `data_quality=observed_l2`, `zone_count=4`, disclaimer present.
  Sources: Landsat `LC08_L2SP_147040_20260609_02_T1` (2026-06-09) +
  Sentinel-2 `S2B_MSIL2A_20260617T052649_R105_T43RGM_20260617T104156`
  (2026-06-17). Example zone: LST 41.5 C, NDVI 0.32, NDBI -0.10,
  vegetation 68.8%, thermal class very_high.
- ml-ai `POST /api/v1/analyze` same city/mode -> 200 (0.5 s, upstream
  cached). `data_mode=live`, `is_synthetic=false`,
  `data_quality=observed_l2`, genuine acquisition date propagated.
  Insight source `deterministic_fallback` (Gemini not configured, as
  expected). Narrative labels observed satellite data and states that
  satellite LST is not human-level air temperature.

No silent demo/synthetic fallback occurred in live mode.

Transport note: on this Windows Python 3.14.10 machine, uvicorn's
proactor event loop dies on first socket accept (WinError 10014) when
launched via shell tools. The smoke used an explicit SelectorEventLoop
with uvicorn `loop='none'` from a throwaway Temp runner (not committed;
Phase 2.0's plain launch worked, so treat this as an environment
workaround, not app code).

Provider pairing note: `PlanetaryComputerClient.acquire()` selects
Landsat and Sentinel-2 independently (lowest cloud in window), so the
smoke pair was 8 days apart. The ±7d pairing is enforced only by the
verification script, not yet by the provider. Recorded for Phase 2.2.

## Tests (actual runs)

- geospatial: 37 passed (31 Phase 2.0 baseline + 6 new offline tests in
  `tests/test_phase21_verification.py`: temporal matching, sentinel
  window, URL redaction, manifest keys/no-SAS, missing-scene guard).
- ml-ai: 14 passed. Frontend: 11 passed. Total 62.

## Limitations

- Preliminary checks only: rasters readable, valid pixels, timestamps,
  CRS. Full calibration/masking/alignment science validation is
  Phase 2.2 (see docs/PHASE2_2_HANDOFF.md).
- Landsat ST_B10 native thermal resolution is 100 m, distributed on a
  30 m grid; do not claim 30 m thermal detail.
- Historical scenes (May 2025 script pair; Jun 2026 smoke pair) are
  observations from those dates, never current temperature.
- Reproducibility depends on continued public Planetary Computer
  access; no credentials are required or stored.

## Criterion status

Pass: genuine Landsat scene discovered (>=1), external raster bytes
read, provenance captured, valid pixels in study area, reproducible
script + manifest committed, bounded resources, regression tests pass,
no paid services, no synthetic-as-genuine, Sentinel-2 verified within
±7d for the script pair. Phase 2.1 done; Phase 2.2 handoff written.
