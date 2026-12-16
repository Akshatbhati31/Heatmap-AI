from __future__ import annotations

import pytest

from app.services.heat_risk import (
    DEFAULT_WEIGHTS,
    HeatRiskConfig,
    HeatRiskValidationError,
    assess_zone_heat_risk,
    compute_weight_sensitivity,
)


def _sample_zones() -> list[dict]:
    return [
        {
            "zone_id": "z_hot",
            "land_surface_temp_c": 44.0,
            "ndvi": 0.08,
            "ndbi": 0.42,
            "vegetation_pct": 10.0,
            "built_up_pct": 82.0,
        },
        {
            "zone_id": "z_mid",
            "land_surface_temp_c": 36.0,
            "ndvi": 0.25,
            "ndbi": 0.12,
            "vegetation_pct": 35.0,
            "built_up_pct": 48.0,
        },
        {
            "zone_id": "z_cool",
            "land_surface_temp_c": 29.0,
            "ndvi": 0.52,
            "ndbi": -0.08,
            "vegetation_pct": 62.0,
            "built_up_pct": 20.0,
        },
    ]


def test_distinct_outputs_and_proxy_label_without_population() -> None:
    res = assess_zone_heat_risk(_sample_zones()[0], scene_mean_lst_c=36.3)
    assert res["risk_model_label"] == "experimental_surface_heat_proxy"
    assert res["surface_heat_intensity"]["status"] == "available"
    assert res["surface_heat_intensity"]["intra_urban_anomaly_c"] == pytest.approx(7.7, abs=1e-3)
    assert res["urban_heat_vulnerability_proxy"]["status"] == "complete"
    assert 0.0 <= res["urban_heat_vulnerability_proxy"]["score"] <= 100.0
    assert res["population_exposure"]["status"] == "unavailable"
    assert res["population_exposure"]["exposure_index"] is None


def test_population_exposure_only_when_explicitly_provided() -> None:
    rec = dict(_sample_zones()[0], population_density_per_km2=18500.0, population_data_source="Census-Test")
    res = assess_zone_heat_risk(rec)
    assert res["population_exposure"]["status"] == "available"
    assert res["population_exposure"]["exposure_index"] > 0.0


def test_missing_data_handling_and_invalid_weights() -> None:
    broken = dict(_sample_zones()[0], ndbi=None)
    with pytest.raises(HeatRiskValidationError, match="missing or non-finite"):
        assess_zone_heat_risk(broken)

    flagged = assess_zone_heat_risk(broken, config=HeatRiskConfig(missing_policy="flag_incomplete"))
    assert flagged["urban_heat_vulnerability_proxy"]["status"] == "partial_missing"
    assert "ndbi" in flagged["urban_heat_vulnerability_proxy"]["missing_inputs"]

    bad_w = dict(DEFAULT_WEIGHTS, surface_heat_intensity=0.90)
    with pytest.raises(HeatRiskValidationError, match="sum to 1.0"):
        assess_zone_heat_risk(_sample_zones()[0], config=HeatRiskConfig(weights=bad_w))


def test_weight_sensitivity_and_ordering() -> None:
    zones = _sample_zones()
    scores = [assess_zone_heat_risk(z)["urban_heat_vulnerability_proxy"]["score"] for z in zones]
    assert scores[0] > scores[1] > scores[2]

    sens = compute_weight_sensitivity(zones, delta=0.10)
    assert sens
    assert all(v["spearman_rank_corr"] >= 0.99 for v in sens.values())


def test_uncertainty_propagation_stable_vs_threshold_sensitive() -> None:
    base = _sample_zones()[0]  # lst=44.0, high/critical zone
    res_no_unc = assess_zone_heat_risk(base, lst_source="model_estimated")
    proxy_no_unc = res_no_unc["urban_heat_vulnerability_proxy"]
    assert proxy_no_unc["uncertainty_propagated"] is False
    assert proxy_no_unc["score_lower_90"] is None
    assert proxy_no_unc["score_upper_90"] is None
    assert proxy_no_unc["classification_stability"] is None

    # Narrow interval inside critical (>=75) -> stable
    res_stable = assess_zone_heat_risk(
        base,
        lst_source="model_estimated",
        lst_uncertainty_90_interval_c=[43.0, 45.0],
    )
    p_stable = res_stable["urban_heat_vulnerability_proxy"]
    assert p_stable["score"] == proxy_no_unc["score"]
    assert p_stable["uncertainty_propagated"] is True
    assert p_stable["score_lower_90"] <= p_stable["score"] <= p_stable["score_upper_90"]
    assert p_stable["level_lower_90"] == p_stable["level_upper_90"] == "critical"
    assert p_stable["classification_stability"] == "stable"
    assert res_stable["population_exposure"]["status"] == "unavailable"

    # Wide interval on mid zone crossing 60.0 threshold -> threshold_sensitive
    mid = _sample_zones()[1]  # lst=36.0
    res_sens = assess_zone_heat_risk(
        mid,
        lst_source="model_estimated",
        lst_uncertainty_90_interval_c=[30.0, 44.0],
    )
    p_sens = res_sens["urban_heat_vulnerability_proxy"]
    assert p_sens["level_lower_90"] != p_sens["level_upper_90"]
    assert p_sens["classification_stability"] == "threshold_sensitive"


def test_uncertainty_clipping_and_partial_missing() -> None:
    # Clipping below 20°C and above 50°C must match exact boundary scores at 20°C and 50°C
    mid = _sample_zones()[1]
    res_clipped = assess_zone_heat_risk(
        mid,
        lst_source="model_estimated",
        lst_uncertainty_90_interval_c=[15.0, 56.0],
    )
    res_exact_bounds = assess_zone_heat_risk(
        mid,
        lst_source="model_estimated",
        lst_uncertainty_90_interval_c=[20.0, 50.0],
    )
    assert (
        res_clipped["urban_heat_vulnerability_proxy"]["score_lower_90"]
        == res_exact_bounds["urban_heat_vulnerability_proxy"]["score_lower_90"]
    )
    assert (
        res_clipped["urban_heat_vulnerability_proxy"]["score_upper_90"]
        == res_exact_bounds["urban_heat_vulnerability_proxy"]["score_upper_90"]
    )

    # Partial-missing (ndbi=None) reuses exact renormalized weights for bounds
    partial = dict(_sample_zones()[1], ndbi=None)
    res_partial = assess_zone_heat_risk(
        partial,
        lst_source="model_estimated",
        lst_uncertainty_90_interval_c=[31.0, 41.0],
        config=HeatRiskConfig(missing_policy="flag_incomplete"),
    )
    p_part = res_partial["urban_heat_vulnerability_proxy"]
    assert p_part["status"] == "partial_missing"
    assert p_part["uncertainty_propagated"] is True
    assert p_part["score_lower_90"] < p_part["score"] < p_part["score_upper_90"]


def test_uncertainty_validation_guards() -> None:
    zone = _sample_zones()[0]
    with pytest.raises(HeatRiskValidationError, match="observed_satellite"):
        assess_zone_heat_risk(
            zone,
            lst_source="observed_satellite",
            lst_uncertainty_90_interval_c=[40.0, 48.0],
        )
    with pytest.raises(HeatRiskValidationError, match="lower <= land_surface_temp_c <= upper"):
        assess_zone_heat_risk(
            zone,
            lst_source="model_estimated",
            lst_uncertainty_90_interval_c=[45.0, 48.0],
        )
    with pytest.raises(HeatRiskValidationError, match="finite"):
        assess_zone_heat_risk(
            zone,
            lst_source="model_estimated",
            lst_uncertainty_90_interval_c=[float("nan"), 48.0],
        )
