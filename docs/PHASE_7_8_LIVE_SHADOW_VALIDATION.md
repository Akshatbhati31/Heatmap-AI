# Phase 7.8 — Live Shadow Validation on Render

**Date:** 2026-12-16  
**Service URL:** `https://heatmap-ai-ml-shadow.onrender.com`  
**Service Name:** `heatmap-ai-ml-shadow` (Render Free, `512 MB` RAM, single Uvicorn worker)  
**Deployed Commit:** `6ccda7a` (`6ccda7af04f45c496a3374c4459495ac29eeebe2`, `main`)

---

## 1. Deployment & Startup Verification

- **Deployment:** Manual deployment of `heatmap-ai-ml-shadow` succeeded on Render Free from `main` commit `6ccda7a`.
- **Model loaded:** `D_surface_era5_xgb` (`delhi_lst_xgb_era5_v1_experimental`).
- **Startup memory (`[MEMORY_DIAGNOSTIC]`):** Process RSS after XGBoost model initialization measured **`210.75 MB`** (well within the `512 MB` Render Free RAM limit).
- **Production isolation:** Production `/api/v1/analyze` and `weighted_rule_based` scoring were not modified.

---

## 2. Live Authenticated Validation Results

All live requests targeted `POST https://heatmap-ai-ml-shadow.onrender.com/api/v1/shadow/heat-risk` using authenticated `SHADOW_API_TOKEN` headers.

### Test 1 — Stable Classification (`model_estimated` + Interval Within `moderate`)
- **Latency:** `522.03 ms`
- **Point score:** `52.22`
- **Propagated range (`score_lower_90` – `score_upper_90`):** `45.29` – `59.15`
- **Classification (`level_lower_90` → `level_upper_90`):** `moderate` → `moderate`
- **Stability (`classification_stability`):** `stable`

### Test 2 — Threshold-Sensitive Classification (Crossing `60.0` Threshold)
- **Latency:** `339.41 ms`
- **Point score:** `60.26`
- **Propagated range (`score_lower_90` – `score_upper_90`):** `53.33` – `67.20`
- **Classification (`level_lower_90` → `level_upper_90`):** `moderate` → `high`
- **Stability (`classification_stability`):** `threshold_sensitive`

### Test 3 — Backward Compatibility (`lst_uncertainty_90_interval_c` Omitted)
- **HTTP status:** `200`
- **Latency:** `506.03 ms`
- **Point score:** `60.26`
- **Classification (`level`):** `high`
- **Uncertainty propagated (`uncertainty_propagated`):** `false`
- **Uncertainty & stability fields:** `null` (`score_lower_90`, `score_upper_90`, `level_lower_90`, `level_upper_90`, `classification_stability`)
- **Population exposure:** `unavailable`

---

## 3. Limitations

- **Illustrative inputs:** All Phase 7.8 live validation payloads used illustrative test values, not verified satellite/ERA5 observations.
- **Not human-risk confidence intervals:** Propagated score bounds reflect only the caller-supplied LST interval passed through a deterministic composite proxy, not independently calibrated human-risk confidence intervals.
- **Marginal conformal coverage:** Upstream `D_surface_era5_xgb` conformal intervals (`±5.1915 °C`) provide marginal coverage across calibration dates/zones, not zone- or season-conditional coverage.
- **Fixed land-cover inputs:** `ndvi`, `ndbi`, `vegetation_pct`, and `built_up_pct` are treated as error-free; their retrieval uncertainty is not propagated.
- **Population exposure unavailable:** `population_exposure` remains `unavailable` without independent verified population distribution data.
- **Experimental status:** Both `D_surface_era5_xgb` and `experimental_surface_heat_proxy` remain experimental only; production API was not modified.
