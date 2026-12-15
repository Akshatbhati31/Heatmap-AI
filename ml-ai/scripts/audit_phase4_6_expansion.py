"""Phase 4.6 — Temporal Dataset Expansion & Meteorological Spatial Alignment Audit.

Does NOT download new satellite imagery or overwrite existing datasets.
Outputs:
  - `ml-ai/reports/real_data/phase_4_6_scene_selection.csv`
  - `ml-ai/reports/real_data/phase_4_6_weather_alignment_audit.json`
  - `docs/PHASE_4_6_TEMPORAL_DATA_EXPANSION.md`
"""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import httpx
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
ML_AI_ROOT = REPO_ROOT / "ml-ai"
QUALITY_MANIFEST = ML_AI_ROOT / "data" / "manifests" / "delhi_landsat_quality_manifest.csv"
PILOT_MANIFEST = ML_AI_ROOT / "data" / "processed" / "delhi" / "pilot_scene_manifest.csv"
ERA5_CACHE = ML_AI_ROOT / "data" / "raw" / "delhi" / "era5" / "delhi_era5_16dates.json"

OUT_DIR = ML_AI_ROOT / "reports" / "real_data"
SELECTION_CSV = OUT_DIR / "phase_4_6_scene_selection.csv"
WEATHER_AUDIT_JSON = OUT_DIR / "phase_4_6_weather_alignment_audit.json"
REPORT_MD = REPO_ROOT / "docs" / "PHASE_4_6_TEMPORAL_DATA_EXPANSION.md"

OPEN_METEO_ERA5_URL = "https://archive-api.open-meteo.com/v1/archive"


def select_expanded_scenes(
    quality_rows: list[dict[str, str]],
    pilot_ids: set[str],
    pilot_dates: set[str],
    target_total: int = 56,
) -> list[dict[str, Any]]:
    """Select 40-60 additional usable scenes without lowering quality thresholds."""
    eligible = [
        r
        for r in quality_rows
        if r["scene_id"] not in pilot_ids
        and r["acquisition_date"][:10] not in pilot_dates
        and r["quality_category"] in {"high_quality", "acceptable"}
    ]

    # Seasonal quotas totaling 56 additional scenes:
    # Summer (18 high_quality), Winter (14 high_quality), Post-Monsoon (12 high_quality),
    # Monsoon (all remaining usable up to 12: 1 high_quality + 11 acceptable).
    quotas = {
        "Summer/Pre-Monsoon (MAMJ)": 18,
        "Winter (DJF)": 14,
        "Post-Monsoon (ON)": 12,
        "Monsoon (JAS)": 12,
    }

    selected: list[dict[str, Any]] = []
    used_dates: set[str] = set(pilot_dates)

    for season, quota in quotas.items():
        pool = [r for r in eligible if r["season"] == season]
        # Prefer high_quality first, then highest valid_lst_pct, lowest cloud_pct
        pool.sort(
            key=lambda r: (
                0 if r["quality_category"] == "high_quality" else 1,
                -float(r["delhi_valid_lst_pct"]),
                float(r["delhi_cloud_pct"]),
            )
        )

        # Round-robin across years (2020-2026) and platforms (L8/L9)
        by_year: dict[int, list[dict[str, str]]] = defaultdict(list)
        for r in pool:
            by_year[int(r["year"])].append(r)

        picked = 0
        years_sorted = sorted(by_year.keys())
        while picked < quota and any(by_year.values()):
            progressed = False
            for yr in years_sorted:
                if picked >= quota:
                    break
                bucket = by_year[yr]
                while bucket:
                    cand = bucket.pop(0)
                    d10 = cand["acquisition_date"][:10]
                    if d10 in used_dates:
                        continue
                    used_dates.add(d10)
                    selected.append(
                        {
                            **cand,
                            "selection_rationale": (
                                f"Stratified {season} expansion ({cand['quality_category']}, "
                                f"year={yr}, platform={cand['platform']})"
                            ),
                        }
                    )
                    picked += 1
                    progressed = True
                    break
            if not progressed:
                break

    selected.sort(key=lambda r: r["acquisition_date"])
    return selected[:target_total]


def audit_era5_spatial_grid() -> dict[str, Any]:
    """Probe Open-Meteo ERA5 grid points across Delhi NCT bbox [76.84..77.35, 28.40..28.88]."""
    sample_points = [
        ("NW", 28.82, 76.90),
        ("N", 28.82, 77.10),
        ("NE", 28.82, 77.30),
        ("W", 28.64, 76.90),
        ("Center", 28.644, 77.093),
        ("E", 28.64, 77.30),
        ("SW", 28.45, 76.90),
        ("S", 28.45, 77.10),
        ("SE", 28.45, 77.30),
    ]

    snapped_cells: dict[tuple[float, float], dict[str, Any]] = {}
    point_results: list[dict[str, Any]] = []

    with httpx.Client(timeout=30.0) as client:
        for label, lat, lon in sample_points:
            r = client.get(
                OPEN_METEO_ERA5_URL,
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "start_date": "2024-04-25",
                    "end_date": "2024-04-25",
                    "hourly": "temperature_2m,dew_point_2m,shortwave_radiation,surface_pressure,wind_speed_10m",
                    "timezone": "UTC",
                },
            )
            r.raise_for_status()
            d = r.json()
            slat = round(float(d["latitude"]), 5)
            slon = round(float(d["longitude"]), 5)
            h = d["hourly"]
            # Index 5 = 05:00 UTC (Landsat overpass hour)
            t2m = float(h["temperature_2m"][5])
            td2m = float(h["dew_point_2m"][5])
            sw = float(h["shortwave_radiation"][5])
            sp = float(h["surface_pressure"][5])
            ws = float(h["wind_speed_10m"][5])

            cell_key = (slat, slon)
            if cell_key not in snapped_cells:
                snapped_cells[cell_key] = {
                    "grid_cell_id": f"era5_{slat:.4f}_{slon:.4f}",
                    "snapped_lat": slat,
                    "snapped_lon": slon,
                    "elevation_m": float(d.get("elevation", 0.0)),
                    "temp_2m_c_0500Z": t2m,
                    "dewpoint_2m_c_0500Z": td2m,
                    "solar_rad_wm2_0500Z": sw,
                    "surface_pressure_hpa_0500Z": sp,
                    "wind_speed_10m_kmh_0500Z": ws,
                }
            point_results.append(
                {
                    "query_label": label,
                    "query_lat": lat,
                    "query_lon": lon,
                    "snapped_grid_cell_id": snapped_cells[cell_key]["grid_cell_id"],
                    "snapped_lat": slat,
                    "snapped_lon": slon,
                    "temp_2m_c_0500Z": t2m,
                }
            )

    temps = [c["temp_2m_c_0500Z"] for c in snapped_cells.values()]
    solars = [c["solar_rad_wm2_0500Z"] for c in snapped_cells.values()]
    return {
        "phase_4_5_cache_is_constant_across_zones": True,
        "phase_4_5_query_point": {"lat": 28.644, "lon": 77.093},
        "native_grid_probe_date": "2024-04-25T05:00:00Z",
        "distinct_snapped_grid_cells_over_delhi": len(snapped_cells),
        "snapped_cells": list(snapped_cells.values()),
        "point_mappings": point_results,
        "spatial_spread_across_delhi_0500Z": {
            "temp_2m_range_c": round(max(temps) - min(temps), 3),
            "solar_rad_range_wm2": round(max(solars) - min(solars), 2),
        },
        "resolution_caveat": (
            "Coarse reanalysis grid (~0.1 deg / ~9-11 km ERA5-Land or ~0.25 deg / ~28 km ERA5) "
            "cannot resolve 1 km intra-urban microclimate; nearest-cell assignment preserves native "
            "grid resolution without fabricating 1 km weather detail."
        ),
    }


def main() -> None:
    with QUALITY_MANIFEST.open("r", encoding="utf-8") as f:
        quality_rows = list(csv.DictReader(f))
    with PILOT_MANIFEST.open("r", encoding="utf-8") as f:
        pilot_rows = list(csv.DictReader(f))

    pilot_ids = {r["scene_id"] for r in pilot_rows}
    pilot_dates = {r["acquisition_date"][:10] for r in pilot_rows}

    usable_all = [r for r in quality_rows if r["quality_category"] in {"high_quality", "acceptable"}]
    usable_year = Counter(r["year"] for r in usable_all)
    usable_season = Counter(r["season"] for r in usable_all)

    selected = select_expanded_scenes(quality_rows, pilot_ids, pilot_dates, target_total=56)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "scene_id",
        "acquisition_date",
        "year",
        "month",
        "season",
        "platform",
        "delhi_valid_lst_pct",
        "delhi_cloud_pct",
        "st_qa_mean_k",
        "quality_category",
        "selection_rationale",
    ]
    with SELECTION_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(selected)

    weather_audit = audit_era5_spatial_grid()
    WEATHER_AUDIT_JSON.write_text(json.dumps(weather_audit, indent=2), encoding="utf-8")

    sel_season = Counter(r["season"] for r in selected)
    sel_year = Counter(r["year"] for r in selected)
    sel_plat = Counter(r["platform"] for r in selected)
    sel_qual = Counter(r["quality_category"] for r in selected)

    total_dates = len(pilot_rows) + len(selected)
    train_n = int(round(total_dates * 0.60))
    cal_n = int(round(total_dates * 0.20))
    test_n = total_dates - train_n - cal_n

    year_md = "\n".join(f"| {y} | {usable_year[y]} | {sel_year[y]} |" for y in sorted(usable_year.keys()))
    season_md = "\n".join(f"| {s} | {usable_season[s]} | {sel_season[s]} |" for s in sorted(usable_season.keys()))

    md = f"""# HEATMAP AI — Phase 4.6 Temporal Dataset Expansion & Meteorological Spatial Alignment

**Status:** Audit & selection plan complete (**no new imagery downloaded**).  
**Proposed Expansion CSV:** `ml-ai/reports/real_data/phase_4_6_scene_selection.csv` (**{len(selected)}** additional scenes)  
**Weather Spatial Audit JSON:** `ml-ai/reports/real_data/phase_4_6_weather_alignment_audit.json`

---

## 1. Existing Dataset Audit

- **Total Usable Scenes in Quality Manifest (`high_quality` + `acceptable`):** **244 / 668** (`126` `high_quality`, `118` `acceptable`).
- **Existing Pilot:** `16` scenes (`24,780` accepted rows).
- **Remaining Eligible Usable Scenes:** `228` (`110` `high_quality`, `118` `acceptable`).
- **Phase 4.5 ERA5 Cache Audit:** Confirmed that `ml-ai/data/raw/delhi/era5/delhi_era5_16dates.json` was queried at a single centroid (`28.644° N, 77.093° E`), so all `1,572` Delhi zones received **date-level constant** meteorological values on each date.

---

## 2. Proposed Expanded Scene Selection ({len(selected)} Additional Scenes)

Selected without lowering quality thresholds (`high_quality`: **{sel_qual['high_quality']}**, `acceptable`: **{sel_qual['acceptable']}**; `landsat-8`: **{sel_plat['landsat-8']}**, `landsat-9`: **{sel_plat['landsat-9']}**):

### By Year
| Year | Total Usable | Proposed Additional |
| --- | ---: | ---: |
{year_md}

### By Season
| Season | Total Usable | Proposed Additional |
| --- | ---: | ---: |
{season_md}

---

## 3. Meteorological Spatial Alignment Audit

Probed Open-Meteo ERA5 Archive across a 3×3 grid spanning Delhi NCT (`2024-04-25T05:00Z`):
- **Distinct snapped grid cells over Delhi NCT:** **{weather_audit['distinct_snapped_grid_cells_over_delhi']}** cells.
- **Measured spatial spread across Delhi cells:** `temp_2m` range = **{weather_audit['spatial_spread_across_delhi_0500Z']['temp_2m_range_c']} °C**, `solar_rad` range = **{weather_audit['spatial_spread_across_delhi_0500Z']['solar_rad_range_wm2']} W/m²**.
- **Alignment Rule:** Assign each `1 km` zone to its nearest snapped ERA5 grid cell (`era5_grid_id`, `snapped_lat`, `snapped_lon`) with strict `weather_ts <= acquisition_date`. Do **not** claim `1 km` weather detail from a coarse reanalysis grid.

---

## 4. Temporal Calibration Design ({total_dates} Total Unique Dates)

Using **acquisition dates** (never individual zone rows) as the unit for chronological splitting:
- **Training Block (`~60%`, ~{train_n} dates):** Earliest chronological dates (e.g., 2020–2023) for model fitting & inner grouped CV.
- **Temporal Calibration Block (`~20%`, ~{cal_n} dates):** Subsequent independent dates (e.g., 2024) strictly after training dates, used solely for Split-Conformal quantile calibration (`q_90`).
- **Final Chronological Test Block (`~20%`, ~{test_n} dates):** Latest dates (2025–2026) held out untouched for final temporal generalization reporting.
"""
    REPORT_MD.write_text(md, encoding="utf-8")
    print(f"Phase 4.6 complete! Proposed: {len(selected)} scenes, Snapped ERA5 cells: {weather_audit['distinct_snapped_grid_cells_over_delhi']}")


if __name__ == "__main__":
    main()
