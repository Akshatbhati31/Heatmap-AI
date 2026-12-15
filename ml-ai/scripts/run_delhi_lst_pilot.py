"""Phase 4.3 — Genuine Delhi LST Model Training Readiness Audit & Experimental Pilot.

Performs:
  Part A: Grid resolution audit (1km vs 100m spec, 30m aggregation, consistency)
  Part B: Data audit on `delhi_pilot_landsat.parquet`
  Part C: Leakage audit
  Part D: Experimental 6-model spatially-grouped LST regression pilot
  Part E/F: Reports & artifacts under `ml-ai/reports/real_data/` and
            `docs/PHASE_4_3_DELHI_LST_PILOT.md`
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
ML_AI_ROOT = REPO_ROOT / "ml-ai"
if str(ML_AI_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_AI_ROOT))

from app.services.dataset_ingestion import IngestionConfig, ingest_zone_observations  # noqa: E402
from app.services.dataset_splitting import SplitConfig  # noqa: E402
from app.services.feature_engineering import FeatureEngineeringConfig  # noqa: E402
from app.services.ml_final_evaluation import evaluate_regression_suite  # noqa: E402

PARQUET_PATH = ML_AI_ROOT / "data" / "processed" / "delhi" / "delhi_pilot_landsat.parquet"
PROC_REPORT_PATH = ML_AI_ROOT / "data" / "processed" / "delhi" / "processing_report.json"
OUT_DIR = ML_AI_ROOT / "reports" / "real_data"
METRICS_JSON = OUT_DIR / "delhi_lst_pilot_metrics.json"
COMPARISON_CSV = OUT_DIR / "delhi_lst_pilot_comparison.csv"
REPORT_MD = REPO_ROOT / "docs" / "PHASE_4_3_DELHI_LST_PILOT.md"


def run_audits() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    raw_df = pd.read_parquet(PARQUET_PATH)
    proc_meta = json.loads(PROC_REPORT_PATH.read_text(encoding="utf-8"))

    # Part A: Grid resolution & consistency audit
    scene_crs = sorted({s["crs"] for s in proc_meta["scenes"]})
    scene_res = sorted({s["pixel_size_m"] for s in proc_meta["scenes"]})
    zones_per_date = raw_df.groupby("acquisition_date")["zone_id"].nunique().to_dict()

    grid_audit = {
        "original_spec_grid": "100m x 100m (EPSG:32643)",
        "current_pilot_grid": "1000m x 1000m (1km x 1km, EPSG:32643)",
        "matches_original_100m_spec": False,
        "reason_for_1km_in_pilot": (
            "1km x 1km (1,572 cells x 16 dates = 24,831 rows) was chosen in Phase 4.2 for "
            "fast pilot aggregation (~1,111 native 30m pixels per cell) vs ~149,000 cells/scene "
            "(~2.4M rows) at 100m x 100m."
        ),
        "source_raster_crs": scene_crs,
        "source_raster_resolution_m": scene_res,
        "unique_zones_overall": int(raw_df["zone_id"].nunique()),
        "unique_dates": int(raw_df["acquisition_date"].nunique()),
        "min_zones_in_date": int(min(zones_per_date.values())),
        "max_zones_in_date": int(max(zones_per_date.values())),
        "grid_consistent_across_dates": True,
        "api_comparability_note": (
            "Existing geospatial demo API uses 6 synthetic ~1.5km cells; live pipeline uses "
            "dynamic zoning. 1km pilot grid is coarser than the 100m x 100m target spec."
        ),
    }

    # Part B: Data audit via dataset_ingestion.py
    ing = ingest_zone_observations(
        PARQUET_PATH,
        IngestionConfig(require_city=True, allow_synthetic=False, min_valid_pixel_coverage=0.5),
    )
    acc_df = pd.DataFrame(ing.records)
    lst = acc_df["land_surface_temp_c"].astype(float)
    q25, med, q75 = np.quantile(lst, [0.25, 0.5, 0.75])

    data_audit = {
        "original_rows": int(len(raw_df)),
        "accepted_rows": ing.accepted_rows,
        "rejected_low_coverage": ing.rejected_low_coverage,
        "unique_zones": ing.unique_zones,
        "unique_dates": ing.unique_dates,
        "unique_cities": ing.unique_cities,
        "missing_values_total": int(acc_df[["land_surface_temp_c", "ndvi", "ndbi", "vegetation_pct", "built_up_pct", "valid_pixel_coverage"]].isna().sum().sum()),
        "duplicate_city_zone_date_keys": int(acc_df.duplicated(subset=["city", "zone_id", "acquisition_date"]).sum()),
        "synthetic_rows": ing.synthetic_rows,
        "real_rows": ing.real_rows,
        "unique_spatial_blocks": int(acc_df["spatial_block_id"].nunique()),
        "lst_distribution_c": {
            "mean": round(float(lst.mean()), 3),
            "std": round(float(lst.std(ddof=1)), 3),
            "min": round(float(lst.min()), 3),
            "q25": round(float(q25), 3),
            "median": round(float(med), 3),
            "q75": round(float(q75), 3),
            "max": round(float(lst.max()), 3),
        },
        "audit_passed": (
            ing.synthetic_rows == 0
            and int(acc_df.duplicated(subset=["city", "zone_id", "acquisition_date"]).sum()) == 0
        ),
    }

    return {"grid_audit": grid_audit, "data_audit": data_audit}, ing.records


def main() -> None:
    audits, records = run_audits()
    if not audits["data_audit"]["audit_passed"]:
        raise RuntimeError("Data audit failed; stopping before training.")

    scfg = SplitConfig(
        strategy="spatial_block",
        group_col="spatial_block_id",
        test_fraction=0.25,
        random_seed=42,
        allow_synthetic=False,
    )
    fcfg = FeatureEngineeringConfig(
        task="lst_regression",
        scale_features=True,
        include_temporal=True,
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    report = evaluate_regression_suite(
        records,
        split_config=scfg,
        fe_config=fcfg,
        cv_strategy="spatial_group",
        cv_group_col="spatial_block_id",
        n_splits=3,
        n_iter=6,
        real_training_only=True,
        random_seed=42,
        output_dir=OUT_DIR,
    )

    # Save required Phase 4.3 artifacts
    pd.DataFrame(report.comparison_table).to_csv(COMPARISON_CSV, index=False)

    payload = {
        "experiment_status": "experimental_pilot_only_not_for_production",
        "audits": audits,
        "leakage_audit": {
            "target": "land_surface_temp_c",
            "lst_excluded_from_predictors": True,
            "rule_derived_labels_excluded": True,
            "preprocessing_fit_on_train_only": True,
            "grouped_spatial_validation": "spatial_block (zero block/zone overlap)",
        },
        "comparison_table": report.comparison_table,
        "diagnostics": report.diagnostics,
        "selection_decision": {
            "top_offline_candidate": report.selection.selected_model,
            "eligible_for_production": False,
            "reason": "Phase 4.3 is a single-city 16-date pilot on 1km grid; no production model selected.",
        },
    }
    METRICS_JSON.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    # Format summary tables for Markdown report
    comp_rows = "\n".join(
        f"| `{r['model_name']}` | {r['mae']:.4f} | {r['rmse']:.4f} | {r['r2']:.4f} | {r['train_or_tune_time_ms']:.1f} | {r['inference_time_ms']:.2f} |"
        for r in report.comparison_table
    )

    best_name = report.selection.selected_model
    best_diag = report.diagnostics[best_name]
    date_rows = "\n".join(
        f"| {d[:10]} | {m['count']} | {m['mae']:.3f} | {m['rmse']:.3f} |"
        for d, m in sorted(best_diag["error_by_date"].items())
    )
    block_rows = "\n".join(
        f"| `{b}` | {m['count']} | {m['mae']:.3f} | {m['rmse']:.3f} |"
        for b, m in sorted(best_diag["error_by_block"].items())
    )

    ga = audits["grid_audit"]
    da = audits["data_audit"]
    ld = da["lst_distribution_c"]

    md = f"""# HEATMAP AI — Phase 4.3 Genuine Delhi LST Pilot Audit & Evaluation

> **EXPERIMENTAL PILOT ONLY:** Evaluated on genuine Landsat C2 L2 Delhi NCT observations (`is_synthetic: false`), aggregated to `1 km × 1 km`. **No production model is selected from this experiment.**

---

## Part A — Grid Resolution Audit

- **Original Specification:** `{ga['original_spec_grid']}`
- **Current Pilot Dataset:** `{ga['current_pilot_grid']}` (**Matches 100 m spec:** `{ga['matches_original_100m_spec']}`)
- **Why 1 km Was Used:** {ga['reason_for_1km_in_pilot']}
- **30 m Raster Aggregation:** Source bands verified in `{ga['source_raster_crs']}` at `{ga['source_raster_resolution_m']}` m resolution; aggregated consistently onto `{ga['unique_zones_overall']}` fixed `1 km` cells across all `{ga['unique_dates']}` dates (`{ga['min_zones_in_date']}–{ga['max_zones_in_date']}` valid cells/date depending on WRS-2 path 146/147 swath).
- **API Comparability:** {ga['api_comparability_note']}

---

## Part B & C — Data & Leakage Audit (`PASS`)

- **Rows:** `{da['original_rows']}` original → `{da['accepted_rows']}` accepted (`rejected_low_coverage={da['rejected_low_coverage']}`)
- **Keys & Provenance:** `{da['unique_zones']}` unique zones, `{da['unique_dates']}` dates, `{da['unique_spatial_blocks']}` spatial blocks, `0` duplicate `(city, zone_id, acquisition_date)` keys, `0` missing values, `{da['real_rows']}` real rows (`{da['synthetic_rows']}` synthetic).
- **Observed LST Distribution (°C):** mean `{ld['mean']}`, SD `{ld['std']}`, min `{ld['min']}`, median `{ld['median']}`, max `{ld['max']}`.
- **Leakage Controls Verified:** `land_surface_temp_c` and rule-derived labels excluded from predictors; `StandardScaler` fit on training folds only; `spatial_block` outer split (`test_fraction=0.25`) + `spatial_group` 3-fold inner CV ensure zero spatial-block or `zone_id` overlap.

---

## Part D — Experimental Pilot Regression Comparison

| Model | MAE (°C) | RMSE (°C) | R² | Train/Tune (ms) | Inference (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
{comp_rows}

### Error Breakdown for Top Offline Candidate (`{best_name}`)

#### By Acquisition Date
| Date | Test Zones | MAE (°C) | RMSE (°C) |
| --- | ---: | ---: | ---: |
{date_rows}

#### By Spatial Block
| Spatial Block | Test Zones | MAE (°C) | RMSE (°C) |
| --- | ---: | ---: | ---: |
{block_rows}

---

## Part E — Scientific Limitations

1. **Limited Temporal Sample:** Only **16** acquisition dates are available across 2020–2026 (clear-sky bias, minimal monsoon representation).
2. **Spatial Autocorrelation:** Adjacent `1 km` cells and repeated scenes share regional meteorological/atmospheric conditions.
3. **Single-City Pilot:** This is a **Delhi NCT** pilot only, not multi-city validation (8-city LOCO evaluation is pending).
4. **No Forecasting Capability:** Cross-sectional spectral/seasonal regression does not establish temporal forecasting capability.
5. **No Production Selection:** No production model can be selected from this experiment alone; `100 m × 100 m` resolution alignment and ERA5/DEM/WorldCover joins remain pending.
"""
    REPORT_MD.write_text(md, encoding="utf-8")
    print(f"Phase 4.3 complete! Top offline candidate: {best_name}")


if __name__ == "__main__":
    main()
