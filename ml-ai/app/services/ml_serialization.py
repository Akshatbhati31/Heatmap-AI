"""Model serialization module for HEATMAP AI baseline ML artifacts."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import sklearn

from app.services.feature_engineering import UrbanHeatFeaturePipeline


def save_model_artifact(
    output_dir: str | Path,
    model_name: str,
    *,
    model: Any,
    pipeline: UrbanHeatFeaturePipeline,
    metadata: dict[str, Any],
) -> tuple[Path, Path]:
    """Persist trained model + fitted pipeline (.joblib) and audit metadata (.meta.json)."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    artifact_path = out_dir / f"{model_name}.joblib"
    meta_path = out_dir / f"{model_name}.meta.json"

    enriched_meta = {
        **metadata,
        "model_name": model_name,
        "sklearn_version": sklearn.__version__,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    joblib.dump({"model": model, "pipeline": pipeline, "metadata": enriched_meta}, artifact_path)
    meta_path.write_text(json.dumps(enriched_meta, indent=2), encoding="utf-8")
    return artifact_path, meta_path


def load_model_artifact(artifact_path: str | Path) -> dict[str, Any]:
    """Load a serialized model + pipeline + metadata bundle."""
    path = Path(artifact_path)
    if not path.exists():
        raise FileNotFoundError(f"Model artifact not found: {path}")
    bundle = joblib.load(path)
    if not isinstance(bundle, dict) or "model" not in bundle or "pipeline" not in bundle:
        raise ValueError(f"Invalid model artifact structure in {path}")
    return bundle


def build_experiment_metadata(
    *,
    task: str,
    target_name: str,
    label_provenance: str | None,
    label_provenance_note: str,
    feature_names: list[str],
    split_strategy: str,
    random_seed: int,
    is_synthetic_experiment: bool,
    train_summary: Any,
    test_summary: Any,
    metrics: dict[str, Any],
    baseline_comparison: dict[str, float],
    hyperparameters: dict[str, Any],
) -> dict[str, Any]:
    """Build reproducible audit metadata for a trained model artifact."""
    return {
        "task": task,
        "target_name": target_name,
        "label_provenance": label_provenance,
        "label_provenance_note": label_provenance_note,
        "feature_names": list(feature_names),
        "split_strategy": split_strategy,
        "random_seed": random_seed,
        "is_synthetic_experiment": is_synthetic_experiment,
        "provenance": {
            "train": asdict(train_summary),
            "test": asdict(test_summary),
        },
        "metrics": metrics,
        "baseline_comparison": baseline_comparison,
        "hyperparameters": hyperparameters,
    }
