"""Environment-backed configuration for the ML & AI service."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    host: str = "0.0.0.0"
    port: int = 8000

    geospatial_api_url: str = "http://localhost:8001"
    geospatial_timeout_seconds: float = 120.0

    gemini_api_key: str = ""
    gemini_model: str = ""
    gemini_timeout_seconds: float = 25.0

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def gemini_key(self) -> str | None:
        value = (self.gemini_api_key or "").strip()
        return value or None

    @property
    def gemini_model_name(self) -> str | None:
        value = (self.gemini_model or "").strip()
        return value or None

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_key and self.gemini_model_name)


@lru_cache
def get_settings() -> Settings:
    return Settings()
