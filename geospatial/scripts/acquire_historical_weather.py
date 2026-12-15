"""Acquire genuine historical weather matched to Landsat scenes (Phase 2.5).

Open-Meteo archive API, explicit models=era5. Matching is most-recent
hourly floor (weather_ts <= satellite_ts, no future information).
Antecedent windows end at the matched hour. Raw values and normalized
units (wind m/s) are both recorded; missing values stay null.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx  # noqa: E402

from auxiliary_common import (  # noqa: E402
    build_weather_params,
    dedupe_grid_points,
    floor_hour_match,
    haversine_km,
    kmh_to_ms,
    load_aux_config,
    parse_iso_utc,
    relative_humidity_magnus,
    temporal_features,
    window_mean,
    window_sum,
)
from historical_common import atomic_write_json, redact_obj  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "configs" / "auxiliary_features.json"
HISTORICAL_DIR = ROOT / "data" / "historical"
AUX_DIR = ROOT / "data" / "auxiliary" / "weather"
CACHE_DIR = AUX_DIR / "cache"


def _git_commit() -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(ROOT.parent), capture_output=True, text=True, timeout=10)
        return out.stdout.strip()[:12] if out.returncode == 0 else "unknown"
    except Exception:
        return "unknown"


def _grid_points(cfg: dict) -> list[dict]:
    bbox = cfg["study_area"]["bbox"]
    points = [{"id": "study-centre", "lat": (bbox[1] + bbox[3]) / 2, "lon": (bbox[0] + bbox[2]) / 2}]
    for sub in cfg["study_area"].get("subregions") or []:
        b = sub["bbox"]
        points.append({"id": sub["id"], "lat": (b[1] + b[3]) / 2, "lon": (b[0] + b[2]) / 2})
    return points


def _fetch(client: httpx.Client, endpoint: str, params: dict, retries: int, backoff: float) -> tuple[dict, int, bool]:
    key = hashlib.sha1(json.dumps(params, sort_keys=True).encode()).hexdigest()[:16]
    cache_path = CACHE_DIR / f"{key}.json"
    if cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8")), 0, True
    last_exc: Exception | None = None
    for attempt in range(retries):
        try:
            resp = client.get(endpoint, params=params)
            if resp.status_code == 429 or resp.status_code >= 500:
                raise httpx.HTTPStatusError(f"HTTP {resp.status_code}", request=resp.request, response=resp)
            resp.raise_for_status()
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            atomic_write_json(cache_path, resp.json())
            return resp.json(), len(resp.content), False
        except (httpx.HTTPError, httpx.TimeoutException) as exc:
            last_exc = exc
            if attempt + 1 < retries:
                time.sleep(backoff * (2 ** attempt))
    raise RuntimeError(f"weather request failed after {retries} attempts: {type(last_exc).__name__}: {last_exc}")


def _match_row(scene: dict, point: dict, payload: dict) -> dict:
    hourly = payload.get("hourly") or {}
    times = hourly.get("time") or []
    sat = parse_iso_utc(scene["acquisition_date"])
    idx, diff_min = floor_hour_match(times, sat)
    row: dict = {
        "scene_id": scene["scene_id"],
        "study_area_id": scene.get("study_area_id"),
        "landsat_datetime_utc": sat.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "grid_point_id": point["id"],
        "requested_lat": point["lat"],
        "requested_lon": point["lon"],
        "returned_lat": payload.get("latitude"),
        "returned_lon": payload.get("longitude"),
        "returned_elevation_m": payload.get("elevation"),
        "matching_distance_km": round(haversine_km(point["lat"], point["lon"], float(payload.get("latitude")), float(payload.get("longitude"))), 3) if payload.get("latitude") is not None else None,
        "weather_datetime_utc": times[idx] if idx is not None else None,
        "diff_minutes_weather_minus_satellite": diff_min,
        "matching_method": "most_recent_hourly_floor",
        "future_info_used": False,
        "source_model": "era5",
        "source_units": payload.get("hourly_units") or {},
        **{f"temporal_{k}": v for k, v in temporal_features(sat).items()},
    }
    if idx is None:
        row["matched"] = False
        return row
    row["matched"] = True
    temp = (hourly.get("temperature_2m") or [None] * len(times))[idx]
    dew = (hourly.get("dew_point_2m") or [None] * len(times))[idx]
    rh = (hourly.get("relative_humidity_2m") or [None] * len(times))[idx]
    row["temperature_2m_c"] = temp
    row["dew_point_2m_c"] = dew
    row["relative_humidity_2m_pct"] = rh
    if rh is None:
        row["relative_humidity_2m_pct"] = relative_humidity_magnus(temp, dew)
        row["relative_humidity_source"] = "magnus_from_T_Td" if rh is None and temp is not None and dew is not None else None
    else:
        row["relative_humidity_source"] = "provider"
    wind_kmh = (hourly.get("wind_speed_10m") or [None] * len(times))[idx]
    row["wind_speed_10m_kmh"] = wind_kmh
    row["wind_speed_10m_ms"] = kmh_to_ms(wind_kmh)
    row["wind_direction_10m_deg"] = (hourly.get("wind_direction_10m") or [None] * len(times))[idx]
    row["shortwave_radiation_wm2"] = (hourly.get("shortwave_radiation") or [None] * len(times))[idx]
    row["precipitation_mm"] = (hourly.get("precipitation") or [None] * len(times))[idx]
    row["surface_pressure_hpa"] = (hourly.get("surface_pressure") or [None] * len(times))[idx]
    row["cloud_cover_pct"] = (hourly.get("cloud_cover") or [None] * len(times))[idx]
    precip = hourly.get("precipitation") or []
    row["precip_prev_24h_mm"] = window_sum(precip, idx, 24)
    row["precip_prev_72h_mm"] = window_sum(precip, idx, 72)
    row["temp_prev_24h_mean_c"] = window_mean(hourly.get("temperature_2m") or [], idx, 24)
    row["radiation_prev_24h_mean_wm2"] = window_mean(hourly.get("shortwave_radiation") or [], idx, 24)
    return row


def main() -> int:
    parser = argparse.ArgumentParser(description="Acquire historical weather matched to Landsat scenes.")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    cfg = load_aux_config(args.config)
    sidecars = []
    for path in sorted(HISTORICAL_DIR.glob("*/observation.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("status") == "completed":
            sidecars.append(data)
    sidecars.sort(key=lambda s: s.get("acquisition_date") or "")
    if args.limit:
        sidecars = sidecars[: int(args.limit)]
    points = _grid_points(cfg)
    resources = cfg.get("resources") or {}
    retries = int(resources.get("retries") or 3)
    backoff = float(resources.get("backoff_seconds") or 2)
    if args.dry_run:
        for s in sidecars:
            print(f"PLANNED scene={s['scene_id']} ts={s['acquisition_date']} points={[p['id'] for p in points]}")
        print(f"dry-run: {len(sidecars)} scenes x {len(points)} requested points (deduped by returned coords at fetch)")
        return 0

    endpoint = cfg["weather"]["endpoint"]
    variables = cfg["weather"].get("variables")
    timeout = float(resources.get("timeout_seconds") or 30)
    started = time.perf_counter()
    rows: list[dict] = []
    stats = {"requests": 0, "cache_hits": 0, "response_bytes": 0, "failed": 0}
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        for scene in sidecars:
            sat = parse_iso_utc(scene["acquisition_date"])
            start_date = (sat - timedelta(days=4)).date().isoformat()
            end_date = sat.date().isoformat()
            fetched = []
            for point in points:
                params = build_weather_params(point["lat"], point["lon"], start_date, end_date,
                                              models=cfg["weather"]["models"], variables=variables)
                try:
                    payload, nbytes, cached = _fetch(client, endpoint, params, retries, backoff)
                except Exception as exc:
                    stats["failed"] += 1
                    rows.append({**point, "scene_id": scene["scene_id"], "matched": False, "error": str(exc)[:200]})
                    continue
                stats["requests"] += 0 if cached else 1
                stats["cache_hits"] += 1 if cached else 0
                stats["response_bytes"] += nbytes
                fetched.append({**point, "returned_lat": payload.get("latitude"), "returned_lon": payload.get("longitude"), "_payload": payload})
            for point in dedupe_grid_points(fetched):
                rows.append(_match_row(scene, point, point.pop("_payload")))
            print(f"{scene['scene_id']} rows={len([r for r in rows if r.get('scene_id') == scene['scene_id']])}")
    elapsed = time.perf_counter() - started
    AUX_DIR.mkdir(parents=True, exist_ok=True)
    obs_path = AUX_DIR / "weather-observations.json"
    atomic_write_json(obs_path, redact_obj({
        "schema_version": 1, "dataset_id": cfg.get("dataset_id"), "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git_commit": _git_commit(), "config": cfg, "rows": rows, "stats": stats, "elapsed_s": round(elapsed, 3),
    }))
    csv_path = AUX_DIR / "weather-matching.csv"
    flat = [{k: v for k, v in r.items() if not isinstance(v, (dict, list))} for r in rows]
    fieldnames = sorted({k for r in flat for k in r}) or ["scene_id"]
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(flat)
    manifest = {
        "schema_version": 1, "dataset_id": cfg.get("dataset_id"),
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git_commit": _git_commit(), "config": redact_obj(cfg),
        "counts": {"scenes": len(sidecars), "rows": len(rows),
                   "matched": sum(1 for r in rows if r.get("matched")),
                   "unique_returned_grid_points": len({(r.get("returned_lat"), r.get("returned_lon")) for r in rows if r.get("matched")})},
        "stats": stats, "elapsed_s": round(elapsed, 3),
        "files": {"observations": str(obs_path.relative_to(ROOT)), "matching_csv": str(csv_path.relative_to(ROOT))},
    }
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    manifest_path = ROOT / "data" / "manifests" / f"auxiliary-weather-{ts}.json"
    atomic_write_json(manifest_path, redact_obj(manifest))
    print(f"scenes={len(sidecars)} rows={len(rows)} matched={manifest['counts']['matched']} elapsed_s={elapsed:.1f} manifest={manifest_path}")
    return 0 if stats["failed"] == 0 and manifest["counts"]["matched"] > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
