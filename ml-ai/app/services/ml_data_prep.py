"""Data preparation module for HEATMAP AI baseline ML experiments.

Composes `dataset_splitting` and `feature_engineering` so that:
  - spatial/temporal/combined splits happen BEFORE any preprocessing fit;
  - `UrbanHeatFeaturePipeline.fit()` runs strictly on training records;
  - synthetic records are rejected when `real_training_only=True`;
  - classification label provenance (`independent_observed` vs
    `rule_based_proxy`) is tracked explicitly.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, Mapping, Sequence

from app.schemas.analysis import ZoneMetrics
from app.services.dataset_splitting import (
    DatasetSplitError,
    DatasetSplitResult,
    SplitConfig,
    split_dataset,
)
from app.services.feature_engineering import (
    EngineeredDataset,
    FeatureEngineeringConfig,
    UrbanHeatFeaturePipeline,
)
from app.services.scoring import compute_priority_score, priority_level_for_score

LabelProvenance = Literal["independent_observed", "rule_based_proxy"]


@dataclass(frozen=True)
class PreparedMLData:
    """Leakage-safe train/test split + preprocessed feature matrices and provenance."""

    task: Literal["lst_regression", "heat_classification"]
    target_name: str
    label_provenance: LabelProvenance | None
    label_provenance_note: str
    is_synthetic_experiment: bool
    split_result: DatasetSplitResult
    pipeline: UrbanHeatFeaturePipeline
    train: EngineeredDataset
    test: EngineeredDataset


def attach_rule_based_proxy_labels(
    records: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Derive `priority_level` from `scoring.py` rules (proxy labels, NOT independent)."""
    out: list[dict[str, Any]] = []
    for raw in records:
        rec = dict(raw)
        metrics = ZoneMetrics(
            land_surface_temp_c=float(rec["land_surface_temp_c"]),
            ndvi=float(rec["ndvi"]),
            ndbi=float(rec["ndbi"]),
            vegetation_pct=float(rec["vegetation_pct"]),
            built_up_pct=float(rec["built_up_pct"]),
        )
        score = compute_priority_score(metrics)
        rec["priority_level"] = priority_level_for_score(score)
        out.append(rec)
    return out


def prepare_ml_datasets(
    records: Sequence[Mapping[str, Any]],
    *,
    split_config: SplitConfig,
    fe_config: FeatureEngineeringConfig,
    real_training_only: bool = True,
    label_provenance: LabelProvenance | None = None,
) -> PreparedMLData:
    """Split records first, then fit preprocessing strictly on training data."""
    if real_training_only and split_config.allow_synthetic:
        # Enforce strict no-synthetic policy in real-training mode
        effective_split_cfg = SplitConfig(
            strategy=split_config.strategy,
            test_fraction=split_config.test_fraction,
            random_seed=split_config.random_seed,
            group_col=split_config.group_col,
            date_col=split_config.date_col,
            target_col=split_config.target_col,
            cutoff_date=split_config.cutoff_date,
            holdout_cities=split_config.holdout_cities,
            allow_synthetic=False,
        )
    else:
        effective_split_cfg = split_config

    if fe_config.task == "heat_classification":
        if label_provenance is None:
            raise DatasetSplitError(
                "Classification experiments must explicitly specify `label_provenance` "
                "('independent_observed' or 'rule_based_proxy')."
            )
        if label_provenance == "rule_based_proxy":
            working_records = attach_rule_based_proxy_labels(records)
            provenance_note = (
                "Labels are derived from weighted_rule_based scoring rules (proxy labels); "
                "classifier imitates the scoring rules rather than independently discovering heat risk."
            )
        else:
            working_records = [dict(r) for r in records]
            provenance_note = "Labels are independently observed heat-category labels."
        target_name = "priority_level"
    else:
        working_records = [dict(r) for r in records]
        provenance_note = "Continuous Land Surface Temperature (land_surface_temp_c) target."
        target_name = "land_surface_temp_c"

    split_res = split_dataset(working_records, effective_split_cfg)

    pipeline = UrbanHeatFeaturePipeline(fe_config)
    train_ds = pipeline.fit_transform(split_res.train_records, require_target=True)
    test_ds = pipeline.transform(split_res.test_records, require_target=True)

    is_synthetic_experiment = bool(
        split_res.train_summary.synthetic_count > 0
        or split_res.test_summary.synthetic_count > 0
    )

    return PreparedMLData(
        task=fe_config.task,
        target_name=target_name,
        label_provenance=label_provenance if fe_config.task == "heat_classification" else None,
        label_provenance_note=provenance_note,
        is_synthetic_experiment=is_synthetic_experiment,
        split_result=split_res,
        pipeline=pipeline,
        train=train_ds,
        test=test_ds,
    )
