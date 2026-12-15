"""Dataset Ingestion & Validation Interface for Incoming Geospatial Datasets.

Supports Parquet, CSV, and pre-loaded DataFrames without modifying the
existing production FastAPI routes or scoring behaviour.

Schema note: Exact column names and encodings (e.g., WKB vs WKT geometry,
`valid_pixel_coverage` scale [0,1] vs [0,100], `scene_id` naming) for the
upcoming Delhi EPSG:32643 100m dataset are marked in `SCHEMA_CONFIRMATION_ITEMS`
and must be confirmed against the first sample file via `ColumnMapping`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

import pandas as pd

CORE_BOUNDS: dict[str, tuple[float, float]] = {
    "land_surface_temp_c": (-30.0, 80.0),
    "ndvi": (-1.0, 1.0),
    "ndbi": (-1.0, 1.0),
    "vegetation_pct": (0.0, 100.0),
    "built_up_pct": (0.0, 100.0),
}

# Fields whose exact column names, units, or encodings require confirmation
# once a sample of the incoming Delhi geospatial dataset is delivered.
SCHEMA_CONFIRMATION_ITEMS: dict[str, str] = {
    "geometry": "Confirm encoding (GeoJSON dict/JSON, WKB bytes, or WKT string) and CRS (EPSG:32643 vs EPSG:4326).",
    "valid_pixel_coverage": "Confirm exact column name and scale ([0.0, 1.0] fraction vs [0.0, 100.0] percentage).",
    "scene_id": "Confirm exact Landsat scene identifier column name (e.g. scene_id, landsat_scene_id, stac_item_id).",
    "spatial_block_id": "Confirm whether precomputed spatial CV block IDs are included or derived from 100m grid indices.",
    "sentinel2_metadata": "Confirm Sentinel-2 matching columns (s2_scene_id, s2_acquisition_date, s2_cloud_cover_pct).",
    "era5_weather": "Confirm ERA5 join timestamp granularity (hourly/3-hourly UTC) and variable names/units.",
    "copernicus_dem": "Confirm Copernicus DEM column names (elevation_m, slope_deg, aspect_deg).",
    "esa_worldcover_2021": "Confirm WorldCover 2021 land-cover fraction column names.",
}


class DatasetIngestionError(ValueError):
    """Raised when an incoming dataset cannot be loaded or fails validation."""


@dataclass(frozen=True)
class ColumnMapping:
    """Explicit column alias mapping from incoming Parquet/CSV to canonical names."""

    aliases: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class IngestionConfig:
    """Validation configuration for incoming satellite zone-observation tables."""

    allow_synthetic: bool = False
    min_valid_pixel_coverage: float = 0.5
    coverage_scale: Literal_CoverageScale = "fraction"  # "fraction" [0,1] or "percent" [0,100]
    require_geometry: bool = True
    require_scene_id: bool = True
    require_city: bool = False
    deduplicate_check: bool = True
    column_mapping: ColumnMapping = field(default_factory=ColumnMapping)


# Use string literal alias compatible with Python 3.10+ without extra imports
Literal_CoverageScale = str


@dataclass(frozen=True)
class IngestionReport:
    """Audit summary produced by dataset ingestion."""

    total_rows: int
    accepted_rows: int
    rejected_low_coverage: int
    unique_zones: int
    unique_cities: list[str]
    unique_dates: int
    date_range: tuple[str | None, str | None]
    synthetic_rows: int
    real_rows: int
    data_sources: list[str]
    records: list[dict[str, Any]]


def _is_finite_number(val: Any) -> bool:
    return (
        isinstance(val, (int, float))
        and not isinstance(val, bool)
        and math.isfinite(float(val))
    )


def _parse_iso_dt(val: Any, row_idx: int) -> tuple[datetime, str]:
    if not isinstance(val, str) or not val.strip():
        raise DatasetIngestionError(f"Row {row_idx}: missing or empty 'acquisition_date'.")
    s = val.strip()
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError as exc:
        raise DatasetIngestionError(
            f"Row {row_idx}: invalid ISO 'acquisition_date' ({val!r})."
        ) from exc
    return dt, s


def _validate_geometry(geom: Any, row_idx: int) -> None:
    if geom is None or (isinstance(geom, float) and math.isnan(geom)):
        raise DatasetIngestionError(f"Row {row_idx}: 'geometry' is missing.")
    if isinstance(geom, Mapping):
        if not geom.get("type") or not geom.get("coordinates"):
            raise DatasetIngestionError(f"Row {row_idx}: invalid GeoJSON geometry mapping.")
        return
    if isinstance(geom, (bytes, bytearray)):
        if len(geom) == 0:
            raise DatasetIngestionError(f"Row {row_idx}: empty WKB geometry bytes.")
        return
    if isinstance(geom, str):
        if not geom.strip():
            raise DatasetIngestionError(f"Row {row_idx}: empty geometry string.")
        return
    raise DatasetIngestionError(
        f"Row {row_idx}: unsupported geometry type {type(geom).__name__}."
    )


def read_tabular_dataset(
    source: str | Path | pd.DataFrame,
    *,
    parquet_reader: Callable[[Path], pd.DataFrame] | None = None,
) -> pd.DataFrame:
    """Load Parquet, CSV, or DataFrame without modifying source files."""
    if isinstance(source, pd.DataFrame):
        return source.copy()

    path = Path(source)
    if not path.exists():
        raise DatasetIngestionError(f"Dataset file not found: {path}")

    suffix = path.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(path)
    if suffix in {".parquet", ".pq"}:
        if parquet_reader is not None:
            return parquet_reader(path)
        try:
            return pd.read_parquet(path)
        except ImportError as exc:
            raise DatasetIngestionError(
                "Parquet support requires 'pyarrow' or 'fastparquet' installed."
            ) from exc

    raise DatasetIngestionError(
        f"Unsupported dataset format '{suffix}'. Expected .parquet or .csv."
    )


def ingest_zone_observations(
    source: str | Path | pd.DataFrame,
    config: IngestionConfig | None = None,
    *,
    parquet_reader: Callable[[Path], pd.DataFrame] | None = None,
) -> IngestionReport:
    """Load and validate repeated zone-date satellite observations."""
    cfg = config or IngestionConfig()
    df = read_tabular_dataset(source, parquet_reader=parquet_reader)

    if df.empty:
        raise DatasetIngestionError("Incoming dataset contains 0 rows.")

    if cfg.column_mapping.aliases:
        df = df.rename(columns=dict(cfg.column_mapping.aliases))

    required_cols = {
        "zone_id",
        "acquisition_date",
        "land_surface_temp_c",
        "ndvi",
        "ndbi",
        "vegetation_pct",
        "built_up_pct",
        "valid_pixel_coverage",
        "is_synthetic",
        "data_source",
    }
    if cfg.require_geometry:
        required_cols.add("geometry")
    if cfg.require_scene_id:
        required_cols.add("scene_id")

    missing_cols = sorted(required_cols - set(df.columns))
    if missing_cols:
        raise DatasetIngestionError(
            f"Incoming dataset is missing required columns: {missing_cols}"
        )

    accepted: list[dict[str, Any]] = []
    rejected_low_cov = 0
    seen_zone_dates: set[tuple[str, str, str]] = set()
    parsed_dates: list[tuple[datetime, str]] = []
    sources: set[str] = set()
    cities: set[str] = set()
    synthetic_count = 0

    for idx, row in enumerate(df.to_dict(orient="records")):
        zone_id = row.get("zone_id")
        if not isinstance(zone_id, str) or not zone_id.strip():
            raise DatasetIngestionError(f"Row {idx}: 'zone_id' must be a non-empty string.")
        zone_id = zone_id.strip()

        raw_city = row.get("city")
        city_val = raw_city.strip() if isinstance(raw_city, str) and raw_city.strip() else ""
        if cfg.require_city and not city_val:
            raise DatasetIngestionError(f"Row {idx} ({zone_id}): 'city' is required when require_city=True.")

        if cfg.require_geometry:
            _validate_geometry(row.get("geometry"), idx)

        dt, date_str = _parse_iso_dt(row.get("acquisition_date"), idx)
        if cfg.deduplicate_check:
            key = (city_val, zone_id, date_str)
            if key in seen_zone_dates:
                raise DatasetIngestionError(
                    f"Row {idx}: duplicate observation for (city={city_val!r}, zone_id={zone_id!r}, acquisition_date={date_str!r})."
                )
            seen_zone_dates.add(key)

        is_syn = row.get("is_synthetic")
        if not isinstance(is_syn, (bool,)):
            # Accept numpy.bool_ via explicit bool check when not string/int
            if type(is_syn).__name__ == "bool_":
                is_syn = bool(is_syn)
            else:
                raise DatasetIngestionError(
                    f"Row {idx} ({zone_id}): 'is_synthetic' must be boolean, got {is_syn!r}."
                )
        if is_syn and not cfg.allow_synthetic:
            raise DatasetIngestionError(
                f"Row {idx} ({zone_id}): synthetic record rejected (allow_synthetic=False)."
            )

        data_source = row.get("data_source")
        if not isinstance(data_source, str) or not data_source.strip():
            raise DatasetIngestionError(
                f"Row {idx} ({zone_id}): 'data_source' must be a non-empty string."
            )

        if cfg.require_scene_id:
            scene_id = row.get("scene_id")
            if not isinstance(scene_id, str) or not scene_id.strip():
                raise DatasetIngestionError(
                    f"Row {idx} ({zone_id}): 'scene_id' must be a non-empty string."
                )

        cov = row.get("valid_pixel_coverage")
        if not _is_finite_number(cov):
            raise DatasetIngestionError(
                f"Row {idx} ({zone_id}): 'valid_pixel_coverage' must be finite, got {cov!r}."
            )
        cov_f = float(cov)
        max_cov = 100.0 if cfg.coverage_scale == "percent" else 1.0
        if not (0.0 <= cov_f <= max_cov):
            raise DatasetIngestionError(
                f"Row {idx} ({zone_id}): 'valid_pixel_coverage'={cov_f} outside [0, {max_cov}]."
            )

        for col, (lo, hi) in CORE_BOUNDS.items():
            val = row.get(col)
            if not _is_finite_number(val):
                raise DatasetIngestionError(
                    f"Row {idx} ({zone_id}): '{col}' must be finite, got {val!r}."
                )
            fval = float(val)
            if not (lo <= fval <= hi):
                raise DatasetIngestionError(
                    f"Row {idx} ({zone_id}): '{col}'={fval} outside [{lo}, {hi}]."
                )
            row[col] = fval

        if row["vegetation_pct"] + row["built_up_pct"] > 100.0 + 1e-6:
            raise DatasetIngestionError(
                f"Row {idx} ({zone_id}): vegetation_pct + built_up_pct exceeds 100%."
            )

        if cov_f < cfg.min_valid_pixel_coverage:
            rejected_low_cov += 1
            continue

        row["zone_id"] = zone_id
        if city_val:
            row["city"] = city_val
            cities.add(city_val)
        row["is_synthetic"] = bool(is_syn)
        row["data_source"] = data_source.strip()
        row.setdefault("name", zone_id)

        if row["is_synthetic"]:
            synthetic_count += 1
        sources.add(row["data_source"])
        parsed_dates.append((dt, date_str))
        accepted.append(row)

    if not accepted:
        raise DatasetIngestionError(
            "No records remained after valid_pixel_coverage filtering."
        )

    parsed_dates.sort(key=lambda item: item[0])
    unique_zones = len({(r.get("city", ""), r["zone_id"]) for r in accepted})
    unique_dates = len({r["acquisition_date"] for r in accepted})

    return IngestionReport(
        total_rows=len(df),
        accepted_rows=len(accepted),
        rejected_low_coverage=rejected_low_cov,
        unique_zones=unique_zones,
        unique_cities=sorted(cities),
        unique_dates=unique_dates,
        date_range=(parsed_dates[0][1], parsed_dates[-1][1]),
        synthetic_rows=synthetic_count,
        real_rows=len(accepted) - synthetic_count,
        data_sources=sorted(sources),
        records=accepted,
    )
