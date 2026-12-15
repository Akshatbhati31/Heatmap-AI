"""GeoJSON assembly for the geospatial response."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.schemas.geospatial import GeospatialFeatureCollection
from app.services.satellite import SatelliteDataset, ZoneObservation
from app.services.zoning import geometry_bbox


def observation_to_feature(observation: ZoneObservation) -> dict[str, Any]:
    return {
        "type": "Feature",
        "id": observation.zone_id,
        "geometry": observation.geometry,
        "properties": observation.properties(),
    }


def build_feature_collection(
    dataset: SatelliteDataset,
    city: str,
    data_mode: str,
) -> GeospatialFeatureCollection:
    if not dataset.observations:
        raise ValueError("Cannot build a FeatureCollection with zero observations")

    features = [observation_to_feature(item) for item in dataset.observations]

    boxes = [geometry_bbox(item.geometry) for item in dataset.observations]
    bbox = [
        min(box[0] for box in boxes),
        min(box[1] for box in boxes),
        max(box[2] for box in boxes),
        max(box[3] for box in boxes),
    ]

    payload = {
        "type": "FeatureCollection",
        "bbox": bbox,
        "features": features,
        "metadata": {
            "city": city,
            "data_mode": data_mode,
            "data_source": dataset.data_source,
            "provider": dataset.provider,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "zone_count": len(features),
            "is_synthetic": dataset.is_synthetic,
            "test_area": dataset.test_area,
            "disclaimer": dataset.disclaimer,
            "schema_version": "1.0",
        },
    }
    if dataset.scientific_metadata is not None:
        payload["metadata"]["scientific_metadata"] = dataset.scientific_metadata
    return GeospatialFeatureCollection.model_validate(payload)
