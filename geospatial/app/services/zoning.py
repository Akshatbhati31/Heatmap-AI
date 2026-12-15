"""Zoning utilities for the synthetic demo test area.

This module is deliberately independent of the HTTP layer. A future live
provider can reuse the same geometry validation approach with GIS source data.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator
from rasterio.features import geometry_mask
from rasterio.warp import transform_geom
from shapely.geometry import Polygon, mapping, shape

from app.services.acquisition import BoundingBox
from app.services.ndbi import classify_ndbi
from app.services.ndvi import classify_ndvi
from app.services.temperature import classify_lst

if TYPE_CHECKING:
    from app.services.processing import ProcessedEnvironmentData

APP_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DEMO_FILE = APP_DIR / "data" / "demo_zones.json"


class GeoPoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class TestArea(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    city_label: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=1200)
    center: GeoPoint
    disclaimer: str = Field(min_length=1, max_length=1600)


class DemoGrid(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rows: int = Field(ge=1, le=20)
    columns: int = Field(ge=1, le=20)
    cell_width_deg: float = Field(gt=0, le=0.2)
    cell_height_deg: float = Field(gt=0, le=0.2)
    gap_deg: float = Field(ge=0, le=0.05)


class DemoZoneSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    zone_id: str = Field(pattern=r"^[a-z0-9_-]+$", max_length=64)
    name: str = Field(min_length=1, max_length=160)
    row: int = Field(ge=0)
    col: int = Field(ge=0)
    land_surface_temp_c: float = Field(ge=-30, le=80)
    ndvi: float = Field(ge=-1, le=1)
    ndbi: float = Field(ge=-1, le=1)
    vegetation_pct: float = Field(ge=0, le=100)
    built_up_pct: float = Field(ge=0, le=100)


class DemoAreaConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    test_area: TestArea
    grid: DemoGrid
    zones: list[DemoZoneSpec] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def validate_grid(self) -> "DemoAreaConfig":
        ids: set[str] = set()
        positions: set[tuple[int, int]] = set()
        for zone in self.zones:
            if zone.zone_id in ids:
                raise ValueError(f"Duplicate zone_id: {zone.zone_id}")
            ids.add(zone.zone_id)
            if not (0 <= zone.row < self.grid.rows):
                raise ValueError(f"{zone.zone_id}: row outside configured grid")
            if not (0 <= zone.col < self.grid.columns):
                raise ValueError(f"{zone.zone_id}: col outside configured grid")
            pos = (zone.row, zone.col)
            if pos in positions:
                raise ValueError(f"Duplicate grid position: {pos}")
            positions.add(pos)
        return self


class ZonedArea(BaseModel):
    """A validated demo zone paired with its generated GeoJSON polygon."""

    spec: DemoZoneSpec
    geometry: dict[str, Any]


def resolve_demo_path(configured_path: str | None) -> Path:
    """Resolve the demo file path, preferring the packaged data directory."""

    if not configured_path:
        return DEFAULT_DEMO_FILE

    candidate = Path(configured_path)
    if candidate.is_absolute():
        return candidate

    cwd_candidate = Path.cwd() / candidate
    if cwd_candidate.exists():
        return cwd_candidate

    return APP_DIR.parent / candidate


def load_demo_area(
    configured_path: str | None = None,
    center_override: tuple[float, float] | None = None,
) -> DemoAreaConfig:
    """Load and validate the synthetic test area."""

    path = resolve_demo_path(configured_path)
    if not path.exists():
        raise FileNotFoundError(f"Demo dataset not found: {path}")

    with path.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)

    config = DemoAreaConfig.model_validate(raw)

    if center_override is not None:
        lat, lon = center_override
        config.test_area.center = GeoPoint(lat=lat, lon=lon)

    return config


def _beveled_rectangle(
    west: float,
    south: float,
    east: float,
    north: float,
    bevel: float,
) -> Polygon:
    coordinates = [
        (west + bevel, south),
        (east - bevel, south),
        (east, south + bevel),
        (east, north - bevel),
        (east - bevel, north),
        (west + bevel, north),
        (west, north - bevel),
        (west, south + bevel),
        (west + bevel, south),
    ]
    return Polygon(coordinates)


def _geometry_dict(polygon: Polygon) -> dict[str, Any]:
    geometry = mapping(polygon)
    if geometry["type"] != "Polygon":
        raise ValueError("Expected a Polygon geometry")

    return {
        "type": "Polygon",
        "coordinates": [
            [[round(float(x), 7), round(float(y), 7)] for x, y in ring]
            for ring in geometry["coordinates"]
        ],
    }


def build_zoned_area(
    config: DemoAreaConfig,
    center_override: tuple[float, float] | None = None,
) -> list[ZonedArea]:
    """Generate one validated polygon per configured zone."""

    grid = config.grid
    center = config.test_area.center
    if center_override is not None:
        center = GeoPoint(lat=center_override[0], lon=center_override[1])

    total_width = grid.columns * grid.cell_width_deg + (grid.columns - 1) * grid.gap_deg
    total_height = grid.rows * grid.cell_height_deg + (grid.rows - 1) * grid.gap_deg
    bevel = min(grid.cell_width_deg, grid.cell_height_deg) * 0.12

    zoned: list[ZonedArea] = []
    for spec in config.zones:
        west = (
            center.lon
            - total_width / 2
            + spec.col * (grid.cell_width_deg + grid.gap_deg)
        )
        south = (
            center.lat
            - total_height / 2
            + spec.row * (grid.cell_height_deg + grid.gap_deg)
        )
        east = west + grid.cell_width_deg
        north = south + grid.cell_height_deg

        polygon = _beveled_rectangle(west, south, east, north, bevel)
        if polygon.is_empty or not polygon.is_valid:
            raise ValueError(f"Invalid generated polygon for {spec.zone_id}")

        zoned.append(
            ZonedArea(
                spec=spec,
                geometry=_geometry_dict(polygon),
            )
        )

    return zoned


def geometry_bbox(geometry: dict[str, Any]) -> tuple[float, float, float, float]:
    """Return a lon/lat bounding box for a Polygon or MultiPolygon geometry."""

    geom_type = geometry.get("type")
    if geom_type not in {"Polygon", "MultiPolygon"}:
        raise ValueError("Only Polygon and MultiPolygon geometries are supported")

    geom = shape(geometry)
    if geom.is_empty or not geom.is_valid:
        raise ValueError(f"Invalid {geom_type} geometry")

    minx, miny, maxx, maxy = geom.bounds
    return float(minx), float(miny), float(maxx), float(maxy)


def data_quality_label(mode: Literal["demo", "live"]) -> str:
    return "synthetic_demo" if mode == "demo" else "observed_l2"


@dataclass(frozen=True)
class DynamicZone:
    """A dynamically generated non-overlapping zone polygon within an AOI."""

    zone_id: str
    name: str
    geometry: dict[str, Any]


@dataclass(frozen=True)
class ZoneAggregateMetrics:
    """Environmental metrics aggregated from processed raster pixels for one zone."""

    zone_id: str
    name: str
    geometry: dict[str, Any]
    land_surface_temp_c: float
    ndvi: float
    ndbi: float
    vegetation_pct: float
    built_up_pct: float
    thermal_class: str
    vegetation_class: str
    built_up_class: str
    valid_pixel_pct: float
    lst_median_c: float | None = None
    lst_std_c: float | None = None
    lst_min_c: float | None = None
    lst_max_c: float | None = None
    lst_p10_c: float | None = None
    lst_p90_c: float | None = None
    valid_pixel_count: int = 0
    thermal_valid_count: int = 0
    optical_valid_count: int = 0
    zone_pixel_count: int = 0


def _sector_label(row: int, col: int, rows: int, cols: int) -> str:
    v_label = "North" if row == rows - 1 else ("South" if row == 0 else "Central")
    h_label = "West" if col == 0 else ("East" if col == cols - 1 else "Mid")
    if rows == 1 and cols == 1:
        return "Center"
    if v_label == "Central" and h_label == "Mid":
        return "Central"
    if h_label == "Mid":
        return v_label
    if v_label == "Central":
        return h_label
    return f"{v_label}-{h_label}"


def _choose_grid_dimensions(aoi_bbox: BoundingBox) -> tuple[int, int]:
    lon_span = aoi_bbox.east - aoi_bbox.west
    lat_span = aoi_bbox.north - aoi_bbox.south
    if lon_span < 0.03 and lat_span < 0.03:
        return 2, 2
    if lon_span >= 0.18 and lat_span >= 0.18:
        return 3, 3
    if lon_span >= lat_span:
        return 2, 3
    return 3, 2


def build_dynamic_zones(
    aoi_bbox: BoundingBox,
    rows: int | None = None,
    cols: int | None = None,
) -> list[DynamicZone]:
    """Partition an AOI bounding box into non-overlapping valid GeoJSON Polygons."""

    auto_rows, auto_cols = _choose_grid_dimensions(aoi_bbox)
    n_rows = rows if rows is not None else auto_rows
    n_cols = cols if cols is not None else auto_cols
    if n_rows < 1 or n_cols < 1:
        raise ValueError("Grid rows and cols must be >= 1")

    lon_step = (aoi_bbox.east - aoi_bbox.west) / n_cols
    lat_step = (aoi_bbox.north - aoi_bbox.south) / n_rows

    zones: list[DynamicZone] = []
    idx = 1
    # Iterate top-to-bottom (North to South), left-to-right (West to East)
    for row in range(n_rows - 1, -1, -1):
        south = aoi_bbox.south + row * lat_step
        north = aoi_bbox.north if row == n_rows - 1 else aoi_bbox.south + (row + 1) * lat_step
        for col in range(n_cols):
            west = aoi_bbox.west + col * lon_step
            east = aoi_bbox.east if col == n_cols - 1 else aoi_bbox.west + (col + 1) * lon_step

            poly = Polygon(
                [
                    (west, south),
                    (east, south),
                    (east, north),
                    (west, north),
                    (west, south),
                ]
            )
            if poly.is_empty or not poly.is_valid:
                raise ValueError(f"Generated invalid zone polygon at row={row}, col={col}")

            zone_id = f"zone_{idx:03d}"
            sector = _sector_label(row, col, n_rows, n_cols)
            zones.append(
                DynamicZone(
                    zone_id=zone_id,
                    name=f"Zone {idx:02d} · {sector}",
                    geometry=_geometry_dict(poly),
                )
            )
            idx += 1

    return zones


def aggregate_zones_from_processed(
    processed: "ProcessedEnvironmentData",
    zones: list[DynamicZone],
    min_valid_coverage_pct: float = 10.0,
) -> list[ZoneAggregateMetrics]:
    """Aggregate calibrated LST, NDVI, NDBI, and cover percentages per zone."""

    from app.services.processing import (
        NDBI_BUILT_UP_THRESHOLD,
        NDVI_VEGETATION_THRESHOLD,
    )

    if not zones:
        raise ValueError("At least one zone is required for aggregation")

    results: list[ZoneAggregateMetrics] = []
    excluded_ids: list[str] = []
    out_shape = (processed.height, processed.width)

    for zone in zones:
        reprojected = transform_geom(
            "EPSG:4326",
            processed.crs,
            zone.geometry,
        )
        zone_mask = geometry_mask(
            [reprojected],
            out_shape=out_shape,
            transform=processed.transform,
            invert=True,
            all_touched=False,
        )
        if not np.any(zone_mask):
            zone_mask = geometry_mask(
                [reprojected],
                out_shape=out_shape,
                transform=processed.transform,
                invert=True,
                all_touched=True,
            )

        zone_total = int(np.count_nonzero(zone_mask))
        if zone_total == 0:
            continue

        zone_thermal = zone_mask & processed.thermal_valid_mask
        zone_optical = zone_mask & processed.optical_valid_mask
        both_count = int(np.count_nonzero(zone_thermal & zone_optical))
        valid_pct = round((both_count / zone_total) * 100.0, 1)
        if valid_pct < min_valid_coverage_pct:
            excluded_ids.append(zone.zone_id)
            continue

        thm_count = int(np.count_nonzero(zone_thermal))
        opt_count = int(np.count_nonzero(zone_optical))
        if thm_count == 0 or opt_count == 0:
            continue

        mean_lst = round(float(np.mean(processed.lst_c[zone_thermal])), 1)
        mean_ndvi = round(float(np.mean(processed.ndvi[zone_optical])), 2)
        mean_ndbi = round(float(np.mean(processed.ndbi[zone_optical])), 2)

        veg_pixels = int(
            np.count_nonzero(processed.ndvi[zone_optical] >= NDVI_VEGETATION_THRESHOLD)
        )
        built_pixels = int(
            np.count_nonzero(processed.ndbi[zone_optical] >= NDBI_BUILT_UP_THRESHOLD)
        )

        veg_pct = round((veg_pixels / opt_count) * 100.0, 1)
        built_pct = round((built_pixels / opt_count) * 100.0, 1)

        lst_vals = processed.lst_c[zone_thermal]
        lst_median_c = round(float(np.median(lst_vals)), 2)
        lst_std_c = round(float(np.std(lst_vals)), 2)
        lst_min_c = round(float(np.min(lst_vals)), 1)
        lst_max_c = round(float(np.max(lst_vals)), 1)
        lst_p10_c = round(float(np.percentile(lst_vals, 10)), 1)
        lst_p90_c = round(float(np.percentile(lst_vals, 90)), 1)
        results.append(
            ZoneAggregateMetrics(
                zone_id=zone.zone_id,
                name=zone.name,
                geometry=zone.geometry,
                land_surface_temp_c=mean_lst,
                ndvi=mean_ndvi,
                ndbi=mean_ndbi,
                vegetation_pct=veg_pct,
                built_up_pct=built_pct,
                thermal_class=classify_lst(mean_lst),
                vegetation_class=classify_ndvi(mean_ndvi),
                built_up_class=classify_ndbi(mean_ndbi),
                valid_pixel_pct=valid_pct,
                lst_median_c=lst_median_c, lst_std_c=lst_std_c, lst_min_c=lst_min_c,
                lst_max_c=lst_max_c, lst_p10_c=lst_p10_c, lst_p90_c=lst_p90_c,
                valid_pixel_count=both_count, thermal_valid_count=thm_count,
                optical_valid_count=opt_count, zone_pixel_count=zone_total,
            )
        )

    if not results:
        raise ValueError(
            f"No zones passed the {min_valid_coverage_pct}% valid-pixel coverage threshold; "
            f"excluded zones: {excluded_ids}"
        )

    return results
