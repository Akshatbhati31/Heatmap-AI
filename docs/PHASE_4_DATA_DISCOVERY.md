# HEATMAP AI — Phase 4.0 Data Discovery & Multi-City Expansion Plan

**Workstream:** AI/ML (`ml-ai/`)  
**Status:** Local workspace audit complete; **no genuine satellite dataset or ~127 MB archive is present locally**. Authoritative public STAC metadata verified for Delhi and 7 expansion cities.

---

## 1. Local Workspace Discovery Results

A recursive search across `d:\PROJECTS\HeatMap_AI_Latest` for `.parquet`, `.csv`, `.geojson`, `.json`, `.tif`, `.tiff`, `.zip`, `.tar`, and `.gz` (excluding `node_modules`, `.git`, `.venv`, `__pycache__`) found **zero** genuine satellite files, Parquet tables, GeoTIFFs, or Landsat manifests.

| File Discovered | Size | Classification | Notes |
| --- | ---: | --- | --- |
| `Heatmap-AI/geospatial/app/data/demo_zones.json` | 2.32 KB | **Synthetic demo fixture** | 6 hand-crafted zones (`is_synthetic: true`, `acquisition_date: null`), centered near Delhi for map context only. |
| `Heatmap-AI/ml-ai/reports/eda/eda_summary.json` | 4.78 KB | Derived EDA artifact | Summary of the 6 synthetic demo zones above. |
| `Heatmap-AI/docs/qa/lighthouse/*/report.json` | 178–186 KB | Frontend QA reports | Lighthouse audits. |
| `Heatmap-AI/frontend/package*.json` | 0.86 / 98.07 KB | Node manifests | Frontend dependencies. |

**Conclusion:** The ~127 MB historical Delhi archive (16 Landsat dates 2022–2026) reported by the geospatial teammate has **not** been committed or placed in this local workspace.

---

## 2. Smallest Practical Genuine Delhi Sample (Authoritative STAC)

Rather than downloading a 127 MB archive or fabricating synthetic substitutes, a single low-cloud **USGS Landsat Collection 2 Level-2 (`landsat-c2-l2`)** scene over Delhi was identified via read-only query to the **Microsoft Planetary Computer STAC API** (`https://planetarycomputer.microsoft.com/api/stac/v1/search`):

- **Recommended Pilot Scene ID:** `LC09_L2SP_147040_20261210_02_T1`
  - **Platform:** `landsat-9` (Collection 2 Level-2, Tier 1)
  - **Acquisition Date (UTC):** `2026-12-10T05:25:14.986720Z`
  - **Scene Cloud Cover:** `5.56%`
  - **Backup Scene ID:** `LC09_L2SP_146040_20261203_02_T1` (`2026-12-03T05:19:02.008235Z`, cloud `8.93%`)
- **Minimal Acquisition Method (No Full-Archive Download):**
  1. Fetch the single STAC item: `GET https://planetarycomputer.microsoft.com/api/stac/v1/collections/landsat-c2-l2/items/LC09_L2SP_147040_20261210_02_T1`
  2. Sign only required band assets (`lwir11` / `ST_B10`, `red`, `nir08`, `swir16`, `qa_pixel`) via `https://planetarycomputer.microsoft.com/api/sas/v1/sign`.
  3. Perform a **windowed Cloud-Optimized GeoTIFF (COG) read** clipped to the Delhi AOI (`[77.05, 28.45, 77.35, 28.75]`), keeping downloaded bytes to a few megabytes.

---

## 3. ML Ingestion & Schema Readiness

Because no genuine Parquet/CSV sample exists locally yet, **actual column names and `geometry` encodings remain unconfirmed**. The ML ingestion pipeline ([dataset_ingestion.py](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/ml-ai/app/services/dataset_ingestion.py)) is ready for genuine data with:
- Native `.parquet` (`pyarrow 26.0.1`) and `.csv` support + `ColumnMapping(aliases=...)` for non-destructive column alignment.
- Strict enforcement of `allow_synthetic=False`, physical bounds, `valid_pixel_coverage`, `scene_id`, `data_source`, and `acquisition_date`.
- **Multi-city key scoping:** Deduplication and unique zone counting use `(city, zone_id, acquisition_date)` so identical `zone_id`s across different cities never collide, and `require_city=True` enforces non-empty `city` labels.

---

## 4. Multi-City Expansion Roadmap (8 Indian Cities)

HEATMAP AI targets 8 Indian cities, with **Delhi as the initial pilot**. A read-only STAC metadata check against `landsat-c2-l2` (`2022–2026`, `eo:cloud_cover < 15%`) confirmed recent low-cloud Landsat-8/9 scenes exist for all 8 cities (no datasets downloaded):

| Priority | City | Observed Low-Cloud STAC Scene (Example) | Acquisition (UTC) | Cloud % | Climate / Availability Caveat |
| --- | --- | --- | --- | ---: | --- |
| 1 (Pilot) | **Delhi** | `LC09_L2SP_147040_20261210_02_T1` | `2026-12-10T05:25:14Z` | 5.56% | Monsoon (Jul–Sep) & winter haze reduce clear scenes |
| 2 | **Mumbai** | `LC08_L2SP_148047_20261209_02_T1` | `2026-12-09T05:34:08Z` | 0.00% | Heavy coastal monsoon cloud cover (Jun–Sep); urban-coastal humidity |
| 3 | **Ahmedabad** | `LC08_L2SP_148044_20261209_02_T1` | `2026-12-09T05:32:56Z` | 0.06% | Semi-arid; high clear-sky availability outside peak monsoon |
| 4 | **Bengaluru** | `LC09_L2SP_144051_20261119_02_T1` | `2026-11-19T05:11:00Z` | 0.32% | Higher elevation (~900 m) & cloudier pre/post-monsoon periods |
| 5 | **Chennai** | `LC09_L2SP_142051_20261121_02_T1` | `2026-11-21T04:58:38Z` | 1.68% | Northeast monsoon (Oct–Dec) drives cloud gaps; coastal sea-breeze gradient |
| 6 | **Hyderabad** | `LC09_L2SP_144048_20261119_02_T1` | `2026-11-19T05:09:48Z` | 0.45% | Deccan plateau; good dry-season coverage |
| 7 | **Jaipur** | `LC08_L2SP_147042_20261116_02_T1` | `2026-11-16T05:26:00Z` | 3.85% | Arid/semi-arid; high bare-soil NDBI confounding risk |
| 8 | **Kolkata** | `LC09_L2SP_138044_20261211_02_T1` | `2026-12-11T04:31:13Z` | 0.00% | Deltaic humidity & heavy monsoon cloud cover |

### Multi-City ML Governance Rules
1. **City & Provenance Preservation:** Every record must retain `city`, `zone_id`, `acquisition_date`, `scene_id`, `data_source`, and `is_synthetic`.
2. **Sensor & Resolution Harmonization:** Landsat-8/9 TIRS (100 m native resampled to 30 m) and Sentinel-2 (10–20 m) must never be mixed into a single feature column without explicit documented harmonization and resolution metadata.
3. **Leave-One-City-Out (LOCO) Validation:** Cross-city generalization must be evaluated using `leave_one_city_out_folds()` (`ml-ai/app/services/dataset_splitting.py`), keeping every city's test observations completely independent of training and preprocessing fits.
4. **No Premature Generalization Claims:** Cross-city performance must not be claimed until independent LOCO evaluation is executed on genuine multi-city data.

---

## 5. Recommended Next Action

1. Obtain either the geospatial teammate's Delhi Parquet/JSON sample file OR run a single windowed COG extraction on `LC09_L2SP_147040_20261210_02_T1` into a `100 × 100 m` grid.
2. Validate the delivered sample through `ingest_zone_observations(..., IngestionConfig(require_city=True, allow_synthetic=False))` and `UrbanHeatFeaturePipeline`.
3. Only after Delhi ingestion + Phase 3.2 EDA pass on genuine observations, proceed to multi-date Delhi evaluation and phased multi-city expansion.
