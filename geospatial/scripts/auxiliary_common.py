"""Shared helpers for Phase 2.5 auxiliary acquisition (weather/static).

Pure logic only (no network): UTC parsing, floor-hour temporal matching
with a strict no-future guard, preceding-window antecedent aggregates,
unit conversions, grid-point dedupe, WorldCover class validation and
the feature-registry validator. Genuine acquisition lives in scripts.
"""

from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from historical_common import atomic_write_json, redact_obj, sha256_file  # noqa: E402,F401

WEATHER_VARIABLES = [
    "temperature_2m", "dew_point_2m", "relative_humidity_2m",
    "wind_speed_10m", "wind_direction_10m", "shortwave_radiation",
    "precipitation", "surface_pressure", "cloud_cover",
]

# Official ESA WorldCover class codes (2021 v200 legend).
WORLDCOVER_CLASSES = {
    10: "tree_cover",
    20: "shrubland",
    30: "grassland",
    40: "cropland",
    50: "built_up",
    60: "bare_sparse_vegetation",
    70: "snow_and_ice",
    80: "permanent_water",
    90: "herbaceous_wetland",
    95: "mangroves",
    100: "moss_and_lichen",
}

REGISTRY_ROLES = {
    "candidate_predictor", "target", "geo_identifier",
    "temporal_grouping", "qc", "provenance",
}


# --- config ---

def validate_aux_config(cfg: dict[str, Any]) -> dict[str, Any]:
    weather = cfg.get("weather") or {}
    models = str(weather.get("models") or "").strip().lower()
    if not models or models == "auto":
        raise ValueError("weather.models must be an explicit model (e.g. era5), never auto")
    return cfg


def load_aux_config(path: str | Path) -> dict[str, Any]:
    return validate_aux_config(json.loads(Path(path).read_text(encoding="utf-8")))


# --- time ---

def parse_iso_utc(value: Any) -> datetime:
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def floor_hour_match(times: list, satellite_ts: Any) -> tuple[int | None, float | None]:
    """Most recent weather hour at or before satellite time.

    Returns (index, diff_minutes) where diff = weather - satellite
    (always <= 0 when found). Never returns a future hour.
    """
    sat = parse_iso_utc(satellite_ts)
    best_idx: int | None = None
    best_dt: datetime | None = None
    for idx, t in enumerate(times):
        wt = parse_iso_utc(t)
        if wt <= sat and (best_dt is None or wt > best_dt):
            best_idx, best_dt = idx, wt
    if best_idx is None or best_dt is None:
        return None, None
    return best_idx, (best_dt - sat).total_seconds() / 60.0


def _window_values(values: list, idx: int, hours: int) -> list | None:
    if idx is None or hours <= 0 or idx - hours + 1 < 0:
        return None
    window = list(values[idx - hours + 1 : idx + 1])
    if len(window) != hours or any(v is None for v in window):
        return None
    return window


def window_sum(values: list, idx: int, hours: int) -> float | None:
    window = _window_values(values, idx, hours)
    return None if window is None else float(sum(window))


def window_mean(values: list, idx: int, hours: int) -> float | None:
    window = _window_values(values, idx, hours)
    return None if window is None else float(sum(window)) / len(window)


def temporal_features(iso_ts: Any) -> dict[str, Any]:
    dt = parse_iso_utc(iso_ts)
    doy = dt.timetuple().tm_yday
    month = dt.month
    season = {12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM",
              6: "JJA", 7: "JJA", 8: "JJA", 9: "SON", 10: "SON", 11: "SON"}[month]
    days_in_year = 366 if (dt.year % 4 == 0 and (dt.year % 100 != 0 or dt.year % 400 == 0)) else 365
    angle = 2.0 * math.pi * doy / days_in_year
    return {
        "year": dt.year,
        "month": month,
        "day_of_year": doy,
        "hour_utc": dt.hour,
        "sin_doy": math.sin(angle),
        "cos_doy": math.cos(angle),
        "season": season,
    }


# --- units ---

def kmh_to_ms(value: float | None) -> float | None:
    return None if value is None else float(value) / 3.6


def relative_humidity_magnus(temp_c: float | None, dew_point_c: float | None) -> float | None:
    """Magnus-formula RH (%) from 2m temperature/dew point (a=17.27, b=237.7 C)."""
    if temp_c is None or dew_point_c is None:
        return None
    a, b = 17.27, 237.7
    return 100.0 * math.exp(a * dew_point_c / (b + dew_point_c) - a * temp_c / (b + temp_c))


# --- spatial matching ---

def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def dedupe_grid_points(points: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Dedupe requested points by provider-returned grid coordinates."""
    seen: set[tuple[float, float]] = set()
    out: list[dict[str, Any]] = []
    for p in points:
        lat = p.get("returned_lat", p.get("lat"))
        lon = p.get("returned_lon", p.get("lon"))
        if lat is None or lon is None:
            out.append(p)
            continue
        key = (round(float(lat), 2), round(float(lon), 2))
        if key in seen:
            continue
        seen.add(key)
        out.append(p)
    return out


# --- weather request ---

def build_weather_params(lat: float, lon: float, start_date: str, end_date: str,
                         models: str = "era5", variables: list[str] | None = None) -> dict[str, Any]:
    return {
        "latitude": float(lat),
        "longitude": float(lon),
        "hourly": ",".join(variables or WEATHER_VARIABLES),
        "timezone": "UTC",
        "start_date": str(start_date)[:10],
        "end_date": str(end_date)[:10],
        "models": models,
    }


# --- land cover classes ---

def validate_class_codes(codes) -> set[int]:
    seen = {int(c) for c in codes}
    unknown = sorted(seen - set(WORLDCOVER_CLASSES))
    if unknown:
        raise ValueError(f"unknown WorldCover class codes: {unknown}")
    return seen


# --- feature registry ---

def validate_registry(features: list[dict[str, Any]]) -> list[dict[str, Any]]:
    names: set[str] = set()
    for f in features:
        name = f.get("name")
        if not name:
            raise ValueError("feature registry entry missing name")
        if name in names:
            raise ValueError(f"duplicate feature name: {name}")
        names.add(name)
        role = f.get("role")
        if role not in REGISTRY_ROLES:
            raise ValueError(f"feature {name}: role must be one of {sorted(REGISTRY_ROLES)}")
        if role == "candidate_predictor" and not str(f.get("units") or "").strip():
            raise ValueError(f"feature {name}: candidate predictors require units")
    return features
