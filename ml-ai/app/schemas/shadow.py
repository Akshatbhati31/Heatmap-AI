"""Pydantic schemas for the isolated experimental Shadow ML API.

Strictly separated from `app.schemas.analysis` so the production `/api/v1/analyze`
contract remains completely unchanged.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ShadowHealthResponse(BaseModel):
    enabled: bool
    lst_model_loaded: bool
    model_version: str | None = None
    model_identifier: str | None = None
    model_type: str | None = None
    selected_model_path: str | None = None
    experimental: bool = True
    heat_risk_available: bool
    reason: str | None = None


class ShadowMeteorologyInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    met_air_temp_c: float = Field(ge=-80.0, le=65.0)
    met_dewpoint_c: float = Field(ge=-90.0, le=50.0)
    met_relative_humidity_pct: float = Field(ge=0.0, le=100.0)
    met_solar_rad_wm2: float = Field(ge=0.0, le=1500.0)
    met_surface_pressure_hpa: float = Field(ge=500.0, le=1100.0)
    met_wind_speed_mps: float = Field(ge=0.0, le=75.0)
    met_wind_u10_mps: float = Field(ge=-75.0, le=75.0)
    met_wind_v10_mps: float = Field(ge=-75.0, le=75.0)
    met_precip_24h_mm: float = Field(ge=0.0, le=1000.0)
    met_air_temp_24h_mean_c: float = Field(ge=-80.0, le=65.0)
    met_diurnal_temp_range_24h_c: float = Field(ge=0.0, le=60.0)

    @model_validator(mode="after")
    def check_dewpoint(self) -> "ShadowMeteorologyInput":
        if self.met_dewpoint_c > self.met_air_temp_c + 0.5:
            raise ValueError("met_dewpoint_c cannot exceed met_air_temp_c by > 0.5°C")
        return self


class ShadowLSTZoneInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    zone_id: str = Field(min_length=1, max_length=64)
    acquisition_date: str = Field(min_length=10, max_length=64)
    ndvi: float = Field(ge=-1.0, le=1.0)
    ndbi: float = Field(ge=-1.0, le=1.0)
    vegetation_pct: float = Field(ge=0.0, le=100.0)
    built_up_pct: float = Field(ge=0.0, le=100.0)
    meteorology: ShadowMeteorologyInput
    is_synthetic: bool = False

    @field_validator("acquisition_date")
    @classmethod
    def check_iso_date(cls, v: str) -> str:
        try:
            datetime.fromisoformat(v.strip().replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("acquisition_date must be a valid ISO-8601 timestamp") from exc
        return v.strip()

    @model_validator(mode="after")
    def check_land_cover_and_provenance(self) -> "ShadowLSTZoneInput":
        if self.vegetation_pct + self.built_up_pct > 100.0 + 1e-6:
            raise ValueError("vegetation_pct + built_up_pct cannot exceed 100%")
        if self.is_synthetic:
            raise ValueError("Synthetic records are rejected by the real-data experimental LST model")
        return self


class ShadowLSTEstimateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    city: str = Field(default="Delhi", min_length=1, max_length=120)
    zones: list[ShadowLSTZoneInput] = Field(min_length=1, max_length=200)


class ShadowLSTZoneResult(BaseModel):
    zone_id: str
    estimated_lst_c: float
    unit: str = "°C"
    is_observed_satellite: bool = False
    uncertainty_90_interval_c: list[float] | None = None
    uncertainty_method: str | None = None


class ShadowLSTEstimateResponse(BaseModel):
    is_experimental: bool = True
    eligible_for_production: bool = False
    model_version: str
    model_identifier: str | None = None
    model_type: str | None = None
    city: str
    results: list[ShadowLSTZoneResult]
    limitations: list[str]


class ShadowHeatRiskZoneInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    zone_id: str = Field(min_length=1, max_length=64)
    land_surface_temp_c: float = Field(ge=-30.0, le=80.0)
    ndvi: float = Field(ge=-1.0, le=1.0)
    ndbi: float = Field(ge=-1.0, le=1.0)
    vegetation_pct: float = Field(ge=0.0, le=100.0)
    built_up_pct: float = Field(ge=0.0, le=100.0)
    scene_mean_lst_c: float | None = Field(default=None, ge=-30.0, le=80.0)
    lst_source: Literal["observed_satellite", "model_estimated"] = "observed_satellite"
    lst_uncertainty_90_interval_c: list[float] | None = Field(
        default=None,
        min_length=2,
        max_length=2,
    )
    population_density_per_km2: float | None = Field(default=None, ge=0.0)
    population_data_source: str | None = Field(default=None, max_length=120)

    @model_validator(mode="after")
    def check_cover_sum(self) -> "ShadowHeatRiskZoneInput":
        if self.vegetation_pct + self.built_up_pct > 100.0 + 1e-6:
            raise ValueError("vegetation_pct + built_up_pct cannot exceed 100%")
        if self.lst_uncertainty_90_interval_c is not None:
            if self.lst_source != "model_estimated":
                raise ValueError(
                    "lst_uncertainty_90_interval_c is only valid when lst_source='model_estimated'"
                )
            lo, hi = self.lst_uncertainty_90_interval_c
            if not (math.isfinite(lo) and math.isfinite(hi)):
                raise ValueError("lst_uncertainty_90_interval_c bounds must be finite")
            if not (-30.0 <= lo <= 80.0 and -30.0 <= hi <= 80.0):
                raise ValueError("lst_uncertainty_90_interval_c bounds must be within [-30, 80]°C")
            if not (lo <= self.land_surface_temp_c <= hi):
                raise ValueError(
                    "lst_uncertainty_90_interval_c must satisfy lower <= land_surface_temp_c <= upper"
                )
        return self


class ShadowHeatRiskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    zones: list[ShadowHeatRiskZoneInput] = Field(min_length=1, max_length=200)


class ShadowHeatRiskResponse(BaseModel):
    is_experimental: bool = True
    eligible_for_production: bool = False
    risk_model_label: str = "experimental_surface_heat_proxy"
    results: list[dict[str, Any]]
    disclaimer: str
