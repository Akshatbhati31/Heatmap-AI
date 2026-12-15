"""Request and response schemas for the geospatial HTTP API."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from shapely.geometry import shape


def _validate_coordinate_ring(ring: list[list[float]]) -> None:
    if len(ring) < 4:
        raise ValueError("Polygon ring must contain at least 4 coordinate positions")
    for point in ring:
        if len(point) < 2:
            raise ValueError("Coordinate position must have [lon, lat]")
        lon, lat = point[0], point[1]
        if not (-180.0 <= lon <= 180.0):
            raise ValueError(f"Longitude {lon} out of range [-180, 180]")
        if not (-90.0 <= lat <= 90.0):
            raise ValueError(f"Latitude {lat} out of range [-90, 90]")
    if ring[0][:2] != ring[-1][:2]:
        raise ValueError("Polygon ring must be closed (first position equals last)")


class GeospatialAnalyzeRequest(BaseModel):
    city: str = Field(
        default="Demo City",
        min_length=1,
        max_length=120,
        description="City label echoed in the response metadata.",
    )
    data_mode: Literal["demo", "live"] = Field(
        default="demo",
        description="`demo` returns clearly labelled synthetic data. `live` is not configured in this milestone.",
    )


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str = Field(min_length=1)
    version: str = Field(min_length=1)
    data_mode: Literal["demo", "live"]
    providers: dict[str, str]
    timestamp: str = Field(min_length=1)


class GeoJSONPolygonGeometry(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    type: Literal["Polygon"] = "Polygon"
    coordinates: list[list[list[float]]] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_polygon(self) -> "GeoJSONPolygonGeometry":
        for ring in self.coordinates:
            _validate_coordinate_ring(ring)
        geom = shape({"type": self.type, "coordinates": self.coordinates})
        if geom.is_empty or not geom.is_valid:
            raise ValueError("Invalid Polygon geometry")
        return self


class GeoJSONMultiPolygonGeometry(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    type: Literal["MultiPolygon"] = "MultiPolygon"
    coordinates: list[list[list[list[float]]]] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_multipolygon(self) -> "GeoJSONMultiPolygonGeometry":
        for polygon_coords in self.coordinates:
            if not polygon_coords:
                raise ValueError("MultiPolygon cannot contain an empty Polygon")
            for ring in polygon_coords:
                _validate_coordinate_ring(ring)
        geom = shape({"type": self.type, "coordinates": self.coordinates})
        if geom.is_empty or not geom.is_valid:
            raise ValueError("Invalid MultiPolygon geometry")
        return self


GeoJSONGeometry = Annotated[
    GeoJSONPolygonGeometry | GeoJSONMultiPolygonGeometry,
    Field(discriminator="type"),
]


class ZoneProperties(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    zone_id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=160)
    land_surface_temp_c: float = Field(ge=-30, le=80)
    ndvi: float = Field(ge=-1, le=1)
    ndbi: float = Field(ge=-1, le=1)
    vegetation_pct: float = Field(ge=0, le=100)
    built_up_pct: float = Field(ge=0, le=100)
    thermal_class: Literal["very_high", "high", "moderate", "lower"]
    vegetation_class: Literal["very_sparse", "sparse", "moderate", "dense"]
    built_up_class: Literal["very_high", "high", "moderate", "low"]
    data_source: str = Field(min_length=1)
    acquisition_date: str | None = None
    data_quality: str = Field(min_length=1)
    is_synthetic: bool
    valid_pixel_pct: float | None = Field(default=None, ge=0, le=100)
    lst_median_c: float | None = Field(default=None, ge=-30, le=80)
    lst_std_c: float | None = Field(default=None, ge=0, le=100)
    lst_min_c: float | None = Field(default=None, ge=-30, le=80)
    lst_max_c: float | None = Field(default=None, ge=-30, le=80)
    lst_p10_c: float | None = Field(default=None, ge=-30, le=80)
    lst_p90_c: float | None = Field(default=None, ge=-30, le=80)
    thermal_valid_count: int | None = Field(default=None, ge=0)
    optical_valid_count: int | None = Field(default=None, ge=0)
    valid_pixel_count: int | None = Field(default=None, ge=0)
    zone_pixel_count: int | None = Field(default=None, ge=0)
    optical_acquisition_date: str | None = None
    temporal_diff_days: float | None = Field(default=None, ge=0)
    science_quality_status: str | None = None


class GeoJSONFeature(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    type: Literal["Feature"] = "Feature"
    id: str = Field(min_length=1, max_length=64)
    geometry: GeoJSONGeometry
    properties: ZoneProperties

    @model_validator(mode="after")
    def validate_feature_id(self) -> "GeoJSONFeature":
        if self.id != self.properties.zone_id:
            raise ValueError(
                f"Feature id '{self.id}' must match properties.zone_id '{self.properties.zone_id}'"
            )
        return self


class GeospatialMetadata(BaseModel):
    model_config = ConfigDict(extra="allow", allow_inf_nan=False)

    city: str = Field(min_length=1, max_length=120)
    data_mode: Literal["demo", "live"]
    data_source: str = Field(min_length=1)
    provider: str = Field(min_length=1)
    generated_at: str = Field(min_length=1)
    zone_count: int = Field(ge=1)
    is_synthetic: bool
    test_area: dict[str, Any] | None = None
    disclaimer: str = Field(min_length=1)
    schema_version: str = Field(default="1.0", min_length=1)


class GeospatialFeatureCollection(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    type: Literal["FeatureCollection"] = "FeatureCollection"
    bbox: list[float] = Field(min_length=4, max_length=4)
    features: list[GeoJSONFeature] = Field(min_length=1)
    metadata: GeospatialMetadata

    @model_validator(mode="after")
    def validate_collection(self) -> "GeospatialFeatureCollection":
        zone_ids: set[str] = set()
        for feature in self.features:
            zid = feature.properties.zone_id
            if zid in zone_ids:
                raise ValueError(f"Duplicate zone_id in FeatureCollection: {zid}")
            zone_ids.add(zid)

        if self.metadata.zone_count != len(self.features):
            raise ValueError(
                f"metadata.zone_count ({self.metadata.zone_count}) does not match "
                f"feature count ({len(self.features)})"
            )

        west, south, east, north = self.bbox
        if not (-180.0 <= west <= east <= 180.0):
            raise ValueError(f"Invalid bbox longitude bounds: {self.bbox}")
        if not (-90.0 <= south <= north <= 90.0):
            raise ValueError(f"Invalid bbox latitude bounds: {self.bbox}")

        return self
