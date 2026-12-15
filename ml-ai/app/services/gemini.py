"""Optional Gemini enrichment with a deterministic, non-breaking fallback."""

from __future__ import annotations

import asyncio
import json
import logging
import re

from pydantic import BaseModel, ConfigDict, Field

from app.core.config import Settings, get_settings
from app.prompts.zone_insight import SYSTEM_INSTRUCTION, build_zone_insight_prompt
from app.schemas.analysis import AIInfo, AnalyzeResponse

logger = logging.getLogger(__name__)


class AIZoneInsight(BaseModel):
    model_config = ConfigDict(extra="ignore")

    zone_id: str = Field(min_length=1, max_length=64)
    insight: str = Field(min_length=20, max_length=1200)


class AIEnrichment(BaseModel):
    model_config = ConfigDict(extra="ignore")

    city_summary: str = Field(min_length=20, max_length=1200)
    zones: list[AIZoneInsight] = Field(default_factory=list, max_length=20)


def _strip_code_fence(text: str) -> str:
    value = text.strip()
    if value.startswith("```"):
        value = re.sub(r"^```(?:json)?\s*", "", value, flags=re.IGNORECASE)
        value = re.sub(r"\s*```$", "", value)
    return value.strip()


def _call_gemini(prompt: str, settings: Settings) -> str:
    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:  # pragma: no cover - dependency is in requirements
        raise RuntimeError("google-genai SDK is not installed") from exc

    client = genai.Client(api_key=settings.gemini_key)
    response = client.models.generate_content(
        model=settings.gemini_model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            response_mime_type="application/json",
            temperature=0.2,
            max_output_tokens=2048,
        ),
    )
    text = getattr(response, "text", None)
    if not text:
        raise RuntimeError("Gemini returned an empty response")
    return text


async def enrich_with_gemini(
    analysis: AnalyzeResponse,
    settings: Settings | None = None,
) -> AnalyzeResponse:
    """Return an enriched copy, or the deterministic analysis on any failure."""

    config = settings or get_settings()
    updated = analysis.model_copy(deep=True)
    fallback_summary = analysis.ai.city_summary

    if not config.gemini_configured:
        updated.ai = AIInfo(
            provider="none",
            model=None,
            status="not_configured",
            message=(
                "Gemini is not configured (GEMINI_API_KEY and GEMINI_MODEL). "
                "Deterministic explanations are used."
            ),
            city_summary=fallback_summary,
            summary_source="deterministic",
        )
        return updated

    prompt = build_zone_insight_prompt(analysis)

    try:
        raw_text = await asyncio.wait_for(
            asyncio.to_thread(_call_gemini, prompt, config),
            timeout=config.gemini_timeout_seconds,
        )
        parsed = AIEnrichment.model_validate_json(_strip_code_fence(raw_text))
    except Exception as exc:  # noqa: BLE001 - AI must never break core analysis
        logger.warning("Gemini enrichment failed: %s", exc)
        updated.ai = AIInfo(
            provider="gemini",
            model=config.gemini_model_name,
            status="fallback",
            message=(
                "Gemini was unavailable or returned an invalid response. "
                "Deterministic explanations are used."
            ),
            city_summary=fallback_summary,
            summary_source="deterministic",
        )
        return updated

    zones_by_id = {zone.id: zone for zone in updated.zones}
    applied = 0
    for item in parsed.zones:
        zone = zones_by_id.get(item.zone_id)
        if zone is None:
            continue
        zone.ai_insight = item.insight.strip()
        zone.insight_source = "gemini"
        applied += 1

    if applied == 0:
        updated.ai = AIInfo(
            provider="gemini",
            model=config.gemini_model_name,
            status="fallback",
            message=(
                "Gemini returned no usable zone insights. Deterministic explanations "
                "are used."
            ),
            city_summary=fallback_summary,
            summary_source="deterministic",
        )
        return updated

    updated.ai = AIInfo(
        provider="gemini",
        model=config.gemini_model_name,
        status="used",
        message=(
            f"Gemini enriched {applied} of {len(updated.zones)} zone explanations. "
            "Scores and candidate actions remain deterministic."
        ),
        city_summary=parsed.city_summary.strip(),
        summary_source="gemini",
    )
    return updated
