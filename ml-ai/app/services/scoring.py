"""Transparent, rule-based heat priority scoring and intervention ranking.

This is intentionally not a trained machine-learning model. The weights,
normalisation ranges and thresholds are explicit and returned in the API response
as `scoring_config` so the result is reproducible and auditable.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.schemas.analysis import Driver, Recommendation, ZoneMetrics

SCORING_VERSION = "1.0.0"

WEIGHTS: dict[str, float] = {
    "land_surface_temp_c": 0.35,
    "ndvi": 0.20,
    "ndbi": 0.15,
    "vegetation_pct": 0.15,
    "built_up_pct": 0.15,
}

NORMALIZATION: dict[str, dict[str, float | str]] = {
    "land_surface_temp_c": {
        "min": 28.0,
        "max": 45.0,
        "direction": "higher_is_hotter",
    },
    "ndvi": {
        "min": 0.0,
        "max": 0.60,
        "direction": "lower_is_hotter",
    },
    "ndbi": {
        "min": -0.20,
        "max": 0.60,
        "direction": "higher_is_hotter",
    },
    "vegetation_pct": {
        "min": 0.0,
        "max": 100.0,
        "direction": "lower_is_hotter",
    },
    "built_up_pct": {
        "min": 0.0,
        "max": 100.0,
        "direction": "higher_is_hotter",
    },
}

PRIORITY_THRESHOLDS = {
    "critical": 75,
    "high": 60,
    "moderate": 40,
    "low": 0,
}

SCORING_CONFIG = {
    "method": "weighted_rule_based",
    "version": SCORING_VERSION,
    "description": (
        "Rule-based baseline. Each metric is normalised to 0-1, weighted, and "
        "summed to produce a 0-100 priority score. No trained ML model is used."
    ),
    "weights": WEIGHTS,
    "normalization": NORMALIZATION,
    "priority_levels": [
        {"level": "critical", "min_score": 75},
        {"level": "high", "min_score": 60},
        {"level": "moderate", "min_score": 40},
        {"level": "low", "min_score": 0},
    ],
    "notes": [
        "Priority is a relative screening aid, not a measurement of human heat exposure.",
        "Land-surface temperature is not air temperature.",
        "Recommendations are candidate actions; land availability and costs are not assessed.",
    ],
}

SEVERITY_ORDER = {"high": 0, "moderate": 1, "low": 2}


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def _norm(value: float, low: float, high: float) -> float:
    if high <= low:
        raise ValueError("Normalisation maximum must be greater than minimum")
    return _clamp((value - low) / (high - low))


def _fmt(value: float, decimals: int = 1) -> str:
    return f"{value:.{decimals}f}"


def compute_priority_score(metrics: ZoneMetrics) -> int:
    """Return a reproducible 0-100 heat priority score."""

    lst = _norm(metrics.land_surface_temp_c, 28.0, 45.0)
    ndvi_deficit = 1 - _clamp(metrics.ndvi / 0.60)
    ndbi = _norm(metrics.ndbi, -0.20, 0.60)
    vegetation_deficit = 1 - _clamp(metrics.vegetation_pct / 100.0)
    built_up = _clamp(metrics.built_up_pct / 100.0)

    raw = (
        lst * WEIGHTS["land_surface_temp_c"]
        + ndvi_deficit * WEIGHTS["ndvi"]
        + ndbi * WEIGHTS["ndbi"]
        + vegetation_deficit * WEIGHTS["vegetation_pct"]
        + built_up * WEIGHTS["built_up_pct"]
    )
    return int(round(_clamp(raw) * 100))


def priority_level_for_score(score: int) -> str:
    if score >= PRIORITY_THRESHOLDS["critical"]:
        return "critical"
    if score >= PRIORITY_THRESHOLDS["high"]:
        return "high"
    if score >= PRIORITY_THRESHOLDS["moderate"]:
        return "moderate"
    return "low"


def identify_drivers(metrics: ZoneMetrics) -> list[Driver]:
    """Identify transparent, threshold-based heat contributors."""

    drivers: list[Driver] = []
    lst = metrics.land_surface_temp_c
    ndvi = metrics.ndvi
    ndbi = metrics.ndbi
    veg = metrics.vegetation_pct
    built = metrics.built_up_pct

    if lst >= 40:
        drivers.append(
            Driver(
                key="very_high_surface_heat",
                label="Very high land-surface temperature",
                severity="high",
                detail=(
                    f"Land-surface temperature is {_fmt(lst)}°C in this snapshot, "
                    "above the 40°C high-heat screening threshold."
                ),
                evidence=[f"LST {_fmt(lst)}°C ≥ 40°C"],
            )
        )
    elif lst >= 37:
        drivers.append(
            Driver(
                key="elevated_surface_heat",
                label="Elevated land-surface temperature",
                severity="moderate",
                detail=(
                    f"Land-surface temperature is {_fmt(lst)}°C, above the 37°C "
                    "screening threshold."
                ),
                evidence=[f"LST {_fmt(lst)}°C ≥ 37°C"],
            )
        )

    if ndvi < 0.1:
        severity = "high"
        label = "Very sparse vegetation signal"
    elif ndvi < 0.2:
        severity = "high"
        label = "Sparse vegetation signal"
    elif ndvi < 0.3:
        severity = "moderate"
        label = "Below-typical vegetation signal"
    else:
        severity = ""
        label = ""

    if severity:
        drivers.append(
            Driver(
                key="low_ndvi",
                label=label,
                severity=severity,  # type: ignore[arg-type]
                detail=(
                    f"NDVI is {ndvi:.2f}; values below 0.20 indicate limited green "
                    "cover and therefore less evapotranspirative cooling."
                ),
                evidence=[f"NDVI {ndvi:.2f} < 0.30"],
            )
        )

    if veg < 20:
        drivers.append(
            Driver(
                key="low_vegetation_cover",
                label="Low vegetation coverage",
                severity="high",
                detail=(
                    f"Vegetation covers an estimated {_fmt(veg)}% of the zone, "
                    "leaving most surfaces without canopy shade."
                ),
                evidence=[f"Vegetation {_fmt(veg)}% < 20%"],
            )
        )
    elif veg < 35:
        drivers.append(
            Driver(
                key="limited_vegetation_cover",
                label="Limited vegetation coverage",
                severity="moderate",
                detail=(
                    f"Vegetation covers an estimated {_fmt(veg)}% of the zone, "
                    "below the 35% screening threshold."
                ),
                evidence=[f"Vegetation {_fmt(veg)}% < 35%"],
            )
        )

    if ndbi >= 0.4:
        drivers.append(
            Driver(
                key="high_ndbi",
                label="Strong built-up surface signal",
                severity="high",
                detail=(
                    f"NDBI is {ndbi:.2f}, consistent with a high share of "
                    "impervious, heat-retaining surfaces."
                ),
                evidence=[f"NDBI {ndbi:.2f} ≥ 0.40"],
            )
        )
    elif ndbi >= 0.2:
        drivers.append(
            Driver(
                key="elevated_ndbi",
                label="Elevated built-up surface signal",
                severity="moderate",
                detail=(
                    f"NDBI is {ndbi:.2f}, indicating a meaningful built-up component."
                ),
                evidence=[f"NDBI {ndbi:.2f} ≥ 0.20"],
            )
        )

    if built >= 70:
        drivers.append(
            Driver(
                key="high_built_up_cover",
                label="High built-up coverage",
                severity="high",
                detail=(
                    f"Built-up surfaces cover an estimated {_fmt(built)}% of the zone, "
                    "which can store and re-radiate daytime heat."
                ),
                evidence=[f"Built-up {_fmt(built)}% ≥ 70%"],
            )
        )
    elif built >= 50:
        drivers.append(
            Driver(
                key="moderate_built_up_cover",
                label="Moderate built-up coverage",
                severity="moderate",
                detail=(
                    f"Built-up surfaces cover an estimated {_fmt(built)}% of the zone."
                ),
                evidence=[f"Built-up {_fmt(built)}% ≥ 50%"],
            )
        )

    if veg < 25 and built > 55:
        drivers.append(
            Driver(
                key="limited_cooling_capacity",
                label="Limited cooling capacity",
                severity="high",
                detail=(
                    "Low vegetation and high built-up cover coincide, leaving few "
                    "natural cooling surfaces."
                ),
                evidence=[
                    f"Vegetation {_fmt(veg)}% < 25%",
                    f"Built-up {_fmt(built)}% > 55%",
                ],
            )
        )

    if veg >= 40 and not drivers:
        drivers.append(
            Driver(
                key="vegetation_buffering",
                label="Vegetation buffering (protective factor)",
                severity="low",
                detail=(
                    f"Vegetation covers {_fmt(veg)}% of the zone, which may be "
                    "moderating surface heat relative to less vegetated zones."
                ),
                evidence=[f"Vegetation {_fmt(veg)}% ≥ 40%"],
            )
        )

    if not drivers:
        drivers.append(
            Driver(
                key="relatively_lower_heat_signal",
                label="Relatively lower heat signal",
                severity="low",
                detail=(
                    f"No configured high-heat threshold was crossed in this snapshot "
                    f"(LST {_fmt(lst)}°C, NDVI {ndvi:.2f}, built-up {_fmt(built)}%)."
                ),
                evidence=["All configured driver thresholds below high/moderate levels"],
            )
        )

    drivers.sort(key=lambda item: SEVERITY_ORDER[item.severity])
    return drivers[:5]


@dataclass
class _Candidate:
    id: str
    action: str
    score: float
    reason: str
    evidence: list[str]
    complexity_note: str


def _candidates(metrics: ZoneMetrics) -> list[_Candidate]:
    lst = metrics.land_surface_temp_c
    ndvi = metrics.ndvi
    ndbi = metrics.ndbi
    veg = metrics.vegetation_pct
    built = metrics.built_up_pct
    candidates: list[_Candidate] = []

    survey_note = (
        "Not estimated. Requires a site survey, land/structural assessment and "
        "local planning review."
    )

    if ndvi < 0.30 or veg < 35:
        score = (
            55
            + max(0.0, 30 - veg) * 1.2
            + max(0.0, 0.30 - ndvi) * 50
            + max(0.0, lst - 34) * 2.0
        )
        candidates.append(
            _Candidate(
                id="tree_plantation",
                action="Increase tree cover and shaded canopy",
                score=score,
                reason=(
                    f"Vegetation covers only {_fmt(veg)}% of the zone and NDVI is "
                    f"{ndvi:.2f}. Adding appropriately sited canopy can increase shade "
                    "and evapotranspiration where planting space and water are available."
                ),
                evidence=[
                    f"NDVI {ndvi:.2f}",
                    f"Vegetation coverage {_fmt(veg)}%",
                    f"LST {_fmt(lst)}°C",
                ],
                complexity_note=survey_note,
            )
        )

    if built < 85 and veg < 35:
        score = (
            50
            + max(0.0, 30 - veg) * 0.8
            + max(0.0, lst - 34) * 1.6
            + (8 if built < 60 else 0)
        )
        candidates.append(
            _Candidate(
                id="urban_parks",
                action="Create or expand small urban parks",
                score=score,
                reason=(
                    f"Vegetation is limited ({_fmt(veg)}%) while built-up cover is "
                    f"{_fmt(built)}%. A park could add a cool refuge, but land "
                    "availability has not been assessed."
                ),
                evidence=[
                    f"Vegetation coverage {_fmt(veg)}%",
                    f"Built-up coverage {_fmt(built)}%",
                    f"LST {_fmt(lst)}°C",
                ],
                complexity_note=survey_note,
            )
        )

    if built >= 45 and ndbi >= 0.10:
        score = 40 + built * 0.4 + max(0.0, ndbi) * 25 + max(0.0, lst - 34) * 1.2
        candidates.append(
            _Candidate(
                id="green_roofs",
                action="Pilot green roofs on suitable buildings",
                score=score,
                reason=(
                    f"Built-up surfaces cover {_fmt(built)}% of the zone and NDBI is "
                    f"{ndbi:.2f}. Green roofs can add insulated, vegetated surface area "
                    "without consuming ground-level land."
                ),
                evidence=[
                    f"Built-up coverage {_fmt(built)}%",
                    f"NDBI {ndbi:.2f}",
                    f"LST {_fmt(lst)}°C",
                ],
                complexity_note=(
                    "Not estimated. Requires roof-condition and structural suitability "
                    "surveys before any pilot."
                ),
            )
        )

    if built >= 45 and lst >= 35:
        score = 45 + max(0.0, lst - 35) * 2.2 + built * 0.25
        candidates.append(
            _Candidate(
                id="cool_roofs",
                action="Pilot reflective cool roofs",
                score=score,
                reason=(
                    f"The zone is {_fmt(built)}% built-up with a land-surface "
                    f"temperature of {_fmt(lst)}°C. Reflective roof surfaces are a "
                    "candidate where roof inventories and building codes allow."
                ),
                evidence=[
                    f"LST {_fmt(lst)}°C",
                    f"Built-up coverage {_fmt(built)}%",
                ],
                complexity_note=survey_note,
            )
        )

    if built >= 50 and lst >= 36:
        score = 40 + built * 0.3 + max(0.0, lst - 36) * 2.0
        candidates.append(
            _Candidate(
                id="reflective_roads",
                action="Use reflective or high-albedo road surfaces",
                score=score,
                reason=(
                    f"Built-up cover is {_fmt(built)}% and LST is {_fmt(lst)}°C. "
                    "High-albedo paving is a candidate for selected roads, subject to "
                    "glare, durability and maintenance testing."
                ),
                evidence=[
                    f"Built-up coverage {_fmt(built)}%",
                    f"LST {_fmt(lst)}°C",
                ],
                complexity_note=survey_note,
            )
        )

    if built >= 55 and lst >= 36:
        score = (
            42
            + built * 0.28
            + max(0.0, lst - 36) * 1.8
            + (8 if veg < 20 else 0)
        )
        candidates.append(
            _Candidate(
                id="shaded_corridors",
                action="Create shaded pedestrian corridors",
                score=score,
                reason=(
                    f"Dense built-up cover ({_fmt(built)}%) and elevated LST "
                    f"({_fmt(lst)}°C) make shaded walking routes a candidate, "
                    "especially near destinations used by vulnerable groups."
                ),
                evidence=[
                    f"Built-up coverage {_fmt(built)}%",
                    f"LST {_fmt(lst)}°C",
                    f"Vegetation coverage {_fmt(veg)}%",
                ],
                complexity_note=survey_note,
            )
        )

    if built >= 50:
        score = 35 + built * 0.3 + max(0.0, ndbi) * 15 + max(0.0, lst - 36) * 1.0
        candidates.append(
            _Candidate(
                id="permeable_surfaces",
                action="Replace selected paving with permeable surfaces",
                score=score,
                reason=(
                    f"Built-up cover is {_fmt(built)}% and NDBI is {ndbi:.2f}. "
                    "Permeable surfaces offer a modest heat and stormwater co-benefit; "
                    "a quantified cooling effect is not assumed."
                ),
                evidence=[
                    f"Built-up coverage {_fmt(built)}%",
                    f"NDBI {ndbi:.2f}",
                ],
                complexity_note=survey_note,
            )
        )

    if veg >= 40:
        score = 30 + (veg - 40) * 0.2 + max(0.0, 38 - lst) * 0.5
        candidates.append(
            _Candidate(
                id="preserve_canopy",
                action="Protect and maintain existing vegetation",
                score=score,
                reason=(
                    f"Vegetation covers {_fmt(veg)}% of the zone, a protective cooling "
                    "asset. Maintaining canopy and irrigation can help avoid losing "
                    "existing benefits."
                ),
                evidence=[
                    f"Vegetation coverage {_fmt(veg)}%",
                    f"NDVI {ndvi:.2f}",
                ],
                complexity_note=(
                    "Not estimated. Requires an assessment of current maintenance and "
                    "water availability."
                ),
            )
        )

    return candidates


def _action_priority(score: float) -> str:
    if score >= 75:
        return "high"
    if score >= 55:
        return "medium"
    return "low"


def generate_recommendations(
    metrics: ZoneMetrics,
    limit: int = 4,
) -> list[Recommendation]:
    """Rank candidate interventions using the supplied zone measurements."""

    ranked = sorted(_candidates(metrics), key=lambda item: item.score, reverse=True)
    recommendations: list[Recommendation] = []

    for index, candidate in enumerate(ranked[:limit], start=1):
        recommendations.append(
            Recommendation(
                id=candidate.id,
                action=candidate.action,
                reason=candidate.reason,
                priority=_action_priority(candidate.score),  # type: ignore[arg-type]
                evidence=candidate.evidence,
                rank=index,
                implementation_complexity=None,
                complexity_note=candidate.complexity_note,
            )
        )

    return recommendations
