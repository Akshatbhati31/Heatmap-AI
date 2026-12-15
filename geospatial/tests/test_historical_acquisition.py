"""Offline tests for Phase 2.4 historical acquisition helpers.

All fixtures here are fabricated test data, never genuine observations.
Genuine acquisition is exercised separately by the scripts themselves.
"""

from __future__ import annotations

import asyncio
import hashlib
import importlib.util
import json
from pathlib import Path

import httpx
import pytest

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
_SPEC = importlib.util.spec_from_file_location(
    "historical_common", _SCRIPTS / "historical_common.py"
)
assert _SPEC is not None and _SPEC.loader is not None
hc = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(hc)

STUDY = (77.05, 28.47, 77.32, 28.73)


def _item(scene_id: str, dt: str, cloud: float, platform: str = "landsat-8", drop: tuple[str, ...] = ()) -> dict:
    assets = {
        "lwir11": {"href": "https://example.invalid/lwir11.tif"},
        "red": {"href": "https://example.invalid/red.tif"},
        "nir08": {"href": "https://example.invalid/nir08.tif"},
        "swir16": {"href": "https://example.invalid/swir16.tif"},
        "qa_pixel": {"href": "https://example.invalid/qa_pixel.tif"},
        "qa_radsat": {"href": "https://example.invalid/qa_radsat.tif"},
    }
    for key in drop:
        assets.pop(key, None)
    return {
        "type": "Feature",
        "id": scene_id,
        "collection": "landsat-c2-l2",
        "bbox": [77.0, 28.4, 77.4, 28.8],
        "properties": {
            "datetime": dt,
            "eo:cloud_cover": cloud,
            "platform": platform,
            "instruments": ["oli", "tirs"],
            "proj:epsg": 32643,
        },
        "assets": assets,
    }


def _summary(scene_id: str, dt: str, cloud: float, drop: tuple[str, ...] = ()) -> dict:
    return hc.summarise_item(_item(scene_id, dt, cloud, drop=drop), STUDY)


def _base_config() -> dict:
    return {
        "dataset_id": "test-dataset",
        "study_area": {"id": "delhi-core", "bbox": list(STUDY), "crs": "EPSG:32643"},
        "period": {"start": "2022-01-01", "end": "2026-12-15"},
        "selection": {"target_dates": 6, "max_cloud_cover_pct": 40.0, "heat_months": [4, 5, 6], "min_overlap_fraction": 0.95},
        "quality": {"min_valid_coverage_pct": 50.0},
        "resources": {"max_scenes": 20, "retries": 3, "disk_budget_mb": 2048},
    }


# --- config validation ---

def test_config_valid_passes() -> None:
    hc.validate_config(_base_config())


def test_config_rejects_inverted_period() -> None:
    cfg = _base_config()
    cfg["period"] = {"start": "2026-01-01", "end": "2022-01-01"}
    with pytest.raises(ValueError, match="period"):
        hc.validate_config(cfg)


def test_config_rejects_bad_bbox_and_target() -> None:
    cfg = _base_config()
    cfg["study_area"]["bbox"] = [77.32, 28.47, 77.05, 28.73]
    with pytest.raises(ValueError, match="bbox"):
        hc.validate_config(cfg)
    cfg = _base_config()
    cfg["selection"]["target_dates"] = 500
    with pytest.raises(ValueError, match="target_dates"):
        hc.validate_config(cfg)


def test_load_config_roundtrip(tmp_path: Path) -> None:
    path = tmp_path / "cfg.json"
    path.write_text(json.dumps(_base_config()), encoding="utf-8")
    loaded = hc.load_config(path)
    assert loaded["dataset_id"] == "test-dataset"


# --- overlap + summarise + assets ---

def test_overlap_fraction_full_and_partial() -> None:
    assert hc.overlap_fraction(STUDY, STUDY) == pytest.approx(1.0)
    assert hc.overlap_fraction((80.0, 28.0, 81.0, 29.0), STUDY) == 0.0
    partial = hc.overlap_fraction((77.32, 28.47, 77.5, 28.73), STUDY)
    assert partial == 0.0  # touches edge only


def test_summarise_required_assets() -> None:
    ok = _summary("LC08_A", "2024-05-10T05:24:00Z", 5.0)
    assert ok["has_required_assets"] is True
    assert ok["missing_required"] == []
    assert ok["date"] == "2024-05-10"
    missing = _summary("LC08_B", "2024-05-10T05:24:00Z", 5.0, drop=("lwir11",))
    assert missing["has_required_assets"] is False
    assert "lwir11" in missing["missing_required"]


# --- dedupe + selection ---

def test_dedupe_same_date_keeps_lowest_cloud() -> None:
    cands = [
        _summary("LC08_CLOUDY", "2024-05-10T05:24:00Z", 30.0),
        _summary("LC09_CLEAR", "2024-05-10T05:40:00Z", 2.0),
        _summary("LC08_OTHER", "2024-06-10T05:24:00Z", 9.0),
    ]
    kept, rejected = hc.dedupe_by_date(cands)
    kept_ids = {c["scene_id"] for c in kept}
    assert kept_ids == {"LC09_CLEAR", "LC08_OTHER"}
    assert any(r["reason"] == "duplicate-date" for r in rejected)


def test_select_scenes_multi_year_and_seasonal() -> None:
    cands = []
    for year in (2022, 2023, 2024, 2025, 2026):
        cands.append(_summary(f"LC08_{year}MAY", f"{year}-05-10T05:24:00Z", 5.0))
        cands.append(_summary(f"LC08_{year}OCT", f"{year}-10-10T05:24:00Z", 6.0))
    selected, _rejected = hc.select_scenes(cands, _base_config())
    assert len(selected) == 6
    assert len({s["date"][:4] for s in selected}) >= 4
    heat = [s for s in selected if int(s["date"][5:7]) in (4, 5, 6)]
    assert len(heat) >= 3
    assert [s["date"] for s in selected] == sorted(s["date"] for s in selected)


def test_select_rejects_missing_assets() -> None:
    cands = [_summary("LC08_BAD", "2024-05-10T05:24:00Z", 1.0, drop=("red",))]
    selected, rejected = hc.select_scenes(cands, _base_config())
    assert selected == []
    assert any("missing-required-asset" in r["reason"] for r in rejected)


# --- signed temporal diff ---

def test_signed_temporal_diff_direction() -> None:
    assert hc.signed_temporal_diff_days("2024-05-10T05:24:00Z", "2024-05-12T05:24:00Z") == pytest.approx(2.0)
    assert hc.signed_temporal_diff_days("2024-05-12T05:24:00Z", "2024-05-10T05:24:00Z") == pytest.approx(-2.0)


# --- quality gate ---

def test_quality_gate_threshold() -> None:
    assert hc.quality_gate({"thermal_valid_pct": 99.9}, 50.0) is True
    assert hc.quality_gate({"thermal_valid_pct": 12.0}, 50.0) is False
    assert hc.quality_gate({}, 50.0) is False


# --- redaction / atomic / checksum / resume ---

def test_redact_strips_sas() -> None:
    obj = {"href": "https://x/y.tif?sig=secret&token=abc", "nested": [{"signed": "https://x?a=1&sig=z"}], "v": 1}
    red = hc.redact_obj(obj)
    text = json.dumps(red)
    assert "secret" not in text and "sig=" not in text and "token=abc" not in text
    assert red["v"] == 1


def test_atomic_write_json_roundtrip(tmp_path: Path) -> None:
    target = tmp_path / "sub" / "obs.json"
    hc.atomic_write_json(target, {"a": 1})
    assert json.loads(target.read_text(encoding="utf-8")) == {"a": 1}
    assert not list(target.parent.glob("*.tmp*"))


def test_sha256_and_sidecar_resume(tmp_path: Path) -> None:
    tif = tmp_path / "obs.tif"
    tif.write_bytes(b"fake-geotiff-bytes")
    digest = hc.sha256_file(tif)
    assert digest == hashlib.sha256(b"fake-geotiff-bytes").hexdigest()
    sidecar = {
        "status": "completed",
        "scene_id": "LC08_X",
        "file": "obs.tif",
        "sha256": digest,
        "bytes": tif.stat().st_size,
    }
    hc.atomic_write_json(tmp_path / "observation.json", sidecar)
    assert hc.sidecar_state(tmp_path) == "completed"
    # corruption: flip a byte -> checksum mismatch reported, not completed
    tif.write_bytes(b"corrupted-bytes!!")
    assert hc.sidecar_state(tmp_path) == "corrupt"


def test_resource_limit_stop(tmp_path: Path) -> None:
    cfg = _base_config()
    cfg["resources"]["max_scenes"] = 1
    # disk budget of 0 bytes must stop before any work
    cfg["resources"]["disk_budget_mb"] = 0
    assert hc.resource_stop_reason(cfg, planned=0, archive_bytes=10) is not None
    cfg["resources"]["disk_budget_mb"] = 2048
    assert hc.resource_stop_reason(cfg, planned=1, archive_bytes=10) is not None  # planned >= max_scenes
    assert hc.resource_stop_reason(cfg, planned=0, archive_bytes=10) is None


# --- pagination (mock transport, offline) ---

def test_pagination_follows_next_links() -> None:
    pages = {
        "": {
            "features": [{"id": "S1"}],
            "links": [
                {
                    "rel": "next",
                    "href": "https://stac.example/search",
                    "method": "POST",
                    "body": {"page": 2},
                    "merge": True,
                }
            ],
        },
        "2": {"features": [{"id": "S2"}], "links": []},
    }

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode() or "{}")
        return httpx.Response(200, json=pages[str(body.get("page", ""))])

    async def run() -> list[dict]:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            base_url="https://stac.example",
            timeout=5.0,
        ) as client:
            return await hc.search_all(client, "/search", {"collections": ["landsat-c2-l2"]}, max_pages=5)

    items = asyncio.run(run())
    assert [i["id"] for i in items] == ["S1", "S2"]
