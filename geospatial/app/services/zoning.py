"""Zoning utilities for the synthetic demo test area.

This module is deliberately independent of the HTTP layer. A future live
provider can reuse the same geometry validation approach with GIS source data.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from shapely.geometry import Polygon, mapping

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
    """Return a lon/lat bounding box for a Polygon geometry."""

    if geometry.get("type") != "Polygon":
        raise ValueError("Only Polygon geometries are supported in the demo provider")

    ring = geometry.get("coordinates", [[]])[0]
    if not ring:
        raise ValueError("Geometry has no coordinates")

    lons = [float(point[0]) for point in ring]
    lats = [float(point[1]) for point in ring]
    return min(lons), min(lats), max(lons), max(lats)


def data_quality_label(mode: Literal["demo", "live"]) -> str:
    return "synthetic_demo" if mode == "demo" else "observed"
