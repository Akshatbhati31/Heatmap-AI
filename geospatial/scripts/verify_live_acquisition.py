"""Phase 2.1 genuine live-acquisition verification (smoke script).

Exercises the recovered acquisition pipeline against the REAL public
Microsoft Planetary Computer STAC catalogue for a small Delhi study area:
searches Landsat Collection 2 Level-2 (Apr-Jun 2025), selects the best
scene, looks for Sentinel-2 L2A within +/- N days of it, signs asset URLs,
reads bounded COG windows, and writes a machine-readable manifest.

No credentials are needed for the public STAC/SAS endpoints and no signed
URL or token is ever written to disk or stdout (hrefs are redacted to
scheme+host+path in the manifest).

Exit status: 0 = genuine Landsat pixels read; 2 = acquisition failed.
Run from the geospatial/ directory with the service venv:
    python scripts/verify_live_acquisition.py
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import math
import sys
import time
import tracemalloc
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

GEOSPATIAL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(GEOSPATIAL_DIR))

import httpx  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.services.acquisition import (  # noqa: E402
    LANDSAT_COLLECTION,
    SENTINEL2_COLLECTION,
    AcquiredScene,
    BoundingBox,
    DataAcquisitionError,
)
from app.services.planetary_computer import PlanetaryComputerClient  # noqa: E402
from app.services.raster import RasterReadError, read_band_window  # noqa: E402

STUDY_AREA_NAME = "Delhi Hauz Khas (Phase 2.1 smoke)"
STUDY_BBOX = BoundingBox(west=77.185, south=28.535, east=77.225, north=28.575)
DEFAULT_LANDSAT_START = "2025-04-01T00:00:00Z"
DEFAULT_LANDSAT_END = "2025-06-30T23:59:59Z"
MANIFESTS_DIR = GEOSPATIAL_DIR / "data" / "manifests"
PREVIEWS_DIR = GEOSPATIAL_DIR / "data" / "previews"

_REQUIRED_MANIFEST_KEYS = (
    "study_area",
    "provider",
    "stac_endpoint",
    "query_windows",
    "collections",
    "scenes",
    "window_reads",
    "execution_timestamp",
    "limitations",
)


def _parse_iso(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def temporal_diff_days(first_iso: str, second_iso: str) -> float:
    """Absolute difference in days between two ISO-8601 timestamps."""
    delta = _parse_iso(first_iso) - _parse_iso(second_iso)
    return abs(delta.total_seconds()) / 86400.0


def sentinel_window(center_iso: str, days: int = 7) -> tuple[str, str]:
    """Return (start, end) ISO strings spanning +/- days around center."""
    center = _parse_iso(center_iso)
    fmt = lambda dt: dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")  # noqa: E731
    return fmt(center - timedelta(days=days)), fmt(center + timedelta(days=days))


def redact_url(url: str) -> str:
    """Strip query string and fragment (drops SAS signatures) from a URL."""
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}{parts.path}"


def _redact_hrefs(value):
    if isinstance(value, dict):
        return {
            k: (redact_url(v) if k == "href" and isinstance(v, str) else _redact_hrefs(v))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [_redact_hrefs(item) for item in value]
    return value


def build_manifest(record: dict) -> dict:
    """Validate a manifest record, redact hrefs, and stamp manifest_version.

    Raises ValueError if a required key is missing or the Landsat scene
    has no scene_id.
    """
    missing = [key for key in _REQUIRED_MANIFEST_KEYS if key not in record]
    if missing:
        raise ValueError(f"Manifest record missing required keys: {missing}")
    landsat = (record.get("scenes") or {}).get("landsat") or {}
    if not landsat.get("scene_id"):
        raise ValueError("Manifest record is missing scenes.landsat.scene_id")
    redacted = _redact_hrefs(record)
    return {"manifest_version": "1.0", **redacted}


def _scene_record(scene: AcquiredScene) -> dict:
    return {
        "scene_id": scene.scene_id,
        "collection": scene.collection,
        "acquisition_date": scene.acquisition_date,
        "cloud_cover_pct": scene.cloud_cover_pct,
        "platform": scene.platform,
        "instruments": list(scene.instruments),
        "supports_thermal": scene.supports_thermal,
        "data_source": scene.data_source,
        "bbox": list(scene.bbox),
        "assets": [
            {
                "role": asset.role,
                "asset_key": asset.asset_key,
                "href": asset.href,
                "media_type": asset.media_type,
                "raster": {
                    "epsg": asset.raster.epsg,
                    "width": asset.raster.width,
                    "height": asset.raster.height,
                    "resolution_m": asset.raster.resolution_m,
                    "nodata": asset.raster.nodata,
                    "scale": asset.raster.scale,
                    "offset": asset.raster.offset,
                    "data_type": asset.raster.data_type,
                },
            }
            for asset in scene.bands.values()
        ],
    }


def _read_scene_windows(
    scene: AcquiredScene, roles: tuple[str, ...], max_dim: int
) -> tuple[list[dict], dict[str, object]]:
    """Bounded COG window reads for the given band roles of one scene."""
    reads: list[dict] = []
    arrays: dict[str, object] = {}
    for role in roles:
        asset = scene.bands.get(role)
        if asset is None:
            continue
        started = time.perf_counter()
        window = read_band_window(asset, STUDY_BBOX, max_dim=max_dim)
        duration = time.perf_counter() - started
        valid = int(window.valid_mask.sum())
        total = int(window.width * window.height)
        reads.append(
            {
                "scene_id": scene.scene_id,
                "role": role,
                "asset_key": asset.asset_key,
                "width": window.width,
                "height": window.height,
                "valid_count": valid,
                "nodata_count": total - valid,
                "duration_s": round(duration, 3),
            }
        )
        arrays[role] = window
    return reads, arrays


def _write_preview_png(window, path: Path) -> str:
    """Write a small 8-bit PNG preview of valid pixels; return sha256 hex."""
    import numpy as np
    import rasterio

    data = np.asarray(window.data, dtype="float64")
    mask = np.asarray(window.valid_mask, dtype=bool)
    preview = np.zeros(data.shape, dtype="uint8")
    if mask.any():
        lo, hi = float(data[mask].min()), float(data[mask].max())
        if hi > lo:
            preview[mask] = ((data[mask] - lo) / (hi - lo) * 255).astype("uint8")
        else:
            preview[mask] = 255
    with rasterio.open(
        path, "w", driver="PNG", height=preview.shape[0], width=preview.shape[1],
        count=1, dtype="uint8",
    ) as dst:
        dst.write(preview, 1)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _approx_area_km2(bbox: BoundingBox) -> float:
    lat_span_km = (bbox.north - bbox.south) * 111.32
    lon_span_km = (bbox.east - bbox.west) * 111.32 * math.cos(math.radians((bbox.south + bbox.north) / 2))
    return round(lat_span_km * lon_span_km, 2)


async def run_acquisition(args: argparse.Namespace) -> tuple[dict, int]:
    settings = Settings(satellite_provider="planetary_computer", stac_timeout_seconds=30.0)
    client = PlanetaryComputerClient(settings)
    limitations: list[str] = []

    async with httpx.AsyncClient() as http:
        landsat = await client.select_and_validate_scene(
            http, LANDSAT_COLLECTION, STUDY_BBOX, args.landsat_start, args.landsat_end
        )
        s2_start, s2_end = sentinel_window(landsat.acquisition_date, days=args.sentinel_days)
        sentinel2: AcquiredScene | None = None
        try:
            sentinel2 = await client.select_and_validate_scene(
                http, SENTINEL2_COLLECTION, STUDY_BBOX, s2_start, s2_end
            )
        except DataAcquisitionError as exc:
            limitations.append(
                f"Sentinel-2 not acquired within +/-{args.sentinel_days}d of Landsat: {exc}"
            )

    landsat_reads, landsat_arrays = _read_scene_windows(
        landsat, ("thermal", "red", "nir", "swir1"), args.max_dim
    )
    window_reads = list(landsat_reads)
    sentinel_arrays: dict[str, object] = {}
    if sentinel2 is not None:
        s2_reads, sentinel_arrays = _read_scene_windows(
            sentinel2, ("red", "nir", "swir1"), args.max_dim
        )
        window_reads.extend(s2_reads)

    previews: list[dict] = []
    PREVIEWS_DIR.mkdir(parents=True, exist_ok=True)
    for label, window in (
        ("landsat-thermal", landsat_arrays.get("thermal")),
        ("landsat-red", landsat_arrays.get("red")),
        ("sentinel2-red", sentinel_arrays.get("red")),
    ):
        if window is None:
            continue
        try:
            path = PREVIEWS_DIR / f"{label}.png"
            digest = _write_preview_png(window, path)
            previews.append({"file": f"data/previews/{path.name}", "sha256": digest, "source": label})
        except Exception as exc:  # preview is optional; manifest remains authoritative
            limitations.append(f"Preview {label} skipped: {exc}")

    thermal_valid = sum(
        r["valid_count"] for r in landsat_reads if r["role"] == "thermal"
    )
    scenes: dict = {
        "landsat": _scene_record(landsat),
        "sentinel2": _scene_record(sentinel2) if sentinel2 is not None else None,
    }
    if sentinel2 is not None:
        scenes["temporal_difference_days"] = round(
            temporal_diff_days(landsat.acquisition_date, sentinel2.acquisition_date), 3
        )

    record = {
        "study_area": {
            "name": STUDY_AREA_NAME,
            "bbox": {
                "west": STUDY_BBOX.west,
                "south": STUDY_BBOX.south,
                "east": STUDY_BBOX.east,
                "north": STUDY_BBOX.north,
            },
            "crs": "EPSG:4326",
            "approx_area_km2": _approx_area_km2(STUDY_BBOX),
            "rationale": (
                "Dense urban (Hauz Khas Village/Enclave), Deer Park vegetation, "
                "Hauz Khas lake water, paved roads and open land inside one "
                "~4 km x 4 km box; explicit coordinates are the reproducible fallback."
            ),
        },
        "provider": "Microsoft Planetary Computer (public STAC)",
        "stac_endpoint": settings.planetary_computer_stac_url,
        "query_windows": {
            "landsat": [args.landsat_start, args.landsat_end],
            "sentinel2": [s2_start, s2_end] if sentinel2 is not None else None,
        },
        "collections": {"landsat": LANDSAT_COLLECTION, "sentinel2": SENTINEL2_COLLECTION},
        "scenes": scenes,
        "window_reads": window_reads,
        "previews": previews,
        "execution_timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "limitations": limitations
        + [
            "Preliminary checks only (Phase 2.1): no radiometric scaling, QA masking, "
            "alignment or resampling validation (Phase 2.2 scope).",
            "Landsat ST_B10 is distributed on a 30 m grid; native thermal resolution is 100 m.",
            "Historical scene (May 2025) retrieved from the provider; not a current temperature.",
        ],
    }
    manifest = build_manifest(record)
    MANIFESTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    manifest_path = MANIFESTS_DIR / f"phase21-{stamp}.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print(f"Landsat scene: {landsat.scene_id} @ {landsat.acquisition_date} cloud={landsat.cloud_cover_pct}%")
    if sentinel2 is not None:
        print(f"Sentinel-2 scene: {sentinel2.scene_id} @ {sentinel2.acquisition_date} cloud={sentinel2.cloud_cover_pct}%")
    else:
        print(f"Sentinel-2: not acquired ({limitations[0] if limitations else 'no scene'})")
    for read in window_reads:
        print(
            f"  read {read['scene_id'][:12]} {read['role']} ({read['asset_key']}): "
            f"{read['width']}x{read['height']} valid={read['valid_count']} "
            f"nodata={read['nodata_count']} {read['duration_s']}s"
        )
    print(f"Manifest: {manifest_path}")
    return manifest, (0 if thermal_valid > 0 else 2)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--landsat-start", default=DEFAULT_LANDSAT_START)
    parser.add_argument("--landsat-end", default=DEFAULT_LANDSAT_END)
    parser.add_argument("--sentinel-days", type=int, default=7)
    parser.add_argument("--max-dim", type=int, default=512)
    args = parser.parse_args(argv)

    tracemalloc.start()
    try:
        _manifest, exit_code = asyncio.run(run_acquisition(args))
    except (DataAcquisitionError, RasterReadError, httpx.HTTPError) as exc:
        print(f"ACQUISITION FAILED [{type(exc).__name__}]: {exc}", file=sys.stderr)
        exit_code = 2
    _current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(f"tracemalloc peak (Python allocations only): {peak / 1024:.0f} KB")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
