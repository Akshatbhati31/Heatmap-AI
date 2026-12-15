"""Phase 5 — Transparent Delhi Urban Heat-Risk Assessment (Experimental).

Kept strictly separate from production `app.services.scoring` (`weighted_rule_based`).

Distinguishes three separate concepts:
  A. `surface_heat_intensity`: based on observed or model-estimated LST (°C).
  B. `urban_heat_vulnerability_proxy`: transparent environmental composite index
     labeled `experimental_surface_heat_proxy` when independent population /
     socio-demographic vulnerability data is unavailable.
  C. `population_exposure`: computed ONLY when validated population distribution
     data is explicitly supplied; otherwise marked `unavailable` (`None`).

Never describes LST alone as human health risk or human heat exposure.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Literal, Mapping, Sequence

import numpy as np

DEFAULT_WEIGHTS: dict[str, float] = {
    "surface_heat_intensity": 0.40,
    "vegetation_deficit": 0.25,
    "built_up_intensity": 0.20,
    "ndbi_ndvi_contrast": 0.15,
}

NORMALIZATION_RANGES: dict[str, tuple[float, float]] = {
    "surface_heat_intensity": (20.0, 50.0),   # LST °C across Delhi seasons
    "vegetation_deficit": (0.0, 100.0),       # 100 - vegetation_pct (%)
    "built_up_intensity": (0.0, 100.0),       # built_up_pct (%)
    "ndbi_ndvi_contrast": (-0.60, 0.80),      # ndbi - ndvi (unitless)
}


class HeatRiskValidationError(ValueError):
    """Raised when heat-risk inputs fail physical bounds or missingness rules."""


def _is_finite(val: Any) -> bool:
    return (
        isinstance(val, (int, float))
        and not isinstance(val, bool)
        and math.isfinite(float(val))
    )


def _normalize(value: float, lo: float, hi: float) -> float:
    if hi <= lo:
        raise ValueError("Invalid normalization range.")
    return float(min(1.0, max(0.0, (value - lo) / (hi - lo))))


def _risk_band(score: float) -> Literal["critical", "high", "moderate", "low"]:
    if score >= 75.0:
        return "critical"
    if score >= 60.0:
        return "high"
    if score >= 40.0:
        return "moderate"
    return "low"


@dataclass(frozen=True)
class HeatRiskConfig:
    """Configuration for transparent surface heat-risk proxy computation."""

    weights: Mapping[str, float] | None = None
    missing_policy: Literal["raise", "flag_incomplete"] = "raise"


def assess_zone_heat_risk(
    record: Mapping[str, Any],
    *,
    scene_mean_lst_c: float | None = None,
    lst_source: Literal["observed_satellite", "model_estimated"] = "observed_satellite",
    config: HeatRiskConfig | None = None,
) -> dict[str, Any]:
    """Compute distinct Surface Heat Intensity, Vulnerability Proxy, and Exposure."""
    cfg = config or HeatRiskConfig()
    weights = dict(cfg.weights or DEFAULT_WEIGHTS)
    if not math.isclose(sum(weights.values()), 1.0, abs_tol=1e-6):
        raise HeatRiskValidationError(f"Weights must sum to 1.0, got {sum(weights.values()):.6f}")

    zone_id = str(record.get("zone_id", record.get("id", "unknown")))
    lst = record.get("land_surface_temp_c")
    ndvi = record.get("ndvi")
    ndbi = record.get("ndbi")
    veg = record.get("vegetation_pct")
    built = record.get("built_up_pct")

    raw_inputs = {
        "land_surface_temp_c": lst,
        "ndvi": ndvi,
        "ndbi": ndbi,
        "vegetation_pct": veg,
        "built_up_pct": built,
    }
    missing = [k for k, v in raw_inputs.items() if v is None or not _is_finite(v)]

    if missing and cfg.missing_policy == "raise":
        raise HeatRiskValidationError(
            f"Zone '{zone_id}': missing or non-finite required inputs {missing}."
        )

    # Validate bounds on present inputs
    if _is_finite(lst) and not (-30.0 <= float(lst) <= 80.0):
        raise HeatRiskValidationError(f"Zone '{zone_id}': LST {lst} out of [-30, 80]°C.")
    if _is_finite(ndvi) and not (-1.0 <= float(ndvi) <= 1.0):
        raise HeatRiskValidationError(f"Zone '{zone_id}': NDVI {ndvi} out of [-1, 1].")
    if _is_finite(ndbi) and not (-1.0 <= float(ndbi) <= 1.0):
        raise HeatRiskValidationError(f"Zone '{zone_id}': NDBI {ndbi} out of [-1, 1].")
    if _is_finite(veg) and not (0.0 <= float(veg) <= 100.0):
        raise HeatRiskValidationError(f"Zone '{zone_id}': vegetation_pct {veg} out of [0, 100].")
    if _is_finite(built) and not (0.0 <= float(built) <= 100.0):
        raise HeatRiskValidationError(f"Zone '{zone_id}': built_up_pct {built} out of [0, 100].")

    # A. Surface Heat Intensity
    if _is_finite(lst):
        lst_f = float(lst)
        shi_score = round(_normalize(lst_f, *NORMALIZATION_RANGES["surface_heat_intensity"]) * 100.0, 2)
        anomaly = round(lst_f - float(scene_mean_lst_c), 3) if _is_finite(scene_mean_lst_c) else None
        surface_heat_intensity = {
            "status": "available",
            "lst_c": round(lst_f, 3),
            "lst_source": lst_source,
            "intra_urban_anomaly_c": anomaly,
            "intensity_score": shi_score,
            "note": "Land-surface temperature is radiative skin temperature, not ambient air temperature or human health risk.",
        }
    else:
        surface_heat_intensity = {
            "status": "unavailable",
            "lst_c": None,
            "lst_source": lst_source,
            "intra_urban_anomaly_c": None,
            "intensity_score": None,
            "note": "LST missing.",
        }

    # B. Urban Heat Vulnerability Proxy (experimental_surface_heat_proxy)
    component_raw: dict[str, float | None] = {
        "surface_heat_intensity": float(lst) if _is_finite(lst) else None,
        "vegetation_deficit": (100.0 - float(veg)) if _is_finite(veg) else None,
        "built_up_intensity": float(built) if _is_finite(built) else None,
        "ndbi_ndvi_contrast": (float(ndbi) - float(ndvi)) if (_is_finite(ndbi) and _is_finite(ndvi)) else None,
    }
    avail_components = {k: v for k, v in component_raw.items() if v is not None}

    if len(avail_components) == len(weights):
        comp_scores = {
            k: _normalize(float(v), *NORMALIZATION_RANGES[k]) * 100.0
            for k, v in avail_components.items()
        }
        proxy_score = round(sum(weights[k] * comp_scores[k] for k in weights), 2)
        proxy_status = "complete"
        proxy_level: str | None = _risk_band(proxy_score)
    elif len(avail_components) >= 3:
        # Re-weight strictly over available components and flag as partial_missing
        avail_w = sum(weights[k] for k in avail_components)
        comp_scores = {
            k: _normalize(float(v), *NORMALIZATION_RANGES[k]) * 100.0
            for k, v in avail_components.items()
        }
        proxy_score = round(sum((weights[k] / avail_w) * comp_scores[k] for k in avail_components), 2)
        proxy_status = "partial_missing"
        proxy_level = _risk_band(proxy_score)
    else:
        comp_scores = {}
        proxy_score = None
        proxy_status = "incomplete"
        proxy_level = None

    # C. Population Exposure (only when reliable population data is explicitly provided)
    pop_density = record.get("population_density_per_km2")
    pop_source = record.get("population_data_source")
    if _is_finite(pop_density) and float(pop_density) >= 0.0 and isinstance(pop_source, str) and pop_source.strip():
        pop_val = float(pop_density)
        exp_index = round(
            (proxy_score / 100.0) * min(1.0, math.log1p(pop_val) / math.log1p(50000.0)) * 100.0,
            2,
        ) if proxy_score is not None else None
        population_exposure = {
            "status": "available",
            "population_density_per_km2": pop_val,
            "population_data_source": pop_source.strip(),
            "exposure_index": exp_index,
        }
        proxy_label = "surface_and_population_exposure_experimental"
    else:
        population_exposure = {
            "status": "unavailable",
            "population_density_per_km2": None,
            "population_data_source": None,
            "exposure_index": None,
            "note": "Independent population and socio-demographic vulnerability data are unavailable; human exposure is not estimated.",
        }
        proxy_label = "experimental_surface_heat_proxy"

    return {
        "zone_id": zone_id,
        "risk_model_label": proxy_label,
        "surface_heat_intensity": surface_heat_intensity,
        "urban_heat_vulnerability_proxy": {
            "status": proxy_status,
            "missing_inputs": missing,
            "score": proxy_score,
            "level": proxy_level,
            "component_scores": {k: round(v, 2) for k, v in comp_scores.items()},
            "weights": weights,
        },
        "population_exposure": population_exposure,
    }


def compute_weight_sensitivity(
    records: Sequence[Mapping[str, Any]],
    *,
    delta: float = 0.10,
) -> dict[str, Any]:
    """Perturb each weight by +/- delta (re-normalized) and measure score & rank shift."""
    base_scores = np.array(
        [assess_zone_heat_risk(r)["urban_heat_vulnerability_proxy"]["score"] for r in records],
        dtype=float,
    )
    base_ranks = np.argsort(np.argsort(-base_scores))
    results: dict[str, Any] = {}

    for key in DEFAULT_WEIGHTS:
        for sign_name, sign in [("plus", 1.0), ("minus", -1.0)]:
            w = dict(DEFAULT_WEIGHTS)
            w[key] = max(0.05, w[key] + sign * delta)
            total = sum(w.values())
            w = {k: v / total for k, v in w.items()}
            cfg = HeatRiskConfig(weights=w)
            pert_scores = np.array(
                [assess_zone_heat_risk(r, config=cfg)["urban_heat_vulnerability_proxy"]["score"] for r in records],
                dtype=float,
            )
            pert_ranks = np.argsort(np.argsort(-pert_scores))
            rho = float(np.corrcoef(base_ranks, pert_ranks)[0, 1]) if np.std(base_ranks) > 0 else 1.0
            results[f"{key}_{sign_name}_{delta:.2f}"] = {
                "mean_abs_score_delta": round(float(np.mean(np.abs(pert_scores - base_scores))), 4),
                "max_abs_score_delta": round(float(np.max(np.abs(pert_scores - base_scores))), 4),
                "spearman_rank_corr": round(rho, 6),
            }
    return results
