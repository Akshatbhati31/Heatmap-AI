from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import app
from app.services.analysis import build_analysis
from app.services.gemini import enrich_with_gemini
from app.services.geospatial_client import GeospatialServiceError

client = TestClient(app)


def feature(zone_id: str, name: str, temp: float, ndvi: float, ndbi: float, veg: float, built: float) -> dict:
    return {
        "type": "Feature",
        "id": zone_id,
        "geometry": {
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
        },
        "properties": {
            "zone_id": zone_id,
            "name": name,
            "land_surface_temp_c": temp,
            "ndvi": ndvi,
            "ndbi": ndbi,
            "vegetation_pct": veg,
            "built_up_pct": built,
            "data_source": "Synthetic demo dataset (test)",
            "acquisition_date": None,
            "data_quality": "synthetic_demo",
            "is_synthetic": True,
        },
    }


def geojson_payload() -> dict:
    return {
        "type": "FeatureCollection",
        "features": [
            feature("zone_001", "Sample Zone 01", 42.3, 0.08, 0.58, 8, 86),
            feature("zone_002", "Sample Zone 02", 36.8, 0.32, 0.22, 34, 48),
        ],
        "metadata": {
            "city": "Demo City",
            "data_mode": "demo",
            "data_source": "Synthetic demo dataset (test)",
            "disclaimer": "Synthetic test data; not satellite-observed.",
            "test_area": {"name": "Test area", "is_synthetic": True},
        },
    }


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "heatmap-ml-ai"
    assert body["gemini"]["fallback"] == "deterministic"


def test_analyze_returns_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_fetch(city: str, data_mode: str, settings=None) -> dict:
        return geojson_payload()

    async def fake_enrich(analysis):
        return analysis

    monkeypatch.setattr("app.routes.analyze.fetch_geospatial_analysis", fake_fetch)
    monkeypatch.setattr("app.routes.analyze.enrich_with_gemini", fake_enrich)

    response = client.post(
        "/api/v1/analyze",
        json={"city": "Demo City", "data_mode": "demo"},
    )
    assert response.status_code == 200

    body = response.json()
    assert body["analysis_id"].startswith("analysis_")
    assert body["city"] == "Demo City"
    assert body["data_mode"] == "demo"
    assert body["summary"]["zones_analyzed"] == 2
    assert body["summary"]["critical_hotspots"] == 1
    assert body["summary"]["overall_priority_level"] in {"critical", "high", "moderate", "low"}
    assert body["zones"][0]["id"] == "zone_001"
    assert body["zones"][0]["priority_level"] == "critical"
    assert body["zones"][0]["recommendations"]
    assert body["zones"][0]["drivers"]
    assert body["scoring_config"]["method"] == "weighted_rule_based"
    assert body["test_area"]["is_synthetic"] is True


def test_upstream_live_unavailable_is_propagated(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fail_fetch(city: str, data_mode: str, settings=None) -> dict:
        raise GeospatialServiceError("Live satellite data is not configured.", status_code=501)

    monkeypatch.setattr("app.routes.analyze.fetch_geospatial_analysis", fail_fetch)

    response = client.post(
        "/api/v1/analyze",
        json={"city": "Demo City", "data_mode": "live"},
    )
    assert response.status_code == 501
    assert "not configured" in response.json()["detail"].lower()


def test_invalid_geospatial_contract_returns_502(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_fetch(city: str, data_mode: str, settings=None) -> dict:
        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {"type": "Polygon", "coordinates": []},
                    "properties": {"zone_id": "broken"},
                }
            ],
            "metadata": {},
        }

    monkeypatch.setattr("app.routes.analyze.fetch_geospatial_analysis", fake_fetch)

    response = client.post(
        "/api/v1/analyze",
        json={"city": "Demo City", "data_mode": "demo"},
    )
    assert response.status_code == 502
    assert "contract" in response.json()["detail"].lower()


def test_gemini_not_configured_uses_deterministic_fallback() -> None:
    analysis = build_analysis(geojson_payload(), "Demo City", "demo")
    settings = Settings(gemini_api_key="", gemini_model="")
    enriched = asyncio.run(enrich_with_gemini(analysis, settings))

    assert enriched.ai.status == "not_configured"
    assert enriched.ai.provider == "none"
    assert enriched.ai.summary_source == "deterministic"
    assert all(zone.ai_insight for zone in enriched.zones)
    assert all(zone.insight_source == "deterministic_fallback" for zone in enriched.zones)


def test_request_validation() -> None:
    response = client.post("/api/v1/analyze", json={"city": "", "data_mode": "demo"})
    assert response.status_code == 422
