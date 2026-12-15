# HEATMAP AI — Model Explainability with SHAP (Phase 3.9)

**Module:** `ml-ai/app/services/ml_explainability.py`  
**Unit Tests:** `ml-ai/tests/test_ml_explainability.py`  
**Related Docs:** `docs/ML_PROBLEM_FORMULATION.md`, `docs/FEATURE_ENGINEERING.md`

---

## 1. Supported Models & Design

`explain_with_shap()` uses `shap.TreeExplainer` for tree-based estimators:
- **Regression (`lst_regression`):** `RandomForestRegressor`, `XGBRegressor`, and `sklearn.pipeline.Pipeline` wrapping them (pre-transforming `X` through `StandardScaler` while preserving original feature names and units).
- **Classification (`heat_classification`):** `RandomForestClassifier`, `XGBClassifier`, and `EncodedXGBClassifier` (automatically unwrapping the internal `LabelEncoder` and `XGBClassifier` so predicted class labels remain human-readable strings).
- **Explicit Rejection:** Non-tree models (`DummyRegressor`, `LinearRegression`, `DummyClassifier`, `None`) raise `UnsupportedExplainabilityModelError` rather than silently failing or misapplying `TreeExplainer`.

---

## 2. Generated Outputs

When `output_dir` is provided, `explain_with_shap()` writes:
1. **`shap_explanations.json`**:
   - `global_importance`: ranked list of `{rank, feature, unit, mean_abs_shap}`
   - `per_prediction`: per-zone `{zone_id, predicted_value, base_value, positive_drivers, negative_drivers, contributions}`
   - `scientific_warnings`, `is_synthetic_experiment`, and `label_provenance`
2. **`shap_feature_importance.svg`**: ranked horizontal bar chart of Mean $|\text{SHAP}|$ with feature units.
3. **`shap_summary_plot.svg`**: beeswarm-style summary plot showing signed SHAP impact colored by feature magnitude.
4. **`shap_individual_explanation.svg`**: diverging contribution plot for a single zone prediction.

---

## 3. Scientific Safeguards & Limitations

1. **Model Behaviour $\neq$ Causality:** SHAP values quantify how features influence a trained model's output on the given feature distribution; they do not prove physical or causal cooling effects.
2. **Correlated Features (Collinearity):** Urban-heat predictors (`ndvi`, `ndbi`, `vegetation_pct`, `built_up_pct`, `vegetation_deficit_pct`, `ndbi_ndvi_diff`) are strongly correlated. Under collinearity, `TreeExplainer` splits attribution mass across correlated features depending on tree split choices.
3. **Synthetic & Proxy Provenance Guards:**
   - Explanations computed on synthetic fixtures carry `is_synthetic_experiment: true` and an explicit synthetic-data warning.
   - Classification explanations using `label_provenance="rule_based_proxy"` carry an explicit warning that SHAP is explaining imitation of `weighted_rule_based` scoring rules rather than independent scientific discovery.
4. **No Test-Set Leakage:** Models must be trained and selected strictly on training/CV folds before running `explain_with_shap()` on held-out evaluation records.
