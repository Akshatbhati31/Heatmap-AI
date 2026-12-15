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
