from app.schemas.analysis import ZoneMetrics
from app.services.scoring import (
    compute_priority_score,
    generate_recommendations,
    identify_drivers,
    priority_level_for_score,
)


def hot_metrics() -> ZoneMetrics:
    return ZoneMetrics(
        land_surface_temp_c=42.3,
        ndvi=0.08,
        ndbi=0.58,
        vegetation_pct=8.0,
        built_up_pct=86.0,
    )


def cool_metrics() -> ZoneMetrics:
    return ZoneMetrics(
        land_surface_temp_c=34.2,
        ndvi=0.52,
        ndbi=0.02,
        vegetation_pct=58.0,
        built_up_pct=22.0,
    )


def test_hot_zone_scores_critical() -> None:
    score = compute_priority_score(hot_metrics())
    assert 0 <= score <= 100
    assert score >= 75
    assert priority_level_for_score(score) == "critical"


def test_cool_zone_scores_lower() -> None:
    hot = compute_priority_score(hot_metrics())
    cool = compute_priority_score(cool_metrics())
    assert cool < hot
    assert priority_level_for_score(cool) in {"low", "moderate"}


def test_drivers_are_grounded_and_ordered() -> None:
    drivers = identify_drivers(hot_metrics())
    assert drivers
    keys = {driver.key for driver in drivers}
    assert "low_ndvi" in keys
    assert "low_vegetation_cover" in keys
    assert "high_built_up_cover" in keys
    assert drivers[0].severity == "high"
    assert all(driver.evidence for driver in drivers)


def test_recommendations_are_ranked_and_data_dependent() -> None:
    hot = generate_recommendations(hot_metrics())
    cool = generate_recommendations(cool_metrics())

    assert hot
    assert [item.rank for item in hot] == list(range(1, len(hot) + 1))
    assert any(item.id in {"tree_plantation", "green_roofs", "cool_roofs"} for item in hot)
    assert any(item.priority == "high" for item in hot)
    assert cool and cool[0].id == "preserve_canopy"
    assert cool[0].priority == "low"
    assert all(item.implementation_complexity is None for item in hot + cool)
    assert all(item.complexity_note for item in hot + cool)


def test_scores_are_bounded() -> None:
    extreme = ZoneMetrics(
        land_surface_temp_c=80,
        ndvi=-1,
        ndbi=1,
        vegetation_pct=0,
        built_up_pct=100,
    )
    assert compute_priority_score(extreme) == 100
