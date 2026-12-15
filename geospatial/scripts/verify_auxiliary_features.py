"""Verify Phase 2.5 auxiliary datasets independently.

Reopens weather table, DEM derivatives and WorldCover products:
checksums vs sidecars, CRS, value ranges, class validity, temporal
matching invariants (no future weather), and writes previews plus a
coverage report manifest. Exit 0 only if all checks pass.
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

from auxiliary_common import WORLDCOVER_CLASSES, validate_class_codes  # noqa: E402
from historical_common import atomic_write_json, sha256_file  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
AUX_DIR = ROOT / "data" / "auxiliary"
PREVIEWS_DIR = ROOT / "data" / "previews" / "auxiliary"


def _write_png(path: Path, arr: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(path, "w", driver="PNG", height=arr.shape[0], width=arr.shape[1], count=1, dtype="uint8") as dst:
        dst.write(arr.astype(np.uint8), 1)


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify auxiliary features + coverage report.")
    args = parser.parse_args()
    checks: list[dict] = []

    def check(name: str, passed: bool, detail: str = "") -> None:
        checks.append({"name": name, "passed": bool(passed), "detail": str(detail)[:300]})

    # --- weather ---
    obs_path = AUX_DIR / "weather" / "weather-observations.json"
    weather_report: dict = {"present": obs_path.exists()}
    if obs_path.exists():
        data = json.loads(obs_path.read_text(encoding="utf-8"))
        rows = data.get("rows") or []
        matched = [r for r in rows if r.get("matched")]
        mandatory = ["temperature_2m_c", "relative_humidity_2m_pct", "wind_speed_10m_ms", "shortwave_radiation_wm2", "precipitation_mm"]
        coverage = {v: sum(1 for r in matched if r.get(v) is not None) for v in mandatory}
        diffs = [r["diff_minutes_weather_minus_satellite"] for r in matched if r.get("diff_minutes_weather_minus_satellite") is not None]
        check("weather:scenes_matched", len({r["scene_id"] for r in matched}) == 16, f"matched_rows={len(matched)}")
        check("weather:no_future", all(d <= 0 for d in diffs) and all(r.get("future_info_used") is False for r in matched), f"max_diff={max(diffs) if diffs else None}")
        for v, n in coverage.items():
            check(f"weather:mandatory_present:{v}", n == len(matched) and len(matched) > 0, f"{n}/{len(matched)}")
        weather_report = {
            "present": True,
            "rows": len(rows),
            "matched": len(matched),
            "distinct_scenes": len({r["scene_id"] for r in matched}),
            "mandatory_coverage": coverage,
            "diff_minutes_min": min(diffs) if diffs else None,
            "diff_minutes_max": max(diffs) if diffs else None,
            "unique_returned_grid_points": sorted({f"{r.get('returned_lat')},{r.get('returned_lon')}" for r in matched}),
            "stats": data.get("stats"),
            "elapsed_s": data.get("elapsed_s"),
        }
        # simple air-temperature timeline preview (hand-plotted PNG)
        series = [r.get("temperature_2m_c") for r in matched]
        series = [v for v in series if v is not None]
        if series:
            canvas = np.zeros((200, 800), dtype=np.uint8)
            lo, hi = min(series), max(series)
            span = (hi - lo) or 1.0
            pts = []
            for i, v in enumerate(series):
                x = int(i * 799 / max(1, len(series) - 1))
                y = int(190 - (v - lo) / span * 180)
                pts.append((x, y))
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                steps = max(abs(x1 - x0), abs(y1 - y0), 1)
                for s in range(steps + 1):
                    canvas[int(y0 + (y1 - y0) * s / steps), int(x0 + (x1 - x0) * s / steps)] = 255
            _write_png(PREVIEWS_DIR / "weather-temperature-timeline.png", canvas)
    else:
        check("weather:present", False, "weather-observations.json missing")

    # --- elevation ---
    elev_sidecar_path = AUX_DIR / "elevation" / "elevation.json"
    elevation_report: dict = {"present": elev_sidecar_path.exists()}
    if elev_sidecar_path.exists():
        sidecar = json.loads(elev_sidecar_path.read_text(encoding="utf-8"))
        for band_name, info in (sidecar.get("files") or {}).items():
            tif = AUX_DIR / "elevation" / info["file"]
            check(f"elevation:{band_name}:checksum", tif.exists() and sha256_file(tif) == info.get("sha256"))
        with rasterio.open(AUX_DIR / "elevation" / "elevation.tif") as ds:
            arr = ds.read(1)
            valid = arr != -9999.0
            check("elevation:crs_32643", ds.crs is not None and ds.crs.to_epsg() == 32643, str(ds.crs))
            check("elevation:range_matches_sidecar", bool(valid.any()) and abs(float(arr[valid].min()) - float(sidecar["min_m"])) < 0.01 and abs(float(arr[valid].max()) - float(sidecar["max_m"])) < 0.01)
            scaled = np.zeros(arr.shape, dtype=np.uint8)
            if valid.any():
                lo, hi = float(arr[valid].min()), float(arr[valid].max())
                scaled[valid] = ((arr[valid] - lo) / max(hi - lo, 1e-9) * 255).astype(np.uint8)
            _write_png(PREVIEWS_DIR / "elevation.png", scaled)
        elevation_report = {"present": True, "tile_id": sidecar.get("tile_id"),
                            "valid_coverage_pct": sidecar.get("valid_coverage_pct"),
                            "min_m": sidecar.get("min_m"), "max_m": sidecar.get("max_m")}
    else:
        check("elevation:present", False, "elevation.json missing")

    # --- landcover ---
    lc_sidecar_path = AUX_DIR / "landcover" / "landcover.json"
    landcover_report: dict = {"present": lc_sidecar_path.exists()}
    if lc_sidecar_path.exists():
        sidecar = json.loads(lc_sidecar_path.read_text(encoding="utf-8"))
        for key, info in (sidecar.get("files") or {}).items():
            tif = AUX_DIR / "landcover" / info["file"]
            check(f"landcover:{key}:checksum", tif.exists() and sha256_file(tif) == info.get("sha256"))
        with rasterio.open(AUX_DIR / "landcover" / "landcover-2021.tif") as ds:
            arr = ds.read(1)
            codes = set(int(c) for c in np.unique(arr).tolist()) - {0}
            try:
                validate_class_codes(codes)
                check("landcover:class_codes_official", True, str(sorted(codes)))
            except ValueError as exc:
                check("landcover:class_codes_official", False, str(exc))
            check("landcover:crs_32643", ds.crs is not None and ds.crs.to_epsg() == 32643, str(ds.crs))
            _write_png(PREVIEWS_DIR / "landcover-2021.png", np.clip(arr.astype(np.int32) * 2, 0, 255).astype(np.uint8))
        with rasterio.open(AUX_DIR / "landcover" / "landcover-fractions-100m.tif") as ds:
            fracs_ok = all(bool(np.all((ds.read(b) >= 0) & (ds.read(b) <= 1))) for b in (1, 2, 3, 4, 5))
            check("landcover:fractions_0_1", fracs_ok)
            dist = ds.read(6)
            check("landcover:water_distance_nonneg", float(dist.min()) >= 0.0, f"max={float(dist.max()):.0f}m")
        landcover_report = {"present": True, "tile_id": sidecar.get("tile_id"), "year": sidecar.get("year"),
                            "class_fractions_10m": sidecar.get("class_fractions_10m")}
    else:
        check("landcover:present", False, "landcover.json missing")

    report = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "weather": weather_report,
        "elevation": elevation_report,
        "landcover": landcover_report,
        "checks": checks,
        "all_checks_passed": all(c["passed"] for c in checks) and bool(checks),
        "note": "Previews are genuine-data renders (elevation scaled, landcover codes x2 grayscale, temperature timeline). No fabricated values.",
    }
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "data" / "manifests" / f"auxiliary-verification-{ts}.json"
    atomic_write_json(out, report)
    print(f"checks_passed={sum(1 for c in checks if c['passed'])}/{len(checks)} all={report['all_checks_passed']} report={out}")
    for c in checks:
        if not c["passed"]:
            print(f"FAIL {c['name']}: {c['detail']}")
    return 0 if report["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
