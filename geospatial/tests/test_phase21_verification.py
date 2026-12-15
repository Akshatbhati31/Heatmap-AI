"""Offline tests for the Phase 2.1 live-acquisition verification script helpers.

These tests never touch the network. Genuine acquisition is exercised only by
running geospatial/scripts/verify_live_acquisition.py directly.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "verify_live_acquisition.py"
_spec = importlib.util.spec_from_file_location("verify_live_acquisition", SCRIPT_PATH)
verify = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(verify)


def test_temporal_diff_days_two_days_apart():
    diff = verify.temporal_diff_days(
        "2025-05-21T05:24:28.719489Z", "2025-05-23T05:26:49.024000Z"
    )
    assert diff == pytest.approx(2.0024, abs=0.001)


def test_temporal_diff_is_absolute():
    forward = verify.temporal_diff_days("2025-05-21T00:00:00Z", "2025-05-23T00:00:00Z")
    backward = verify.temporal_diff_days("2025-05-23T00:00:00Z", "2025-05-21T00:00:00Z")
    assert forward == backward == pytest.approx(2.0)


def test_sentinel_window_spans_plus_minus_7_days():
    start, end = verify.sentinel_window("2025-05-21T05:24:28.719489Z", days=7)
    assert verify.temporal_diff_days(start, "2025-05-21T05:24:28.719489Z") == pytest.approx(7.0)
    assert verify.temporal_diff_days(end, "2025-05-21T05:24:28.719489Z") == pytest.approx(7.0)


def test_redact_url_strips_sas_query():
    signed = (
        "https://landsateuwest.blob.core.windows.net/landsat-c2/scene/ST_B10.TIF"
        "?sig=SECRET&st=2025-05-21&se=2025-05-22&sp=r"
    )
    redacted = verify.redact_url(signed)
    assert "sig=" not in redacted
    assert "se=" not in redacted
    assert redacted == (
        "https://landsateuwest.blob.core.windows.net/landsat-c2/scene/ST_B10.TIF"
    )


def _minimal_record() -> dict:
    return {
        "study_area": {
            "name": "Delhi Hauz Khas (Phase 2.1 smoke)",
            "bbox": {"west": 77.185, "south": 28.535, "east": 77.225, "north": 28.575},
            "crs": "EPSG:4326",
        },
        "provider": "Microsoft Planetary Computer (public STAC)",
        "stac_endpoint": "https://planetarycomputer.microsoft.com/api/stac/v1",
        "query_windows": {"landsat": ["2025-04-01T00:00:00Z", "2025-06-30T23:59:59Z"]},
        "collections": {"landsat": "landsat-c2-l2", "sentinel2": "sentinel-2-l2a"},
        "scenes": {
            "landsat": {
                "scene_id": "LC08_L2SP_147040_20250521_02_T1",
                "acquisition_date": "2025-05-21T05:24:28.719489Z",
                "cloud_cover_pct": 0.0,
                "assets": [
                    {
                        "role": "thermal",
                        "asset_key": "lwir11",
                        "href": (
                            "https://landsateuwest.blob.core.windows.net/x/ST_B10.TIF"
                            "?sig=SECRET&se=2025-05-22"
                        ),
                    }
                ],
            },
            "sentinel2": None,
        },
        "window_reads": [],
        "execution_timestamp": "2026-12-15T00:00:00Z",
        "limitations": ["preliminary checks only"],
    }


def test_build_manifest_has_required_keys_and_redacts_sas():
    manifest = verify.build_manifest(_minimal_record())
    assert manifest["manifest_version"] == "1.0"
    for key in (
        "study_area",
        "provider",
        "stac_endpoint",
        "query_windows",
        "collections",
        "scenes",
        "window_reads",
        "execution_timestamp",
        "limitations",
    ):
        assert key in manifest
    serialized = json.dumps(manifest)
    assert "sig=" not in serialized
    assert "SECRET" not in serialized


def test_build_manifest_rejects_missing_scene_id():
    record = _minimal_record()
    del record["scenes"]["landsat"]["scene_id"]
    with pytest.raises(ValueError):
        verify.build_manifest(record)
