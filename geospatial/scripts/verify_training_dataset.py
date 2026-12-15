"""Independent source-to-row verification for Phase 2.6 dataset.

Recomputes sampled rows directly from original source raster windows
(not via the builder's warp path) and compares within stated tolerances.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import rasterio  # noqa: E402
from rasterio.windows import from_bounds  # noqa: E402

from historical_common import atomic_write_json  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TOL_LST = 0.35
TOL_IDX = 0.03
TOL_FRAC = 0.03
TOL_ELEV = 2.0


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify training dataset against source rasters.")
    parser.add_argument("--dataset", default=str(ROOT / "data/training/v1/dataset.csv.gz"))
    parser.add_argument("--archive-dir", default=str(ROOT / "data/historical"))
    parser.add_argument("--aux-dir", default=str(ROOT / "data/auxiliary"))
    parser.add_argument("--sample-rows", type=int, default=48)
    args = parser.parse_args()

    with gzip.open(args.dataset, "rt", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    checks: list[dict] = []
    def check(name, passed, detail=""):
        checks.append({"name": name, "passed": bool(passed), "detail": str(detail)[:300]})

    keys = [(r["cell_id"], r["observation_timestamp_utc"]) for r in rows]
    check("primary_key_unique", len(keys) == len(set(keys)), f"rows={len(rows)} unique={len(set(keys))}")
    targets = [float(r["observed_lst_c"]) for r in rows if r.get("observed_lst_c")]
    check("target_physical_range", bool(targets) and min(targets) >= -30 and max(targets) <= 80, f"{min(targets):.2f}..{max(targets):.2f}" if targets else "empty")
    future_bad = sum(1 for r in rows if r.get("weather_datetime_utc") and r["weather_datetime_utc"] > r["observation_timestamp_utc"])
    check("weather_never_future", future_bad == 0, f"future_rows={future_bad}")

    # deterministic sample: evenly spaced rows
    n = int(args.sample_rows)
    step = max(1, len(rows) // max(1, n))
    sample = rows[::step][:n]
    max_err = {"lst": 0.0, "ndvi": 0.0, "ndbi": 0.0, "elev": 0.0, "tree_frac": 0.0}
    fails = 0
    for row in sample:
        scene_id = row["scene_id"]
        cx, cy = float(row["centroid_x_m"]), float(row["centroid_y_m"])
        bounds = (cx - 50, cy - 50, cx + 50, cy + 50)
        tif = Path(args.archive_dir) / scene_id / f"{scene_id}.tif"
        try:
            with rasterio.open(tif) as ds:
                win = from_bounds(*bounds, transform=ds.transform)
                lst = ds.read(1, window=win)
                ndvi = ds.read(2, window=win)
                ndbi = ds.read(3, window=win)
                thm = ds.read(4, window=win) > 0
                opt = ds.read(5, window=win) > 0
                nodata = ds.nodata if ds.nodata is not None else -9999.0
                tv = thm & np.isfinite(lst) & (lst != nodata)
                ov = opt & np.isfinite(ndvi) & (ndvi != nodata)
                lst_rec = float(np.mean(lst[tv])) if tv.any() else None
                ndvi_rec = float(np.mean(ndvi[ov])) if ov.any() else None
                ndbi_rec = float(np.mean(ndbi[ov & np.isfinite(ndbi[0:0])])) if False else (float(np.mean(ndbi[ov])) if ov.any() else None)
            with rasterio.open(Path(args.aux_dir) / "landcover/landcover-2021.tif") as ds:
                win = from_bounds(*bounds, transform=ds.transform)
                lc = ds.read(1, window=win)
                valid = lc != 0
                tree_rec = float(np.mean(lc[valid] == 10)) if valid.any() else None
            with rasterio.open(Path(args.aux_dir) / "elevation/elevation.tif") as ds:
                win = from_bounds(*bounds, transform=ds.transform)
                elev = ds.read(1, window=win)
                ev = np.isfinite(elev) & (elev != -9999.0)
                elev_rec = float(np.mean(elev[ev])) if ev.any() else None
        except Exception as exc:
            fails += 1
            check(f"sample:{scene_id}:{row['cell_id']}", False, f"{type(exc).__name__}: {exc}")
            continue
        def _cmp(key, rec, got, tol):
            nonlocal fails
            if rec is None or got in (None, ""):
                ok = rec is None and got in (None, "")
                err = 0.0 if ok else 999.0
            else:
                err = abs(rec - float(got))
                ok = err <= tol
            max_err[key] = max(max_err[key], err)
            if not ok:
                fails += 1
        _cmp("lst", lst_rec, row.get("observed_lst_c"), TOL_LST)
        _cmp("ndvi", ndvi_rec, row.get("ndvi_mean"), TOL_IDX)
        _cmp("ndbi", ndbi_rec, row.get("ndbi_mean"), TOL_IDX)
        _cmp("tree_frac", tree_rec, row.get("tree_fraction"), TOL_FRAC)
        _cmp("elev", elev_rec, row.get("elevation_mean_m"), TOL_ELEV)
    check("sample_source_recomputation", fails == 0, f"sampled={len(sample)} failures={fails} max_err={ {k: round(v, 4) for k, v in max_err.items()} } tolerances lst=0.35 ndvi/ndbi=0.03 frac=0.03 elev=2.0")

    report = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dataset_rows": len(rows),
        "sampled_rows": len(sample),
        "max_errors": {k: round(v, 6) for k, v in max_err.items()},
        "tolerances": {"lst_c": TOL_LST, "index": TOL_IDX, "fraction": TOL_FRAC, "elevation_m": TOL_ELEV},
        "checks": checks,
        "all_checks_passed": all(c["passed"] for c in checks),
    }
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "data" / "manifests" / f"training-verification-{ts}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(out, report)
    print(f"rows={len(rows)} sampled={len(sample)} all_checks_passed={report['all_checks_passed']} report={out}")
    return 0 if report["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
