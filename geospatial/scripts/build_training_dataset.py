"""Build the versioned Phase 2.6 tabular training dataset (genuine data).

Sequential, memory-bounded: static features computed once and cached as
canonical-grid arrays; scenes processed one at a time and streamed to a
gzip-compressed CSV. Reproduction is by recorded permanent scene IDs.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import math
import json
import os
import subprocess
import sys
import time
import tracemalloc
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import rasterio  # noqa: E402
from rasterio.crs import CRS  # noqa: E402
from rasterio.transform import Affine  # noqa: E402
from rasterio.warp import Resampling, reproject, transform as warp_transform  # noqa: E402

from auxiliary_common import haversine_km, parse_iso_utc, temporal_features  # noqa: E402
from historical_common import projected_bbox_and_grid  # noqa: E402
from training_common import (  # noqa: E402
    DATASET_COLUMNS,
    assert_unique_keys,
    cell_id,
    intersection_fraction,
    make_canonical_grid,
    passes_quality,
    spatial_block_id,
    validate_training_schema,
    FEATURE_REGISTRY,
    PREDICTOR_ALLOWLIST,
    FORBIDDEN_PREDICTORS,
)

ROOT = Path(__file__).resolve().parents[1]
EPSG32643 = CRS.from_epsg(32643)


def _git_commit() -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(ROOT.parent), capture_output=True, text=True, timeout=10)
        return out.stdout.strip()[:12] if out.returncode == 0 else "unknown"
    except Exception:
        return "unknown"


def _warp_sums(values: np.ndarray, valid: np.ndarray, src_transform, dst_transform, dst_w: int, dst_h: int, nodata: float):
    """Area-average reproject of (values*valid) and valid mask to canonical grid."""
    vals = np.where(valid, np.nan_to_num(values.astype(np.float32)), 0.0)
    prod = vals * valid.astype(np.float32)
    sum_dst = np.zeros((dst_h, dst_w), dtype=np.float32)
    cov_dst = np.zeros((dst_h, dst_w), dtype=np.float32)
    reproject(source=prod, destination=sum_dst, src_transform=src_transform, src_crs=EPSG32643,
              dst_transform=dst_transform, dst_crs=EPSG32643, resampling=Resampling.average,
              src_nodata=nodata, dst_nodata=0.0)
    reproject(source=valid.astype(np.float32), destination=cov_dst, src_transform=src_transform, src_crs=EPSG32643,
              dst_transform=dst_transform, dst_crs=EPSG32643, resampling=Resampling.average,
              src_nodata=None, dst_nodata=0.0)
    return sum_dst, cov_dst


def _warp_mean(values, valid, src_transform, dst_transform, dst_w, dst_h, nodata):
    s, c = _warp_sums(values, valid, src_transform, dst_transform, dst_w, dst_h, nodata)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = np.where(c > 0, s / np.where(c > 0, c, 1.0), np.nan)
    return mean, c


def _chamfer_distance_m(water_mask: np.ndarray, cell_m: float = 100.0) -> np.ndarray:
    """Two-pass chamfer distance (numpy loops over rows, cheap at 100 m grid)."""
    inf = 1e18
    dist = np.where(water_mask, 0.0, inf)
    h, w = dist.shape
    diag = math_sqrt2 = float(np.sqrt(2.0))
    for r in range(h):
        for c in range(w):
            if dist[r, c] == 0.0:
                continue
            best = dist[r, c]
            if r > 0:
                best = min(best, dist[r - 1, c] + 1.0)
                if c > 0:
                    best = min(best, dist[r - 1, c - 1] + diag)
                if c + 1 < w:
                    best = min(best, dist[r - 1, c + 1] + diag)
            if c > 0:
                best = min(best, dist[r, c - 1] + 1.0)
            dist[r, c] = best
    for r in range(h - 1, -1, -1):
        for c in range(w - 1, -1, -1):
            if dist[r, c] == 0.0:
                continue
            best = dist[r, c]
            if r + 1 < h:
                best = min(best, dist[r + 1, c] + 1.0)
                if c + 1 < w:
                    best = min(best, dist[r + 1, c + 1] + diag)
                if c > 0:
                    best = min(best, dist[r + 1, c - 1] + diag)
            if c + 1 < w:
                best = min(best, dist[r, c + 1] + 1.0)
            dist[r, c] = best
    return (dist * cell_m).astype(np.float32)


def _load_sidecars(archive: Path) -> list[dict]:
    out = []
    for p in sorted(archive.glob("*/observation.json")):
        sidecar = json.loads(p.read_text(encoding="utf-8"))
        if sidecar.get("status") == "completed":
            sidecar["_scene_dir"] = str(p.parent)
            out.append(sidecar)
    out.sort(key=lambda s: s.get("acquisition_date") or "")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Phase 2.6 training dataset.")
    parser.add_argument("--training-config", default=str(ROOT / "configs" / "training_dataset.json"))
    parser.add_argument("--historical-config", default=str(ROOT / "configs" / "historical_acquisition.json"))
    parser.add_argument("--aux-config", default=str(ROOT / "configs" / "auxiliary_features.json"))
    parser.add_argument("--limit-scenes", type=int, default=0)
    parser.add_argument("--smoke-stride", type=int, default=1)
    parser.add_argument("--out-dir", default=str(ROOT / "data" / "training" / "v1"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    cfg = json.loads(Path(args.training_config).read_text(encoding="utf-8"))
    hist_cfg = json.loads(Path(args.historical_config).read_text(encoding="utf-8"))
    validate_training_schema(FEATURE_REGISTRY)
    threshold = float((cfg.get("aggregation") or {}).get("thermal_min_coverage") or 0.7)
    boundary_min = float((cfg.get("canonical_grid") or {}).get("boundary_min_fraction") or 0.5)

    proj = projected_bbox_and_grid(hist_cfg["study_area"]["bbox"])
    rect = tuple(proj["bbox_projected_m"])
    grid = make_canonical_grid(rect)
    dst_transform = Affine(100, 0, grid["origin_x"], 0, -100, grid["origin_y_top"])
    width, height = grid["width"], grid["height"]
    print(f"canonical grid {width}x{height} origin=({grid['origin_x']},{grid['origin_y_top']}) rect={rect}")

    # grid cells (centroids, lat/lon, intersection)
    xs = grid["origin_x"] + (np.arange(width) + 0.5) * 100.0
    ys = grid["origin_y_top"] - (np.arange(height) + 0.5) * 100.0
    xx, yy = np.meshgrid(xs, ys)
    lon_flat, lat_flat = warp_transform("EPSG:32643", "EPSG:4326", xx.ravel().tolist(), yy.ravel().tolist())
    lon_arr = np.array(lon_flat, dtype=np.float64).reshape(height, width)
    lat_arr = np.array(lat_flat, dtype=np.float64).reshape(height, width)

    cells = []  # (row, col, fraction)
    excluded_boundary = 0
    for r in range(height):
        for c in range(width):
            f = intersection_fraction(r, c, grid, rect)
            if f >= boundary_min:
                cells.append((r, c, f))
            else:
                excluded_boundary += 1
    cell_index = {cell_id(r, c): (r, c) for r, c, _ in cells}
    print(f"included cells={len(cells)} excluded_boundary={excluded_boundary}")

    sidecars = _load_sidecars(ROOT / "data" / "historical")
    if args.limit_scenes:
        sidecars = sidecars[: args.limit_scenes]
    weather_doc = json.loads((ROOT / "data/auxiliary/weather/weather-observations.json").read_text(encoding="utf-8"))
    weather_by_scene: dict[str, list[dict]] = {}
    for row in weather_doc.get("rows") or []:
        weather_by_scene.setdefault(row.get("scene_id") or "", []).append(row)

    if args.dry_run:
        for s in sidecars:
            print(f"PLANNED {s['scene_id']} {s['acquisition_date']} weather_rows={len(weather_by_scene.get(s['scene_id'], []))}")
        print(f"dry-run scenes={len(sidecars)} cells={len(cells)}")
        return 0

    tracemalloc.start()
    run_started = time.perf_counter()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # --- static features (computed once) ---
    aux = ROOT / "data" / "auxiliary"
    statics: dict[str, np.ndarray] = {}
    for name, fname in [("elevation_mean_m", "elevation/elevation.tif"), ("slope_mean_deg", "elevation/slope.tif"), ("relief_mean_m", "elevation/relief.tif")]:
        with rasterio.open(aux / fname) as ds:
            arr = ds.read(1)
            valid = np.isfinite(arr) & (arr != ds.nodata if ds.nodata is not None else True)
            mean, _cov = _warp_mean(arr, valid, ds.transform, dst_transform, width, height, ds.nodata if ds.nodata is not None else -9999.0)
            statics[name] = mean.astype(np.float32)
    # aspect circular
    with rasterio.open(aux / "elevation/aspect.tif") as ds:
        asp = ds.read(1).astype(np.float64)
        valid_asp = np.isfinite(asp) & (asp >= 0) & (asp < 360)
        rad = np.radians(np.where(valid_asp, asp, 0.0))
        sin_mean, sin_cov = _warp_mean(np.sin(rad), valid_asp, ds.transform, dst_transform, width, height, -9999.0)
        cos_mean, cos_cov = _warp_mean(np.cos(rad), valid_asp, ds.transform, dst_transform, width, height, -9999.0)
        sin_cov = np.where(valid_asp.any(), sin_cov, sin_cov)  # placeholder no-op clarity
        rmag = np.hypot(np.nan_to_num(sin_mean), np.nan_to_num(cos_mean))
        with np.errstate(invalid="ignore", divide="ignore"):
            statics["aspect_sin"] = np.where(rmag > 1e-6, sin_mean / np.where(rmag > 1e-6, rmag, 1.0), np.nan).astype(np.float32)
            statics["aspect_cos"] = np.where(rmag > 1e-6, cos_mean / np.where(rmag > 1e-6, rmag, 1.0), np.nan).astype(np.float32)
    # landcover fractions recomputed from categorical onto canonical grid
    with rasterio.open(aux / "landcover/landcover-2021.tif") as ds:
        # reproject nearest to canonical-aligned 10 m grid
        dst10_transform = Affine(10, 0, grid["origin_x"], 0, -10, grid["origin_y_top"])
        dst10 = np.zeros((height * 10, width * 10), dtype=np.uint8)
        reproject(source=rasterio.band(ds, 1), destination=dst10, dst_transform=dst10_transform,
                  dst_crs=EPSG32643, resampling=Resampling.nearest, dst_nodata=0)
        valid10 = dst10 != 0
        def frac(codes):
            m = np.isin(dst10, list(codes)) & valid10
            tot = aggregate_counts(valid10, 10)
            return np.where(tot > 0, aggregate_counts(m, 10) / np.where(tot > 0, tot, 1.0), np.nan).astype(np.float32)
        statics["tree_fraction"] = frac({10})
        statics["green_fraction"] = frac({10, 20, 30, 40, 90, 95})
        statics["built_fraction"] = frac({50})
        statics["water_fraction"] = frac({80})
        statics["bare_fraction"] = frac({60})
        statics["water_distance_m"] = _chamfer_distance_m(statics["water_fraction"] > 0, 100.0)
        # dominant class via block counts handled below from fracs is lossy; compute directly:
        classes = [10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 100]
        counts = np.stack([aggregate_counts(np.isin(dst10, {c}) & valid10, 10) for c in classes])
        dom_idx = np.argmax(counts, axis=0)
        total_valid = counts.sum(axis=0)
        dom = np.array(classes, dtype=np.uint8)[dom_idx]
        statics["landcover_dominant_class"] = np.where(total_valid > 0, dom, 0).astype(np.uint8)
        del dst10

    # --- per-scene aggregation, streaming writes ---
    ds_tmp = out_dir / "dataset.csv.gz.tmp"
    sub_tmp = out_dir / "development_subset.csv.gz.tmp"
    rejected_per_scene: dict[str, dict] = {}
    sensitivity = Counter()
    writer = None
    sub_writer = None
    raw_fh = open(ds_tmp, "wb")
    gz = gzip.GzipFile(filename="", mode="wb", fileobj=raw_fh, mtime=0)
    text = io.TextIOWrapper(gz, encoding="utf-8", newline="")
    writer = csv.DictWriter(text, fieldnames=DATASET_COLUMNS, extrasaction="ignore")
    writer.writeheader()
    sub_raw = open(sub_tmp, "wb")
    sub_gz = gzip.GzipFile(filename="", mode="wb", fileobj=sub_raw, mtime=0)
    sub_text = io.TextIOWrapper(sub_gz, encoding="utf-8", newline="")
    sub_writer = csv.DictWriter(sub_text, fieldnames=DATASET_COLUMNS, extrasaction="ignore")
    sub_writer.writeheader()

    row_counter = 0
    per_scene_rows: dict[str, int] = {}
    target_values: list[float] = []
    try:
        for sidecar in sidecars:
            scene_id = sidecar["scene_id"]
            sat_iso = sidecar["acquisition_date"]
            wrows = [r for r in weather_by_scene.get(scene_id, []) if parse_iso_utc(r["weather_datetime_utc"]) <= parse_iso_utc(sat_iso)]
            rej = Counter()
            tfeat = temporal_features(sat_iso) if False else None
            from auxiliary_common import temporal_features as _tf
            tf = _tf(sat_iso)
            hour_local = int((parse_iso_utc(sat_iso) + timedelta(hours=5, minutes=30)).hour)
            season = tf.get("season")
            tif_path = Path(sidecar["_scene_dir"]) / sidecar["file"]
            with rasterio.open(tif_path) as ds:
                lst = ds.read(1)
                ndvi = ds.read(2)
                ndbi = ds.read(3)
                thm = ds.read(4)
                opt = ds.read(5)
                src_tf = ds.transform
                nodata = ds.nodata if ds.nodata is not None else -9999.0
                thm_valid = (thm > 0) & np.isfinite(lst) & (lst != nodata)
                opt_valid = (opt > 0)
                lst_mean, thm_cov = _warp_mean(lst, thm_valid, src_tf, dst_transform, width, height, nodata)
                ndvi_mean, _oc1 = _warp_mean(ndvi, opt_valid & np.isfinite(ndvi) & (ndvi != nodata), src_tf, dst_transform, width, height, nodata)
                ndbi_mean, _oc2 = _warp_mean(ndbi, opt_valid & np.isfinite(ndbi) & (ndbi != nodata), src_tf, dst_transform, width, height, nodata)
                opt_cov = _oc1
            # weather assignment per cell (nearest returned coords)
            cell_lats = np.array([lat_arr[r, c] for r, c, _f in cells], dtype=np.float64)
            cell_lons = np.array([lon_arr[r, c] for r, c, _f in cells], dtype=np.float64)
            w_assign: list[int | None] = [None] * len(cells)
            w_dist: list[float | None] = [None] * len(cells)
            if wrows:
                dists = np.stack([
                    haversine_km_vec(cell_lats, cell_lons, float(w["returned_lat"]), float(w["returned_lon"]))
                    for w in wrows
                ])
                idxs = np.argmin(dists, axis=0)
                for i, wi in enumerate(idxs):
                    w_assign[i] = int(wi)
                    w_dist[i] = float(dists[wi, i])
            n_rows_scene = 0
            for i, (r, c, frac_in) in enumerate(cells):
                if args.smoke_stride > 1 and not (r % args.smoke_stride == 0 and c % args.smoke_stride == 0):
                    continue
                cov = float(thm_cov[r, c])
                if cov >= 0.5:
                    sensitivity["above_50"] += 1
                if cov >= 0.7:
                    sensitivity["above_70"] += 1
                if cov >= 0.9:
                    sensitivity["above_90"] += 1
                if not passes_quality(cov, threshold):
                    rej["thermal_coverage_below_threshold"] += 1
                    continue
                lst_val = float(lst_mean[r, c])
                if not np.isfinite(lst_val):
                    rej["missing_target"] += 1
                    continue
                wrow = wrows[w_assign[i]] if w_assign[i] is not None else None
                row = {
                    "cell_id": cell_id(r, c),
                    "grid_row": r, "grid_column": c,
                    "centroid_x_m": round(grid["origin_x"] + (c + 0.5) * 100.0, 3),
                    "centroid_y_m": round(grid["origin_y_top"] - (r + 0.5) * 100.0, 3),
                    "latitude": round(float(lat_arr[r, c]), 6), "longitude": round(float(lon_arr[r, c]), 6),
                    "study_area_id": cfg.get("study_area_id") or (hist_cfg.get("study_area") or {}).get("id"),
                    "cell_area_m2": 10000, "study_intersection_fraction": round(float(frac_in), 6),
                    "spatial_block_id": spatial_block_id(r, c),
                    "scene_id": scene_id,
                    "observation_timestamp_utc": sat_iso,
                    "observation_date": sat_iso[:10],
                    "observation_year": tf["year"], "observation_month": tf["month"],
                    "day_of_year": tf["day_of_year"], "day_of_year_sin": round(float(tf["sin_doy"]), 8),
                    "day_of_year_cos": round(float(tf["cos_doy"]), 8),
                    "acquisition_hour_local": hour_local, "season": season,
                    "observed_lst_c": round(lst_val, 4),
                    "lst_median_c": None, "lst_std_c": None,
                    "thermal_valid_fraction": round(cov, 6),
                    "optical_valid_fraction": round(float(opt_cov[r, c]), 6),
                    "ndvi_mean": (round(float(ndvi_mean[r, c]), 6) if np.isfinite(ndvi_mean[r, c]) else None),
                    "ndbi_mean": (round(float(ndbi_mean[r, c]), 6) if np.isfinite(ndbi_mean[r, c]) else None),
                    "elevation_mean_m": _f(statics["elevation_mean_m"][r, c]),
                    "slope_mean_deg": _f(statics["slope_mean_deg"][r, c]),
                    "relief_mean_m": _f(statics["relief_mean_m"][r, c]),
                    "aspect_sin": _f(statics["aspect_sin"][r, c]),
                    "aspect_cos": _f(statics["aspect_cos"][r, c]),
                    "tree_fraction": _f(statics["tree_fraction"][r, c], 6),
                    "green_fraction": _f(statics["green_fraction"][r, c], 6),
                    "built_fraction": _f(statics["built_fraction"][r, c], 6),
                    "water_fraction": _f(statics["water_fraction"][r, c], 6),
                    "bare_fraction": _f(statics["bare_fraction"][r, c], 6),
                    "water_distance_m": _f(statics["water_distance_m"][r, c], 2),
                    "landcover_dominant_class": int(statics["landcover_dominant_class"][r, c]) or None,
                    "dataset_version": cfg.get("dataset_version") or "1.0.0",
                }
                if wrow is not None:
                    wdir = wrow.get("wind_direction_10m_deg")
                    row.update({
                        "air_temperature_c": wrow.get("temperature_2m_c"),
                        "relative_humidity_pct": wrow.get("relative_humidity_2m_pct"),
                        "dew_point_c": wrow.get("dew_point_2m_c"),
                        "wind_speed_ms": wrow.get("wind_speed_10m_ms"),
                        "wind_dir_sin": (round(math.sin(math.radians(float(wdir))), 8) if wdir is not None else None),
                        "wind_dir_cos": (round(math.cos(math.radians(float(wdir))), 8) if wdir is not None else None),
                        "shortwave_radiation_wm2": wrow.get("shortwave_radiation_wm2"),
                        "precipitation_mm": wrow.get("precipitation_mm"),
                        "surface_pressure_hpa": wrow.get("surface_pressure_hpa"),
                        "cloud_cover_pct": wrow.get("cloud_cover_pct"),
                        "precip_prev_24h_mm": wrow.get("precip_prev_24h_mm"),
                        "precip_prev_72h_mm": wrow.get("precip_prev_72h_mm"),
                        "temp_prev_24h_mean_c": wrow.get("temp_prev_24h_mean_c"),
                        "radiation_prev_24h_mean_wm2": wrow.get("radiation_prev_24h_mean_wm2"),
                        "weather_location_id": f"{float(wrow['returned_lat']):.2f}_{float(wrow['returned_lon']):.2f}",
                        "weather_datetime_utc": wrow.get("weather_datetime_utc"),
                        "weather_diff_minutes": wrow.get("diff_minutes_weather_minus_satellite"),
                        "weather_distance_km": round(float(w_dist[i]), 4) if w_dist[i] is not None else None,
                    })
                writer.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in DATASET_COLUMNS})
                if row_counter % 20 == 0:
                    sub_writer.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in DATASET_COLUMNS})
                row_counter += 1
                n_rows_scene += 1
                target_values.append(lst_val)
            per_scene_rows[scene_id] = n_rows_scene
            rejected_per_scene[scene_id] = dict(rej)
            print(f"{scene_id} rows={n_rows_scene} rejected={dict(rej)}")
    finally:
        text.flush(); gz.close(); raw_fh.close()
        sub_text.flush(); sub_gz.close(); sub_raw.close()
    os.replace(ds_tmp, out_dir / "dataset.csv.gz")
    os.replace(sub_tmp, out_dir / "development_subset.csv.gz")

    elapsed = time.perf_counter() - run_started
    _cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    schema = {
        "schema_version": 1, "dataset_id": cfg.get("dataset_id"), "dataset_version": cfg.get("dataset_version"),
        "target": "observed_lst_c", "primary_key": ["cell_id", "observation_timestamp_utc"],
        "columns": FEATURE_REGISTRY, "predictor_allowlist": PREDICTOR_ALLOWLIST,
        "forbidden_predictors": sorted(FORBIDDEN_PREDICTORS),
        "storage_format": "csv.gz (pyarrow absent in geospatial venv; documented alternative)",
    }
    from historical_common import atomic_write_json as _awj
    _awj(out_dir / "schema.json", schema)
    _awj(out_dir / "feature_registry.json", {"features": FEATURE_REGISTRY})
    grid_manifest = {
        "schema_version": 1, "grid": grid,
        "study_projected_bbox_m": list(rect),
        "cells_included": len(cells), "excluded_boundary_cells": excluded_boundary,
        "boundary_min_fraction": boundary_min,
        "cell_id_format": "r{row:03d}c{col:03d} (row 0 = north)",
        "spatial_block_cells": 15, "spatial_block_m": 1500,
    }
    _awj(out_dir / "grid_manifest.json", grid_manifest)
    _awj(out_dir / "rejected_samples.json", {"per_scene": rejected_per_scene, "sensitivity": dict(sensitivity), "threshold": threshold})
    input_hashes = {s["scene_id"]: s.get("sha256") for s in sidecars}
    manifest = {
        "schema_version": 1, "dataset_id": cfg.get("dataset_id"), "dataset_version": cfg.get("dataset_version"),
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git_commit": _git_commit(), "config": cfg,
        "row_count": row_counter, "per_scene_rows": per_scene_rows,
        "input_scene_sha256": input_hashes,
        "output_sha256": {"dataset.csv.gz": _sha(out_dir / "dataset.csv.gz")},
        "elapsed_s": round(elapsed, 3), "tracemalloc_peak_bytes_python_only": peak,
        "smoke_stride": args.smoke_stride, "limit_scenes": args.limit_scenes or None,
    }
    _awj(out_dir / "dataset_manifest.json", manifest)
    tv = np.array(target_values, dtype=np.float64)
    report = {
        "schema_version": 1, "dataset_id": cfg.get("dataset_id"),
        "row_count": row_counter, "unique_cells": len({cell_id(r, c) for r, c, _ in cells}),
        "per_scene_rows": per_scene_rows, "per_year_rows": {str(y): sum(v for k, v in per_scene_rows.items() if k[11:15] == str(y)) for y in sorted({int(k[11:15]) for k in per_scene_rows})},
        "target": {"min": float(tv.min()) if tv.size else None, "max": float(tv.max()) if tv.size else None, "mean": float(tv.mean()) if tv.size else None, "std": float(tv.std()) if tv.size else None},
        "sensitivity": dict(sensitivity), "threshold_thermal_coverage": threshold,
        "elapsed_s": round(elapsed, 3), "tracemalloc_peak_bytes_python_only": peak,
        "dataset_bytes": (out_dir / "dataset.csv.gz").stat().st_size,
    }
    _awj(out_dir / "generation_report.json", report)
    # inspection sample (small, plain csv of first 200 rows via re-read is costly; sample from dev subset head)
    import gzip as _gz, csv as _csv
    with _gz.open(out_dir / "development_subset.csv.gz", "rt", encoding="utf-8", newline="") as fh:
        rows = list(_csv.DictReader(fh))[:200]
    with open(out_dir / "inspection_sample.csv", "w", encoding="utf-8", newline="") as fh:
        w = _csv.DictWriter(fh, fieldnames=DATASET_COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow(r)
    print(f"rows={row_counter} elapsed_s={elapsed:.1f} manifest={out_dir / 'dataset_manifest.json'}")
    return 0 if row_counter > 0 else 1


def _f(v, nd=4):
    return round(float(v), nd) if v is not None and np.isfinite(v) else None


def _sha(p: Path) -> str:
    from historical_common import sha256_file
    return sha256_file(p)


def aggregate_counts(mask: np.ndarray, factor: int) -> np.ndarray:
    h, w = mask.shape
    bh, bw = h // factor, w // factor
    m = mask[: bh * factor, : bw * factor].astype(np.float64)
    return m.reshape(bh, factor, bw, factor).sum(axis=(1, 3))


def haversine_km_vec(lat1, lon1, lat2, lon2):
    r = 6371.0088
    p1 = np.radians(lat1); p2 = np.radians(lat2)
    dphi = np.radians(lat2 - lat1); dl = np.radians(lon2 - lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * r * np.arcsin(np.minimum(1.0, np.sqrt(a)))


if __name__ == "__main__":
    raise SystemExit(main())
