# HEATMAP AI — Verified Delhi NCT Boundary & Landsat C2 L2 Scene Inventory

**Study Area:** Delhi National Capital Territory (NCT, `IN-DL`) — **not** Delhi NCR  
**Period Queried:** `2020-01-01` to `2026-12-15`  
**STAC Collection:** `landsat-c2-l2` (Landsat 8 & Landsat 9)  
**Imagery Downloaded:** **None** (metadata-only inventory)

---

## 1. Boundary Provenance, Attribution & Validation

- **Source:** geoBoundaries Open (`gbOpen / IND / ADM1`)
- **API URL:** `https://www.geoboundaries.org/api/current/gbOpen/IND/ADM1/`
- **Full-Resolution GeoJSON URL:** `https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/IND/ADM1/geoBoundaries-IND-ADM1.geojson`
- **Release / Build Date:** `Nov 06, 2026` (`boundaryID`: `IND-ADM1-93758946`, `sourceDataUpdateDate`: `Mon Nov 11 12:52:47 2024`)
- **Retrieved Date:** `2026-12-15`
- **Attribution & License:** `DataMeet India community` · `Creative Commons Attribution 2.5 India (CC BY 2.5 IN)` (`https://creativecommons.org/licenses/by/2.5/in/`)
- **Preserved Feature Properties:** `shapeName="Delhi"`, `shapeISO="IN-DL"`, `shapeID="93758946B88576103969103"`, `shapeGroup="IND"`, `shapeType="ADM1"`
- **Files:**
  - Unmodified original: `ml-ai/data/boundaries/source/delhi_nct_original.geojson`
  - Normalized `EPSG:4326` for STAC queries: `ml-ai/data/boundaries/normalized/delhi_nct_epsg4326.geojson`
  - Manifest: `ml-ai/data/boundaries/boundary_manifest.json`
- **Validation & Cross-Check:**
  - Geometry: `Polygon`, `3,363` vertices, closed ring, all coordinates finite, source CRS `CRS84` (`EPSG:4326` `[lon, lat]` axis order).
  - Bounding Box (`EPSG:4326`): `[76.83894, 28.40469, 77.34756, 28.88381]`
  - Approximate Area: `1,490.53 km²`
  - Cross-check against `delhi.gov.in`: official NCT Delhi area `1,483 km²` (`28°22'N–28°54'N`, `76°48'E–77°23'E`) — confirms Delhi NCT rather than Delhi NCR (~55,083 km²).

---

## 2. STAC Scene Inventory Summary

- **Endpoint:** `https://planetarycomputer.microsoft.com/api/stac/v1/search`
- **CSV Inventory:** `ml-ai/data/manifests/delhi_landsat_c2_l2_inventory.csv` (**668 scenes**)
- **Platforms:** `landsat-8`: **412** scenes · `landsat-9`: **256** scenes
- **Verified Asset Availability (all 668 scenes):**
  - `lwir11`: `668 / 668`
  - `red`: `668 / 668`
  - `nir08`: `668 / 668`
  - `swir16`: `668 / 668`
  - `qa_pixel`: `668 / 668`
  - `qa`: `668 / 668`

### Scene Counts by Year

| Year | Scenes |
| --- | ---: |
| 2020 | 65 |
| 2021 | 71 |
| 2022 | 99 |
| 2023 | 111 |
| 2024 | 104 |
| 2025 | 112 |
| 2026 (through 2026-12-15) | 106 |
| **Total** | **668** |

### Scene Counts by Month (All Years Combined)

| Month | Scenes | Month | Scenes |
| --- | ---: | --- | ---: |
| 01 (Jan) | 59 | 07 (Jul) | 63 |
| 02 (Feb) | 52 | 08 (Aug) | 62 |
| 03 (Mar) | 52 | 09 (Sep) | 61 |
| 04 (Apr) | 46 | 10 (Oct) | 59 |
| 05 (May) | 52 | 11 (Nov) | 57 |
| 06 (Jun) | 55 | 12 (Dec) | 50 |

---

## 3. Methodological Notes

1. **Scene-wide `eo:cloud_cover` $\neq$ Delhi NCT cloud cover:** A Landsat WRS-2 scene (~185 × 185 km) is much larger than Delhi NCT (1,483 km²). Actual pixel-level usability over Delhi must be computed from `qa_pixel` after windowed COG clipping.
2. **Partial vs. Full Intersection:** Both `intersects_full_bbox` and `intersects_partial_bbox` scenes (e.g., adjacent WRS-2 paths 146/147) are recorded in `geometry_intersection` in the CSV manifest.
3. **No imagery downloaded:** This phase verified boundary geometry and STAC metadata only; no GeoTIFF pixels were fetched.
