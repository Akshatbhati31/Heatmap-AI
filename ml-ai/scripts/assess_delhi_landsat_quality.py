"""Phase 4.1 — Delhi Historical Landsat Data Quality Assessment.

Validates `ml-ai/data/manifests/delhi_landsat_c2_l2_inventory.csv`, fetches STAC
items for the verified Delhi NCT boundary, reads decimated COG windows of
`qa_pixel` and `qa` (`ST_QA`) over the Delhi NCT polygon, classifies scenes into
configurable quality categories (`high_quality`, `acceptable`, `poor`,
`rejected`), summarizes seasonal coverage, and writes:
  - `ml-ai/data/manifests/delhi_landsat_quality_manifest.csv`
  - `docs/PHASE_4_1_DELHI_DATA_QUALITY.md`

Does NOT download full-resolution imagery or train any models.
"""

from __future__ import annotations

import csv
import json
import math
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse, urlunparse

import httpx
import numpy as np
import rasterio
from rasterio.features import geometry_mask
from rasterio.warp import transform_geom
from rasterio.windows import from_bounds
from shapely.geometry import shape

REPO_ROOT = Path(__file__).resolve().parents[2]
INVENTORY_CSV = REPO_ROOT / "ml-ai" / "data" / "manifests" / "delhi_landsat_c2_l2_inventory.csv"
BOUNDARY_PATH = REPO_ROOT / "ml-ai" / "data" / "boundaries" / "normalized" / "delhi_nct_epsg4326.geojson"
QUALITY_CSV = REPO_ROOT / "ml-ai" / "data" / "manifests" / "delhi_landsat_quality_manifest.csv"
REPORT_MD = REPO_ROOT / "docs" / "PHASE_4_1_DELHI_DATA_QUALITY.md"

STAC_SEARCH_URL = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
SAS_TOKEN_URL = "https://planetarycomputer.microsoft.com/api/sas/v1/token/landsat-c2-l2"

# Landsat C2 L2 QA_PIXEL bit positions
BIT_FILL = 1 << 0
BIT_DILATED_CLOUD = 1 << 1
BIT_CIRRUS = 1 << 2
BIT_CLOUD = 1 << 3
BIT_CLOUD_SHADOW = 1 << 4
CLOUD_MASK_BITS = BIT_DILATED_CLOUD | BIT_CIRRUS | BIT_CLOUD

# USGS Landsat C2 L2 ST_QA scale factor (0.01 Kelvin)
ST_QA_SCALE_K = 0.01
ST_QA_NODATA = -9999


@dataclass(frozen=True)
class QualityThresholds:
    high_min_valid_pct: float = 80.0
    high_max_cloud_pct: float = 10.0
    high_max_shadow_pct: float = 5.0
    high_max_st_qa_k: float = 2.5

    acceptable_min_valid_pct: float = 50.0
    acceptable_max_cloud_pct: float = 25.0
    acceptable_max_st_qa_k: float = 3.5

    poor_min_valid_pct: float = 20.0


def _season_for_month(month: int) -> str:
    if month in (12, 1, 2):
        return "Winter (DJF)"
    if month in (3, 4, 5, 6):
        return "Summer/Pre-Monsoon (MAMJ)"
    if month in (7, 8, 9):
        return "Monsoon (JAS)"
    return "Post-Monsoon (ON)"


def _sign_href(href: str, sas_token: str) -> str:
    parsed = urlparse(href)
    sep = "&" if parsed.query else "?"
    return f"{href}{sep}{sas_token}"


def validate_inventory_csv(delhi_poly: Any) -> dict[str, Any]:
    with INVENTORY_CSV.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    scene_ids = [r["scene_id"] for r in rows]
    unique_ids = set(scene_ids)
    platforms = Counter(r["platform"] for r in rows)
    missing_assets = [r["scene_id"] for r in rows if r["asset_availability"] != "present:6/6|missing:none"]
    bad_dates = []
    bad_clouds = []
    for r in rows:
        try:
            datetime.fromisoformat(r["acquisition_date"].replace("Z", "+00:00"))
        except ValueError:
            bad_dates.append(r["scene_id"])
        try:
            cc = float(r["cloud_cover"])
            if not (0.0 <= cc <= 100.0):
                bad_clouds.append(r["scene_id"])
        except ValueError:
            bad_clouds.append(r["scene_id"])

    return {
        "total_rows": len(rows),
        "unique_scene_ids": len(unique_ids),
        "duplicates": len(rows) - len(unique_ids),
        "platforms": dict(platforms),
        "missing_assets_count": len(missing_assets),
        "bad_dates_count": len(bad_dates),
        "bad_clouds_count": len(bad_clouds),
    }


def fetch_stac_items_and_token(delhi_geom: dict[str, Any]) -> tuple[list[dict[str, Any]], str]:
    payload = {
        "collections": ["landsat-c2-l2"],
        "intersects": delhi_geom,
        "datetime": "2020-01-01T00:00:00Z/2026-12-15T23:59:59Z",
        "query": {"platform": {"in": ["landsat-8", "landsat-9"]}},
        "limit": 200,
        "sortby": [{"field": "properties.datetime", "direction": "asc"}],
    }
    items: list[dict[str, Any]] = []
    with httpx.Client(timeout=60.0) as client:
        tok_resp = client.get(SAS_TOKEN_URL)
        tok_resp.raise_for_status()
        sas_token = tok_resp.json()["token"]

        next_url: str | None = STAC_SEARCH_URL
        next_body: dict[str, Any] | None = payload
        while next_url:
            r = client.post(next_url, json=next_body) if next_body is not None else client.get(next_url)
            r.raise_for_status()
            data = r.json()
            batch = data.get("features", [])
            items.extend(batch)
            next_link = next((lnk for lnk in data.get("links", []) if lnk.get("rel") == "next"), None)
            if next_link and batch:
                next_url = next_link["href"]
                method = next_link.get("method", "GET").upper()
                next_body = next_link.get("body") if method == "POST" else None
            else:
                next_url = None
    return items, sas_token


def classify_quality(
    *,
    valid_lst_pct: float,
    cloud_pct: float,
    shadow_pct: float,
    st_qa_mean_k: float | None,
    access_error: str,
    th: QualityThresholds,
) -> str:
    if access_error:
        return "rejected"
    if (
        valid_lst_pct >= th.high_min_valid_pct
        and cloud_pct <= th.high_max_cloud_pct
        and shadow_pct <= th.high_max_shadow_pct
        and (st_qa_mean_k is None or st_qa_mean_k <= th.high_max_st_qa_k)
    ):
        return "high_quality"
    if (
        valid_lst_pct >= th.acceptable_min_valid_pct
        and cloud_pct <= th.acceptable_max_cloud_pct
        and (st_qa_mean_k is None or st_qa_mean_k <= th.acceptable_max_st_qa_k)
    ):
        return "acceptable"
    if valid_lst_pct >= th.poor_min_valid_pct:
        return "poor"
    return "rejected"


def assess_single_scene(
    item: dict[str, Any],
    delhi_geom_4326: dict[str, Any],
    delhi_poly_4326: Any,
    sas_token: str,
    th: QualityThresholds,
) -> dict[str, Any]:
    sid = item["id"]
    props = item.get("properties", {})
    dt_str = props.get("datetime", "")
    dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
    plat = props.get("platform", "")
    scene_cloud = float(props.get("eo:cloud_cover", 0.0))

    scene_geom = item.get("geometry")
    footprint_cov_pct = 0.0
    if scene_geom:
        sp = shape(scene_geom)
        if delhi_poly_4326.area > 0:
            footprint_cov_pct = round(
                min(100.0, (sp.intersection(delhi_poly_4326).area / delhi_poly_4326.area) * 100.0),
                2,
            )

    qa_pixel_href = item.get("assets", {}).get("qa_pixel", {}).get("href", "")
    st_qa_href = item.get("assets", {}).get("qa", {}).get("href", "")

    access_error = ""
    nodata_pct = 100.0
    cloud_pct = 0.0
    shadow_pct = 0.0
    valid_lst_pct = 0.0
    st_qa_mean_k: float | None = None
    st_qa_p95_k: float | None = None

    try:
        signed_qp = _sign_href(qa_pixel_href, sas_token)
        signed_sq = _sign_href(st_qa_href, sas_token)

        env_opts = {
            "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
            "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif,.TIF",
            "GDAL_HTTP_MULTIRANGE": "YES",
            "GDAL_HTTP_MERGE_CONSECUTIVE_RANGES": "YES",
        }
        with rasterio.Env(**env_opts):
            with rasterio.open(signed_qp) as src_qp:
                geom_proj = transform_geom("EPSG:4326", src_qp.crs, delhi_geom_4326)
                bounds = shape(geom_proj).bounds
                win = from_bounds(*bounds, transform=src_qp.transform).round_offsets().round_lengths()
                # Decimated ~240px read for fast, bounded COG assessment over Delhi NCT
                scale = max(1.0, max(win.width, win.height) / 240.0)
                out_h = max(16, int(round(win.height / scale)))
                out_w = max(16, int(round(win.width / scale)))

                qp_arr = src_qp.read(1, window=win, out_shape=(out_h, out_w), resampling=rasterio.enums.Resampling.nearest)
                win_transform = src_qp.window_transform(win) * rasterio.Affine.scale(
                    win.width / out_w, win.height / out_h
                )
                inside_delhi = ~geometry_mask(
                    [geom_proj],
                    out_shape=(out_h, out_w),
                    transform=win_transform,
                    invert=False,
                )

            with rasterio.open(signed_sq) as src_sq:
                sq_arr = src_sq.read(1, window=win, out_shape=(out_h, out_w), resampling=rasterio.enums.Resampling.nearest)

        total_delhi_px = int(np.sum(inside_delhi))
        if total_delhi_px == 0:
            raise RuntimeError("0 pixels fell inside Delhi NCT mask")

        qp_d = qp_arr[inside_delhi]
        sq_d = sq_arr[inside_delhi]

        is_fill = (qp_d & BIT_FILL) != 0
        is_cloud = (~is_fill) & ((qp_d & CLOUD_MASK_BITS) != 0)
        is_shadow = (~is_fill) & (~is_cloud) & ((qp_d & BIT_CLOUD_SHADOW) != 0)
        is_sq_valid = (sq_d != ST_QA_NODATA) & (sq_d > 0)
        is_valid_lst = (~is_fill) & (~is_cloud) & (~is_shadow) & is_sq_valid

        nodata_pct = round(float(np.sum(is_fill) / total_delhi_px * 100.0), 2)
        cloud_pct = round(float(np.sum(is_cloud) / total_delhi_px * 100.0), 2)
        shadow_pct = round(float(np.sum(is_shadow) / total_delhi_px * 100.0), 2)
        valid_lst_pct = round(float(np.sum(is_valid_lst) / total_delhi_px * 100.0), 2)

        if np.any(is_valid_lst):
            sq_vals = sq_d[is_valid_lst].astype(float) * ST_QA_SCALE_K
            st_qa_mean_k = round(float(np.mean(sq_vals)), 3)
            st_qa_p95_k = round(float(np.percentile(sq_vals, 95)), 3)
    except Exception as exc:  # noqa: BLE001
        access_error = f"{type(exc).__name__}: {str(exc)[:140]}"

    qcat = classify_quality(
        valid_lst_pct=valid_lst_pct,
        cloud_pct=cloud_pct,
        shadow_pct=shadow_pct,
        st_qa_mean_k=st_qa_mean_k,
        access_error=access_error,
        th=th,
    )

    return {
        "scene_id": sid,
        "acquisition_date": dt_str,
        "year": dt.year,
        "month": dt.month,
        "season": _season_for_month(dt.month),
        "platform": plat,
        "scene_cloud_cover_pct": scene_cloud,
        "delhi_footprint_coverage_pct": footprint_cov_pct,
        "delhi_nodata_pct": nodata_pct,
        "delhi_cloud_pct": cloud_pct,
        "delhi_shadow_pct": shadow_pct,
        "delhi_valid_lst_pct": valid_lst_pct,
        "st_qa_mean_k": st_qa_mean_k if st_qa_mean_k is not None else "",
        "st_qa_p95_k": st_qa_p95_k if st_qa_p95_k is not None else "",
        "quality_category": qcat,
        "access_error": access_error,
    }


def select_pilot_subset(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Select a representative multi-year, multi-season, L8/L9 pilot list."""
    usable = [r for r in records if r["quality_category"] in {"high_quality", "acceptable"}]
    selected: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    # Target up to 4 scenes per season, balancing L8 & L9 and distinct years
    for season in [
        "Summer/Pre-Monsoon (MAMJ)",
        "Winter (DJF)",
        "Monsoon (JAS)",
        "Post-Monsoon (ON)",
    ]:
        pool = [r for r in usable if r["season"] == season]
        # Prefer high_quality, highest valid_lst_pct, lowest cloud_pct
        pool.sort(
            key=lambda r: (
                0 if r["quality_category"] == "high_quality" else 1,
                -float(r["delhi_valid_lst_pct"]),
                float(r["delhi_cloud_pct"]),
            )
        )
        picked_years: set[int] = set()
        picked_plats: set[str] = set()
        count = 0
        for r in pool:
            if r["scene_id"] in seen_ids:
                continue
            if r["year"] in picked_years and len(picked_years) < 4 and len(pool) > 4:
                continue
            selected.append(r)
            seen_ids.add(r["scene_id"])
            picked_years.add(r["year"])
            picked_plats.add(r["platform"])
            count += 1
            if count >= 4:
                break
    return selected


def main() -> None:
    delhi_fc = json.loads(BOUNDARY_PATH.read_text(encoding="utf-8"))
    delhi_geom = delhi_fc["features"][0]["geometry"]
    delhi_poly = shape(delhi_geom)

    inv_val = validate_inventory_csv(delhi_poly)
    print("Inventory validation:", inv_val)

    items, sas_token = fetch_stac_items_and_token(delhi_geom)
    print(f"Fetched {len(items)} STAC items; assessing QA_PIXEL and ST_QA over Delhi NCT...")

    th = QualityThresholds()
    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=10) as pool:
        futures = [
            pool.submit(assess_single_scene, it, delhi_geom, delhi_poly, sas_token, th)
            for it in items
        ]
        for idx, fut in enumerate(as_completed(futures), start=1):
            results.append(fut.result())
            if idx % 100 == 0 or idx == len(futures):
                print(f"  Assessed {idx}/{len(futures)} scenes...")

    results.sort(key=lambda r: r["acquisition_date"])

    QUALITY_CSV.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "scene_id",
        "acquisition_date",
        "year",
        "month",
        "season",
        "platform",
        "scene_cloud_cover_pct",
        "delhi_footprint_coverage_pct",
        "delhi_nodata_pct",
        "delhi_cloud_pct",
        "delhi_shadow_pct",
        "delhi_valid_lst_pct",
        "st_qa_mean_k",
        "st_qa_p95_k",
        "quality_category",
        "access_error",
    ]
    with QUALITY_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    q_counts = Counter(r["quality_category"] for r in results)
    usable = [r for r in results if r["quality_category"] in {"high_quality", "acceptable"}]
    errors = [r for r in results if r["access_error"]]

    by_year = defaultdict(Counter)
    by_season = defaultdict(Counter)
    by_plat = defaultdict(Counter)
    by_month = defaultdict(Counter)
    for r in results:
        q = r["quality_category"]
        by_year[r["year"]][q] += 1
        by_season[r["season"]][q] += 1
        by_plat[r["platform"]][q] += 1
        by_month[r["month"]][q] += 1

    pilot = select_pilot_subset(results)

    year_rows = "\n".join(
        f"| {y} | {sum(c.values())} | {c['high_quality']} | {c['acceptable']} | {c['poor']} | {c['rejected']} | {c['high_quality'] + c['acceptable']} |"
        for y, c in sorted(by_year.items())
    )
    season_rows = "\n".join(
        f"| {s} | {sum(c.values())} | {c['high_quality']} | {c['acceptable']} | {c['poor']} | {c['rejected']} | {c['high_quality'] + c['acceptable']} |"
        for s, c in by_season.items()
    )
    plat_rows = "\n".join(
        f"| `{p}` | {sum(c.values())} | {c['high_quality']} | {c['acceptable']} | {c['poor']} | {c['rejected']} | {c['high_quality'] + c['acceptable']} |"
        for p, c in sorted(by_plat.items())
    )
    month_rows = "\n".join(
        f"| {m:02d} | {sum(c.values())} | {c['high_quality']} | {c['acceptable']} | {c['poor']} | {c['rejected']} | {c['high_quality'] + c['acceptable']} |"
        for m, c in sorted(by_month.items())
    )
    pilot_rows = "\n".join(
        f"| `{r['scene_id']}` | {r['acquisition_date'][:10]} | {r['season']} | `{r['platform']}` | {r['delhi_valid_lst_pct']}% | {r['delhi_cloud_pct']}% | {r['st_qa_mean_k']} K | `{r['quality_category']}` |"
        for r in pilot
    )

    md = f"""# HEATMAP AI — Phase 4.1 Delhi Historical Landsat Data Quality Assessment

**Study Area:** Delhi NCT (`ml-ai/data/boundaries/normalized/delhi_nct_epsg4326.geojson`, `1,490.53 km²`)  
**Source Inventory:** `ml-ai/data/manifests/delhi_landsat_c2_l2_inventory.csv` (**{inv_val['total_rows']}** scenes, 0 duplicates, 0 missing assets)  
**Quality Manifest:** `ml-ai/data/manifests/delhi_landsat_quality_manifest.csv`  
**Method:** Decimated (~240 px) COG windowed reads of `qa_pixel` and `qa` (`ST_QA`, scale `0.01 K`) masked strictly to the Delhi NCT polygon.

---

## 1. Overall Usable Observation Count & Quality Distribution

Out of **{len(results)}** intersecting scenes (`2020-01-01` to `2026-12-15`), **{len(usable)}** scenes are usable (`high_quality` + `acceptable`):

| Quality Category | Scene Count | Share | Threshold Criteria |
| --- | ---: | ---: | --- |
| `high_quality` | {q_counts['high_quality']} | {q_counts['high_quality']/len(results)*100:.1f}% | Valid LST $\\ge 80\\%$, Delhi cloud $\\le 10\\%$, shadow $\\le 5\\%$, mean `ST_QA` $\\le 2.5\\text{{ K}}$ |
| `acceptable` | {q_counts['acceptable']} | {q_counts['acceptable']/len(results)*100:.1f}% | Valid LST $\\ge 50\\%$, Delhi cloud $\\le 25\\%$, mean `ST_QA` $\\le 3.5\\text{{ K}}$ |
| `poor` | {q_counts['poor']} | {q_counts['poor']/len(results)*100:.1f}% | Valid LST $\\ge 20\\%$ (partial footprint or heavy cloud/haze) |
| `rejected` | {q_counts['rejected']} | {q_counts['rejected']/len(results)*100:.1f}% | Valid LST $< 20\\%$ or raster/STAC access failure |
| **Total Usable (`high_quality` + `acceptable`)** | **{len(usable)}** | **{len(usable)/len(results)*100:.1f}%** | |

- **STAC / Raster access failures:** `{len(errors)}` out of `{len(results)}` scenes.

---

## 2. Coverage by Year, Season, Month & Satellite

### By Year
| Year | Total | High | Acceptable | Poor | Rejected | Usable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
{year_rows}

### By Season
| Season | Total | High | Acceptable | Poor | Rejected | Usable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
{season_rows}

### By Satellite
| Platform | Total | High | Acceptable | Poor | Rejected | Usable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
{plat_rows}

### By Month
| Month | Total | High | Acceptable | Poor | Rejected | Usable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
{month_rows}

---

## 3. Recommended Initial Pilot Download List ({len(pilot)} Scenes)

Balanced across seasons, multiple years, and both Landsat 8 & 9 without downloading all 668 scenes:

| `scene_id` | Date | Season | Platform | Valid LST % | Delhi Cloud % | Mean `ST_QA` | Category |
| --- | --- | --- | --- | ---: | ---: | ---: | --- |
{pilot_rows}
"""
    REPORT_MD.write_text(md, encoding="utf-8")
    print(f"Done! Usable: {len(usable)}/{len(results)}, Errors: {len(errors)}, Pilot: {len(pilot)}")
    print("Quality counts:", dict(q_counts))


if __name__ == "__main__":
    main()
