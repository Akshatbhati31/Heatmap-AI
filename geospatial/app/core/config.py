"""Environment-backed configuration for the geospatial service."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    host: str = "0.0.0.0"
    port: int = 8001
    data_mode: Literal["demo", "live"] = "demo"

    demo_city: str = "Demo City"
    demo_data_file: str = "app/data/demo_zones.json"
    demo_center_lat: float | None = None
    demo_center_lon: float | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
