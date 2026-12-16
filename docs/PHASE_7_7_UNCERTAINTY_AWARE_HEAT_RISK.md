# Phase 7.7 — Uncertainty-Aware Shadow Heat-Risk Scoring

**Date:** 2026-12-16  
**Branch / PR:** `feature/shadow-heat-risk-uncertainty` → PR #7 merged into `main`  
**Implementation Commit:** `c2ce4f28bacf815fcce02ea57428bbe0bfde73b1` (`c2ce4f2`)  
**Merge Commit:** `6ccda7af04f45c496a3374c4459495ac29eeebe2` (`6ccda7a`)  
**Scope:** Isolated Shadow ML heat-risk endpoint (`POST /api/v1/shadow/heat-risk`). Production `/api/v1/analyze`, `weighted_rule_based`, `frontend/`, `geospatial/`, and model artifacts were not modified.

---

## 1. Objective

Extend the experimental Shadow ML heat-risk service (`experimental_surface_heat_proxy`) so callers providing model-estimated Land Surface Temperature (`lst_source="model_estimated"`) can optionally supply the LST model's 90% uncertainty interval (`lst_uncertainty_90_interval_c`) and receive propagated lower/upper vulnerability proxy bounds and classification stability indicators, while preserving exact point-score behavior and backward compatibility.

---

## 2. Files Changed

1. [shadow.py](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/ml-ai/app/schemas/shadow.py) — Added optional `lst_uncertainty_90_interval_c` (`list[float] | None`, 2 bounds) to `ShadowHeatRiskZoneInput` with strict finiteness, `[-30.0, 80.0]` °C bounds, `lower <= land_surface_temp_c <= upper`, and `lst_source == "model_estimated"` validation.
2. [heat_risk.py](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/ml-ai/app/services/heat_risk.py) — Extracted `_score_components()` and updated `assess_zone_heat_risk()` to evaluate lower/upper bounds using the exact same normalization and weight/renormalization logic without hardcoding any conformal quantile.
3. [shadow.py](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/ml-ai/app/routes/shadow.py) — Forwarded `z.lst_uncertainty_90_interval_c` to `assess_zone_heat_risk(...)`.
4. [test_heat_risk.py](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/ml-ai/tests/test_heat_risk.py) — Added unit tests for `stable` vs. `threshold_sensitive` classification, `[20, 50] °C` normalization clipping, `partial_missing` renormalization, omitted uncertainty, `observed_satellite` rejection, and invalid/non-finite bounds.
5. [test_shadow_api.py](file:///d:/PROJECTS/HeatMap_AI_Latest/Heatmap-AI/ml-ai/tests/test_shadow_api.py) — Added endpoint tests for backward compatibility, `model_estimated` propagation, `population_exposure` safeguards, and `422` validation errors.

---

## 3. Input, Output & Safeguards

- **Optional input:** `lst_uncertainty_90_interval_c: [lower_c, upper_c]` on `ShadowHeatRiskZoneInput`.
- **Propagated output fields** (inside `urban_heat_vulnerability_proxy`):
  - `uncertainty_propagated`: `true` when propagated, `false` when omitted
  - `lst_uncertainty_90_interval_c`: echoed `[lower, upper]` (or `null`)
  - `score_lower_90`, `score_upper_90`: propagated proxy scores (or `null`)
  - `level_lower_90`, `level_upper_90`: risk bands at lower/upper bounds (or `null`)
  - `classification_stability`: `"stable"` when `level_lower_90 == level_upper_90`, `"threshold_sensitive"` when bounds cross one or more thresholds, or `null` when omitted
  - `uncertainty_note`: explicit disclosure that bounds are propagated from the caller-supplied LST interval with fixed land-cover inputs, not independently calibrated human-risk confidence intervals.
- **Backward compatibility:** When `lst_uncertainty_90_interval_c` is omitted, point scores and risk bands are unchanged, `uncertainty_propagated` is `false`, and all new uncertainty/stability fields are `null`.
- **Observed satellite rejection:** Supplying `lst_uncertainty_90_interval_c` with `lst_source="observed_satellite"` is rejected (`422` HTTP / `HeatRiskValidationError`) so model-estimated uncertainty is never applied to observed satellite inputs.
- **Population exposure safeguard:** `population_exposure` remains `status: "unavailable"` (`exposure_index: null`) unless independent population density and source are explicitly supplied.

---

## 4. Mathematical Calculation & Normalization

Using the existing `DEFAULT_WEIGHTS` (`surface_heat_intensity: 0.40`, `vegetation_deficit: 0.25`, `built_up_intensity: 0.20`, `ndbi_ndvi_contrast: 0.15`) and `NORMALIZATION_RANGES` (`surface_heat_intensity: [20.0, 50.0]` °C, `vegetation_deficit: [0.0, 100.0]` %, `built_up_intensity: [0.0, 100.0]` %, `ndbi_ndvi_contrast: [-0.60, 0.80]`):

1. Non-LST components are normalized and weighted once (using full weights for `complete` or re-normalized `avail_w` for `partial_missing`).
2. `score_lower_90` and `score_upper_90` are computed by evaluating `_score_components(...)` at `surface_heat_intensity = lower_c` and `surface_heat_intensity = upper_c`, with `SHI(T) = clamp((T - 20.0) / 30.0, 0.0, 1.0) * 100.0`.
3. `level_lower_90` and `level_upper_90` use the unchanged `_risk_band()` thresholds (`>= 75.0` critical, `>= 60.0` high, `>= 40.0` moderate, `< 40.0` low).

---

## 5. Test Results

Executed prior to commit on `ml-ai/`:
- **Targeted tests** (`pytest tests/test_heat_risk.py tests/test_shadow_api.py tests/test_api.py tests/test_scoring.py -q`): **`28 passed`**, `0 failed` (`4.06s`).
- **Complete ML test suite** (`pytest -q`): **`89 passed`**, `0 failed` (`22.96s`).
