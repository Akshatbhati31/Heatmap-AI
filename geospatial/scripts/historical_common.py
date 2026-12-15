"""Shared helpers for Phase 2.4 historical acquisition scripts.

Pure/offline-testable logic lives here; the three scripts
(discover/acquire/verify) are thin drivers over this module.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

STAC_BASE = "https://planetarycomputer.microsoft.com/api/stac/v1"
SAS_BASE = "https://planetarycomputer.microsoft.com/api/sas/v1"
LANDSAT_COLLECTION = "landsat-c2-l2"
SENTINEL2_COLLECTION = "sentinel-2-l2a"
REQUIRED_ASSETS = ("lwir11", "red", "nir08", "swir16")


# --- config ---

def _parse_date(value: str):
    return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()


def validate_config(cfg: dict[str, Any]) -> dict[str, Any]:
    period = cfg.get("period") or {}
    try:
        start = _parse_date(period["start"])
        end = _parse_date(period["end"])
    except Exception as exc:
        raise ValueError(f"period start/end must be YYYY-MM-DD dates: {exc}") from exc
    if end < start:
        raise ValueError("period end must be on or after period start")
    bbox = (cfg.get("study_area") or {}).get("bbox")
    if not (isinstance(bbox, (list, tuple)) and len(bbox) == 4):
        raise ValueError("study_area bbox must be [west, south, east, north]")
    west, south, east, north = (float(v) for v in bbox)
    if not (-180.0 <= west < east <= 180.0 and -90.0 <= south < north <= 90.0):
        raise ValueError("study_area bbox must satisfy west<east and south<north within lon/lat ranges")
    target = (cfg.get("selection") or {}).get("target_dates")
    if not isinstance(target, int) or isinstance(target, bool) or not (1 <= target <= 100):
        raise ValueError("selection.target_dates must be an integer between 1 and 100")
    if not cfg.get("dataset_id"):
        raise ValueError("dataset_id is required")
    return cfg


def load_config(path: str | Path) -> dict[str, Any]:
    cfg = json.loads(Path(path).read_text(encoding="utf-8"))
    return validate_config(cfg)


# --- geometry ---

def overlap_fraction(item_bbox, study_bbox) -> float:
    iw = max(0.0, min(float(item_bbox[2]), float(study_bbox[2])) - max(float(item_bbox[0]), float(study_bbox[0])))
    ih = max(0.0, min(float(item_bbox[3]), float(study_bbox[3])) - max(float(item_bbox[1]), float(study_bbox[1])))
    sw = float(study_bbox[2]) - float(study_bbox[0])
    sh = float(study_bbox[3]) - float(study_bbox[1])
    area = sw * sh
    if area <= 0:
        return 0.0
    return (iw * ih) / area


def projected_bbox_and_grid(bbox4326) -> dict[str, Any]:
    """Projected bbox in EPSG:32643 + 100 m snapped grid origin (stable for 2.6)."""
    from rasterio.warp import transform_bounds

    left, bottom, right, top = transform_bounds("EPSG:4326", "EPSG:32643", *bbox4326)
    origin_x = float(int(left // 100 * 100))
    origin_y = float(int(top // 100 * 100))  # top snapped up via floor for north-up origin clarity
    return {
        "crs": "EPSG:32643",
        "bbox_projected_m": [left, bottom, right, top],
        "grid_origin_m": [origin_x, origin_y],
        "grid_cell_m": 100,
        "width_m": right - left,
        "height_m": top - bottom,
        "area_km2": (right - left) * (top - bottom) / 1_000_000.0,
    }


# --- STAC items ---

def summarise_item(item: dict[str, Any], study_bbox) -> dict[str, Any]:
    props = item.get("properties") or {}
    assets = item.get("assets") or {}
    dt = str(props.get("datetime") or "")
    missing = [key for key in REQUIRED_ASSETS if key not in assets]
    item_bbox = item.get("bbox") or props.get("bbox") or study_bbox
    return {
        "scene_id": item.get("id"),
        "collection": item.get("collection") or props.get("collection"),
        "datetime": dt,
        "date": dt[:10],
        "cloud_cover_pct": props.get("eo:cloud_cover"),
        "platform": props.get("platform"),
        "instruments": props.get("instruments"),
        "bbox": list(item_bbox),
        "overlap_fraction": overlap_fraction(item_bbox, study_bbox),
        "assets": sorted(assets.keys()),
        "has_required_assets": not missing,
        "missing_required": missing,
        "proj_epsg": props.get("proj:epsg"),
        "s2_processing_baseline": props.get("s2:processing_baseline"),
    }


def dedupe_by_date(summaries: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    by_date: dict[str, list[dict[str, Any]]] = {}
    for s in summaries:
        by_date.setdefault(s.get("date") or "", []).append(s)
    kept: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for date in sorted(by_date):
        group = sorted(
            by_date[date],
            key=lambda s: ((s.get("cloud_cover_pct") if s.get("cloud_cover_pct") is not None else 999.0), s.get("scene_id") or ""),
        )
        kept.append(group[0])
        for dup in group[1:]:
            rejected.append({**dup, "reason": "duplicate-date"})
    return kept, rejected


def select_scenes(candidates: list[dict[str, Any]], cfg: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    sel = cfg.get("selection") or {}
    target = int(sel.get("target_dates") or 16)
    max_cloud = float(sel.get("max_cloud_cover_pct") or 40.0)
    heat_months = set(sel.get("heat_months") or [4, 5, 6])
    min_overlap = float(sel.get("min_overlap_fraction") or 0.95)

    rejected: list[dict[str, Any]] = []
    eligible: list[dict[str, Any]] = []
    for c in candidates:
        if not c.get("has_required_assets"):
            rejected.append({**c, "reason": f"missing-required-asset: {','.join(c.get('missing_required') or [])}"})
        elif float(c.get("overlap_fraction") or 0.0) < min_overlap:
            rejected.append({**c, "reason": "insufficient-overlap"})
        elif c.get("cloud_cover_pct") is not None and float(c["cloud_cover_pct"]) > max_cloud:
            rejected.append({**c, "reason": "cloud-cover-above-threshold"})
        else:
            eligible.append(c)

    deduped, dup_rejected = dedupe_by_date(eligible)
    rejected.extend(dup_rejected)
    deduped.sort(key=lambda s: (s.get("date") or "", s.get("cloud_cover_pct") or 999.0, s.get("scene_id") or ""))

    years = sorted({int(s["date"][:4]) for s in deduped if s.get("date")})
    selected: list[dict[str, Any]] = []
    chosen: set[str] = set()

    def take(pred) -> None:
        for year in years:
            if len(selected) >= target:
                return
            for s in deduped:
                if s["date"] and int(s["date"][:4]) == year and s["scene_id"] not in chosen and pred(s):
                    selected.append(s)
                    chosen.add(s["scene_id"])
                    break

    def is_heat(s: dict[str, Any]) -> bool:
        try:
            return int(str(s["date"])[5:7]) in heat_months
        except Exception:
            return False

    # Round-robin by year (heat-season preferred within each year) so the
    # selection spreads across years instead of filling from the earliest.
    while len(selected) < target:
        progressed = False
        for year in years:
            if len(selected) >= target:
                break
            picked = None
            for prefer_heat in (True, False):
                for s in deduped:
                    if (
                        s["date"]
                        and int(s["date"][:4]) == year
                        and s["scene_id"] not in chosen
                        and is_heat(s) == prefer_heat
                    ):
                        picked = s
                        break
                if picked is not None:
                    break
            if picked is not None:
                selected.append(picked)
                chosen.add(picked["scene_id"])
                progressed = True
        if not progressed:
            break

    selected.sort(key=lambda s: (s.get("date") or "", s.get("cloud_cover_pct") or 999.0, s.get("scene_id") or ""))
    for s in deduped:
        if s["scene_id"] not in chosen:
            rejected.append({**s, "reason": "not-selected"})
    return selected, rejected


def _parse_dt(value: str) -> datetime:
    dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def signed_temporal_diff_days(landsat_dt: str, other_dt: str) -> float:
    """Signed days from Landsat datetime to the other sensor datetime (other - landsat)."""
    return (_parse_dt(other_dt) - _parse_dt(landsat_dt)).total_seconds() / 86400.0


# --- quality / resources ---

def quality_gate(quality_counts: dict[str, Any] | None, min_valid_pct: float) -> bool:
    if not quality_counts:
        return False
    value = quality_counts.get("thermal_valid_pct")
    if value is None:
        return False
    try:
        return float(value) >= float(min_valid_pct)
    except (TypeError, ValueError):
        return False


def resource_stop_reason(cfg: dict[str, Any], planned: int, archive_bytes: int) -> str | None:
    res = cfg.get("resources") or {}
    max_scenes = int(res.get("max_scenes") or 20)
    disk_budget = float(res.get("disk_budget_mb") or 0) * 1024 * 1024
    if disk_budget <= 0 or archive_bytes >= disk_budget:
        return f"disk budget reached: {archive_bytes} bytes used, limit {res.get('disk_budget_mb')} MB"
    if planned >= max_scenes:
        return f"max_scenes reached: planned/completed {planned} >= limit {max_scenes}"
    return None


# --- redaction / files ---

_SAS_PARAMS = ("sig=", "token=", "se=", "st=", "sp=", "sv=", "sr=", "spr=")


def _redact_string(value: str) -> str:
    if "?" in value and any(p in value.lower() for p in _SAS_PARAMS):
        return value.split("?", 1)[0]
    return value


def redact_obj(obj: Any) -> Any:
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        for key, val in obj.items():
            if str(key).lower() in {"signed_href", "signed_url", "signed", "token", "sig"} and isinstance(val, str):
                out[key] = _redact_string(val)
            else:
                out[key] = redact_obj(val)
        return out
    if isinstance(obj, list):
        return [redact_obj(v) for v in obj]
    if isinstance(obj, str):
        return _redact_string(obj)
    return obj


def atomic_write_json(path: str | Path, obj: Any) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(target.parent), suffix=".tmp", prefix=target.stem + ".")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(obj, fh, indent=2, sort_keys=True)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, target)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sidecar_state(scene_dir: str | Path) -> str:
    """Return completed | corrupt | <sidecar status> | missing."""
    scene_dir = Path(scene_dir)
    sidecar_path = scene_dir / "observation.json"
    if not sidecar_path.exists():
        return "missing"
    try:
        sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
    except Exception:
        return "corrupt"
    status = str(sidecar.get("status") or "missing")
    if status != "completed":
        return status
    fname = sidecar.get("file")
    if not fname:
        return "corrupt"
    tif = scene_dir / Path(str(fname)).name
    if not tif.exists():
        return "corrupt"
    try:
        if sha256_file(tif) != sidecar.get("sha256"):
            return "corrupt"
    except OSError:
        return "corrupt"
    return "completed"


# --- STAC transport ---

async def search_all(client, path: str, body: dict[str, Any], max_pages: int = 10) -> list[dict[str, Any]]:
    """POST search following STAC next links (method/body/merge aware)."""
    items: list[dict[str, Any]] = []
    url: str | None = path
    payload: dict[str, Any] | None = dict(body)
    for _ in range(max_pages):
        if url is None:
            break
        if payload is None:
            resp = await client.get(url)
        else:
            resp = await client.post(url, json=payload)
        resp.raise_for_status()
        page = resp.json()
        items.extend(page.get("features") or [])
        nxt = None
        for link in page.get("links") or []:
            if link.get("rel") == "next":
                nxt = link
                break
        if not nxt:
            break
        url = nxt.get("href") or url
        if str(nxt.get("method") or "POST").upper() == "GET":
            payload = None
        elif nxt.get("merge") and isinstance(nxt.get("body"), dict):
            payload = {**(payload or {}), **nxt["body"]}
        elif isinstance(nxt.get("body"), dict):
            payload = dict(nxt["body"])
    return items


async def get_collection_token(client, collection: str) -> str:
    resp = await client.get(f"{SAS_BASE}/token/{collection}")
    resp.raise_for_status()
    return str(resp.json().get("token") or "")


def apply_sas_token(href: str, token: str) -> str:
    if not token:
        return href
    sep = "&" if "?" in href else "?"
    return f"{href}{sep}{token.lstrip('?')}"


async def fetch_item(client, collection: str, scene_id: str) -> dict[str, Any]:
    resp = await client.get(f"{STAC_BASE}/collections/{collection}/items/{scene_id}")
    resp.raise_for_status()
    return resp.json()


async def signed_urls_for_item(client, item: dict[str, Any], collection: str) -> dict[str, str]:
    token = await get_collection_token(client, collection)
    out: dict[str, str] = {}
    for key, asset in (item.get("assets") or {}).items():
        href = asset.get("href")
        if href:
            out[key] = apply_sas_token(str(href), token)
    return out
