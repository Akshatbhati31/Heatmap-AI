"""Phase 4.2 — Delhi Genuine Landsat Pilot Data Acquisition & Processing.

Reads the exact 16 pilot scene IDs from `docs/PHASE_4_1_DELHI_DATA_QUALITY.md`
and `ml-ai/data/manifests/delhi_landsat_quality_manifest.csv`, performs native
30m windowed COG reads clipped to the verified Delhi NCT boundary, preserves
raw cropped DN GeoTIFFs + STAC metadata under `ml-ai/data/raw/delhi/landsat/`,
applies official USGS Landsat C2 L2 scale factors/offsets, aggregates onto a
1 km x 1 km EPSG:32643 analytical grid inside Delhi NCT, writes per-scene and
combined Parquet outputs under `ml-ai/data/processed/delhi/`, and generates
`docs/PHASE_4_2_DELHI_PILOT_DATA.md`.
"""

from __future__ import annotations

import csv
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import geometry_mask
from rasterio.warp import transform_geom
from rasterio.windows import from_bounds
from shapely.geometry import box, shape

REPO_ROOT = Path(__file__).resolve().parents[2]
ML_AI_ROOT = REPO_ROOT / "ml-ai"
if str(ML_AI_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_AI_ROOT))

from app.services.dataset_ingestion import IngestionConfig, ingest_zone_observations  # noqa: E402
from app.services.feature_engineering import (  # noqa: E402
    FeatureEngineeringConfig,
    UrbanHeatFeaturePipeline,
)

PHASE_4_1_MD = REPO_ROOT / "docs" / "PHASE_4_1_DELHI_DATA_QUALITY.md"
QUALITY_MANIFEST_CSV = ML_AI_ROOT / "data" / "manifests" / "delhi_landsat_quality_manifest.csv"
BOUNDARY_PATH = ML_AI_ROOT / "data" / "boundaries" / "normalized" / "delhi_nct_epsg4326.geojson"

RAW_DIR = ML_AI_ROOT / "data" / "raw" / "delhi" / "landsat"
PROCESSED_DIR = ML_AI_ROOT / "data" / "processed" / "delhi"
PROCESSED_SCENES_DIR = PROCESSED_DIR / "landsat"
COMBINED_PARQUET = PROCESSED_DIR / "delhi_pilot_landsat.parquet"
SCENE_MANIFEST_CSV = PROCESSED_DIR / "pilot_scene_manifest.csv"
PROCESSING_REPORT_JSON = PROCESSED_DIR / "processing_report.json"
PHASE_4_2_MD = REPO_ROOT / "docs" / "PHASE_4_2_DELHI_PILOT_DATA.md"

STAC_ITEM_URL = "https://planetarycomputer.microsoft.com/api/stac/v1/collections/landsat-c2-l2/items/{scene_id}"
SAS_TOKEN_URL = "https://planetarycomputer.microsoft.com/api/sas/v1/token/landsat-c2-l2"

ASSET_MAP = {
    "ST_B10": "lwir11",
    "SR_B4": "red",
    "SR_B5": "nir08",
    "SR_B6": "swir16",
    "QA_PIXEL": "qa_pixel",
    "ST_QA": "qa",
}

# Official USGS Landsat Collection 2 Level-2 scale factors & offsets
ST_SCALE = 0.00341802
ST_OFFSET = 149.0
SR_SCALE = 0.0000275
SR_OFFSET = -0.2
ST_QA_SCALE_K = 0.01

BIT_FILL = 1 << 0
BIT_DILATED_CLOUD = 1 << 1
BIT_CIRRUS = 1 << 2
BIT_CLOUD = 1 << 3
BIT_CLOUD_SHADOW = 1 << 4
INVALID_QA_BITS = BIT_FILL | BIT_DILATED_CLOUD | BIT_CIRRUS | BIT_CLOUD | BIT_CLOUD_SHADOW

NDVI_VEG_THRESHOLD = 0.2
NDBI_BUILT_THRESHOLD = 0.0


def extract_16_pilot_scene_ids() -> list[str]:
    text = PHASE_4_1_MD.read_text(encoding="utf-8")
    ids = re.findall(r"`(LC0[89]_L2SP_\d{6}_\d{8}_02_T1)`", text)
    # Preserve order and deduplicate
    seen: set[str] = set()
    ordered: list[str] = []
    for sid in ids:
        if sid not in seen:
            seen.add(sid)
            ordered.append(sid)
    if len(ordered) != 16:
        raise RuntimeError(f"Expected 16 pilot scenes in {PHASE_4_1_MD}, found {len(ordered)}")
    return ordered


def _sign_href(href: str, token: str) -> str:
    sep = "&" if urlparse(href).query else "?"
    return f"{href}{sep}{token}"


def _build_1km_grid(delhi_geom_4326: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Build 1km x 1km EPSG:32643 grid cells intersecting Delhi NCT."""
    geom_utm = transform_geom("EPSG:4326", "EPSG:32643", delhi_geom_4326)
    poly_utm = shape(geom_utm)
    minx, miny, maxx, maxy = poly_utm.bounds
    step = 1000.0
    x0 = math.floor(minx / step) * step
    y0 = math.floor(miny / step) * step

    cells: list[dict[str, Any]] = []
    cols = int(math.ceil((maxx - x0) / step))
    rows = int(math.ceil((maxy - y0) / step))
    for r in range(rows):
        cy0 = y0 + r * step
        cy1 = cy0 + step
        for c in range(cols):
            cx0 = x0 + c * step
            cx1 = cx0 + step
            cell_poly = box(cx0, cy0, cx1, cy1)
            if not cell_poly.intersects(poly_utm):
                continue
            inter = cell_poly.intersection(poly_utm)
            if inter.area < (step * step * 0.1):
                continue
            cell_4326 = shape(
                transform_geom("EPSG:32643", "EPSG:4326", cell_poly.__geo_interface__)
            )
            cells.append(
                {
                    "zone_id": f"delhi_1km_r{r:03d}_c{c:03d}",
                    "spatial_block_id": f"block_r{r // 5:02d}_c{c // 5:02d}",
                    "row": r,
                    "col": c,
                    "cx0": cx0,
                    "cy0": cy0,
                    "cx1": cx1,
                    "cy1": cy1,
                    "wkt_4326": cell_4326.wkt,
                }
            )
    return cells, geom_utm


def process_one_scene(
    scene_id: str,
    phase41_row: dict[str, str],
    delhi_geom_4326: dict[str, Any],
    delhi_geom_utm: dict[str, Any],
    grid_cells: list[dict[str, Any]],
    sas_token: str,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Download native 30m cropped raw bands, compute LST/NDVI/NDBI, aggregate to 1km grid."""
    scene_raw_dir = RAW_DIR / scene_id
    scene_proc_dir = PROCESSED_SCENES_DIR / scene_id
    scene_raw_dir.mkdir(parents=True, exist_ok=True)
    scene_proc_dir.mkdir(parents=True, exist_ok=True)

    raw_complete = (scene_raw_dir / "stac_item.json").exists() and all(
        (scene_raw_dir / f"{b}.tif").exists() for b in ASSET_MAP
    )

    if raw_complete:
        item = json.loads((scene_raw_dir / "stac_item.json").read_text(encoding="utf-8"))
    else:
        with httpx.Client(timeout=60.0) as client:
            item_resp = client.get(STAC_ITEM_URL.format(scene_id=scene_id))
            item_resp.raise_for_status()
            item = item_resp.json()
        (scene_raw_dir / "stac_item.json").write_text(json.dumps(item, indent=2), encoding="utf-8")

    props = item.get("properties", {})
    acq_date = props["datetime"]
    platform = props["platform"]

    env_opts = {
        "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
        "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif,.TIF",
        "GDAL_HTTP_MULTIRANGE": "YES",
        "GDAL_HTTP_MERGE_CONSECUTIVE_RANGES": "YES",
    }

    arrays: dict[str, np.ndarray] = {}
    ref_transform = None
    ref_crs = None
    ref_shape = None
    win = None

    if raw_complete:
        for band_name in ASSET_MAP:
            with rasterio.open(scene_raw_dir / f"{band_name}.tif") as src:
                if ref_transform is None:
                    ref_transform = src.transform
                    ref_crs = src.crs
                    ref_shape = (src.height, src.width)
                arrays[band_name] = src.read(1)
    else:
        with rasterio.Env(**env_opts):
            for band_name, asset_key in ASSET_MAP.items():
                href = item["assets"][asset_key]["href"]
                signed = _sign_href(href, sas_token)
                with rasterio.open(signed) as src:
                    if win is None:
                        geom_proj = transform_geom("EPSG:4326", src.crs, delhi_geom_4326)
                        bounds = shape(geom_proj).bounds
                        win = from_bounds(*bounds, transform=src.transform).round_offsets().round_lengths()
                        ref_transform = src.window_transform(win)
                        ref_crs = src.crs
                        ref_shape = (int(win.height), int(win.width))
                    arr = src.read(1, window=win)
                    arrays[band_name] = arr

                    # Preserve original DN, dtype, nodata, CRS, and 30m transform
                    profile = src.profile.copy()
                    profile.update(
                        driver="GTiff",
                        height=arr.shape[0],
                        width=arr.shape[1],
                        transform=ref_transform,
                        compress="lzw",
                    )
                    with rasterio.open(scene_raw_dir / f"{band_name}.tif", "w", **profile) as dst:
                        dst.write(arr, 1)

    # Build Delhi NCT mask on native 30m grid
    geom_for_mask = transform_geom("EPSG:4326", ref_crs, delhi_geom_4326)
    inside_delhi = ~geometry_mask(
        [geom_for_mask],
        out_shape=ref_shape,
        transform=ref_transform,
        invert=False,
    )

    qp = arrays["QA_PIXEL"]
    sq = arrays["ST_QA"]
    st_dn = arrays["ST_B10"]
    b4_dn = arrays["SR_B4"]
    b5_dn = arrays["SR_B5"]
    b6_dn = arrays["SR_B6"]

    valid_qa = (qp & INVALID_QA_BITS) == 0
    valid_sq = (sq != -9999) & (sq > 0)
    valid_dn = (st_dn > 0) & (b4_dn > 0) & (b5_dn > 0) & (b6_dn > 0)

    # Compute calibrated LST (°C) and surface reflectances
    lst_c = np.full(ref_shape, np.nan, dtype=np.float32)
    lst_c[valid_dn] = (ST_SCALE * st_dn[valid_dn].astype(np.float64) + ST_OFFSET - 273.15).astype(np.float32)

    sr4 = np.where(b4_dn > 0, np.clip(SR_SCALE * b4_dn.astype(np.float64) + SR_OFFSET, 0.0, 1.0), np.nan)
    sr5 = np.where(b5_dn > 0, np.clip(SR_SCALE * b5_dn.astype(np.float64) + SR_OFFSET, 0.0, 1.0), np.nan)
    sr6 = np.where(b6_dn > 0, np.clip(SR_SCALE * b6_dn.astype(np.float64) + SR_OFFSET, 0.0, 1.0), np.nan)

    denom_ndvi = sr5 + sr4
    ndvi = np.where((denom_ndvi > 1e-6) & np.isfinite(denom_ndvi), (sr5 - sr4) / denom_ndvi, np.nan).astype(np.float32)

    denom_ndbi = sr6 + sr5
    ndbi = np.where((denom_ndbi > 1e-6) & np.isfinite(denom_ndbi), (sr6 - sr5) / denom_ndbi, np.nan).astype(np.float32)

    valid_mask = (
        inside_delhi
        & valid_qa
        & valid_sq
        & valid_dn
        & np.isfinite(lst_c)
        & (lst_c >= -30.0)
        & (lst_c <= 80.0)
        & np.isfinite(ndvi)
        & np.isfinite(ndbi)
    )

    # Save per-scene processed GeoTIFFs (LST_C, NDVI, NDBI, VALID_MASK)
    float_prof = {
        "driver": "GTiff",
        "height": ref_shape[0],
        "width": ref_shape[1],
        "count": 1,
        "dtype": "float32",
        "crs": ref_crs,
        "transform": ref_transform,
        "nodata": -9999.0,
        "compress": "lzw",
    }
    for fname, data_arr in [("LST_C.tif", lst_c), ("NDVI.tif", ndvi), ("NDBI.tif", ndbi)]:
        out_arr = np.where(valid_mask, data_arr, -9999.0).astype(np.float32)
        with rasterio.open(scene_proc_dir / fname, "w", **float_prof) as dst:
            dst.write(out_arr, 1)

    mask_prof = {**float_prof, "dtype": "uint8", "nodata": 0}
    with rasterio.open(scene_proc_dir / "VALID_MASK.tif", "w", **mask_prof) as dst:
        dst.write(valid_mask.astype(np.uint8), 1)

    # Aggregate to 1km x 1km EPSG:32643 analytical grid
    # Note: ref_crs is EPSG:32643 for Delhi WRS-2 paths 146/147
    zone_rows: list[dict[str, Any]] = []
    inv_t = ~ref_transform
    H, W = ref_shape
    for cell in grid_cells:
        c0, r1 = inv_t * (cell["cx0"], cell["cy0"])
        c1, r0 = inv_t * (cell["cx1"], cell["cy1"])
        ri0, ri1 = max(0, int(math.floor(r0))), min(H, int(math.ceil(r1)))
        ci0, ci1 = max(0, int(math.floor(c0))), min(W, int(math.ceil(c1)))
        if ri1 <= ri0 or ci1 <= ci0:
            continue

        sub_delhi = inside_delhi[ri0:ri1, ci0:ci1]
        n_delhi = int(np.sum(sub_delhi))
        if n_delhi == 0:
            continue

        sub_valid = valid_mask[ri0:ri1, ci0:ci1]
        n_valid = int(np.sum(sub_valid))
        cov = round(n_valid / n_delhi, 4)
        if n_valid == 0:
            continue

        z_lst = float(np.mean(lst_c[ri0:ri1, ci0:ci1][sub_valid]))
        z_ndvi_vals = ndvi[ri0:ri1, ci0:ci1][sub_valid]
        z_ndbi_vals = ndbi[ri0:ri1, ci0:ci1][sub_valid]
        z_ndvi = float(np.mean(z_ndvi_vals))
        z_ndbi = float(np.mean(z_ndbi_vals))
        # Mutually exclusive land-cover classes so vegetation_pct + built_up_pct <= 100%
        is_veg_px = z_ndvi_vals > NDVI_VEG_THRESHOLD
        is_built_px = (~is_veg_px) & (z_ndbi_vals > NDBI_BUILT_THRESHOLD)
        z_veg = float(np.mean(is_veg_px) * 100.0)
        z_built = float(np.mean(is_built_px) * 100.0)
        z_sq = float(np.mean(sq[ri0:ri1, ci0:ci1][sub_valid].astype(np.float64) * ST_QA_SCALE_K))

        zone_rows.append(
            {
                "zone_id": cell["zone_id"],
                "name": f"Delhi {cell['zone_id']}",
                "city": "Delhi",
                "spatial_block_id": cell["spatial_block_id"],
                "geometry": cell["wkt_4326"],
                "acquisition_date": acq_date,
                "land_surface_temp_c": round(z_lst, 3),
                "ndvi": round(z_ndvi, 4),
                "ndbi": round(z_ndbi, 4),
                "vegetation_pct": round(z_veg, 2),
                "built_up_pct": round(z_built, 2),
                "valid_pixel_coverage": cov,
                "is_synthetic": False,
                "data_source": "USGS Landsat Collection 2 Level-2 (Planetary Computer)",
                "data_quality": phase41_row["quality_category"],
                "scene_id": scene_id,
                "platform": platform,
                "st_qa_mean_k": round(z_sq, 3),
            }
        )

    pd.DataFrame(zone_rows).to_parquet(scene_proc_dir / "zones.parquet", index=False)

    proc_valid_pct = round(float(np.sum(valid_mask) / max(1, int(np.sum(inside_delhi))) * 100.0), 2)
    scene_summary = {
        "scene_id": scene_id,
        "acquisition_date": acq_date,
        "platform": platform,
        "season": phase41_row["season"],
        "crs": str(ref_crs),
        "pixel_size_m": round(abs(float(ref_transform.a)), 2),
        "shape_px": f"{ref_shape[0]}x{ref_shape[1]}",
        "phase41_valid_lst_pct": float(phase41_row["delhi_valid_lst_pct"]),
        "processed_valid_pct": proc_valid_pct,
        "coverage_diff_pct": round(proc_valid_pct - float(phase41_row["delhi_valid_lst_pct"]), 2),
        "zone_rows": len(zone_rows),
        "mean_lst_c": round(float(np.mean(lst_c[valid_mask])), 2),
        "mean_ndvi": round(float(np.mean(ndvi[valid_mask])), 3),
        "mean_ndbi": round(float(np.mean(ndbi[valid_mask])), 3),
        "status": "ok",
    }
    return scene_summary, zone_rows


def main() -> None:
    import math as _m
    globals()["math"] = _m

    pilot_ids = extract_16_pilot_scene_ids()
    with QUALITY_MANIFEST_CSV.open("r", encoding="utf-8") as f:
        qmap = {r["scene_id"]: r for r in csv.DictReader(f)}

    delhi_fc = json.loads(BOUNDARY_PATH.read_text(encoding="utf-8"))
    delhi_geom_4326 = delhi_fc["features"][0]["geometry"]
    grid_cells, delhi_geom_utm = _build_1km_grid(delhi_geom_4326)
    print(f"Pilot scenes: {len(pilot_ids)}, 1km EPSG:32643 Delhi NCT grid cells: {len(grid_cells)}")

    with httpx.Client(timeout=30.0) as client:
        sas_token = client.get(SAS_TOKEN_URL).json()["token"]

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_SCENES_DIR.mkdir(parents=True, exist_ok=True)

    summaries: list[dict[str, Any]] = []
    all_zone_rows: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []

    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = {
            pool.submit(
                process_one_scene,
                sid,
                qmap[sid],
                delhi_geom_4326,
                delhi_geom_utm,
                grid_cells,
                sas_token,
            ): sid
            for sid in pilot_ids
        }
        for fut in as_completed(futs):
            sid = futs[fut]
            try:
                summary, zrows = fut.result()
                summaries.append(summary)
                all_zone_rows.extend(zrows)
                print(f"  OK {sid}: valid={summary['processed_valid_pct']}% (P4.1={summary['phase41_valid_lst_pct']}%), zones={len(zrows)}")
            except Exception as exc:  # noqa: BLE001
                failures.append({"scene_id": sid, "error": f"{type(exc).__name__}: {exc}"})
                print(f"  FAIL {sid}: {exc}")

    summaries.sort(key=lambda r: r["acquisition_date"])
    pd.DataFrame(summaries).to_csv(SCENE_MANIFEST_CSV, index=False)

    combined_df = pd.DataFrame(all_zone_rows)
    combined_df.to_parquet(COMBINED_PARQUET, index=False)

    # Test with dataset_ingestion.py and feature_engineering.py
    ing_report = ingest_zone_observations(
        COMBINED_PARQUET,
        IngestionConfig(require_city=True, allow_synthetic=False, min_valid_pixel_coverage=0.5),
    )
    fe_pipe = UrbanHeatFeaturePipeline(FeatureEngineeringConfig(task="lst_regression", scale_features=True))
    fe_ds = fe_pipe.fit_transform(ing_report.records, require_target=True)

    proc_report = {
        "pilot_scenes_requested": len(pilot_ids),
        "pilot_scenes_succeeded": len(summaries),
        "pilot_scenes_failed": len(failures),
        "failures": failures,
        "combined_parquet_rows": len(combined_df),
        "ingestion_test": {
            "total_rows": ing_report.total_rows,
            "accepted_rows": ing_report.accepted_rows,
            "rejected_low_coverage": ing_report.rejected_low_coverage,
            "unique_zones": ing_report.unique_zones,
            "unique_dates": ing_report.unique_dates,
            "real_rows": ing_report.real_rows,
            "synthetic_rows": ing_report.synthetic_rows,
        },
        "feature_engineering_test": {
            "X_shape": list(fe_ds.X.shape),
            "feature_names": fe_ds.feature_names,
            "is_synthetic_only": fe_ds.is_synthetic_only,
        },
        "scenes": summaries,
    }
    PROCESSING_REPORT_JSON.write_text(json.dumps(proc_report, indent=2), encoding="utf-8")

    scene_rows_md = "\n".join(
        f"| `{s['scene_id']}` | {s['acquisition_date'][:10]} | {s['season']} | `{s['platform']}` | `{s['crs']}` ({s['pixel_size_m']} m) | {s['phase41_valid_lst_pct']}% | {s['processed_valid_pct']}% | {s['mean_lst_c']} °C | {s['zone_rows']} |"
        for s in summaries
    )
    md = f"""# HEATMAP AI — Phase 4.2 Delhi Genuine Landsat Pilot Data Acquisition

**Status:** {len(summaries)}/{len(pilot_ids)} pilot scenes acquired and processed ({len(failures)} failures).  
**Raw Source Data (Preserved DN + Metadata):** `ml-ai/data/raw/delhi/landsat/<scene_id>/`  
**Processed Per-Scene Data:** `ml-ai/data/processed/delhi/landsat/<scene_id>/`  
**Combined Pilot Parquet:** `ml-ai/data/processed/delhi/delhi_pilot_landsat.parquet` (**{len(combined_df)}** zone-date rows)  
**Scene Manifest:** `ml-ai/data/processed/delhi/pilot_scene_manifest.csv`

---

## 1. Official Landsat C2 L2 Calibration Applied

- **LST (°C):** `0.00341802 * ST_B10 + 149.0 - 273.15`
- **Surface Reflectance (`SR_B4`, `SR_B5`, `SR_B6`):** `0.0000275 * DN - 0.2` (clamped `[0, 1]`)
- **Valid-Pixel Mask:** `QA_PIXEL` bits 0–4 clear (`Fill`, `Dilated Cloud`, `Cirrus`, `Cloud`, `Cloud Shadow`), `ST_QA != -9999`, positive DN, physical `LST ∈ [-30, 80]°C`, and inside Delhi NCT polygon.

---

## 2. Per-Scene Quality Control Summary

| `scene_id` | Date | Season | Platform | CRS / Res | P4.1 Valid % | P4.2 Valid % | Mean LST | 1 km Zones |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: |
{scene_rows_md}

---

## 3. ML Pipeline Compatibility Verification

- **`dataset_ingestion.py`:** `PASS` — ingested `{ing_report.total_rows}` rows, accepted `{ing_report.accepted_rows}` rows (`rejected_low_coverage={ing_report.rejected_low_coverage}`), `{ing_report.unique_zones}` unique `1 km` zones across `{ing_report.unique_dates}` dates, `{ing_report.real_rows}` real rows (`0` synthetic).
- **`feature_engineering.py`:** `PASS` — `UrbanHeatFeaturePipeline(task='lst_regression')` produced `X` shape `{list(fe_ds.X.shape)}` with `is_synthetic_only={fe_ds.is_synthetic_only}`.
- **Disclaimer:** 16 pilot scenes establish pipeline readiness and genuine data quality only; they do not establish model generalization or real-world predictive accuracy.
"""
    PHASE_4_2_MD.write_text(md, encoding="utf-8")
    print("Phase 4.2 complete!")


if __name__ == "__main__":
    main()
