# HEATMAP AI — Leakage-Safe Dataset Splitting (Phase 3.4)

**Module:** `ml-ai/app/services/dataset_splitting.py`  
**Unit Tests:** `ml-ai/tests/test_dataset_splitting.py`  
**Related Docs:** `docs/ML_PROBLEM_FORMULATION.md`, `docs/FEATURE_ENGINEERING.md`

---

## 1. Supported Split Strategies

| Strategy (`SplitStrategy`) | Behavior | Leakage Protection | Intended Use |
| --- | --- | --- | --- |
| `random_dev` | Shuffled row split (`is_dev_only=True`) | None (spatial/temporal correlation persists) | Local smoke tests / schema development **only** |
| `grouped_spatial` | Keeps all zones of each `city` / `spatial_group` in one split | Zero spatial group overlap | Standard multi-city train/test split |
| `leave_one_city_out` | Holds out one city (or generates all city folds via `leave_one_city_out_folds`) | Zero spatial overlap per fold | Cross-city generalization benchmarking |
| `temporal_holdout` | Strict forward split (`train < cutoff_date <= test`) | Zero future-to-past leakage | Seasonal / out-of-time forecasting |
| `spatial_temporal_holdout` | Unseen cities + future dates (`city not in holdout and date < cutoff` vs `city in holdout and date >= cutoff`) | Zero spatial AND zero temporal overlap | Strictest real-world generalization gate |

### Strict Failure Policy
When `city`/`spatial_group` or `acquisition_date` is missing, malformed, or has fewer than 2 distinct groups/timestamps, `split_dataset()` raises `DatasetSplitError`. **It never silently falls back to random splitting.**

---

## 2. Recommended Split Strategies by Task

1. **LST Regression (`land_surface_temp_c` / $\Delta\text{LST}_z$):**
   - **Primary:** `leave_one_city_out_folds` across geographically diverse cities so the model cannot memorize city-specific background climates.
   - **Secondary (when multi-date scenes exist per city):** `spatial_temporal_holdout` to verify robustness across both unseen cities and later seasons.
2. **Heat-Category Classification (`priority_level`):**
   - **Primary:** `grouped_spatial` or `leave_one_city_out_folds` with `target_col="priority_level"` to inspect class balance (`critical`, `high`, `moderate`, `low`) per fold in `SplitStats.target_distribution`.
   - **Temporal check:** `temporal_holdout` to verify hotspot tier stability across seasons.
3. **Multi-City Generalization Gate:**
   - Require `allow_synthetic=False` so synthetic demo rows (`is_synthetic: true`) can never enter training or validation folds.
   - Use `split_and_preprocess()` so `UrbanHeatFeaturePipeline.fit()` is executed **only** on `train_records` before transforming `test_records`.

---

## 3. Split Summary (`SplitStats`)

Every `DatasetSplitResult` includes `train_summary` and `test_summary` reporting:
- `record_count`: number of records in the split
- `geographic_groups`: sorted unique `city` / `spatial_group` values
- `date_range`: `(min_iso_date, max_iso_date)`
- `synthetic_count` vs. `real_count`: explicit count of `is_synthetic: true` vs. `false`
- `target_distribution`: mean/std/min/max for continuous targets or per-class counts for categorical targets

> **Limitation:** The 6 synthetic records in `geospatial/app/data/demo_zones.json` belong to a single synthetic city (`Demo City`) with `acquisition_date: null`. They cannot be used for spatial/temporal generalization claims.
