"""Independently verify the Phase 2.4 historical archive.

Reopens every persisted GeoTIFF/sidecar pair: checksum, CRS, dims,
physical LST range, mask-count agreement with sidecar quality counts.
Writes a coverage report (counts by year/month, S2 pairing availability,
archive size) and per-scene LST previews. Exit 0 only if all checks pass.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import rasterio  # noqa: E402

from historical_common import atomic_write_json, load_config, sha256_file  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "configs" / "historical_acquisition.json"
ARCHIVE_DIR = ROOT / "data" / "historical"
PREVIEWS_DIR = ROOT / "data" / "previews" / "historical"


def _write_preview(path: Path, lst: np.ndarray, valid: np.ndarray) -> None:
    scaled = np.zeros(lst.shape, dtype=np.uint8)
    clipped = np.clip(lst, -10.0, 60.0)
    scaled[valid] = ((clipped[valid] + 10.0) / 70.0 * 255.0).astype(np.uint8)
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(
        path, "w", driver="PNG", height=lst.shape[0], width=lst.shape[1], count=1, dtype="uint8"
    ) as dst:
        dst.write(scaled, 1)


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify historical archive + coverage report.")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--archive-dir", default=str(ARCHIVE_DIR))
    parser.add_argument("--previews-dir", default=str(PREVIEWS_DIR))
    args = parser.parse_args()
    cfg = load_config(args.config)
    archive = Path(args.archive_dir)
    previews = Path(args.previews_dir)
    checks: list[dict] = []
    def check(name: str, passed: bool, detail: str = "") -> None:
        checks.append({"name": name, "passed": bool(passed), "detail": str(detail)[:300]})

    scene_dirs = sorted(p for p in archive.iterdir() if p.is_dir()) if archive.exists() else []
    completed = []
    rejected = []
    failed = []
    total_bytes = 0
    for scene_dir in scene_dirs:
        sidecar_path = scene_dir / "observation.json"
        if not sidecar_path.exists():
            check(f"{scene_dir.name}:sidecar_present", False, "observation.json missing")
            continue
        sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
        status = sidecar.get("status")
        if status == "rejected":
            rejected.append(sidecar)
            continue
        if status != "completed":
            failed.append(sidecar)
            continue
        tif = scene_dir / str(sidecar.get("file") or "")
        if not tif.exists():
            check(f"{scene_dir.name}:file_present", False, "geotiff missing")
            continue
        total_bytes += tif.stat().st_size
        digest_ok = sha256_file(tif) == sidecar.get("sha256")
        check(f"{scene_dir.name}:checksum", digest_ok)
        try:
            with rasterio.open(tif) as ds:
                lst = ds.read(1)
                thm = ds.read(4)
                valid = ds.read(5)
                check(f"{scene_dir.name}:crs_epsg32643", ds.crs is not None and ds.crs.to_epsg() == 32643, str(ds.crs))
                check(f"{scene_dir.name}:dims_match", ds.width == sidecar["spatial"]["width"] and ds.height == sidecar["spatial"]["height"], f"{ds.width}x{ds.height}")
                vals = lst[ds.nodata != lst] if ds.nodata is not None else lst.ravel()
                finite = vals[np.isfinite(vals) & (vals != -9999.0)]
                check(f"{scene_dir.name}:lst_physical_range", bool(finite.size) and float(finite.min()) >= -30.0 and float(finite.max()) <= 80.0, f"min={finite.min():.2f} max={finite.max():.2f}" if finite.size else "empty")
                qc = sidecar.get("quality_counts") or {}
                if qc.get("thermal_valid") is not None:
                    check(f"{scene_dir.name}:thermal_count_match", int(np.count_nonzero(thm)) == int(qc["thermal_valid"]), f"tif={int(np.count_nonzero(thm))} sidecar={qc['thermal_valid']}")
            preview_name = f"{sidecar['scene_id']}.png"
            _write_preview(previews / preview_name, lst, thm.astype(bool))
            sidecar["_preview"] = preview_name
            completed.append(sidecar)
        except Exception as exc:
            check(f"{scene_dir.name}:open", False, f"{type(exc).__name__}: {exc}")

    by_year = Counter(str(s.get("acquisition_date") or "")[:4] for s in completed)
    by_month = Counter(str(s.get("acquisition_date") or "")[:7] for s in completed)
    s2_paired = [s for s in completed if s.get("sentinel2_pairing")]
    report = {
        "schema_version": 1,
        "dataset_id": cfg.get("dataset_id"),
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "counts": {
            "completed": len(completed),
            "rejected": len(rejected),
            "failed": len(failed),
            "by_year": dict(sorted(by_year.items())),
            "by_month": dict(sorted(by_month.items())),
            "sentinel2_paired": len(s2_paired),
            "sentinel2_signed_diffs_days": [s["sentinel2_pairing"]["signed_temporal_diff_days"] for s in s2_paired],
        },
        "archive_bytes": total_bytes,
        "scenes": [
            {
                "scene_id": s.get("scene_id"),
                "acquisition_date": s.get("acquisition_date"),
                "cloud_cover_pct": s.get("cloud_cover_pct"),
                "quality_counts": s.get("quality_counts"),
                "sentinel2_pairing": s.get("sentinel2_pairing"),
                "file": s.get("file"),
                "sha256": s.get("sha256"),
                "preview": s.get("_preview"),
            }
            for s in completed
        ],
        "rejected_scenes": [{"scene_id": s.get("scene_id"), "reason": s.get("reason")} for s in rejected],
        "checks": checks,
        "all_checks_passed": all(c["passed"] for c in checks) and bool(completed),
        "note": "Previews are LST (degC, scaled -10..60C) from genuine persisted GeoTIFFs; dates/units per sidecar. No causal claims from date differences.",
    }
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "data" / "manifests" / f"historical-verification-{ts}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(out, report)
    print(f"completed={len(completed)} rejected={len(rejected)} failed={len(failed)} archive_bytes={total_bytes}")
    print(f"by_year={dict(sorted(by_year.items()))} s2_paired={len(s2_paired)}")
    print(f"report={out} all_checks_passed={report['all_checks_passed']}")
    return 0 if report["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
