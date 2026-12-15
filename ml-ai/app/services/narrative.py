"""Deterministic explanations used when Gemini is unavailable."""

from __future__ import annotations

from app.schemas.analysis import AnalysisSummary, ZoneAnalysis


def deterministic_zone_insight(zone: ZoneAnalysis) -> str:
    metrics = zone.metrics
    drivers = ", ".join(driver.label.lower() for driver in zone.drivers[:3])
    actions = ", ".join(item.action.lower() for item in zone.recommendations[:2])

    driver_text = f"The main contributing factors are {drivers}." if drivers else ""
    action_text = (
        f"Candidate actions include {actions}; these require site-level verification."
        if actions
        else "No intervention is ranked for this zone in the current snapshot."
    )

    if zone.is_synthetic:
        provenance_note = (
            "This is a screening result based on synthetic demo data, not a "
            "measurement of human heat exposure."
        )
    else:
        acq_note = f" (acquired {zone.acquisition_date})" if zone.acquisition_date else ""
        provenance_note = (
            f"This is a screening result based on observed satellite data{acq_note}; "
            "satellite-derived land-surface temperature is not human-level air temperature."
        )

    return (
        f"{zone.name} is classified {zone.priority_level} priority with a score of "
        f"{zone.priority_score}/100. Land-surface temperature is "
        f"{metrics.land_surface_temp_c:.1f}°C, NDVI is {metrics.ndvi:.2f}, vegetation "
        f"cover is {metrics.vegetation_pct:.1f}% and built-up cover is "
        f"{metrics.built_up_pct:.1f}%. {driver_text} {action_text} "
        f"{provenance_note}"
    )


def deterministic_city_summary(
    zones: list[ZoneAnalysis],
    summary: AnalysisSummary,
    city: str,
    is_synthetic: bool | None = None,
) -> str:
    if not zones:
        return "No zones were available for this analysis."

    synthetic = is_synthetic if is_synthetic is not None else any(z.is_synthetic for z in zones)
    hottest = max(zones, key=lambda item: item.priority_score)

    if synthetic:
        return (
            f"{summary.zones_analyzed} zones were screened for {city} using synthetic demo "
            f"data. {summary.critical_hotspots} zone(s) reached critical priority. Mean "
            f"land-surface temperature is {summary.average_land_surface_temp_c:.1f}°C and "
            f"mean vegetation cover is {summary.average_vegetation_pct:.1f}%. "
            f"{hottest.name} has the highest priority score "
            f"({hottest.priority_score}/100, {hottest.priority_level}). "
            "Land-surface temperature is not air temperature; results are for demonstration."
        )

    acq_dates = sorted({z.acquisition_date for z in zones if z.acquisition_date})
    acq_text = f" (acquisition: {acq_dates[0]})" if acq_dates else ""
    return (
        f"{summary.zones_analyzed} zones were screened for {city} using observed satellite "
        f"data{acq_text}. {summary.critical_hotspots} zone(s) reached critical priority. "
        f"Mean land-surface temperature is {summary.average_land_surface_temp_c:.1f}°C "
        f"and mean vegetation cover is {summary.average_vegetation_pct:.1f}%. "
        f"{hottest.name} has the highest priority score "
        f"({hottest.priority_score}/100, {hottest.priority_level}). "
        "Satellite-derived land-surface temperature is not human-level air temperature; "
        "results require site-level verification."
    )
