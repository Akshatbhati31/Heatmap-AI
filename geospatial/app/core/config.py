"""Environment-backed configuration for the geospatial service."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    host: str = "0.0.0.0"
    port: int = 8001
    data_mode: Literal["demo", "live"] = "demo"

    demo_city: str = "Demo City"
    demo_data_file: str = "app/data/demo_zones.json"
    demo_center_lat: float | None = None
    demo_center_lon: float | None = None

    # Future live-provider settings (Planetary Computer STAC)
    satellite_provider: str = ""
    planetary_computer_stac_url: str = "https://planetarycomputer.microsoft.com/api/stac/v1"
    planetary_computer_sas_url: str = "https://planetarycomputer.microsoft.com/api/sas/v1"
    planetary_computer_api_key: str = ""
    stac_timeout_seconds: float = 10.0
    stac_max_cloud_cover_pct: float = 30.0
    stac_lookback_days: int = 90
    stac_max_pages: int = 3
    enable_sentinel2_supplement: bool = True
    stac_temporal_match_days: int = 7
    min_zone_valid_coverage_pct: float = 10.0

    geocoding_url: str = "https://nominatim.openstreetmap.org/search"
    geocoding_user_agent: str = "heatmap-ai-geospatial/0.1.0"
    geocoding_timeout_seconds: float = 5.0
    max_aoi_span_deg: float = 0.25

    cache_ttl_seconds: int = 900
    cache_max_entries: int = 64

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
