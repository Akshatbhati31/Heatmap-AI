"""Request schemas for the geospatial HTTP API."""

from typing import Literal

from pydantic import BaseModel, Field


class GeospatialAnalyzeRequest(BaseModel):
    city: str = Field(
        default="Demo City",
        min_length=1,
        max_length=120,
        description="City label echoed in the response metadata.",
    )
    data_mode: Literal["demo", "live"] = Field(
        default="demo",
        description="`demo` returns clearly labelled synthetic data. `live` is not configured in this milestone.",
    )
