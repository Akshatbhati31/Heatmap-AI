"""Shared pure/os-level helpers for Phase 2.6 training dataset builder.

Canonical 100 m grid (EPSG:32643), known-answer-safe aggregation helpers,
weather assignment, schema/registry validation and CSV.gz persistence.
No network access in this module.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import math
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from auxiliary_common import haversine_km, parse_iso_utc, validate_registry  # noqa: E402
from historical_common import atomic_write_json, redact_obj, sha256_file  # noqa: E402,F401

CELL_M = 100.0


# --- canonical grid ---

def make_canonical_grid(projected_bbox, cell_size_m: float = CELL_M) -> dict[str, Any]:
    left, bottom, right, top = (float(v) for v in projected_bbox)
    origin_x = math.floor(left / cell_size_m) * cell_size_m
    origin_y_top = math.ceil(top / cell_size_m) * cell_size_m
    width = int(math.ceil((right - origin_x) / cell_size_m))
    height = int(math.ceil((origin_y_top - bottom) / cell_size_m))
    return {
        "crs": "EPSG:32643",
        "cell_size_m": float(cell_size_m),
        "origin_x": float(origin_x),
        "origin_y_top": float(origin_y_top),
        "width": width,
        "height": height,
        "transform": (float(cell_size_m), 0.0, float(origin_x), 0.0, -float(cell_size_m), float(origin_y_top), 0.0, 0.0, 1.0),
    }


def cell_id(row: int, col: int) -> str:
    return f"r{int(row):03d}c{int(col):03d}"


def spatial_block_id(row: int, col: int, block_cells: int = 15) -> str:
    return f"b{int(row) // int(block_cells):02d}_{int(col) // int(block_cells):02d}"


def intersection_fraction(row: int, col: int, grid: dict[str, Any], rect) -> float:
    cell = float(grid["cell_size_m"])
    x0 = float(grid["origin_x"]) + int(col) * cell
    x1 = x0 + cell
    y1 = float(grid["origin_y_top"]) - int(row) * cell
    y0 = y1 - cell
    iw = max(0.0, min(x1, float(rect[2])) - max(x0, float(rect[0])))
    ih = max(0.0, min(y1, float(rect[3])) - max(y0, float(rect[1])))
    return (iw * ih) / (cell * cell)


def centroid_xy(row: int, col: int, grid: dict[str, Any]) -> tuple[float, float]:
    cell = float(grid["cell_size_m"])
    return (
        float(grid["origin_x"]) + (int(col) + 0.5) * cell,
        float(grid["origin_y_top"]) - (int(row) + 0.5) * cell,
    )


# --- aggregation helpers (known-answer tested) ---

def aggregate_block_means(values: np.ndarray, valid_mask: np.ndarray, factor: int) -> tuple[np.ndarray, np.ndarray]:
    """Block means over valid pixels (fabricated-fixture helper; aligned grids)."""
    h, w = values.shape
    bh, bw = h // factor, w // factor
    v = np.asarray(values, dtype=np.float64)[: bh * factor, : bw * factor]
    m = np.asarray(valid_mask, dtype=np.float64)[: bh * factor, : bw * factor]
    vb = v.reshape(bh, factor, bw, factor)
    mb = m.reshape(bh, factor, bw, factor)
    coverage = mb.mean(axis=(1, 3))
    sums = (vb * mb).sum(axis=(1, 3))
    counts = mb.sum(axis=(1, 3))
    means = np.where(counts > 0, sums / np.where(counts > 0, counts, 1.0), np.nan)
    return means, coverage


def circular_aspect_stats(aspect_deg: np.ndarray, valid: np.ndarray) -> tuple[float | None, float | None]:
    ang = np.radians(np.asarray(aspect_deg, dtype=np.float64))
    ok = np.asarray(valid, dtype=bool) & np.isfinite(ang)
    if not np.any(ok):
        return None, None
    s = float(np.mean(np.sin(ang[ok])))
    c = float(np.mean(np.cos(ang[ok])))
    r = math.hypot(s, c)
    if r < 1e-12:
        return 0.0, 0.0
    return s / r, c / r


def passes_quality(coverage_fraction, threshold: float) -> bool:
    if coverage_fraction is None:
        return False
    try:
        return float(coverage_fraction) >= float(threshold)
    except (TypeError, ValueError):
        return False


# --- weather assignment ---

def assign_weather(lat: float, lon: float, rows: list[dict[str, Any]], satellite_ts: Any):
    """Nearest non-future weather row for a cell; (row, distance_km) or (None, None)."""
    sat = parse_iso_utc(satellite_ts)
    best = None
    best_dist = None
    for row in rows or []:
        wt_raw = row.get("weather_datetime_utc")
        if wt_raw is None:
            continue
        if parse_iso_utc(wt_raw) > sat:
            continue  # future weather is never assigned
        rlat = row.get("returned_lat", row.get("lat"))
        rlon = row.get("returned_lon", row.get("lon"))
        if rlat is None or rlon is None:
            continue
        d = haversine_km(float(lat), float(lon), float(rlat), float(rlon))
        if best_dist is None or d < best_dist:
            best, best_dist = row, d
    return (best, best_dist) if best is not None else (None, None)


# --- schema / registry / leakage ---

def _entry(name, role, units, source, description, valid_range="any", nullable=True, transformation="none", limitations=""):
    return {
        "name": name, "role": role, "units": units, "source": source,
        "description": description, "valid_range": valid_range, "nullable": nullable,
        "transformation": transformation, "limitations": limitations,
    }


FEATURE_REGISTRY: list[dict[str, Any]] = [
    _entry("cell_id", "geo_identifier", "identifier", "canonical grid", "Deterministic 100 m cell identifier, stable across dates.", "rNNNcNNN pattern", False),
    _entry("grid_row", "geo_identifier", "index", "canonical grid", "Grid row (0 = north).", ">=0", False),
    _entry("grid_column", "geo_identifier", "index", "canonical grid", "Grid column (0 = west).", ">=0", False),
    _entry("centroid_x_m", "geo_identifier", "m", "canonical grid", "Cell centroid easting EPSG:32643.", "projected metres", False),
    _entry("centroid_y_m", "geo_identifier", "m", "canonical grid", "Cell centroid northing EPSG:32643.", "projected metres", False),
    _entry("latitude", "geo_identifier", "deg", "canonical grid", "Cell centroid latitude.", "[-90,90]", False, "metadata/grouping only; never a matrix predictor (location memorisation)"),
    _entry("longitude", "geo_identifier", "deg", "canonical grid", "Cell centroid longitude.", "[-180,180]", False, "metadata/grouping only; never a matrix predictor (location memorisation)"),
    _entry("study_area_id", "geo_identifier", "identifier", "historical config", "Study area identifier (delhi-core-v1).", "", False),
    _entry("cell_area_m2", "geo_identifier", "m2", "canonical grid", "Cell plan area (10000 m2).", "10000", False),
    _entry("study_intersection_fraction", "qc", "fraction", "canonical grid", "Fraction of cell inside study bbox rectangle.", "[0,1]", False),
    _entry("spatial_block_id", "geo_identifier", "identifier", "canonical grid", "1500 m spatial block id for grouped evaluation.", "bNN_NN pattern", False),
    _entry("scene_id", "provenance", "identifier", "Landsat archive sidecar", "Permanent Planetary Computer scene id.", "", False),
    _entry("observation_timestamp_utc", "provenance", "ISO8601 UTC", "archive sidecar", "Exact Landsat acquisition timestamp (UTC).", "", False, "grouping only; never a numeric predictor"),
    _entry("observation_date", "temporal_grouping", "date", "archive sidecar", "Acquisition calendar date (UTC).", "", False),
    _entry("observation_year", "temporal_grouping", "year", "derived", "Acquisition year.", "", False),
    _entry("observation_month", "temporal_grouping", "month", "derived", "Acquisition month.", "[1,12]", False),
    _entry("day_of_year", "temporal_grouping", "day", "derived", "Leap-aware day of year.", "[1,366]", False),
    _entry("day_of_year_sin", "candidate_predictor", "unitless", "derived", "Cyclic day-of-year sine (leap-aware denominator).", "[-1,1]"),
    _entry("day_of_year_cos", "candidate_predictor", "unitless", "derived", "Cyclic day-of-year cosine (leap-aware denominator).", "[-1,1]"),
    _entry("acquisition_hour_local", "temporal_grouping", "hour", "derived", "Acquisition hour Asia/Kolkata (UTC+5:30 fixed, no DST).", "[0,23]", False),
    _entry("season", "temporal_grouping", "category", "derived", "Meteorological season DJF/MAM/JJA/SON.", "DJF|MAM|JJA|SON", False),
    _entry("observed_lst_c", "target", "degC", "Landsat C2 L2 ST_B10 archive", "Mean observed land-surface temperature over valid thermal pixels in cell. FORBIDDEN as predictor.", "[-30,80]", False),
    _entry("lst_median_c", "qc", "degC", "derived from target raster", "QC only; forbidden predictor (target-derived).", "[-30,80]"),
    _entry("lst_std_c", "qc", "degC", "derived from target raster", "QC only; forbidden predictor (target-derived).", "[0,100]"),
    _entry("thermal_valid_fraction", "qc", "fraction", "QA mask aggregation", "Fraction of cell with scientifically valid thermal pixels.", "[0,1]", False),
    _entry("optical_valid_fraction", "qc", "fraction", "QA mask aggregation", "Fraction of cell with valid optical pixels.", "[0,1]", False),
    _entry("ndvi_mean", "candidate_predictor", "unitless", "persisted Landsat NDVI band", "Mean NDVI over optical-valid pixels; null when no valid optical pixels.", "[-1,1]"),
    _entry("ndbi_mean", "candidate_predictor", "unitless", "persisted Landsat NDBI band", "Mean NDBI over optical-valid pixels; null when no valid optical pixels.", "[-1,1]"),
    _entry("elevation_mean_m", "candidate_predictor", "m", "Copernicus DEM GLO-30 (DSM)", "Mean DSM elevation over valid DEM pixels in cell.", "[-500,9000]", True, "masked warp-average; null when no valid DEM pixels"),
    _entry("slope_mean_deg", "candidate_predictor", "deg", "derived from DEM (Phase 2.5)", "Mean slope over valid pixels.", "[0,90]", True),
    _entry("relief_mean_m", "candidate_predictor", "m", "derived from DEM (Phase 2.5)", "Mean local relief (5x5 std) over valid pixels.", "[0,1000]", True),
    _entry("aspect_sin", "candidate_predictor", "unitless", "derived from DEM aspect", "Mean sine of aspect unit vectors (circular mean).", "[-1,1]", True, "null when no valid non-flat aspect pixels"),
    _entry("aspect_cos", "candidate_predictor", "unitless", "derived from DEM aspect", "Mean cosine of aspect unit vectors (circular mean).", "[-1,1]", True, "null when no valid non-flat aspect pixels"),
    _entry("tree_fraction", "candidate_predictor", "fraction", "ESA WorldCover 2021 v200 class 10", "Area fraction, 2021 baseline only.", "[0,1]", True),
    _entry("green_fraction", "candidate_predictor", "fraction", "WorldCover classes 10/20/30/40/90/95", "Vegetation classes fraction, 2021 baseline. Overlaps tree_fraction.", "[0,1]", True),
    _entry("built_fraction", "candidate_predictor", "fraction", "WorldCover class 50", "Built-up fraction, 2021 baseline. Not building-footprint density.", "[0,1]", True),
    _entry("water_fraction", "candidate_predictor", "fraction", "WorldCover class 80", "Permanent water fraction, 2021 baseline.", "[0,1]", True),
    _entry("bare_fraction", "candidate_predictor", "fraction", "WorldCover class 60", "Bare/sparse vegetation fraction, 2021 baseline.", "[0,1]", True),
    _entry("water_distance_m", "candidate_predictor", "m", "WorldCover class 80 chamfer (Phase 2.5)", "Approximate distance to mapped water (100 m cells); water outside study bounds missed.", "[0,50000]", True),
    _entry("landcover_dominant_class", "candidate_predictor", "class code", "ESA WorldCover 2021 v200", "Modal class in cell (categorical; never averaged).", "official codes", True),
    _entry("air_temperature_c", "candidate_predictor", "degC", "Open-Meteo ERA5 temperature_2m", "2 m air temperature at matched hour (NOT LST).", "[-60,60]", True),
    _entry("relative_humidity_pct", "candidate_predictor", "%", "Open-Meteo ERA5 relative_humidity_2m", "2 m relative humidity (provider; Magnus fallback documented).", "[0,100]", True),
    _entry("dew_point_c", "candidate_predictor", "degC", "Open-Meteo ERA5 dew_point_2m", "2 m dew point.", "[-80,40]", True),
    _entry("wind_speed_ms", "candidate_predictor", "m/s", "Open-Meteo ERA5 wind_speed_10m", "Converted from km/h dividing by 3.6.", "[0,80]", True),
    _entry("wind_dir_sin", "candidate_predictor", "unitless", "derived from wind_direction_10m", "Sine of wind direction (circular).", "[-1,1]", True),
    _entry("wind_dir_cos", "candidate_predictor", "unitless", "derived from wind_direction_10m", "Cosine of wind direction (circular).", "[-1,1]", True),
    _entry("shortwave_radiation_wm2", "candidate_predictor", "W/m2", "Open-Meteo ERA5 shortwave_radiation", "Mean downwelling shortwave flux over matched hour.", "[0,1400]", True),
    _entry("precipitation_mm", "candidate_predictor", "mm", "Open-Meteo ERA5 precipitation", "Accumulation over matched hour.", "[0,500]", True),
    _entry("surface_pressure_hpa", "candidate_predictor", "hPa", "Open-Meteo ERA5 surface_pressure", "Mean sea-level pressure.", "[800,1100]", True),
    _entry("cloud_cover_pct", "candidate_predictor", "%", "Open-Meteo ERA5 cloud_cover", "Total cloud cover.", "[0,100]", True),
    _entry("precip_prev_24h_mm", "candidate_predictor", "mm", "derived preceding-only (Phase 2.5)", "Precipitation sum over 24 hourly values ending at matched hour.", "[0,1000]", True, "null when window incomplete"),
    _entry("precip_prev_72h_mm", "candidate_predictor", "mm", "derived preceding-only (Phase 2.5)", "Precipitation sum over 72 hourly values ending at matched hour.", "[0,2000]", True, "null when window incomplete"),
    _entry("temp_prev_24h_mean_c", "candidate_predictor", "degC", "derived preceding-only (Phase 2.5)", "Mean air temperature over preceding 24 h.", "[-60,60]", True, "null when window incomplete"),
    _entry("radiation_prev_24h_mean_wm2", "candidate_predictor", "W/m2", "derived preceding-only (Phase 2.5)", "Mean shortwave over preceding 24 h.", "[0,1400]", True, "null when window incomplete"),
    _entry("weather_location_id", "provenance", "identifier", "Open-Meteo ERA5 returned coords", "Returned grid cell identifier (lat_lon).", "", False),
    _entry("weather_datetime_utc", "provenance", "ISO8601 UTC", "Open-Meteo ERA5 hourly", "Matched weather hour (<= satellite ts).", "", False),
    _entry("weather_diff_minutes", "qc", "min", "derived", "Weather minus satellite timestamp (always <= 0).", "[-60,0]", False),
    _entry("weather_distance_km", "qc", "km", "derived", "Cell centroid to returned ERA5 coords distance.", "[0,200]", False),
    _entry("dataset_version", "provenance", "version string", "builder config", "Dataset version stamp.", "", False),
]

FORBIDDEN_PREDICTORS = {
    "observed_lst_c", "lst_median_c", "lst_std_c", "lst_min_c", "lst_max_c",
    "lst_p10_c", "lst_p90_c", "thermal_dn", "scene_id", "cell_id",
    "observation_timestamp_utc", "latitude", "longitude",
    "grid_row", "grid_column", "centroid_x_m", "centroid_y_m",
}

PREDICTOR_ALLOWLIST = [e["name"] for e in FEATURE_REGISTRY if e["role"] == "candidate_predictor"]
DATASET_COLUMNS = [e["name"] for e in FEATURE_REGISTRY]


def validate_training_schema(registry: list[dict[str, Any]]) -> bool:
    validate_registry(registry)
    by_name = {e["name"]: e for e in registry}
    for name in PREDICTOR_ALLOWLIST:
        if name in FORBIDDEN_PREDICTORS:
            raise ValueError(f"forbidden predictor in allowlist: {name}")
    for entry in registry:
        if entry.get("role") == "candidate_predictor" and entry.get("name") in FORBIDDEN_PREDICTORS:
            raise ValueError(f"forbidden predictor marked candidate: {entry.get('name')}")
    targets = [e for e in registry if e.get("role") == "target"]
    if len(targets) != 1 or targets[0].get("name") != "observed_lst_c":
        raise ValueError("schema must declare exactly one target: observed_lst_c")
    return True


# --- persistence ---

def assert_unique_keys(pairs) -> None:
    seen: set = set()
    for pair in pairs:
        key = tuple(pair)
        if key in seen:
            raise ValueError(f"duplicate primary key: {key}")
        seen.add(key)


def write_dataset_csv_gz(path: str | Path, rows: list[dict[str, Any]], columns: list[str]) -> str:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    with open(tmp, "wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
            text = io.TextIOWrapper(gz, encoding="utf-8", newline="")
            writer = csv.DictWriter(text, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            for row in rows:
                writer.writerow({c: ("" if row.get(c) is None else row.get(c)) for c in columns})
            text.flush()
    os.replace(tmp, target)
    return sha256_file(target)


def read_dataset_csv_gz(path: str | Path) -> list[dict[str, str]]:
    with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))
