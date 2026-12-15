"""Gemini prompt construction for zone insights.

The deterministic engine remains authoritative for scores and candidate actions.
Gemini adds plain-language explanations only.
"""

from __future__ import annotations

import json

from app.schemas.analysis import AnalyzeResponse

SYSTEM_INSTRUCTION = """You are an urban climate analyst explaining a screening tool.
You must be precise, cautious and grounded only in the supplied measurements.
Rules:
- Use only the measurements and candidate actions in the input.
- Never invent satellite observations, temperatures, costs, land availability,
  cooling percentages, implementation timelines or health outcomes.
- The data is synthetic demo data unless the input explicitly says otherwise.
  Say so when it is synthetic.
- Land-surface temperature is not human-level air temperature. Do not imply that
  it is.
- Do not claim a guaranteed temperature reduction.
- Keep each zone insight to 2-4 sentences and under 110 words.
- Return valid JSON only, matching the requested schema.
"""


def build_zone_insight_prompt(analysis: AnalyzeResponse) -> str:
    zones = []
    for zone in analysis.zones:
        zones.append(
            {
                "zone_id": zone.id,
                "name": zone.name,
                "is_synthetic": zone.is_synthetic,
                "acquisition_date": zone.acquisition_date,
                "metrics": zone.metrics.model_dump(),
                "priority_score": zone.priority_score,
                "priority_level": zone.priority_level,
                "drivers": [
                    {
                        "label": driver.label,
                        "severity": driver.severity,
                        "detail": driver.detail,
                    }
                    for driver in zone.drivers
                ],
                "candidate_actions": [
                    {
                        "id": recommendation.id,
                        "action": recommendation.action,
                        "priority": recommendation.priority,
                        "reason": recommendation.reason,
                    }
                    for recommendation in zone.recommendations
                ],
            }
        )

    is_synthetic = analysis.data_mode == "demo" or any(
        zone.is_synthetic for zone in analysis.zones
    )
    payload = {
        "city": analysis.city,
        "data_mode": analysis.data_mode,
        "is_synthetic": is_synthetic,
        "data_source": analysis.data_source,
        "disclaimer": analysis.disclaimer,
        "summary": analysis.summary.model_dump(),
        "zones": zones,
    }

    schema = {
        "city_summary": "2-3 sentence overview grounded in the supplied summary and zones",
        "zones": [
            {
                "zone_id": "must match an input zone_id",
                "insight": "2-4 sentences explaining the measurements, drivers and candidate actions",
            }
        ],
    }

    data_note = (
        "that synthetic demo data is not satellite-observed"
        if is_synthetic
        else (
            "that the measurements are satellite-derived screening estimates "
            "(land-surface temperature is not human-level air temperature) and "
            "preserve the satellite provenance/acquisition date"
        )
    )

    return (
        "Explain the supplied urban-heat screening results. Mention the leading "
        "drivers and the most relevant candidate interventions. Note that candidate "
        f"actions require site verification and {data_note}. "
        "Do not add any measurement not present in the input.\n\n"
        f"INPUT:\n{json.dumps(payload, indent=2)}\n\n"
        f"RETURN THIS JSON SHAPE:\n{json.dumps(schema, indent=2)}"
    )
