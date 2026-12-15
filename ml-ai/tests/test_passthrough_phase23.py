"""Phase 2.3 additive passthrough tests.

Fixtures are fabricated (labelled test data, no network): a live-shaped
GeoJSON carrying Phase 2.2 optional zone stats + metadata.scientific_metadata,
and a demo-shaped GeoJSON without them.
"""

from __future__ import annotations

from app.services.analysis import build_analysis

SCIENTIFIC_METADATA = {
    "thermal_scene_id": "LC08_L2SP_147040_20260609_02_T1",
    "thermal_acquisition_date": "2026-06-09T05:24:07Z",
    "optical_scene_id": "S2B_MSIL2A_20260607T052639_R105_T43RGM_20260607T091704",
    "optical_acquisition_date": "2026-06-07T05:26:39Z",
    "temporal_diff_days": 1.998,
    "science_quality_status": "ok",
    "quality_counts": {"total_pixels": 11300, "both_valid": 11300},
    "processing_resolution_m": 10.0,
    "thermal_native_resolution_m": 100.0,
    "s2_processing_baseline": "05.12",
}

ZONE_OPTIONAL = {
    "valid_pixel_pct": 100.0,
    "lst_median_c": 43.87,
    "lst_std_c": 1.02,
    "lst_min_c": 41.6,
    "lst_max_c": 47.3,
    "lst_p10_c": 42.7,
    "lst_p90_c": 45.4,
    "thermal_valid_count": 11300,
    "optical_valid_count": 11300,
    "valid_pixel_count": 11300,
    "zone_pixel_count": 11300,
    "optical_acquisition_date": "2026-06-07T05:26:39Z",
    "temporal_diff_days": 1.998,
    "science_quality_status": "ok",
}


def _geojson(*, live: bool) -> dict:
    properties = {
        "zone_id": "zone_001",
        "name": "Zone 01",
        "land_surface_temp_c": 44.0,
        "ndvi": 0.28,
        "ndbi": 0.1,
        "vegetation_pct": 40.0,
        "built_up_pct": 45.0,
        "data_source": "Fabricated live source" if live else "Fabricated demo source",
        "acquisition_date": "2026-06-09T05:24:07Z" if live else None,
        "data_quality": "observed_l2" if live else "synthetic_demo",
        "is_synthetic": not live,
    }
    if live:
        properties.update(ZONE_OPTIONAL)
    metadata = {
        "data_mode": "live" if live else "demo",
        "data_source": properties["data_source"],
        "disclaimer": "Fabricated disclaimer. Not air temperature.",
        "provider": "planetary_computer" if live else "demo",
        "is_synthetic": not live,
    }
    if live:
        metadata["scientific_metadata"] = SCIENTIFIC_METADATA
    return {
        "type": "FeatureCollection",
        "metadata": metadata,
        "features": [
            {
                "type": "Feature",
                "id": "zone_001",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [
                        [
                            [77.20, 28.60],
                            [77.24, 28.60],
                            [77.24, 28.64],
                            [77.20, 28.64],
                            [77.20, 28.60],
                        ]
                    ],
                },
                "properties": properties,
            }
        ],
    }


def test_live_zone_stats_and_scientific_metadata_pass_through() -> None:
    response = build_analysis(_geojson(live=True), city="Delhi", data_mode="live")

    assert response.scientific_metadata == SCIENTIFIC_METADATA
    zone = response.zones[0]
    assert zone.valid_pixel_pct == 100.0
    assert zone.lst_median_c == 43.87
    assert zone.lst_std_c == 1.02
    assert zone.lst_min_c == 41.6
    assert zone.lst_max_c == 47.3
    assert zone.lst_p10_c == 42.7
    assert zone.lst_p90_c == 45.4
    assert zone.thermal_valid_count == 11300
    assert zone.valid_pixel_count == 11300
    assert zone.zone_pixel_count == 11300
    assert zone.optical_acquisition_date == "2026-06-07T05:26:39Z"
    assert zone.temporal_diff_days == 1.998
    assert zone.science_quality_status == "ok"


def test_demo_shape_has_no_scientific_metadata() -> None:
    response = build_analysis(_geojson(live=False), city="Demo City", data_mode="demo")

    assert response.scientific_metadata is None
    zone = response.zones[0]
    assert zone.valid_pixel_pct is None
    assert zone.lst_std_c is None
    assert zone.science_quality_status is None
