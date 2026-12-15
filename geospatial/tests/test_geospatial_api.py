import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "heatmap-geospatial"
    assert body["providers"]["demo"] == "available"


def test_demo_analysis_returns_six_labelled_zones() -> None:
    response = client.post(
        "/internal/v1/geospatial/analyze",
        json={"city": "Demo City", "data_mode": "demo"},
    )
    assert response.status_code == 200

    body = response.json()
    assert body["type"] == "FeatureCollection"
    assert body["metadata"]["is_synthetic"] is True
    assert "synthetic" in body["metadata"]["data_source"].lower()
    assert body["metadata"]["zone_count"] == 6
    assert len(body["features"]) == 6

    feature = body["features"][0]
    assert feature["type"] == "Feature"
    assert feature["geometry"]["type"] == "Polygon"
    assert feature["properties"]["zone_id"] == "zone_001"
    assert feature["properties"]["data_quality"] == "synthetic_demo"
    assert feature["properties"]["acquisition_date"] is None
    assert 0 <= feature["properties"]["vegetation_pct"] <= 100
    assert 0 <= feature["properties"]["built_up_pct"] <= 100
    assert -1 <= feature["properties"]["ndvi"] <= 1
    assert -1 <= feature["properties"]["ndbi"] <= 1
    assert feature["properties"]["land_surface_temp_c"] > 0


def test_live_mode_is_explicitly_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.routes.geospatial.get_settings",
        lambda: Settings(satellite_provider=""),
    )
    response = client.post(
        "/internal/v1/geospatial/analyze",
        json={"city": "Demo City", "data_mode": "live"},
    )
    assert response.status_code == 501
    assert "not configured" in response.json()["detail"].lower()


def test_invalid_request_is_rejected() -> None:
    response = client.post(
        "/internal/v1/geospatial/analyze",
        json={"city": "", "data_mode": "demo"},
    )
    assert response.status_code == 422
