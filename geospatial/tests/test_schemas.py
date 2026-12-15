from __future__ import annotations

import copy
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import app
from app.schemas.geospatial import GeospatialFeatureCollection

client = TestClient(app)


def _valid_polygon() -> dict:
    return {
        "type": "Polygon",
        "coordinates": [
            [
                [77.20, 28.60],
                [77.21, 28.60],
                [77.21, 28.61],
                [77.20, 28.61],
                [77.20, 28.60],
            ]
        ],
    }


def _valid_multipolygon() -> dict:
    return {
        "type": "MultiPolygon",
        "coordinates": [
            [
                [
                    [77.20, 28.60],
                    [77.21, 28.60],
                    [77.21, 28.61],
                    [77.20, 28.61],
                    [77.20, 28.60],
                ]
            ],
            [
                [
                    [77.22, 28.62],
                    [77.23, 28.62],
                    [77.23, 28.63],
                    [77.22, 28.63],
                    [77.22, 28.62],
                ]
            ],
        ],
    }


def _valid_feature(zone_id: str = "zone_001", geometry: dict | None = None) -> dict:
    return {
        "type": "Feature",
        "id": zone_id,
        "geometry": geometry or _valid_polygon(),
        "properties": {
            "zone_id": zone_id,
            "name": "Sample Zone 01",
            "land_surface_temp_c": 41.2,
            "ndvi": 0.12,
            "ndbi": 0.45,
            "vegetation_pct": 14.0,
            "built_up_pct": 78.0,
            "thermal_class": "very_high",
            "vegetation_class": "sparse",
            "built_up_class": "very_high",
            "data_source": "Test dataset",
            "acquisition_date": None,
            "data_quality": "synthetic_demo",
            "is_synthetic": True,
        },
    }


def _valid_collection(features: list[dict] | None = None) -> dict:
    feat_list = features or [_valid_feature("zone_001")]
    return {
        "type": "FeatureCollection",
        "bbox": [77.20, 28.60, 77.23, 28.63],
        "features": feat_list,
        "metadata": {
            "city": "Demo City",
            "data_mode": "demo",
            "data_source": "Test dataset",
            "provider": "demo",
            "generated_at": "2026-01-01T12:00:00+00:00",
            "zone_count": len(feat_list),
            "is_synthetic": True,
            "test_area": {"name": "Test Area", "is_synthetic": True},
            "disclaimer": "Synthetic test data.",
            "schema_version": "1.0",
        },
    }


def test_valid_polygon_and_multipolygon_feature_collection() -> None:
    payload = _valid_collection(
        [
            _valid_feature("zone_001", _valid_polygon()),
            _valid_feature("zone_002", _valid_multipolygon()),
        ]
    )
    model = GeospatialFeatureCollection.model_validate(payload)
    assert len(model.features) == 2
    assert model.features[0].geometry.type == "Polygon"
    assert model.features[1].geometry.type == "MultiPolygon"


def test_api_demo_response_validates_against_contract_schema() -> None:
    response = client.post(
        "/internal/v1/geospatial/analyze",
        json={"city": "Demo City", "data_mode": "demo"},
    )
    assert response.status_code == 200
    body = response.json()
    validated = GeospatialFeatureCollection.model_validate(body)

    expected_metadata_keys = {
        "city",
        "data_mode",
        "data_source",
        "provider",
        "generated_at",
        "zone_count",
        "is_synthetic",
        "test_area",
        "disclaimer",
        "schema_version",
    }
    assert expected_metadata_keys.issubset(body["metadata"].keys())
    assert len(body["bbox"]) == 4

    expected_prop_keys = {
        "zone_id",
        "name",
        "land_surface_temp_c",
        "ndvi",
        "ndbi",
        "vegetation_pct",
        "built_up_pct",
        "thermal_class",
        "vegetation_class",
        "built_up_class",
        "data_source",
        "acquisition_date",
        "data_quality",
        "is_synthetic",
    }
    for feat in body["features"]:
        assert expected_prop_keys.issubset(feat["properties"].keys())
    assert validated.metadata.zone_count == 6


def test_rejects_duplicate_zone_ids() -> None:
    payload = _valid_collection(
        [
            _valid_feature("zone_001"),
            _valid_feature("zone_001"),
        ]
    )
    with pytest.raises(ValidationError, match="Duplicate zone_id"):
        GeospatialFeatureCollection.model_validate(payload)


def test_rejects_mismatched_feature_id_and_zone_id() -> None:
    payload = _valid_collection()
    payload["features"][0]["id"] = "zone_999"
    with pytest.raises(ValidationError, match="must match properties.zone_id"):
        GeospatialFeatureCollection.model_validate(payload)


def test_rejects_out_of_range_metrics() -> None:
    base = _valid_collection()

    too_hot = copy.deepcopy(base)
    too_hot["features"][0]["properties"]["land_surface_temp_c"] = 95.0
    with pytest.raises(ValidationError):
        GeospatialFeatureCollection.model_validate(too_hot)

    bad_ndvi = copy.deepcopy(base)
    bad_ndvi["features"][0]["properties"]["ndvi"] = 1.5
    with pytest.raises(ValidationError):
        GeospatialFeatureCollection.model_validate(bad_ndvi)

    bad_veg = copy.deepcopy(base)
    bad_veg["features"][0]["properties"]["vegetation_pct"] = -5.0
    with pytest.raises(ValidationError):
        GeospatialFeatureCollection.model_validate(bad_veg)


def test_rejects_invalid_geometry() -> None:
    unclosed = _valid_collection()
    unclosed["features"][0]["geometry"]["coordinates"][0].pop()
    with pytest.raises(ValidationError):
        GeospatialFeatureCollection.model_validate(unclosed)

    out_of_bounds = _valid_collection()
    out_of_bounds["features"][0]["geometry"]["coordinates"][0][0] = [200.0, 28.6]
    with pytest.raises(ValidationError):
        GeospatialFeatureCollection.model_validate(out_of_bounds)


def test_rejects_empty_features() -> None:
    payload = _valid_collection()
    payload["features"] = []
    with pytest.raises(ValidationError):
        GeospatialFeatureCollection.model_validate(payload)
