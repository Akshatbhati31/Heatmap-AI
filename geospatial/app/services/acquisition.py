"""Module A — Environmental Data Acquisition contracts and validation.

This module defines the data structures, error types, and validation rules
for real satellite data acquisition. It is intentionally independent of Module B
(spectral/thermal index calculations and zoning).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

LANDSAT_COLLECTION = "landsat-c2-l2"
SENTINEL2_COLLECTION = "sentinel-2-l2a"

# Canonical band roles mapped to Planetary Computer STAC asset keys.
LANDSAT_REQUIRED_BANDS: dict[str, tuple[str, ...]] = {
    "thermal": ("lwir11",),
    "red": ("red",),
    "nir": ("nir08",),
    "swir1": ("swir16",),
}
LANDSAT_OPTIONAL_BANDS: dict[str, tuple[str, ...]] = {
    "qa": ("qa_pixel",),
    "qa_radsat": ("qa_radsat",),
}

# Sentinel-2 L2A is used only for vegetation (NDVI) and built-up (NDBI), never thermal.
SENTINEL2_REQUIRED_BANDS: dict[str, tuple[str, ...]] = {
    "red": ("B04", "red"),
    "nir": ("B08", "nir"),
    "swir1": ("B11", "swir16"),
}
SENTINEL2_OPTIONAL_BANDS: dict[str, tuple[str, ...]] = {
    "qa": ("SCL",),
}


class DataAcquisitionError(RuntimeError):
    """Base error for Module A satellite data acquisition failures."""


class NoScenesFoundError(DataAcquisitionError):
    """Raised when no satellite scenes match the AOI, date range, and cloud criteria."""


class SceneValidationError(DataAcquisitionError):
    """Raised when a STAC scene fails band, CRS, resolution, or metadata validation."""


class AssetSigningError(DataAcquisitionError):
    """Raised when signing a Planetary Computer asset URL fails."""


class ProviderRequestError(DataAcquisitionError):
    """Raised on network errors, timeouts, or invalid responses from the STAC provider."""


@dataclass(frozen=True)
class BoundingBox:
    """WGS84 (EPSG:4326) bounding box: [west, south, east, north]."""

    west: float
    south: float
    east: float
    north: float

    def __post_init__(self) -> None:
        if not (-180.0 <= self.west < self.east <= 180.0):
            raise ValueError(f"Invalid longitude bounds: [{self.west}, {self.east}]")
        if not (-90.0 <= self.south < self.north <= 90.0):
            raise ValueError(f"Invalid latitude bounds: [{self.south}, {self.north}]")

    def as_list(self) -> list[float]:
        return [self.west, self.south, self.east, self.north]


@dataclass(frozen=True)
class RasterBandMetadata:
    """Validated raster metadata for a single satellite band asset."""

    epsg: int | None
    crs_wkt: str | None
    width: int
    height: int
    resolution_m: float
    nodata: float | int | None
    scale: float
    offset: float
    data_type: str | None = None


@dataclass(frozen=True)
class AcquiredBandAsset:
    """A validated, signed STAC asset ready for windowed reading by Module B."""

    role: str  # e.g. "thermal", "red", "nir", "swir1", "qa"
    asset_key: str
    href: str
    signed_href: str
    media_type: str | None
    raster: RasterBandMetadata


@dataclass(frozen=True)
class AcquiredScene:
    """One validated satellite scene with all required signed band assets."""

    scene_id: str
    collection: str
    acquisition_date: str
    cloud_cover_pct: float
    bbox: tuple[float, float, float, float]
    platform: str | None
    instruments: tuple[str, ...]
    data_source: str
    supports_thermal: bool
    bands: dict[str, AcquiredBandAsset]
    properties: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AcquisitionResult:
    """Output contract passed from Module A to Module B."""

    city: str
    aoi_bbox: BoundingBox
    requested_start: str
    requested_end: str
    primary_scene: AcquiredScene
    supplemental_scene: AcquiredScene | None = None
    is_synthetic: Literal[False] = False


def _extract_crs(item_props: dict[str, Any], asset: dict[str, Any]) -> tuple[int | None, str | None]:
    epsg = asset.get("proj:epsg") or item_props.get("proj:epsg")
    proj_code = asset.get("proj:code") or item_props.get("proj:code")
    wkt = asset.get("proj:wkt2") or item_props.get("proj:wkt2")
    projjson = asset.get("proj:projjson") or item_props.get("proj:projjson")

    if epsg is None and isinstance(proj_code, str) and proj_code.strip().upper().startswith("EPSG:"):
        epsg = proj_code.strip().split(":", 1)[1]

    if epsg is not None:
        try:
            epsg_int = int(epsg)
        except (TypeError, ValueError) as exc:
            raise SceneValidationError(f"Invalid proj:epsg value: {epsg}") from exc
        if epsg_int <= 0:
            raise SceneValidationError(f"Invalid proj:epsg code: {epsg_int}")
        return epsg_int, str(wkt) if wkt else None

    if isinstance(proj_code, str) and proj_code.strip():
        return None, proj_code.strip()

    if isinstance(wkt, str) and wkt.strip():
        return None, wkt.strip()

    if isinstance(projjson, dict) and projjson:
        return None, "projjson"

    raise SceneValidationError("Coordinate reference system (proj:code / proj:epsg / proj:wkt2) is missing")


def _extract_dimensions(item_props: dict[str, Any], asset: dict[str, Any]) -> tuple[int, int]:
    shape = asset.get("proj:shape") or item_props.get("proj:shape")
    if not isinstance(shape, (list, tuple)) or len(shape) != 2:
        raise SceneValidationError(f"Invalid or missing proj:shape: {shape}")
    try:
        height = int(shape[0])
        width = int(shape[1])
    except (TypeError, ValueError) as exc:
        raise SceneValidationError(f"Non-integer proj:shape: {shape}") from exc
    if height <= 0 or width <= 0:
        raise SceneValidationError(f"Raster dimensions must be positive, got {height}x{width}")
    return width, height


def _extract_resolution(item_props: dict[str, Any], asset: dict[str, Any]) -> float:
    gsd = asset.get("gsd") or item_props.get("gsd")
    if gsd is not None:
        try:
            res = float(gsd)
        except (TypeError, ValueError) as exc:
            raise SceneValidationError(f"Invalid gsd value: {gsd}") from exc
        if res <= 0:
            raise SceneValidationError(f"Spatial resolution must be positive, got {res}")
        return res

    transform = asset.get("proj:transform") or item_props.get("proj:transform")
    if isinstance(transform, (list, tuple)) and len(transform) >= 5:
        try:
            x_scale = abs(float(transform[0]))
            y_scale = abs(float(transform[4]))
        except (TypeError, ValueError) as exc:
            raise SceneValidationError(f"Invalid proj:transform: {transform}") from exc
        if x_scale > 0 and y_scale > 0:
            return min(x_scale, y_scale)

    raise SceneValidationError("Spatial resolution (gsd or proj:transform) is missing or invalid")


def _extract_raster_band_info(
    asset: dict[str, Any],
    collection: str,
    role: str,
    *,
    s2_baseline: float | None = None,
) -> tuple[float | int | None, float, float, str | None]:
    raster_bands = asset.get("raster:bands")
    if isinstance(raster_bands, list) and raster_bands and isinstance(raster_bands[0], dict):
        info = raster_bands[0]
        nodata = info.get("nodata")
        scale = float(info.get("scale", 1.0))
        offset = float(info.get("offset", 0.0))
        data_type = info.get("data_type")
        if scale == 0:
            raise SceneValidationError(f"Band scale cannot be zero for asset ({role})")
        # S2 L2A baselines >= 4.0 carry a -0.1 BOA reflectance offset that PC
        # STAC does not encode in raster:bands; apply only when absent there.
        if (
            collection == SENTINEL2_COLLECTION
            and role in {"red", "nir", "swir1"}
            and s2_baseline is not None
            and s2_baseline >= 4.0
            and "offset" not in info
        ):
            offset = -0.1
        return nodata, scale, offset, str(data_type) if data_type else None

    # Calibrated collection defaults when STAC item omits raster:bands
    if collection == LANDSAT_COLLECTION:
        if role == "thermal":
            # Landsat C2 L2 ST_B10 scale & offset to Kelvin
            return 0, 0.00341802, 149.0, "uint16"
        if role in {"red", "nir", "swir1"}:
            return 0, 0.0000275, -0.2, "uint16"
        return 1, 1.0, 0.0, "uint16"

    # Sentinel-2 L2A surface reflectance scale (BOA_QUANTIFICATION_VALUE = 10000)
    if role in {"red", "nir", "swir1"}:
        s2_offset = -0.1 if (s2_baseline is not None and s2_baseline >= 4.0) else 0.0
        return 0, 0.0001, s2_offset, "uint16"
    return 0, 1.0, 0.0, "uint8"


def _resolve_band_key(
    assets: dict[str, Any],
    candidates: tuple[str, ...],
) -> tuple[str, dict[str, Any]] | None:
    for key in candidates:
        asset = assets.get(key)
        if isinstance(asset, dict) and isinstance(asset.get("href"), str) and asset["href"].strip():
            return key, asset
    return None


def validate_stac_item(
    item: dict[str, Any],
    collection: str,
    signed_urls: dict[str, str],
) -> AcquiredScene:
    """Validate a STAC item's metadata, bands, CRS, dimensions, and signed URLs."""

    if not isinstance(item, dict) or item.get("type") != "Feature":
        raise SceneValidationError("STAC item must be a GeoJSON Feature")

    scene_id = item.get("id")
    if not isinstance(scene_id, str) or not scene_id.strip():
        raise SceneValidationError("STAC item is missing a valid 'id'")

    props = item.get("properties")
    if not isinstance(props, dict):
        raise SceneValidationError(f"STAC item '{scene_id}' is missing 'properties'")

    acquisition_date = props.get("datetime")
    if not isinstance(acquisition_date, str) or not acquisition_date.strip():
        raise SceneValidationError(f"STAC item '{scene_id}' is missing 'properties.datetime'")

    cloud_cover = props.get("eo:cloud_cover")
    if cloud_cover is None:
        raise SceneValidationError(f"STAC item '{scene_id}' is missing 'eo:cloud_cover'")
    try:
        cloud_cover_pct = float(cloud_cover)
    except (TypeError, ValueError) as exc:
        raise SceneValidationError(f"Invalid eo:cloud_cover for '{scene_id}': {cloud_cover}") from exc

    raw_bbox = item.get("bbox")
    if not isinstance(raw_bbox, (list, tuple)) or len(raw_bbox) != 4:
        raise SceneValidationError(f"STAC item '{scene_id}' is missing a valid 4-element bbox")
    bbox = (float(raw_bbox[0]), float(raw_bbox[1]), float(raw_bbox[2]), float(raw_bbox[3]))

    assets = item.get("assets")
    if not isinstance(assets, dict) or not assets:
        raise SceneValidationError(f"STAC item '{scene_id}' has no assets")

    if collection == LANDSAT_COLLECTION:
        required_map = LANDSAT_REQUIRED_BANDS
        optional_map = LANDSAT_OPTIONAL_BANDS
        supports_thermal = True
        data_source = f"USGS/NASA Landsat Collection 2 Level-2 via Microsoft Planetary Computer ({scene_id})"
    elif collection == SENTINEL2_COLLECTION:
        required_map = SENTINEL2_REQUIRED_BANDS
        optional_map = SENTINEL2_OPTIONAL_BANDS
        supports_thermal = False
        data_source = f"ESA Copernicus Sentinel-2 Level-2A via Microsoft Planetary Computer ({scene_id})"
    else:
        raise SceneValidationError(f"Unsupported STAC collection: {collection}")

    try:
        s2_baseline = float(props.get("s2:processing_baseline"))
    except (TypeError, ValueError):
        s2_baseline = None

    validated_bands: dict[str, AcquiredBandAsset] = {}

    for role, candidates in required_map.items():
        resolved = _resolve_band_key(assets, candidates)
        if resolved is None:
            raise SceneValidationError(
                f"Scene '{scene_id}' ({collection}) is missing required '{role}' band "
                f"(expected one of {candidates})"
            )
        asset_key, asset = resolved
        href = asset["href"].strip()
        signed_href = signed_urls.get(asset_key)
        if not signed_href:
            raise AssetSigningError(
                f"Missing signed URL for required asset '{asset_key}' in scene '{scene_id}'"
            )

        epsg, crs_wkt = _extract_crs(props, asset)
        width, height = _extract_dimensions(props, asset)
        resolution_m = _extract_resolution(props, asset)
        nodata, scale, offset, data_type = _extract_raster_band_info(asset, collection, role, s2_baseline=s2_baseline)

        validated_bands[role] = AcquiredBandAsset(
            role=role,
            asset_key=asset_key,
            href=href,
            signed_href=signed_href,
            media_type=asset.get("type"),
            raster=RasterBandMetadata(
                epsg=epsg,
                crs_wkt=crs_wkt,
                width=width,
                height=height,
                resolution_m=resolution_m,
                nodata=nodata,
                scale=scale,
                offset=offset,
                data_type=data_type,
            ),
        )

    for role, candidates in optional_map.items():
        resolved = _resolve_band_key(assets, candidates)
        if resolved is None:
            continue
        asset_key, asset = resolved
        signed_href = signed_urls.get(asset_key)
        if not signed_href:
            continue
        try:
            epsg, crs_wkt = _extract_crs(props, asset)
            width, height = _extract_dimensions(props, asset)
            resolution_m = _extract_resolution(props, asset)
            nodata, scale, offset, data_type = _extract_raster_band_info(asset, collection, role, s2_baseline=s2_baseline)
        except SceneValidationError:
            continue

        validated_bands[role] = AcquiredBandAsset(
            role=role,
            asset_key=asset_key,
            href=asset["href"].strip(),
            signed_href=signed_href,
            media_type=asset.get("type"),
            raster=RasterBandMetadata(
                epsg=epsg,
                crs_wkt=crs_wkt,
                width=width,
                height=height,
                resolution_m=resolution_m,
                nodata=nodata,
                scale=scale,
                offset=offset,
                data_type=data_type,
            ),
        )

    instruments_raw = props.get("instruments") or ()
    instruments = tuple(str(i) for i in instruments_raw) if isinstance(instruments_raw, list) else ()
    platform = str(props["platform"]) if props.get("platform") else None

    scene_properties: dict = {
        "eo:cloud_cover": cloud_cover_pct,
        "platform": platform,
        "instruments": list(instruments),
    }
    for key in ("s2:processing_baseline", "s2:product_uri", "landsat:product_id"):
        if props.get(key) is not None:
            scene_properties[key] = props[key]

    return AcquiredScene(
        scene_id=scene_id,
        collection=collection,
        acquisition_date=acquisition_date,
        cloud_cover_pct=cloud_cover_pct,
        bbox=bbox,
        platform=platform,
        instruments=instruments,
        data_source=data_source,
        supports_thermal=supports_thermal,
        bands=validated_bands,
        properties=scene_properties,
    )
