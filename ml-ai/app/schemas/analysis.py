"""Pydantic schemas for the public ML & AI API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

PriorityLevel = Literal["critical", "high", "moderate", "low"]
ActionPriority = Literal["high", "medium", "low"]


class AnalyzeRequest(BaseModel):
    city: str = Field(default="Demo City", min_length=1, max_length=120)
    data_mode: Literal["demo", "live"] = "demo"


class ZoneMetrics(BaseModel):
    land_surface_temp_c: float
    ndvi: float
    ndbi: float
    vegetation_pct: float
    built_up_pct: float


class Driver(BaseModel):
    key: str
    label: str
    severity: Literal["high", "moderate", "low"]
    detail: str
    evidence: list[str]


class Recommendation(BaseModel):
    id: str
    action: str
    reason: str
    priority: ActionPriority
    evidence: list[str]
    rank: int
    implementation_complexity: Literal["low", "medium", "high"] | None = None
    complexity_note: str


class ZoneAnalysis(BaseModel):
    id: str
    name: str
    geometry: dict[str, Any]
    metrics: ZoneMetrics
    priority_score: int = Field(ge=0, le=100)
    priority_level: PriorityLevel
    drivers: list[Driver]
    recommendations: list[Recommendation]
    ai_insight: str | None = None
    insight_source: Literal["gemini", "deterministic_fallback"] = "deterministic_fallback"
    data_source: str
    data_quality: str
    acquisition_date: str | None = None
    is_synthetic: bool = False
    valid_pixel_pct: float | None = Field(default=None, ge=0, le=100)
    lst_median_c: float | None = Field(default=None, ge=-30, le=80)
    lst_std_c: float | None = Field(default=None, ge=0, le=100)
    lst_min_c: float | None = Field(default=None, ge=-30, le=80)
    lst_max_c: float | None = Field(default=None, ge=-30, le=80)
    lst_p10_c: float | None = Field(default=None, ge=-30, le=80)
    lst_p90_c: float | None = Field(default=None, ge=-30, le=80)
    thermal_valid_count: int | None = Field(default=None, ge=0)
    optical_valid_count: int | None = Field(default=None, ge=0)
    valid_pixel_count: int | None = Field(default=None, ge=0)
    zone_pixel_count: int | None = Field(default=None, ge=0)
    optical_acquisition_date: str | None = None
    temporal_diff_days: float | None = Field(default=None, ge=0)
    science_quality_status: str | None = None


class AnalysisSummary(BaseModel):
    zones_analyzed: int
    critical_hotspots: int
    average_land_surface_temp_c: float
    average_vegetation_pct: float
    overall_priority_score: int
    overall_priority_level: PriorityLevel


class AIInfo(BaseModel):
    provider: Literal["gemini", "none"] = "none"
    model: str | None = None
    status: Literal["used", "not_configured", "fallback"] = "not_configured"
    message: str
    city_summary: str
    summary_source: Literal["gemini", "deterministic"] = "deterministic"


class AnalyzeResponse(BaseModel):
    analysis_id: str
    city: str
    data_mode: str
    generated_at: str
    data_source: str
    disclaimer: str
    summary: AnalysisSummary
    zones: list[ZoneAnalysis]
    ai: AIInfo
    scoring_config: dict[str, Any]
    test_area: dict[str, Any] | None = None
    scientific_metadata: dict[str, Any] | None = None
