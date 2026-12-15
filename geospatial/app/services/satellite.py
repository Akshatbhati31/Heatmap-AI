"""Satellite data provider interfaces and the synthetic demo provider.

The demo provider is intentionally the only working provider in this milestone.
Live providers must implement the same interface and must return observed values
with real acquisition dates and quality metadata.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import anyio
import httpx

from app.core.config import Settings
from app.services.acquisition import DataAcquisitionError
from app.services.cache import TTLCache
from app.services.geocoding import GeocodedAOI, geocode_city
from app.services.ndbi import classify_ndbi
from app.services.ndvi import classify_ndvi
from app.services.planetary_computer import PlanetaryComputerClient
from app.services.processing import ProcessingError, process_acquired_data
from app.services.temperature import classify_lst
from app.services.zoning import (
    aggregate_zones_from_processed,
    build_dynamic_zones,
    build_zoned_area,
    load_demo_area,
)

DEMO_DATA_SOURCE = "Synthetic demo dataset (illustrative; not satellite-observed)"
DEMO_QUALITY = "synthetic_demo"
LIVE_DISCLAIMER = (
    "Satellite-derived land-surface temperature and spectral indices are screening "
    "estimates subject to cloud cover, atmospheric effects, and sensor resolution. "
    "Land-surface temperature is not human-level air temperature."
)

_GEOCODE_CACHE: TTLCache[GeocodedAOI] = TTLCache(ttl_seconds=3600, max_entries=128)
_LIVE_DATASET_CACHE: TTLCache["SatelliteDataset"] = TTLCache(ttl_seconds=900, max_entries=64)


class SatelliteProviderUnavailable(RuntimeError):
    """Raised when a configured provider cannot satisfy a request."""


class SatelliteProviderNotConfigured(RuntimeError):
    """Raised when live mode is requested but no live provider is configured."""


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
    valid_pixel_pct: float | None = None
    lst_median_c: float | None = None
    lst_std_c: float | None = None
    lst_min_c: float | None = None
    lst_max_c: float | None = None
    lst_p10_c: float | None = None
    lst_p90_c: float | None = None
    thermal_valid_count: int | None = None
    optical_valid_count: int | None = None
    valid_pixel_count: int | None = None
    zone_pixel_count: int | None = None
    optical_acquisition_date: str | None = None
    temporal_diff_days: float | None = None
    science_quality_status: str | None = None

    def properties(self) -> dict[str, Any]:
        props = {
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
        for _key in ("valid_pixel_pct", "lst_median_c", "lst_std_c", "lst_min_c", "lst_max_c", "lst_p10_c", "lst_p90_c", "thermal_valid_count", "optical_valid_count", "valid_pixel_count", "zone_pixel_count", "optical_acquisition_date", "temporal_diff_days", "science_quality_status"):
            _val = getattr(self, _key)
            if _val is not None:
                props[_key] = _val
        return props


@dataclass(frozen=True)
class SatelliteDataset:
    observations: tuple[ZoneObservation, ...]
    test_area: dict[str, Any] | None
    data_source: str
    disclaimer: str
    provider: str
    is_synthetic: bool
    scientific_metadata: dict[str, Any] | None = None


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
    """Live satellite data provider backed by Microsoft Planetary Computer STAC."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        http_client: httpx.AsyncClient | None = None,
        use_cache: bool = True,
    ) -> None:
        self.settings = settings or Settings()
        self._http_client = http_client
        self._use_cache = use_cache

    @property
    def is_configured(self) -> bool:
        return self.settings.satellite_provider.strip().lower() == "planetary_computer"

    def load(self, city: str) -> SatelliteDataset:
        return anyio.run(self.load_async, city)

    async def load_async(self, city: str) -> SatelliteDataset:
        if not self.is_configured:
            raise SatelliteProviderNotConfigured(
                "Live satellite data is not configured. Set SATELLITE_PROVIDER=planetary_computer "
                "or use data_mode='demo' for clearly labelled synthetic data."
            )

        norm_city = city.strip().lower()
        dataset_key = (
            f"{norm_city}:{self.settings.stac_max_cloud_cover_pct}:"
            f"{self.settings.stac_lookback_days}:{self.settings.enable_sentinel2_supplement}"
            f":{self.settings.stac_temporal_match_days}:{self.settings.min_zone_valid_coverage_pct}"
        )
        if self._use_cache and self.settings.cache_ttl_seconds > 0:
            cached = _LIVE_DATASET_CACHE.get(dataset_key)
            if cached is not None:
                return cached

        aoi = _GEOCODE_CACHE.get(norm_city) if self._use_cache else None
        if aoi is None:
            aoi = await geocode_city(city, self.settings, http_client=self._http_client)
            if self._use_cache:
                _GEOCODE_CACHE.set(norm_city, aoi)

        pc_client = PlanetaryComputerClient(self.settings, http_client=self._http_client)
        try:
            acquisition = await pc_client.acquire(city, aoi.bbox)
        except DataAcquisitionError as exc:
            raise SatelliteProviderUnavailable(str(exc)) from exc

        try:
            processed = await anyio.to_thread.run_sync(process_acquired_data, acquisition)
            zones = build_dynamic_zones(aoi.bbox)
            aggregated = aggregate_zones_from_processed(processed, zones, min_valid_coverage_pct=self.settings.min_zone_valid_coverage_pct)
        except (ProcessingError, ValueError) as exc:
            raise SatelliteProviderUnavailable(
                f"Satellite raster processing failed for '{city}': {exc}"
            ) from exc

        if processed.optical_source != processed.thermal_source:
            combined_source = f"{processed.thermal_source} + {processed.optical_source}"
        else:
            combined_source = processed.thermal_source

        observations = tuple(
            ZoneObservation(
                zone_id=item.zone_id,
                name=item.name,
                geometry=item.geometry,
                land_surface_temp_c=item.land_surface_temp_c,
                ndvi=item.ndvi,
                ndbi=item.ndbi,
                vegetation_pct=item.vegetation_pct,
                built_up_pct=item.built_up_pct,
                thermal_class=item.thermal_class,
                vegetation_class=item.vegetation_class,
                built_up_class=item.built_up_class,
                data_source=combined_source,
                acquisition_date=processed.acquisition_date,
                data_quality="observed_l2",
                is_synthetic=False,
                            valid_pixel_pct=item.valid_pixel_pct, lst_median_c=item.lst_median_c, lst_std_c=item.lst_std_c,
                            lst_min_c=item.lst_min_c, lst_max_c=item.lst_max_c, lst_p10_c=item.lst_p10_c, lst_p90_c=item.lst_p90_c,
                            thermal_valid_count=item.thermal_valid_count, optical_valid_count=item.optical_valid_count,
                            valid_pixel_count=item.valid_pixel_count, zone_pixel_count=item.zone_pixel_count,
                            optical_acquisition_date=processed.optical_acquisition_date, temporal_diff_days=processed.temporal_diff_days,
                            science_quality_status=processed.science_quality_status,
            )
            for item in aggregated
        )

        supplemental_scene = acquisition.supplemental_scene
        optical_scene_meta = supplemental_scene if (supplemental_scene is not None and processed.science_quality_status == "ok") else acquisition.primary_scene
        scientific_metadata: dict[str, Any] = {
            "thermal_scene_id": acquisition.primary_scene.scene_id,
            "thermal_acquisition_date": processed.acquisition_date,
            "thermal_cloud_cover_pct": acquisition.primary_scene.cloud_cover_pct,
            "optical_scene_id": optical_scene_meta.scene_id,
            "optical_acquisition_date": processed.optical_acquisition_date,
            "optical_cloud_cover_pct": optical_scene_meta.cloud_cover_pct,
            "temporal_diff_days": processed.temporal_diff_days,
            "science_quality_status": processed.science_quality_status,
            "warnings": list(processed.warnings),
            "quality_counts": processed.quality_counts,
            "processing_resolution_m": processed.processing_resolution_m,
            "thermal_native_resolution_m": processed.thermal_native_resolution_m,
            "zones_requested": len(zones),
            "zones_returned": len(aggregated),
            "zones_excluded": len(zones) - len(aggregated),
            "primary_scene_id": acquisition.primary_scene.scene_id,
            "supplemental_scene_id": supplemental_scene.scene_id if supplemental_scene is not None else None,
            "s2_processing_baseline": supplemental_scene.properties.get("s2:processing_baseline") if supplemental_scene is not None else None,
            "min_zone_valid_coverage_pct": self.settings.min_zone_valid_coverage_pct,
            "stac_temporal_match_days": self.settings.stac_temporal_match_days,
        }
        dataset = SatelliteDataset(
            observations=observations,
            test_area=None,
            data_source=combined_source,
            disclaimer=LIVE_DISCLAIMER,
            provider="planetary_computer",
            is_synthetic=False,
            scientific_metadata=scientific_metadata,
        )
        if self._use_cache and self.settings.cache_ttl_seconds > 0:
            _LIVE_DATASET_CACHE.set(dataset_key, dataset)
        return dataset
