"""Phase 3.4 — Leakage-Safe Dataset Splitting for HEATMAP AI.

Provides deterministic, leakage-safe dataset splitting across:
  - `random_dev`: random split for development experiments only
  - `grouped_spatial`: group-preserving split by `spatial_group` / `city`
  - `leave_one_city_out`: generator of (train, test) folds per city
  - `temporal_holdout`: strict forward-in-time split by `acquisition_date`
  - `spatial_temporal_holdout`: combined unseen-city + future-date holdout

Never silently falls back to random splitting when group or date metadata is
missing or insufficient. Includes `split_and_preprocess()` to guarantee that
feature engineering (`UrbanHeatFeaturePipeline.fit`) is fit strictly on
training records before transforming validation/test records.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Mapping, Sequence

import numpy as np
import pandas as pd

from app.services.feature_engineering import (
    EngineeredDataset,
    FeatureEngineeringConfig,
    UrbanHeatFeaturePipeline,
)

SplitStrategy = Literal[
    "random_dev",
    "grouped_spatial",
    "spatial_block",
    "leave_one_city_out",
    "temporal_holdout",
    "spatial_temporal_holdout",
]


class DatasetSplitError(ValueError):
    """Raised when splitting cannot be performed safely without leakage."""


@dataclass(frozen=True)
class SplitConfig:
    """Configuration for reproducible, leakage-safe dataset splitting."""

    strategy: SplitStrategy = "grouped_spatial"
    test_fraction: float = 0.25
    random_seed: int = 42
    group_col: str = "city"
    date_col: str = "acquisition_date"
    target_col: str | None = None
    cutoff_date: str | None = None
    holdout_cities: tuple[str, ...] = ()
    allow_synthetic: bool = True


@dataclass(frozen=True)
class SplitStats:
    """Summary statistics for a single split partition."""

    name: str
    record_count: int
    geographic_groups: list[str]
    date_range: tuple[str | None, str | None]
    synthetic_count: int
    real_count: int
    target_distribution: dict[str, Any]


@dataclass(frozen=True)
class DatasetSplitResult:
    """Result of a single train/test split with audit summary."""

    strategy: SplitStrategy
    train_records: list[dict[str, Any]]
    test_records: list[dict[str, Any]]
    train_summary: SplitStats
    test_summary: SplitStats
    is_dev_only: bool = False


def _parse_iso_datetime(value: Any, index: int, date_col: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise DatasetSplitError(
            f"Record {index}: missing or empty '{date_col}' required for temporal splitting."
        )
    normalized = value.strip().replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise DatasetSplitError(
            f"Record {index}: invalid ISO timestamp '{value}' in '{date_col}'."
        ) from exc


def _extract_group(rec: Mapping[str, Any], index: int, group_col: str) -> str:
    val = rec.get(group_col)
    if not isinstance(val, str) or not val.strip():
        raise DatasetSplitError(
            f"Record {index}: missing or empty '{group_col}' required for spatial grouping; "
            "refusing to fall back to random splitting."
        )
    return val.strip()


def _check_synthetic_policy(records: Sequence[Mapping[str, Any]], allow_synthetic: bool) -> None:
    if not allow_synthetic:
        synthetic_ids = [
            rec.get("zone_id", rec.get("id", idx))
            for idx, rec in enumerate(records)
            if bool(rec.get("is_synthetic", False))
        ]
        if synthetic_ids:
            raise DatasetSplitError(
                f"Synthetic records are disallowed by config (found {len(synthetic_ids)} synthetic records)."
            )


def _summarize_split(
    name: str,
    records: Sequence[Mapping[str, Any]],
    group_col: str,
    date_col: str,
    target_col: str | None,
) -> SplitStats:
    groups = sorted(
        {
            str(r[group_col]).strip()
            for r in records
            if isinstance(r.get(group_col), str) and str(r[group_col]).strip()
        }
    )

    parsed_dates: list[tuple[datetime, str]] = []
    for r in records:
        raw_d = r.get(date_col)
        if isinstance(raw_d, str) and raw_d.strip():
            dt = _parse_iso_datetime(raw_d, 0, date_col)
            parsed_dates.append((dt, raw_d.strip()))

    if parsed_dates:
        parsed_dates.sort(key=lambda item: item[0])
        date_range = (parsed_dates[0][1], parsed_dates[-1][1])
    else:
        date_range = (None, None)

    synthetic_count = sum(1 for r in records if bool(r.get("is_synthetic", False)))
    real_count = len(records) - synthetic_count

    target_dist: dict[str, Any] = {}
    if target_col:
        vals = [r.get(target_col) for r in records if r.get(target_col) is not None]
        if vals:
            if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in vals):
                arr = np.array(vals, dtype=float)
                target_dist = {
                    "type": "continuous",
                    "count": int(len(arr)),
                    "mean": round(float(arr.mean()), 4),
                    "std": round(float(arr.std(ddof=1)) if len(arr) > 1 else 0.0, 4),
                    "min": round(float(arr.min()), 4),
                    "max": round(float(arr.max()), 4),
                }
            else:
                series = pd.Series([str(v) for v in vals])
                target_dist = {
                    "type": "categorical",
                    "counts": {str(k): int(v) for k, v in series.value_counts().items()},
                }

    return SplitStats(
        name=name,
        record_count=len(records),
        geographic_groups=groups,
        date_range=date_range,
        synthetic_count=synthetic_count,
        real_count=real_count,
        target_distribution=target_dist,
    )


def _validate_base_inputs(records: Sequence[Mapping[str, Any]], config: SplitConfig) -> list[dict[str, Any]]:
    if len(records) < 2:
        raise DatasetSplitError(
            f"At least 2 records are required to split a dataset, got {len(records)}."
        )
    if not (0.0 < config.test_fraction < 1.0):
        raise DatasetSplitError(
            f"test_fraction must be in (0, 1), got {config.test_fraction}."
        )
    _check_synthetic_policy(records, config.allow_synthetic)
    return [dict(r) for r in records]


def split_dataset(
    records: Sequence[Mapping[str, Any]],
    config: SplitConfig | None = None,
) -> DatasetSplitResult:
    """Split records using the configured leakage-safe strategy."""
    cfg = config or SplitConfig()
    rows = _validate_base_inputs(records, cfg)
    rng = np.random.default_rng(cfg.random_seed)

    if cfg.strategy == "random_dev":
        indices = np.arange(len(rows))
        rng.shuffle(indices)
        n_test = max(1, int(round(len(rows) * cfg.test_fraction)))
        if n_test >= len(rows):
            n_test = len(rows) - 1
        test_idx = set(indices[:n_test].tolist())
        train = [rows[i] for i in range(len(rows)) if i not in test_idx]
        test = [rows[i] for i in range(len(rows)) if i in test_idx]
        return DatasetSplitResult(
            strategy="random_dev",
            train_records=train,
            test_records=test,
            train_summary=_summarize_split("train", train, cfg.group_col, cfg.date_col, cfg.target_col),
            test_summary=_summarize_split("test", test, cfg.group_col, cfg.date_col, cfg.target_col),
            is_dev_only=True,
        )

    if cfg.strategy in {"grouped_spatial", "spatial_block"}:
        group_col = "spatial_block_id" if cfg.strategy == "spatial_block" and cfg.group_col == "city" else cfg.group_col
        groups = [_extract_group(r, idx, group_col) for idx, r in enumerate(rows)]
        unique_groups = sorted(set(groups))
        if len(unique_groups) < 2:
            raise DatasetSplitError(
                f"{cfg.strategy} requires at least 2 distinct '{group_col}' groups, "
                f"found {len(unique_groups)} ({unique_groups})."
            )
        shuffled = list(unique_groups)
        rng.shuffle(shuffled)
        n_test_groups = max(1, int(round(len(shuffled) * cfg.test_fraction)))
        if n_test_groups >= len(shuffled):
            n_test_groups = len(shuffled) - 1
        test_groups = set(shuffled[:n_test_groups])
        train = [r for r, g in zip(rows, groups) if g not in test_groups]
        test = [r for r, g in zip(rows, groups) if g in test_groups]
        train_zones = {r.get("zone_id") for r in train if r.get("zone_id")}
        test_zones = {r.get("zone_id") for r in test if r.get("zone_id")}
        overlap = train_zones & test_zones
        if overlap:
            raise DatasetSplitError(
                f"Spatial group split leaked zone_id(s) across train/test: {sorted(overlap)}"
            )
        return DatasetSplitResult(
            strategy=cfg.strategy,
            train_records=train,
            test_records=test,
            train_summary=_summarize_split("train", train, group_col, cfg.date_col, cfg.target_col),
            test_summary=_summarize_split("test", test, group_col, cfg.date_col, cfg.target_col),
            is_dev_only=False,
        )

    elif cfg.strategy == "leave_one_city_out":
        groups = [_extract_group(r, idx, cfg.group_col) for idx, r in enumerate(rows)]
        unique_groups = sorted(set(groups))
        if len(unique_groups) < 2:
            raise DatasetSplitError(
                f"leave_one_city_out requires at least 2 distinct '{cfg.group_col}' groups."
            )
        if cfg.holdout_cities:
            test_groups = set(cfg.holdout_cities)
            unknown = test_groups - set(unique_groups)
            if unknown:
                raise DatasetSplitError(f"Unknown holdout city/group(s): {sorted(unknown)}")
        else:
            test_groups = {unique_groups[0]}
        train = [r for r, g in zip(rows, groups) if g not in test_groups]
        test = [r for r, g in zip(rows, groups) if g in test_groups]

    elif cfg.strategy == "temporal_holdout":
        parsed = [_parse_iso_datetime(r.get(cfg.date_col), i, cfg.date_col) for i, r in enumerate(rows)]
        if cfg.cutoff_date:
            cutoff = _parse_iso_datetime(cfg.cutoff_date, 0, "cutoff_date")
        else:
            unique_dates = sorted(set(parsed))
            if len(unique_dates) < 2:
                raise DatasetSplitError(
                    "temporal_holdout requires at least 2 distinct timestamps."
                )
            cutoff_idx = max(1, int(round(len(unique_dates) * (1.0 - cfg.test_fraction))))
            if cutoff_idx >= len(unique_dates):
                cutoff_idx = len(unique_dates) - 1
            cutoff = unique_dates[cutoff_idx]

        train = [r for r, dt in zip(rows, parsed) if dt < cutoff]
        test = [r for r, dt in zip(rows, parsed) if dt >= cutoff]

    elif cfg.strategy == "spatial_temporal_holdout":
        groups = [_extract_group(r, idx, cfg.group_col) for idx, r in enumerate(rows)]
        parsed = [_parse_iso_datetime(r.get(cfg.date_col), i, cfg.date_col) for i, r in enumerate(rows)]
        unique_groups = sorted(set(groups))
        if len(unique_groups) < 2:
            raise DatasetSplitError(
                "spatial_temporal_holdout requires at least 2 distinct geographic groups."
            )
        if cfg.holdout_cities:
            test_groups = set(cfg.holdout_cities)
        else:
            shuffled = list(unique_groups)
            rng.shuffle(shuffled)
            n_test_g = max(1, int(round(len(shuffled) * cfg.test_fraction)))
            if n_test_g >= len(shuffled):
                n_test_g = len(shuffled) - 1
            test_groups = set(shuffled[:n_test_g])

        if cfg.cutoff_date:
            cutoff = _parse_iso_datetime(cfg.cutoff_date, 0, "cutoff_date")
        else:
            unique_dates = sorted(set(parsed))
            if len(unique_dates) < 2:
                raise DatasetSplitError(
                    "spatial_temporal_holdout requires at least 2 distinct timestamps."
                )
            cutoff_idx = max(1, int(round(len(unique_dates) * (1.0 - cfg.test_fraction))))
            if cutoff_idx >= len(unique_dates):
                cutoff_idx = len(unique_dates) - 1
            cutoff = unique_dates[cutoff_idx]

        train = [r for r, g, dt in zip(rows, groups, parsed) if g not in test_groups and dt < cutoff]
        test = [r for r, g, dt in zip(rows, groups, parsed) if g in test_groups and dt >= cutoff]

    else:
        raise DatasetSplitError(f"Unsupported split strategy: {cfg.strategy!r}")

    if not train or not test:
        raise DatasetSplitError(
            f"Strategy '{cfg.strategy}' produced an empty split (train={len(train)}, test={len(test)})."
        )

    return DatasetSplitResult(
        strategy=cfg.strategy,
        train_records=train,
        test_records=test,
        train_summary=_summarize_split("train", train, cfg.group_col, cfg.date_col, cfg.target_col),
        test_summary=_summarize_split("test", test, cfg.group_col, cfg.date_col, cfg.target_col),
        is_dev_only=False,
    )


def leave_one_city_out_folds(
    records: Sequence[Mapping[str, Any]],
    *,
    group_col: str = "city",
    date_col: str = "acquisition_date",
    target_col: str | None = None,
    allow_synthetic: bool = True,
) -> list[DatasetSplitResult]:
    """Generate one deterministic (train, test) fold per unique city/group."""
    _check_synthetic_policy(records, allow_synthetic)
    rows = [dict(r) for r in records]
    groups = [_extract_group(r, idx, group_col) for idx, r in enumerate(rows)]
    unique_groups = sorted(set(groups))
    if len(unique_groups) < 2:
        raise DatasetSplitError(
            f"leave_one_city_out_folds requires at least 2 distinct '{group_col}' values."
        )

    folds: list[DatasetSplitResult] = []
    for city in unique_groups:
        train = [r for r, g in zip(rows, groups) if g != city]
        test = [r for r, g in zip(rows, groups) if g == city]
        folds.append(
            DatasetSplitResult(
                strategy="leave_one_city_out",
                train_records=train,
                test_records=test,
                train_summary=_summarize_split("train", train, group_col, date_col, target_col),
                test_summary=_summarize_split(f"test_{city}", test, group_col, date_col, target_col),
                is_dev_only=False,
            )
        )
    return folds


def split_and_preprocess(
    records: Sequence[Mapping[str, Any]],
    split_config: SplitConfig,
    fe_config: FeatureEngineeringConfig,
    *,
    require_target: bool = False,
) -> tuple[DatasetSplitResult, EngineeredDataset, EngineeredDataset]:
    """Split first, then fit FeatureEngineering ONLY on train before transforming test."""
    split_res = split_dataset(records, split_config)
    pipeline = UrbanHeatFeaturePipeline(fe_config)
    train_ds = pipeline.fit_transform(split_res.train_records, require_target=require_target)
    test_ds = pipeline.transform(split_res.test_records, require_target=require_target)
    return split_res, train_ds, test_ds
