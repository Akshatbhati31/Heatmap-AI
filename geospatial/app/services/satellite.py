"""Satellite data provider interfaces and the synthetic demo provider.

The demo provider is intentionally the only working provider in this milestone.
Live providers must implement the same interface and must return observed values
with real acquisition dates and quality metadata.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from app.core.config import Settings
from app.services.ndbi import classify_ndbi
from app.services.ndvi import classify_ndvi
from app.services.temperature import classify_lst
from app.services.zoning import build_zoned_area, load_demo_area

DEMO_DATA_SOURCE = "Synthetic demo dataset (illustrative; not satellite-observed)"
DEMO_QUALITY = "synthetic_demo"


class SatelliteProviderUnavailable(RuntimeError):
    """Raised when a provider cannot satisfy a request."""


@dataclass(frozen=True)
class ZoneObservation:
    zone_id: str
    name: str
    geometry: dict[str, Any]
    land_surface_temp_c: float
    ndvi: float
    ndbi: float
    vegetation_pct: float
    built_up_pct: float
    thermal_class: str
    vegetation_class: str
    built_up_class: str
    data_source: str
    acquisition_date: str | None
    data_quality: str
    is_synthetic: bool

    def properties(self) -> dict[str, Any]:
        return {
            "zone_id": self.zone_id,
            "name": self.name,
            "land_surface_temp_c": self.land_surface_temp_c,
            "ndvi": self.ndvi,
            "ndbi": self.ndbi,
            "vegetation_pct": self.vegetation_pct,
            "built_up_pct": self.built_up_pct,
            "thermal_class": self.thermal_class,
            "vegetation_class": self.vegetation_class,
            "built_up_class": self.built_up_class,
            "data_source": self.data_source,
            "acquisition_date": self.acquisition_date,
            "data_quality": self.data_quality,
            "is_synthetic": self.is_synthetic,
        }


@dataclass(frozen=True)
class SatelliteDataset:
    observations: tuple[ZoneObservation, ...]
    test_area: dict[str, Any]
    data_source: str
    disclaimer: str
    provider: str
    is_synthetic: bool


class SatelliteDataProvider(ABC):
    """Contract for demo and future live satellite-data providers."""

    @abstractmethod
    def load(self, city: str) -> SatelliteDataset:
        """Return one dataset for the requested city label."""


class DemoDataProvider(SatelliteDataProvider):
    """Return clearly labelled synthetic polygons and measurements."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def load(self, city: str) -> SatelliteDataset:
        center_override = None
        if (
            self.settings.demo_center_lat is not None
            and self.settings.demo_center_lon is not None
        ):
            center_override = (
                self.settings.demo_center_lat,
                self.settings.demo_center_lon,
            )

        config = load_demo_area(self.settings.demo_data_file, center_override)
        zoned_areas = build_zoned_area(config, center_override)

        observations: list[ZoneObservation] = []
        for zoned in zoned_areas:
            spec = zoned.spec
            observations.append(
                ZoneObservation(
                    zone_id=spec.zone_id,
                    name=spec.name,
                    geometry=zoned.geometry,
                    land_surface_temp_c=spec.land_surface_temp_c,
                    ndvi=spec.ndvi,
                    ndbi=spec.ndbi,
                    vegetation_pct=spec.vegetation_pct,
                    built_up_pct=spec.built_up_pct,
                    thermal_class=classify_lst(spec.land_surface_temp_c),
                    vegetation_class=classify_ndvi(spec.ndvi),
                    built_up_class=classify_ndbi(spec.ndbi),
                    data_source=DEMO_DATA_SOURCE,
                    acquisition_date=None,
                    data_quality=DEMO_QUALITY,
                    is_synthetic=True,
                )
            )

        test_area = {
            "name": config.test_area.name,
            "city_label": config.test_area.city_label,
            "description": config.test_area.description,
            "center": {
                "lat": config.test_area.center.lat,
                "lon": config.test_area.center.lon,
            },
            "is_synthetic": True,
            "requested_city": city,
            "location_note": (
                "Synthetic grid centred near Delhi, India for map context only. "
                "The zones are not real neighbourhoods."
            ),
        }

        return SatelliteDataset(
            observations=tuple(observations),
            test_area=test_area,
            data_source=DEMO_DATA_SOURCE,
            disclaimer=config.test_area.disclaimer,
            provider="demo",
            is_synthetic=True,
        )


class LiveDataProvider(SatelliteDataProvider):
    """Placeholder for a future configured satellite-data provider."""

    def load(self, city: str) -> SatelliteDataset:
        raise SatelliteProviderUnavailable(
            "Live satellite data is not configured. Use data_mode='demo' for the "
            "synthetic demonstration, or implement a live provider with real "
            "acquisition metadata."
        )
