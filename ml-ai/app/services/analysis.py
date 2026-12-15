"""Build the public analysis response from geospatial GeoJSON."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.analysis import (
    AIInfo,
    AnalysisSummary,
    AnalyzeResponse,
    ZoneAnalysis,
    ZoneMetrics,
)
from app.services.narrative import deterministic_city_summary, deterministic_zone_insight
from app.services.scoring import (
    SCORING_CONFIG,
    compute_priority_score,
    generate_recommendations,
    identify_drivers,
    priority_level_for_score,
)

DEFAULT_DISCLAIMER = (
    "Results are illustrative and must not be used for real planning decisions. "
    "Land-surface temperature is not human-level air temperature."
)


class GeospatialContractError(ValueError):
    """Raised when the geospatial response does not match the contract."""


class FeatureProperties(BaseModel):
    model_config = ConfigDict(extra="ignore")

    zone_id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=160)
    land_surface_temp_c: float = Field(ge=-30, le=80)
    ndvi: float = Field(ge=-1, le=1)
    ndbi: float = Field(ge=-1, le=1)
    vegetation_pct: float = Field(ge=0, le=100)
    built_up_pct: float = Field(ge=0, le=100)
    data_source: str = "Unknown source"
    acquisition_date: str | None = None
    data_quality: str = "unknown"
    is_synthetic: bool = False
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


def _require_feature_collection(payload: Any) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if not isinstance(payload, dict):
        raise GeospatialContractError("Geospatial response must be a JSON object")
    if payload.get("type") != "FeatureCollection":
        raise GeospatialContractError("Geospatial response must be a FeatureCollection")

    features = payload.get("features")
    if not isinstance(features, list) or not features:
        raise GeospatialContractError("Geospatial response contains no features")

    metadata = payload.get("metadata")
    return features, metadata if isinstance(metadata, dict) else {}


def _build_zone(feature: dict[str, Any], metadata: dict[str, Any]) -> ZoneAnalysis:
    if feature.get("type") != "Feature":
        raise GeospatialContractError("Every geospatial item must be a GeoJSON Feature")

    geometry = feature.get("geometry")
    if not isinstance(geometry, dict) or geometry.get("type") not in {
        "Polygon",
        "MultiPolygon",
    }:
        raise GeospatialContractError("Feature geometry must be a Polygon or MultiPolygon")

    raw_properties = feature.get("properties")
    if not isinstance(raw_properties, dict):
        raise GeospatialContractError("Feature properties are missing")

    try:
        properties = FeatureProperties.model_validate(raw_properties)
    except ValueError as exc:
        raise GeospatialContractError(
            f"Invalid geospatial measurements for zone: {exc}"
        ) from exc

    metrics = ZoneMetrics(
        land_surface_temp_c=round(properties.land_surface_temp_c, 1),
        ndvi=round(properties.ndvi, 2),
        ndbi=round(properties.ndbi, 2),
        vegetation_pct=round(properties.vegetation_pct, 1),
        built_up_pct=round(properties.built_up_pct, 1),
    )
    score = compute_priority_score(metrics)
    level = priority_level_for_score(score)

    zone = ZoneAnalysis(
        id=properties.zone_id,
        name=properties.name,
        geometry=geometry,
        metrics=metrics,
        priority_score=score,
        priority_level=level,  # type: ignore[arg-type]
        drivers=identify_drivers(metrics),
        recommendations=generate_recommendations(metrics),
        data_source=properties.data_source
        or str(metadata.get("data_source", "Unknown source")),
        data_quality=properties.data_quality,
        acquisition_date=properties.acquisition_date,
        is_synthetic=properties.is_synthetic,
        valid_pixel_pct=properties.valid_pixel_pct,
        lst_median_c=properties.lst_median_c,
        lst_std_c=properties.lst_std_c,
        lst_min_c=properties.lst_min_c,
        lst_max_c=properties.lst_max_c,
        lst_p10_c=properties.lst_p10_c,
        lst_p90_c=properties.lst_p90_c,
        thermal_valid_count=properties.thermal_valid_count,
        optical_valid_count=properties.optical_valid_count,
        valid_pixel_count=properties.valid_pixel_count,
        zone_pixel_count=properties.zone_pixel_count,
        optical_acquisition_date=properties.optical_acquisition_date,
        temporal_diff_days=properties.temporal_diff_days,
        science_quality_status=properties.science_quality_status,
    )
    zone.ai_insight = deterministic_zone_insight(zone)
    return zone


def build_analysis(
    geojson: dict[str, Any],
    city: str,
    data_mode: str,
) -> AnalyzeResponse:
    features, metadata = _require_feature_collection(geojson)

    zones = [_build_zone(feature, metadata) for feature in features]

    ids = [zone.id for zone in zones]
    if len(ids) != len(set(ids)):
        raise GeospatialContractError("Duplicate zone IDs in geospatial response")

    zones.sort(key=lambda item: item.priority_score, reverse=True)

    average_lst = round(
        sum(zone.metrics.land_surface_temp_c for zone in zones) / len(zones), 1
    )
    average_veg = round(
        sum(zone.metrics.vegetation_pct for zone in zones) / len(zones), 1
    )
    overall_score = int(round(sum(zone.priority_score for zone in zones) / len(zones)))
    overall_level = priority_level_for_score(overall_score)

    summary = AnalysisSummary(
        zones_analyzed=len(zones),
        critical_hotspots=sum(1 for zone in zones if zone.priority_level == "critical"),
        average_land_surface_temp_c=average_lst,
        average_vegetation_pct=average_veg,
        overall_priority_score=overall_score,
        overall_priority_level=overall_level,  # type: ignore[arg-type]
    )

    city_summary = deterministic_city_summary(
        zones,
        summary,
        city,
        is_synthetic=any(zone.is_synthetic for zone in zones),
    )

    return AnalyzeResponse(
        analysis_id=f"analysis_{uuid4().hex[:12]}",
        city=city,
        data_mode=data_mode,
        generated_at=datetime.now(timezone.utc).isoformat(),
        data_source=str(metadata.get("data_source", zones[0].data_source)),
        disclaimer=str(metadata.get("disclaimer", DEFAULT_DISCLAIMER)),
        summary=summary,
        zones=zones,
        ai=AIInfo(
            provider="none",
            model=None,
            status="not_configured",
            message="Deterministic explanations are active.",
            city_summary=city_summary,
            summary_source="deterministic",
        ),
        scoring_config=SCORING_CONFIG,
        test_area=metadata.get("test_area")
        if isinstance(metadata.get("test_area"), dict)
        else None,
        scientific_metadata=metadata.get("scientific_metadata")
        if isinstance(metadata.get("scientific_metadata"), dict)
        else None,
    )
