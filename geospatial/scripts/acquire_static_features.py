"""Acquire bounded Copernicus DEM + ESA WorldCover static features (Phase 2.5).

DEM (cop-dem-glo-30) and WorldCover 2021 (esa-worldcover) windows over
the study area via Planetary Computer STAC signing + rasterio COG reads.
DEM derivatives (slope/aspect/relief) are computed in EPSG:32643 metres.
WorldCover fractions are 100 m area aggregations; water distance uses a
numpy chamfer two-pass transform (no scipy dependency).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx  # noqa: E402
import numpy as np  # noqa: E402
import rasterio  # noqa: E402
from rasterio.enums import Resampling  # noqa: E402
from rasterio.warp import reproject, transform_bounds  # noqa: E402

from auxiliary_common import WORLDCOVER_CLASSES, load_aux_config, validate_class_codes  # noqa: E402
from historical_common import (  # noqa: E402
    STAC_BASE,
    atomic_write_json,
    projected_bbox_and_grid,
    redact_obj,
    search_all,
    sha256_file,
    signed_urls_for_item,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "configs" / "auxiliary_features.json"
AUX_DIR = ROOT / "data" / "auxiliary"
NODATA_F = -9999.0


def _git_commit() -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(ROOT.parent), capture_output=True, text=True, timeout=10)
        return out.stdout.strip()[:12] if out.returncode == 0 else "unknown"
    except Exception:
        return "unknown"


async def _search_first(client, collection: str, bbox: list, contains: str | None = None) -> dict:
    body = {"collections": [collection], "bbox": list(bbox), "limit": 100}
    items = await search_all(client, f"{STAC_BASE}/search", body, max_pages=5)
    if not items:
        raise RuntimeError(f"no items found in {collection} intersecting study bbox")
    if contains:
        for it in items:
            if contains in str(it.get("id") or ""):
                return it
    return items[0]


def _read_window(signed_href: str, bbox4326: list, categorical: bool = False):
    with rasterio.open(signed_href) as ds:
        win = rasterio.windows.from_bounds(*bbox4326, transform=ds.transform)
        win = win.round_offsets().round_lengths()
        arr = ds.read(1, window=win)
        return arr, ds.crs, ds.window_transform(win), ds.nodata, win


def _reproject(arr, src_crs, src_transform, dst_crs, dst_transform, dst_shape, resampling, src_nodata=None, dst_nodata=NODATA_F):
    dst = np.full(dst_shape, dst_nodata, dtype=arr.dtype if arr.dtype != np.uint8 else np.uint8)
    reproject(
        source=arr, destination=dst,
        src_transform=src_transform, src_crs=src_crs,
        dst_transform=dst_transform, dst_crs=dst_crs,
        resampling=resampling, src_nodata=src_nodata, dst_nodata=dst_nodata,
    )
    return dst


def _dst_grid(bbox4326: list, cell_m: float):
    proj = projected_bbox_and_grid(bbox4326)
    left, bottom, right, top = proj["bbox_projected_m"]
    origin_x = math.floor(left / cell_m) * cell_m
    origin_y = math.ceil(top / cell_m) * cell_m
    width = int(math.ceil((right - origin_x) / cell_m))
    height = int(math.ceil((origin_y - bottom) / cell_m))
    from rasterio.transform import Affine
    return Affine(cell_m, 0, origin_x, 0, -cell_m, origin_y), height, width, proj


def _slope_aspect_relief(elev: np.ndarray, valid: np.ndarray, cell: float):
    dzdy, dzdx = np.gradient(np.where(valid, elev, 0.0), cell, cell)
    slope = np.degrees(np.arctan(np.hypot(dzdx, dzdy))).astype(np.float32)
    aspect = (90.0 - np.degrees(np.arctan2(dzdy, -dzdx))) % 360.0
    aspect = np.where(np.hypot(dzdx, dzdy) > 1e-9, aspect, -1.0).astype(np.float32)
    # local relief proxy: std in 5x5 window via integral images
    vals = np.where(valid, elev, 0.0).astype(np.float64)
    w = valid.astype(np.float64)
    def box_sum(a):
        pad = np.pad(a, ((2, 2), (2, 2)), mode="edge")
        integ = pad.cumsum(0).cumsum(1)
        integ = np.pad(integ, ((1, 0), (1, 0)))
        return integ[5:, 5:] - integ[:-5, 5:] - integ[5:, :-5] + integ[:-5, :-5]
    count = box_sum(w)
    mean = np.where(count > 0, box_sum(vals) / np.maximum(count, 1), 0.0)
    var = np.where(count > 0, box_sum(vals * vals) / np.maximum(count, 1) - mean ** 2, 0.0)
    relief = np.sqrt(np.maximum(var, 0)).astype(np.float32)
    return slope, aspect.astype(np.float32), relief


def _chamfer_distance_m(water_mask: np.ndarray, cell_m: float) -> np.ndarray:
    """Two-pass chamfer distance (weights 1, sqrt(2)) in metres."""
    inf = 1e9
    dist = np.where(water_mask, 0.0, inf)
    h, w = dist.shape
    for y in range(h):
        row = dist[y]
        for x in range(w):
            if row[x] == 0:
                continue
            best = row[x]
            if x > 0:
                best = min(best, row[x - 1] + 1.0)
            if y > 0:
                best = min(best, dist[y - 1, x] + 1.0)
                if x > 0:
                    best = min(best, dist[y - 1, x - 1] + math.sqrt(2))
                if x + 1 < w:
                    best = min(best, dist[y - 1, x + 1] + math.sqrt(2))
            row[x] = best
    for y in range(h - 1, -1, -1):
        row = dist[y]
        for x in range(w - 1, -1, -1):
            if row[x] == 0:
                continue
            best = row[x]
            if x + 1 < w:
                best = min(best, row[x + 1] + 1.0)
            if y + 1 < h:
                best = min(best, dist[y + 1, x] + 1.0)
                if x + 1 < w:
                    best = min(best, dist[y + 1, x + 1] + math.sqrt(2))
                if x > 0:
                    best = min(best, dist[y + 1, x - 1] + math.sqrt(2))
            row[x] = best
    return (dist * cell_m).astype(np.float32)


def _write_tif(path: Path, arr: np.ndarray, crs, transform, nodata=NODATA_F, dtype=None, descriptions=None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp.tif")
    profile = {"driver": "GTiff", "height": arr.shape[-2], "width": arr.shape[-1],
               "count": arr.shape[0] if arr.ndim == 3 else 1, "dtype": dtype or str(arr.dtype),
               "crs": crs, "transform": transform, "compress": "deflate", "nodata": nodata}
    with rasterio.open(tmp, "w", **profile) as dst:
        if arr.ndim == 3:
            dst.write(arr)
            for i, desc in enumerate(descriptions or [], start=1):
                dst.set_band_description(i, desc)
        else:
            dst.write(arr, 1)
            if descriptions:
                dst.set_band_description(1, descriptions[0])
    os.replace(tmp, path)


async def _run(args) -> int:
    cfg = load_aux_config(args.config)
    bbox = cfg["study_area"]["bbox"]
    started = time.perf_counter()
    timeout = float((cfg.get("resources") or {}).get("timeout_seconds") or 30)
    elev_dir = AUX_DIR / "elevation"
    lc_dir = AUX_DIR / "landcover"
    elev_dir.mkdir(parents=True, exist_ok=True)
    lc_dir.mkdir(parents=True, exist_ok=True)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        dem_item = await _search_first(client, cfg["elevation"]["collection"], bbox)
        dem_signed = await signed_urls_for_item(client, dem_item, cfg["elevation"]["collection"])
        wc_item = await _search_first(client, cfg["landcover"]["collection"], bbox, contains=cfg["landcover"].get("expected_item_contains") or "2021")
        wc_signed = await signed_urls_for_item(client, wc_item, cfg["landcover"]["collection"])

    # --- DEM ---
    dem_arr, dem_crs, dem_tf, dem_nodata, _win = await asyncio.to_thread(_read_window, dem_signed["data"], bbox)
    src_nodata = dem_nodata
    valid_src = np.isfinite(dem_arr) & (dem_arr != src_nodata if src_nodata is not None else True) & (dem_arr > -500)
    dst_tf30, h30, w30, proj = _dst_grid(bbox, 30.0)
    elev30 = _reproject(np.where(valid_src, dem_arr, -9999.0).astype(np.float32), dem_crs, dem_tf,
                        "EPSG:32643", dst_tf30, (h30, w30), Resampling.bilinear, src_nodata=-9999.0, dst_nodata=NODATA_F)
    valid30 = np.isfinite(elev30) & (elev30 != NODATA_F)
    slope, aspect, relief = _slope_aspect_relief(np.where(valid30, elev30, 0.0), valid30, 30.0)
    slope = np.where(valid30, slope, NODATA_F).astype(np.float32)
    aspect = np.where(valid30, aspect, NODATA_F).astype(np.float32)
    relief = np.where(valid30, relief, NODATA_F).astype(np.float32)
    dem_files = {}
    for name, arr, desc in [("elevation", elev30, "elevation_m_dsm"), ("slope", slope, "slope_deg"),
                            ("aspect", aspect, "aspect_deg_flat_minus1"), ("relief", relief, "local_relief_std_5x5_m")]:
        p = elev_dir / f"{name}.tif"
        _write_tif(p, arr.astype(np.float32), "EPSG:32643", dst_tf30, descriptions=[desc])
        dem_files[name] = {"file": p.name, "sha256": sha256_file(p), "bytes": p.stat().st_size}
    elevation_sidecar = {
        "schema_version": 1, "dataset_id": cfg.get("dataset_id"),
        "collection": cfg["elevation"]["collection"], "tile_id": dem_item.get("id"),
        "asset_key": cfg["elevation"]["asset_key"], "item_datetime": (dem_item.get("properties") or {}).get("datetime"),
        "product_note": "Copernicus DEM GLO-30 DSM (surface incl. buildings/vegetation), NOT bare-earth. Vertical datum as published by provider.",
        "crs": "EPSG:32643", "cell_m": 30.0, "units": "metres",
        "valid_coverage_pct": round(float(valid30.mean() * 100), 3),
        "min_m": float(elev30[valid30].min()) if valid30.any() else None,
        "max_m": float(elev30[valid30].max()) if valid30.any() else None,
        "mean_m": float(elev30[valid30].mean()) if valid30.any() else None,
        "projected_bbox": proj, "files": dem_files,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    atomic_write_json(elev_dir / "elevation.json", redact_obj(elevation_sidecar))

    # --- WorldCover ---
    wc_arr, wc_crs, wc_tf, wc_nodata, _win2 = await asyncio.to_thread(_read_window, wc_signed[cfg["landcover"]["asset_key"]], bbox, categorical=True)
    codes = validate_class_codes(set(np.unique(wc_arr).tolist()) - ({int(wc_nodata)} if wc_nodata is not None else set()))
    dst_tf10, h10, w10, _proj = _dst_grid(bbox, 10.0)
    wc10 = _reproject(wc_arr.astype(np.uint8), wc_crs, wc_tf, "EPSG:32643", dst_tf10, (h10, w10), Resampling.nearest, src_nodata=wc_nodata, dst_nodata=0)
    lc_path = lc_dir / "landcover-2021.tif"
    _write_tif(lc_path, wc10.astype(np.uint8), "EPSG:32643", dst_tf10, nodata=0, descriptions=["worldcover_2021_class"])
    # 100 m fractions by 10x10 block area aggregation + water distance
    bh, bw = h10 // 10 * 10, w10 // 10 * 10
    blocks = wc10[:bh, :bw].reshape(bh // 10, 10, bw // 10, 10)
    def frac(cls_set):
        mask = np.isin(blocks, list(cls_set))
        return mask.mean(axis=(1, 3)).astype(np.float32)
    tree_f = frac({10}); green_f = frac({10, 20, 30, 40, 90, 95}); built_f = frac({50}); water_f = frac({80}); bare_f = frac({60})
    water_dist = _chamfer_distance_m(water_f > 0, 100.0)
    frac_arr = np.stack([tree_f, green_f, built_f, water_f, bare_f, water_dist])
    dst_tf100 = rasterio.transform.Affine(100.0, 0, dst_tf10.c, 0, -100.0, dst_tf10.f)
    frac_path = lc_dir / "landcover-fractions-100m.tif"
    _write_tif(frac_path, frac_arr, "EPSG:32643", dst_tf100,
               descriptions=["tree_fraction", "green_fraction", "built_up_fraction", "water_fraction", "bare_fraction", "water_distance_m"])
    total_px = int(np.count_nonzero(wc10))
    class_counts = {str(int(k)): int((wc10 == k).sum()) for k in sorted(codes) if int(k) != 0}
    landcover_sidecar = {
        "schema_version": 1, "dataset_id": cfg.get("dataset_id"),
        "collection": cfg["landcover"]["collection"], "tile_id": wc_item.get("id"),
        "asset_key": cfg["landcover"]["asset_key"], "year": cfg["landcover"].get("year"),
        "attribution": "ESA WorldCover 2021, ESA WorldCover project (esa-worldcover.org)",
        "baseline_note": "2021 baseline may not reflect 2022-2026 development; not per-date verified land cover.",
        "classes_present": {str(k): WORLDCOVER_CLASSES[k] for k in sorted(codes)},
        "class_pixel_counts_10m": class_counts,
        "class_fractions_10m": {k: round(v / total_px, 6) if total_px else 0.0 for k, v in class_counts.items()},
        "files": {
            "landcover_10m": {"file": lc_path.name, "sha256": sha256_file(lc_path), "bytes": lc_path.stat().st_size},
            "fractions_100m": {"file": frac_path.name, "sha256": sha256_file(frac_path), "bytes": frac_path.stat().st_size},
        },
        "grid_100m": {"origin": [dst_tf100.c, dst_tf100.f], "cell_m": 100, "width": frac_arr.shape[2], "height": frac_arr.shape[1]},
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    atomic_write_json(lc_dir / "landcover.json", redact_obj(landcover_sidecar))
    elapsed = time.perf_counter() - started
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    manifest = {
        "schema_version": 1, "dataset_id": cfg.get("dataset_id"),
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git_commit": _git_commit(), "config": redact_obj(cfg),
        "elevation": elevation_sidecar, "landcover": landcover_sidecar,
        "elapsed_s": round(elapsed, 3),
    }
    out = ROOT / "data" / "manifests" / f"auxiliary-static-{ts}.json"
    atomic_write_json(out, redact_obj(manifest))
    print(f"DEM tile={dem_item.get('id')} elev_range={elevation_sidecar['min_m']:.1f}..{elevation_sidecar['max_m']:.1f} valid%={elevation_sidecar['valid_coverage_pct']}")
    print(f"WorldCover item={wc_item.get('id')} classes={sorted(codes)} manifest={out} elapsed_s={elapsed:.1f}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Acquire bounded DEM + WorldCover static features.")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    args = parser.parse_args()
    return asyncio.run(_run(args))


if __name__ == "__main__":
    raise SystemExit(main())
