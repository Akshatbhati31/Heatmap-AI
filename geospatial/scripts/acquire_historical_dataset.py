"""Acquire selected historical Landsat observations (Phase 2.4).

Reproduces observations by permanent scene ID from a selection file
(never a fresh lowest-cloud search). Per scene: exact STAC item fetch,
validated processing (Landsat-only baseline), quality gate, compressed
GeoTIFF + sidecar written atomically, sidecar last = completion marker.
Sentinel-2 pairing within +/-match_days is recorded as metadata only
(signed temporal difference), never used for processing.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import time
import tracemalloc
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx  # noqa: E402
import numpy as np  # noqa: E402
import rasterio  # noqa: E402

from historical_common import (  # noqa: E402
    LANDSAT_COLLECTION,
    SENTINEL2_COLLECTION,
    STAC_BASE,
    atomic_write_json,
    fetch_item,
    load_config,
    projected_bbox_and_grid,
    quality_gate,
    redact_obj,
    resource_stop_reason,
    search_all,
    sha256_file,
    sidecar_state,
    signed_temporal_diff_days,
    signed_urls_for_item,
    summarise_item,
)

from app.services.acquisition import (  # noqa: E402
    AcquisitionResult,
    BoundingBox,
    validate_stac_item,
)
from app.services.processing import process_acquired_data  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "configs" / "historical_acquisition.json"
ARCHIVE_DIR = ROOT / "data" / "historical"


def _git_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=str(ROOT.parent), capture_output=True, text=True, timeout=10
        )
        return out.stdout.strip()[:12] if out.returncode == 0 else "unknown"
    except Exception:
        return "unknown"


async def _find_s2_pairing(client, cfg: dict, landsat_dt_iso: str, bbox: list) -> dict | None:
    """Lowest-cloud S2 scene within +/-match_days; metadata only."""
    days = int((cfg.get("sentinel2") or {}).get("match_days") or 7)
    centre = datetime.fromisoformat(landsat_dt_iso.replace("Z", "+00:00"))
    start = (centre - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    end = (centre + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    body = {
        "collections": [SENTINEL2_COLLECTION],
        "bbox": list(bbox),
        "datetime": f"{start}/{end}",
        "query": {"eo:cloud_cover": {"lte": 40.0}},
        "limit": 100,
    }
    items = await search_all(client, f"{STAC_BASE}/search", body, max_pages=3)
    if not items:
        return None
    def cloud(it):
        v = (it.get("properties") or {}).get("eo:cloud_cover")
        return float(v) if v is not None else 999.0
    best = min(items, key=lambda it: (cloud(it), it.get("id") or ""))
    props = best.get("properties") or {}
    return {
        "scene_id": best.get("id"),
        "datetime": props.get("datetime"),
        "cloud_cover_pct": props.get("eo:cloud_cover"),
        "s2_processing_baseline": props.get("s2:processing_baseline"),
        "signed_temporal_diff_days": round(signed_temporal_diff_days(landsat_dt_iso, str(props.get("datetime"))), 4),
        "sensor": "sentinel-2-l2a",
    }


def _band_calibration(scene) -> dict:
    out = {}
    for role, band in (scene.bands or {}).items():
        r = band.raster
        out[role] = {
            "asset_key": band.asset_key,
            "scale": r.scale,
            "offset": r.offset,
            "nodata": r.nodata,
            "resolution_m": r.resolution_m,
            "data_type": r.data_type,
        }
    return out


def _write_geotiff(tmp_path: Path, processed, tags: dict) -> None:
    lst = np.where(np.isfinite(processed.lst_c), processed.lst_c, -9999.0).astype(np.float32)
    ndvi = np.where(np.isfinite(processed.ndvi), processed.ndvi, -9999.0).astype(np.float32)
    ndbi = np.where(np.isfinite(processed.ndbi), processed.ndbi, -9999.0).astype(np.float32)
    thm = processed.thermal_valid_mask.astype(np.uint8)
    opt = processed.optical_valid_mask.astype(np.uint8)
    profile = {
        "driver": "GTiff",
        "height": int(processed.height),
        "width": int(processed.width),
        "count": 5,
        "dtype": "float32",
        "crs": processed.crs,
        "transform": processed.transform,
        "compress": "deflate",
        "nodata": -9999.0,
    }
    with rasterio.open(tmp_path, "w", **profile) as dst:
        dst.write(lst, 1)
        dst.write(ndvi, 2)
        dst.write(ndbi, 3)
        dst.write(thm, 4)
        dst.write(opt, 5)
        dst.set_band_description(1, "land_surface_temp_c")
        dst.set_band_description(2, "ndvi")
        dst.set_band_description(3, "ndbi")
        dst.set_band_description(4, "thermal_valid_mask")
        dst.set_band_description(5, "optical_valid_mask")
        dst.update_tags(**tags)


async def acquire_one(client, cfg: dict, entry: dict, scene_dir: Path, reprocess: bool) -> dict:
    scene_id = entry["scene_id"]
    state = sidecar_state(scene_dir)
    if state == "completed" and not reprocess:
        return {"scene_id": scene_id, "status": "skipped-completed"}
    scene_dir.mkdir(parents=True, exist_ok=True)
    bbox = cfg["study_area"]["bbox"]
    retries = int((cfg.get("resources") or {}).get("retries") or 3)
    backoff = float((cfg.get("resources") or {}).get("backoff_seconds") or 2)
    last_exc: Exception | None = None
    for attempt in range(retries):
        try:
            item = await fetch_item(client, LANDSAT_COLLECTION, scene_id)
            summary = summarise_item(item, bbox)
            if not summary["has_required_assets"]:
                sidecar = {"schema_version": 1, "scene_id": scene_id, "status": "failed_permanent",
                           "error": f"missing-required-asset: {summary['missing_required']}"}
                atomic_write_json(scene_dir / "observation.json", sidecar)
                return {"scene_id": scene_id, "status": "failed_permanent"}
            signed = await signed_urls_for_item(client, item, LANDSAT_COLLECTION)
            scene = validate_stac_item(item, LANDSAT_COLLECTION, signed)
            pairing = None
            if (cfg.get("sentinel2") or {}).get("enabled", True):
                try:
                    pairing = await _find_s2_pairing(client, cfg, scene.acquisition_date, bbox)
                except Exception:
                    pairing = None
            acquisition = AcquisitionResult(
                city=cfg.get("dataset_id") or "historical",
                aoi_bbox=BoundingBox(west=bbox[0], south=bbox[1], east=bbox[2], north=bbox[3]),
                requested_start=str(scene.acquisition_date)[:10],
                requested_end=str(scene.acquisition_date)[:10],
                primary_scene=scene,
                supplemental_scene=None,
            )
            max_dim = int((cfg.get("resources") or {}).get("window_max_dim") or 1024)
            started = time.perf_counter()
            processed = process_acquired_data(acquisition, max_dim=max_dim)
            duration = time.perf_counter() - started
            min_cov = float((cfg.get("quality") or {}).get("min_valid_coverage_pct") or 50.0)
            if not quality_gate(processed.quality_counts, min_cov):
                sidecar = {
                    "schema_version": 1, "scene_id": scene_id, "status": "rejected",
                    "reason": f"thermal_valid_pct below {min_cov}", "quality_counts": processed.quality_counts,
                    "acquisition_date": scene.acquisition_date, "sentinel2_pairing": pairing,
                }
                atomic_write_json(scene_dir / "observation.json", sidecar)
                return {"scene_id": scene_id, "status": "rejected"}
            final_name = f"{scene_id}.tif"
            tmp_path = scene_dir / f".tmp-{scene_id}.tif"
            tags = {
                "scene_id": scene_id,
                "acquisition_date": str(scene.acquisition_date),
                "sensor": "landsat-c2-l2",
                "units": "band1 degC; band2 ndvi; band3 ndbi; band4 thermal_valid; band5 optical_valid",
                "nodata": "-9999 (float bands)",
                "calibration": "Landsat C2 L2 ST/SR scale+offset from STAC raster:bands (no double calibration)",
            }
            _write_geotiff(tmp_path, processed, tags)
            digest = sha256_file(tmp_path)
            os.replace(tmp_path, scene_dir / final_name)
            sidecar = {
                "schema_version": 1,
                "dataset_id": cfg.get("dataset_id"),
                "study_area_id": (cfg.get("study_area") or {}).get("id"),
                "status": "completed",
                "scene_id": scene_id,
                "file": final_name,
                "sha256": digest,
                "bytes": (scene_dir / final_name).stat().st_size,
                "duration_s": round(duration, 3),
                "acquisition_date": scene.acquisition_date,
                "cloud_cover_pct": scene.cloud_cover_pct,
                "platform": scene.platform,
                "collection": LANDSAT_COLLECTION,
                "level": "Collection 2 Level-2",
                "science_quality_status": processed.science_quality_status,
                "warnings": list(processed.warnings),
                "quality_counts": processed.quality_counts,
                "optical_acquisition_date": processed.optical_acquisition_date,
                "temporal_diff_days": processed.temporal_diff_days,
                "sentinel2_pairing": pairing,
                "spatial": {
                    "crs": str(processed.crs),
                    "transform": list(processed.transform)[:9],
                    "width": int(processed.width),
                    "height": int(processed.height),
                    "processing_resolution_m": processed.processing_resolution_m,
                    "thermal_native_resolution_m": processed.thermal_native_resolution_m,
                },
                "calibration": _band_calibration(scene),
                "assets": sorted((scene.bands or {}).keys()),
                "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            atomic_write_json(scene_dir / "observation.json", redact_obj(sidecar))
            return {"scene_id": scene_id, "status": "completed", "duration_s": round(duration, 3)}
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code if exc.response is not None else 0
            last_exc = exc
            if code < 500:
                sidecar = {"schema_version": 1, "scene_id": scene_id, "status": "failed_permanent",
                           "error": f"HTTP {code}: {exc}"}
                atomic_write_json(scene_dir / "observation.json", sidecar)
                return {"scene_id": scene_id, "status": "failed_permanent"}
            await asyncio.sleep(backoff * (2 ** attempt))
        except (httpx.TimeoutException, httpx.ConnectError, httpx.ReadError) as exc:
            last_exc = exc
            await asyncio.sleep(backoff * (2 ** attempt))
        except Exception as exc:  # validation/processing errors are permanent for this scene id
            sidecar = {"schema_version": 1, "scene_id": scene_id, "status": "failed_permanent",
                       "error": f"{type(exc).__name__}: {exc}"}
            atomic_write_json(scene_dir / "observation.json", sidecar)
            return {"scene_id": scene_id, "status": "failed_permanent"}
    sidecar = {"schema_version": 1, "scene_id": scene_id, "status": "failed",
               "error": f"transient failures after {retries} attempts: {type(last_exc).__name__ if last_exc else 'unknown'}"}
    atomic_write_json(scene_dir / "observation.json", sidecar)
    return {"scene_id": scene_id, "status": "failed"}


def _load_selected(path: Path) -> list[dict]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    if isinstance(data.get("selected"), list):
        return data["selected"]
    if isinstance(data.get("selection", {}).get("selected"), list):
        return data["selection"]["selected"]
    if isinstance(data.get("selected_scene_ids"), list):
        return [{"scene_id": s} for s in data["selected_scene_ids"]]
    raise ValueError("selection file has no selected scenes list")


async def _main_async(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    selected = _load_selected(Path(args.selection))
    if args.limit:
        selected = selected[: int(args.limit)]
    archive = ARCHIVE_DIR
    archive.mkdir(parents=True, exist_ok=True)
    if args.dry_run:
        for entry in selected:
            print(f"PLANNED scene={entry['scene_id']} state={sidecar_state(archive / entry['scene_id'])}")
        print(f"dry-run: {len(selected)} scenes, no downloads")
        return 0
    tracemalloc.start()
    run_started = time.perf_counter()
    timeout = float((cfg.get("resources") or {}).get("stac_timeout_seconds") or 30)
    results: list[dict] = []
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        for entry in selected:
            archive_bytes = sum(p.stat().st_size for p in archive.rglob("*.tif")) if archive.exists() else 0
            planned = sum(1 for r in results if r["status"] in {"completed", "skipped-completed"})
            stop = resource_stop_reason(cfg, planned=planned, archive_bytes=archive_bytes)
            if stop:
                print(f"STOP: {stop}")
                results.append({"scene_id": entry["scene_id"], "status": "not-attempted-resource-limit"})
                break
            res = await acquire_one(client, cfg, entry, archive / entry["scene_id"], bool(args.reprocess))
            results.append(res)
            print(f"{res['scene_id']} -> {res['status']}")
    elapsed = time.perf_counter() - run_started
    _cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    archive_bytes = sum(p.stat().st_size for p in archive.rglob("*.tif")) if archive.exists() else 0
    counts: dict[str, int] = {}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    manifest = {
        "schema_version": 1,
        "dataset_id": cfg.get("dataset_id"),
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git_commit": _git_commit(),
        "config": redact_obj(cfg),
        "study_area_projected": projected_bbox_and_grid(cfg["study_area"]["bbox"]),
        "period": cfg.get("period"),
        "counts": counts,
        "results": results,
        "resources": {
            "elapsed_s": round(elapsed, 3),
            "archive_bytes": archive_bytes,
            "tracemalloc_peak_bytes_python_only": peak,
            "note": "tracemalloc counts Python allocations only; rasterio C reads are largely untracked.",
        },
        "selection_file": Path(args.selection).name,
    }
    out = ROOT / "data" / "manifests" / f"historical-acquisition-{ts}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(out, redact_obj(manifest))
    print(f"counts={counts} elapsed_s={elapsed:.1f} archive_bytes={archive_bytes} manifest={out}")
    failed = counts.get("failed", 0) + counts.get("failed_permanent", 0)
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Acquire selected historical Landsat observations.")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--selection", required=True, help="Catalogue/selection JSON from discover script")
    parser.add_argument("--limit", type=int, default=0, help="Only first N selected scenes (Stage A smoke)")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--reprocess", action="store_true", help="Force re-acquire completed scenes")
    args = parser.parse_args()
    return asyncio.run(_main_async(args))


if __name__ == "__main__":
    raise SystemExit(main())
