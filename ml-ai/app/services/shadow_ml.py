"""Startup lifecycle & inference service for the isolated experimental Shadow ML API.

Never modifies or replaces production `weighted_rule_based` scoring.
When `SHADOW_ML_ENABLED=false` (the default), no model artifact is loaded.
"""

from __future__ import annotations

import json
import logging
import math
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from app.core.config import Settings
from app.schemas.shadow import (
    ShadowHealthResponse,
    ShadowLSTEstimateRequest,
    ShadowLSTEstimateResponse,
    ShadowLSTZoneResult,
)
from app.services.feature_engineering import (
    FeatureEngineeringConfig,
    UrbanHeatFeaturePipeline,
)
from app.services.meteorological_features import MET_FEATURE_NAMES

logger = logging.getLogger(__name__)

ML_AI_ROOT = Path(__file__).resolve().parents[2]


@dataclass
class ShadowModelState:
    enabled: bool = False
    lst_model_loaded: bool = False
    model_version: str | None = None
    model_identifier: str | None = None
    model_type: str | None = None
    selected_model_path: str | None = None
    pipeline: Any = None
    feature_names: list[str] | None = None
    q90_global_c: float | None = None
    expected_token: str | None = None
    unavailable_reason: str | None = "Shadow ML is disabled."


def _safe_model_label(resolved: Path) -> str:
    """Return a relative path inside ML_AI_ROOT or filename only, never full host paths."""
    try:
        return resolved.resolve().relative_to(ML_AI_ROOT.resolve()).as_posix()
    except ValueError:
        return resolved.name


def _infer_model_type(pipeline: Any, meta: dict[str, Any] | None) -> str:
    if meta and isinstance(meta.get("model_type"), str) and meta["model_type"].strip():
        return meta["model_type"].strip()
    named_steps = getattr(pipeline, "named_steps", None)
    if isinstance(named_steps, dict) and "est" in named_steps:
        return type(named_steps["est"]).__name__
    return type(pipeline).__name__


def get_process_rss_mb(proc_status_path: Path = Path("/proc/self/status")) -> float | None:
    """Return current process RSS in MB, preferring Linux /proc/self/status (VmRSS)."""
    try:
        if proc_status_path.exists():
            for line in proc_status_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("VmRSS:"):
                    parts = line.split()
                    if len(parts) >= 2:
                        return round(int(parts[1]) / 1024.0, 2)
    except OSError:
        pass
    except ValueError:
        pass

    try:
        import psutil  # type: ignore[import-not-found]

        rss_bytes = psutil.Process(os.getpid()).memory_info().rss
        return round(rss_bytes / (1024.0 * 1024.0), 2)
    except Exception:  # noqa: BLE001 - diagnostic helper must never fail service
        return None


def log_memory_diagnostic(
    stage: str,
    *,
    model_identifier: str | None = None,
    rss_mb: float | None = None,
) -> float | None:
    """Log safe process RSS memory diagnostic without exposing secrets or env vars."""
    rss = get_process_rss_mb() if rss_mb is None else rss_mb
    rss_label = f"{rss:.2f}" if rss is not None else "unavailable"
    logger.info(
        "[MEMORY_DIAGNOSTIC] stage=%s rss_mb=%s model=%s",
        stage,
        rss_label,
        model_identifier or "none",
    )
    return rss


class ShadowMLService:
    """Manages startup loading and isolated inference for experimental shadow models."""

    def __init__(self) -> None:
        self.state = ShadowModelState()
        self._first_inference_logged = False

    def initialize(self, settings: Settings) -> None:
        """Load experimental artifact once at startup if SHADOW_ML_ENABLED=true."""
        self._first_inference_logged = False
        log_memory_diagnostic("before_shadow_init")
        token = (settings.shadow_api_token or "").strip() or None
        if not settings.shadow_ml_enabled:
            self.state = ShadowModelState(
                enabled=False,
                lst_model_loaded=False,
                expected_token=token,
                unavailable_reason="Shadow ML is disabled (SHADOW_ML_ENABLED=false).",
            )
            log_memory_diagnostic("after_shadow_init")
            return

        raw_path = Path(settings.shadow_model_path)
        resolved = raw_path if raw_path.is_absolute() else (ML_AI_ROOT / raw_path)
        safe_path = _safe_model_label(resolved)

        try:
            if not resolved.exists():
                raise FileNotFoundError("Artifact file missing.")
            bundle = joblib.load(resolved)
            if (
                not isinstance(bundle, dict)
                or "pipeline" not in bundle
                or not hasattr(bundle["pipeline"], "predict")
                or "feature_names" not in bundle
                or not isinstance(bundle["feature_names"], list)
                or not bundle["feature_names"]
                or not all(isinstance(f, str) and f for f in bundle["feature_names"])
                or not bundle.get("model_version")
            ):
                raise ValueError("Incompatible artifact bundle structure.")

            meta_path = resolved.with_suffix(".meta.json")
            meta: dict[str, Any] | None = None
            if meta_path.exists():
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                if not isinstance(meta, dict):
                    raise ValueError("Invalid metadata JSON structure.")
                if meta.get("model_version") != bundle["model_version"]:
                    raise ValueError("Metadata model_version mismatch.")
                if meta.get("feature_names") != bundle["feature_names"]:
                    raise ValueError("Metadata feature_names mismatch.")

            cal = bundle.get("conformal_calibration") or {}
            q90 = cal.get("q90_global_c")
            q90_val = float(q90) if isinstance(q90, (int, float)) and math.isfinite(float(q90)) else None

            model_identifier = (
                (meta.get("model_identifier") if meta else None)
                or bundle.get("model_identifier")
                or resolved.stem
            )
            model_type = _infer_model_type(bundle["pipeline"], meta)

            self.state = ShadowModelState(
                enabled=True,
                lst_model_loaded=True,
                model_version=str(bundle["model_version"]),
                model_identifier=str(model_identifier),
                model_type=model_type,
                selected_model_path=safe_path,
                pipeline=bundle["pipeline"],
                feature_names=list(bundle["feature_names"]),
                q90_global_c=q90_val,
                expected_token=token,
                unavailable_reason=None,
            )
            logger.info(
                "Shadow experimental LST model loaded: id=%s version=%s type=%s",
                self.state.model_identifier,
                self.state.model_version,
                self.state.model_type,
            )
        except Exception as exc:  # noqa: BLE001 - never block production API startup or fall back silently
            logger.warning("Shadow experimental LST model failed to load: %s", type(exc).__name__)
            self.state = ShadowModelState(
                enabled=True,
                lst_model_loaded=False,
                model_version=None,
                model_identifier=None,
                model_type=None,
                selected_model_path=safe_path,
                pipeline=None,
                feature_names=None,
                q90_global_c=None,
                expected_token=token,
                unavailable_reason="Experimental LST model artifact is unavailable or invalid.",
            )
        log_memory_diagnostic("after_shadow_init", model_identifier=self.state.model_identifier)

    def health(self) -> ShadowHealthResponse:
        return ShadowHealthResponse(
            enabled=self.state.enabled,
            lst_model_loaded=self.state.lst_model_loaded,
            model_version=self.state.model_version,
            model_identifier=self.state.model_identifier,
            model_type=self.state.model_type,
            selected_model_path=self.state.selected_model_path,
            experimental=True,
            heat_risk_available=self.state.enabled,
            reason=self.state.unavailable_reason,
        )

    def estimate_lst(self, payload: ShadowLSTEstimateRequest) -> ShadowLSTEstimateResponse:
        t0 = time.perf_counter()
        surface_records = [
            {
                "zone_id": z.zone_id,
                "name": z.zone_id,
                "acquisition_date": z.acquisition_date,
                "ndvi": z.ndvi,
                "ndbi": z.ndbi,
                "vegetation_pct": z.vegetation_pct,
                "built_up_pct": z.built_up_pct,
            }
            for z in payload.zones
        ]

        fe = UrbanHeatFeaturePipeline(
            FeatureEngineeringConfig(
                task="lst_regression",
                scale_features=False,
                include_temporal=True,
            )
        )
        ds = fe.fit_transform(surface_records, require_target=False)

        met_rows = [
            {col: getattr(z.meteorology, col) for col in MET_FEATURE_NAMES}
            for z in payload.zones
        ]
        X_full = pd.concat([ds.X.reset_index(drop=True), pd.DataFrame(met_rows)], axis=1)

        expected_cols = self.state.feature_names or []
        missing_cols = [c for c in expected_cols if c not in X_full.columns]
        if missing_cols:
            raise ValueError(f"Missing expected model features: {missing_cols}")

        X_ordered = X_full[expected_cols]
        preds = np.asarray(self.state.pipeline.predict(X_ordered), dtype=float)
        if not np.all(np.isfinite(preds)):
            raise ValueError("Model produced non-finite predictions.")

        q90 = self.state.q90_global_c
        results: list[ShadowLSTZoneResult] = []
        for z, p_val in zip(payload.zones, preds):
            est = round(float(p_val), 3)
            interval = (
                [round(est - q90, 3), round(est + q90, 3)]
                if q90 is not None
                else None
            )
            results.append(
                ShadowLSTZoneResult(
                    zone_id=z.zone_id,
                    estimated_lst_c=est,
                    unit="°C",
                    is_observed_satellite=False,
                    uncertainty_90_interval_c=interval,
                    uncertainty_method="global_split_conformal" if interval is not None else None,
                )
            )

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        if not self._first_inference_logged:
            self._first_inference_logged = True
            log_memory_diagnostic(
                "after_first_inference",
                model_identifier=self.state.model_identifier,
            )
        logger.info(
            "shadow_lst_estimate status=ok model=%s zones=%d latency_ms=%.2f",
            self.state.model_version,
            len(results),
            latency_ms,
        )

        model_label = self.state.model_identifier or self.state.model_version or "unknown"
        return ShadowLSTEstimateResponse(
            is_experimental=True,
            eligible_for_production=False,
            model_version=self.state.model_version or "unknown",
            model_identifier=self.state.model_identifier,
            model_type=self.state.model_type,
            city=payload.city,
            results=results,
            limitations=[
                f"Experimental Delhi NCT 1 km {model_label} estimate; not observed satellite LST.",
                "Land-surface temperature is not ambient air temperature or human heat exposure.",
                "Requires verified historical/overpass-aligned ERA5 inputs; not an operational forecast.",
            ],
        )
