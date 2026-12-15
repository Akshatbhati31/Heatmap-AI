"""Phase 2.2 scientific validation of the recovered geospatial pipeline.

Genuine mode (default) acquires real Landsat C2 L2 + Sentinel-2 L2A scenes
from Microsoft Planetary Computer for a small Delhi study area, runs the
production processing path, and independently recomputes LST/SR/NDVI sample
statistics from raw DN windows for comparison. ``--offline`` builds a tiny
synthetic GeoTIFF fixture in a temp directory instead and runs the same
checks (labelled ``mode="offline"`` in the report; never presented as
genuine data).

Outputs (all small): PNG previews under geospatial/data/previews/ (gitignored)
and a redacted machine report under geospatial/data/manifests/ (committed;
no hrefs, no SAS tokens). Exit code 0 only when every check passes.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from rasterio.transform import from_bounds

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import Settings  # noqa: E402
from app.services.acquisition import (  # noqa: E402
    LANDSAT_COLLECTION,
    SENTINEL2_COLLECTION,
    AcquiredBandAsset,
    AcquiredScene,
    AcquisitionResult,
    BoundingBox,
    RasterBandMetadata,
)
from app.services.planetary_computer import PlanetaryComputerClient  # noqa: E402
from app.services.processing import build_quality_mask, process_acquired_data  # noqa: E402
from app.services.raster import align_to_reference, read_band_window  # noqa: E402
from app.services.zoning import aggregate_zones_from_processed, build_dynamic_zones  # noqa: E402

CITY = "Hauz Khas, New Delhi"
BBOX = BoundingBox(west=77.185, south=28.535, east=77.225, north=28.575)
ROOT = Path(__file__).resolve().parents[2]
MANIFEST_DIR = ROOT / "geospatial" / "data" / "manifests"
PREVIEW_DIR = ROOT / "geospatial" / "data" / "previews"

LST_TOL_C = 0.6
NDVI_TOL = 0.05


def _scene_report(scene: AcquiredScene | None) -> dict[str, Any] | None:
    if scene is None:
        return None
    return {
        "scene_id": scene.scene_id,
        "collection": scene.collection,
        "acquisition_date": scene.acquisition_date,
        "cloud_cover_pct": scene.cloud_cover_pct,
        "platform": scene.platform,
        "supports_thermal": scene.supports_thermal,
        "properties": {
            k: scene.properties.get(k)
            for k in ("s2:processing_baseline", "s2:product_uri", "landsat:product_id")
            if scene.properties.get(k) is not None
        },
        "bands": {
            role: {
                "asset_key": band.asset_key,
                "scale": band.raster.scale,
                "offset": band.raster.offset,
                "nodata": band.raster.nodata,
                "resolution_m": band.raster.resolution_m,
                "data_type": band.raster.data_type,
                "width": band.raster.width,
                "height": band.raster.height,
            }
            for role, band in sorted(scene.bands.items())
        },
    }


def _qa_fractions(acquisition: AcquisitionResult, bbox: BoundingBox) -> dict[str, Any]:
    """Masked-fraction proxies computed straight from QA windows."""
    out: dict[str, Any] = {}
    primary = acquisition.primary_scene
    if "qa" in primary.bands:
        qa_win = read_band_window(primary.bands["qa"], bbox, max_dim=512, is_categorical=True)
        mask = build_quality_mask(qa_win, primary.collection)
        finite = np.isfinite(qa_win.data)
        out["landsat_qa_pixel_invalid_pct"] = round(float(100.0 * (1.0 - mask[finite].mean())), 3) if finite.any() else None
    if "qa_radsat" in primary.bands:
        rad_win = read_band_window(primary.bands["qa_radsat"], bbox, max_dim=512, is_categorical=True)
        finite = np.isfinite(rad_win.data)
        saturated = (np.rint(rad_win.data).astype(np.int64) & 1) == 1
        out["landsat_qa_radsat_saturated_pct"] = round(float(100.0 * saturated[finite].mean()), 3) if finite.any() else None
    out["landsat_qa_radsat_validated"] = "qa_radsat" in primary.bands
    supp = acquisition.supplemental_scene
    if supp is not None and "qa" in supp.bands:
        scl_win = read_band_window(supp.bands["qa"], bbox, max_dim=512, is_categorical=True)
        mask = build_quality_mask(scl_win, supp.collection)
        finite = np.isfinite(scl_win.data)
        out["sentinel2_scl_invalid_pct"] = round(float(100.0 * (1.0 - mask[finite].mean())), 3) if finite.any() else None
    return out


def _independent_recomputation(
    acquisition: AcquisitionResult, bbox: BoundingBox, processed: Any
) -> dict[str, Any]:
    """Manual DN -> LST/SR/NDVI means on the Landsat grid vs pipeline means."""
    primary = acquisition.primary_scene
    optical_scene = (
        acquisition.supplemental_scene
        if acquisition.supplemental_scene is not None
        and processed.science_quality_status == "ok"
        else primary
    )

    def calibrate(role: str, scene: Any) -> tuple[np.ndarray, np.ndarray, Any]:
        band = scene.bands[role]
        win = read_band_window(band, bbox, max_dim=512)
        raw = win.data.astype(np.float64)
        scaled = raw * band.raster.scale + band.raster.offset
        return scaled, win.valid_mask & np.isfinite(scaled), win

    lst_k, thm_mask, _thermal_win = calibrate("thermal", primary)
    lst_c = lst_k - 273.15
    thm_mask &= (lst_c >= -30.0) & (lst_c <= 80.0)
    red, red_mask, red_win = calibrate("red", optical_scene)
    nir, nir_mask, _nir_win = calibrate("nir", optical_scene)
    swir, swir_mask, swir_win = calibrate("swir1", optical_scene)
    if swir.shape != red.shape:
        swir_aligned = align_to_reference(
            swir_win, red_win.crs, red_win.transform, red_win.height, red_win.width, is_categorical=False
        )
        _sb = optical_scene.bands["swir1"]
        swir = swir_aligned.data.astype(np.float64) * _sb.raster.scale + _sb.raster.offset
        swir_mask = swir_aligned.valid_mask & np.isfinite(swir)
    for arr_name in ("red", "nir", "swir"):
        pass  # SR validity band-specific below
    def sr_valid(scaled: np.ndarray, base: np.ndarray) -> np.ndarray:
        raw_ok = base.copy()
        return raw_ok & (scaled >= -0.1) & (scaled <= 1.5)

    red_c = np.clip(red, 0.0, 1.0)
    nir_c = np.clip(nir, 0.0, 1.0)
    swir_c = np.clip(swir, 0.0, 1.0)
    opt_mask = sr_valid(red, red_mask) & sr_valid(nir, nir_mask) & sr_valid(swir, swir_mask)
    denom = nir_c + red_c
    ndvi_mask = opt_mask & (np.abs(denom) > 1e-6)
    ndvi = np.full(red_c.shape, np.nan, dtype=np.float64)
    if ndvi_mask.any():
        ndvi[ndvi_mask] = np.clip((nir_c[ndvi_mask] - red_c[ndvi_mask]) / denom[ndvi_mask], -1.0, 1.0)
        ndvi_mask &= np.isfinite(ndvi)
    d_numer = swir_c - nir_c
    d_denom = swir_c + nir_c
    ndbi_mask = opt_mask & (np.abs(d_denom) > 1e-6)
    ndbi = np.full(swir_c.shape, np.nan, dtype=np.float64)
    if ndbi_mask.any():
        ndbi[ndbi_mask] = np.clip(d_numer[ndbi_mask] / d_denom[ndbi_mask], -1.0, 1.0)
        ndbi_mask &= np.isfinite(ndbi)

    def safe_mean(arr: np.ndarray, mask: np.ndarray) -> float | None:
        return round(float(arr[mask].mean()), 4) if mask.any() else None

    manual_lst = safe_mean(lst_c, thm_mask)
    manual_ndvi = safe_mean(ndvi, ndvi_mask)
    manual_ndbi = safe_mean(ndbi, ndbi_mask)
    d_lst = round(abs(manual_lst - processed.mean_lst_c), 4) if manual_lst is not None else None
    d_ndvi = round(abs(manual_ndvi - processed.mean_ndvi), 4) if manual_ndvi is not None else None
    d_ndbi = round(abs(manual_ndbi - processed.mean_ndbi), 4) if manual_ndbi is not None else None
    return {
        "manual_lst_c_mean": manual_lst,
        "pipeline_lst_c_mean": processed.mean_lst_c,
        "abs_delta_lst_c": d_lst,
        "lst_within_tol_0.6C": bool(d_lst is not None and d_lst <= LST_TOL_C),
        "manual_ndvi_mean": manual_ndvi,
        "pipeline_ndvi_mean": processed.mean_ndvi,
        "abs_delta_ndvi": d_ndvi,
        "ndvi_within_tol_0.05": bool(d_ndvi is not None and d_ndvi <= NDVI_TOL),
        "manual_ndbi_mean": manual_ndbi,
        "pipeline_ndbi_mean": processed.mean_ndbi,
        "abs_delta_ndbi": d_ndbi,
        "note": "Manual means on the Landsat 30 m grid; pipeline means on its processing grid (Sentinel-2 when the supplement is used, thermal bilinearly aligned). Small sensor/grid deltas expected.",
    }


def _write_preview_png(path: Path, array: np.ndarray, vmin: float, vmax: float) -> None:
    scaled = np.clip((array - vmin) / (vmax - vmin), 0.0, 1.0)
    img = np.where(np.isfinite(array), scaled * 255.0, 0.0).astype(np.uint8)
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(path, "w", driver="PNG", height=img.shape[0], width=img.shape[1], count=1, dtype="uint8") as dst:
        dst.write(img, 1)


def _write_mask_preview(path: Path, processed: Any) -> None:
    img = np.zeros(processed.thermal_valid_mask.shape, dtype=np.uint8)
    img[processed.thermal_valid_mask] = 170
    img[processed.optical_valid_mask] = np.maximum(img[processed.optical_valid_mask], 85)
    both = processed.thermal_valid_mask & processed.optical_valid_mask
    img[both] = 255
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(path, "w", driver="PNG", height=img.shape[0], width=img.shape[1], count=1, dtype="uint8") as dst:
        dst.write(img, 1)


# ---------------------------------------------------------------- offline fixture
def _write_geotiff(path: Path, array: np.ndarray, nodata: int) -> str:
    h, w = array.shape
    with rasterio.open(
        path, "w", driver="GTiff", height=h, width=w, count=1, dtype=array.dtype,
        crs="EPSG:4326", transform=from_bounds(77.19, 28.59, 77.25, 28.65, w, h), nodata=nodata,
    ) as dst:
        dst.write(array, 1)
    return str(path)


def _band(role: str, key: str, path: str, scale: float, offset: float, nodata: int, width: int, height: int, res: float) -> AcquiredBandAsset:
    return AcquiredBandAsset(
        role=role, asset_key=key, href=path, signed_href=path, media_type="image/tiff",
        raster=RasterBandMetadata(epsg=4326, crs_wkt=None, width=width, height=height, resolution_m=res,
                                   nodata=nodata, scale=scale, offset=offset, data_type="uint16"),
    )


def _offline_acquisition(tmp: Path) -> tuple[AcquisitionResult, BoundingBox]:
    bbox = BoundingBox(west=77.20, south=28.60, east=77.24, north=28.64)
    qa = np.full((4, 4), 21824, dtype=np.uint16)
    qa[0, :] = 21824 | (1 << 3)  # one cloud row
    radsat = np.zeros((4, 4), dtype=np.uint16)
    radsat[:, :2] = 1  # left half saturated
    landsat = AcquiredScene(
        scene_id="OFFLINE_LANDSAT_FIXTURE", collection=LANDSAT_COLLECTION,
        acquisition_date="2025-05-21T05:24:28Z", cloud_cover_pct=0.0,
        bbox=(77.19, 28.59, 77.25, 28.65), platform="landsat-8", instruments=("oli", "tirs"),
        data_source="offline synthetic fixture (NOT genuine)", supports_thermal=True,
        bands={
            "thermal": _band("thermal", "lwir11", _write_geotiff(tmp / "lwir11.tif", np.full((2, 2), 48025, np.uint16), 0), 0.00341802, 149.0, 0, 2, 2, 100.0),
            "red": _band("red", "red", _write_geotiff(tmp / "red.tif", np.full((4, 4), 10909, np.uint16), 0), 0.0000275, -0.2, 0, 4, 4, 30.0),
            "nir": _band("nir", "nir08", _write_geotiff(tmp / "nir08.tif", np.full((4, 4), 25455, np.uint16), 0), 0.0000275, -0.2, 0, 4, 4, 30.0),
            "swir1": _band("swir1", "swir16", _write_geotiff(tmp / "swir16.tif", np.full((4, 4), 14545, np.uint16), 0), 0.0000275, -0.2, 0, 4, 4, 30.0),
            "qa": _band("qa", "qa_pixel", _write_geotiff(tmp / "qa_pixel.tif", qa, 1), 1.0, 0.0, 1, 4, 4, 30.0),
            "qa_radsat": _band("qa_radsat", "qa_radsat", _write_geotiff(tmp / "qa_radsat.tif", radsat, 0), 1.0, 0.0, 0, 4, 4, 30.0),
        },
    )
    s2 = AcquiredScene(
        scene_id="OFFLINE_S2_FIXTURE", collection=SENTINEL2_COLLECTION,
        acquisition_date="2025-05-23T05:26:49Z", cloud_cover_pct=0.0,
        bbox=(77.19, 28.59, 77.25, 28.65), platform="Sentinel-2B", instruments=("msi",),
        data_source="offline synthetic fixture (NOT genuine)", supports_thermal=False,
        properties={"s2:processing_baseline": "05.11"},
        bands={
            "red": _band("red", "B04", _write_geotiff(tmp / "B04.tif", np.full((4, 4), 2000, np.uint16), 0), 0.0001, -0.1, 0, 4, 4, 10.0),
            "nir": _band("nir", "B08", _write_geotiff(tmp / "B08.tif", np.full((4, 4), 2000, np.uint16), 0), 0.0001, -0.1, 0, 4, 4, 10.0),
            "swir1": _band("swir1", "B11", _write_geotiff(tmp / "B11.tif", np.full((2, 2), 4000, np.uint16), 0), 0.0001, -0.1, 0, 2, 2, 20.0),
            "qa": _band("qa", "SCL", _write_geotiff(tmp / "SCL.tif", np.full((4, 4), 5, np.uint8), 0), 1.0, 0.0, 0, 4, 4, 20.0),
        },
    )
    return AcquisitionResult(city=CITY, aoi_bbox=bbox, requested_start="2025-05-01T00:00:00Z",
                             requested_end="2025-06-01T00:00:00Z", primary_scene=landsat, supplemental_scene=s2), bbox


async def _genuine_acquisition(settings: Settings) -> AcquisitionResult:
    client = PlanetaryComputerClient(settings)
    return await client.acquire(CITY, BBOX)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="synthetic Temp fixture instead of genuine Planetary Computer acquisition")
    args = parser.parse_args()

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    settings = Settings(satellite_provider="planetary_computer", stac_lookback_days=600,
                        stac_timeout_seconds=30, stac_temporal_match_days=7)
    tmp_ctx = tempfile.TemporaryDirectory(prefix="phase22-fixture-") if args.offline else None
    if args.offline:
        acquisition, bbox = _offline_acquisition(Path(tmp_ctx.name))  # type: ignore[union-attr]
    else:
        acquisition = asyncio.run(_genuine_acquisition(settings))
        bbox = BBOX

    processed = process_acquired_data(acquisition)
    recomputation = _independent_recomputation(acquisition, bbox, processed)
    qa_fractions = _qa_fractions(acquisition, bbox)

    zones = build_dynamic_zones(bbox)
    zone_rows: list[dict[str, Any]] = []
    zone_error: str | None = None
    try:
        for z in aggregate_zones_from_processed(processed, zones, min_valid_coverage_pct=settings.min_zone_valid_coverage_pct):
            zone_rows.append({
                "zone_id": z.zone_id, "name": z.name,
                "land_surface_temp_c": z.land_surface_temp_c, "lst_median_c": z.lst_median_c,
                "lst_std_c": z.lst_std_c, "lst_min_c": z.lst_min_c, "lst_max_c": z.lst_max_c,
                "lst_p10_c": z.lst_p10_c, "lst_p90_c": z.lst_p90_c,
                "ndvi": z.ndvi, "ndbi": z.ndbi,
                "vegetation_pct": z.vegetation_pct, "built_up_pct": z.built_up_pct,
                "valid_pixel_pct": z.valid_pixel_pct,
                "valid_pixel_count": z.valid_pixel_count, "thermal_valid_count": z.thermal_valid_count,
                "optical_valid_count": z.optical_valid_count, "zone_pixel_count": z.zone_pixel_count,
            })
    except ValueError as exc:
        zone_error = str(exc)

    preview_names = [f"phase22-{ts}_{kind}.png" for kind in ("lst", "ndvi", "ndbi", "mask")]
    _write_preview_png(PREVIEW_DIR / preview_names[0], processed.lst_c.astype(np.float64), -10.0, 60.0)
    _write_preview_png(PREVIEW_DIR / preview_names[1], processed.ndvi.astype(np.float64), -1.0, 1.0)
    _write_preview_png(PREVIEW_DIR / preview_names[2], processed.ndbi.astype(np.float64), -1.0, 1.0)
    _write_mask_preview(PREVIEW_DIR / preview_names[3], processed)

    lst_finite = processed.lst_c[np.isfinite(processed.lst_c)]
    checks = [
        {"name": "not_synthetic", "passed": processed.is_synthetic is False,
         "detail": f"science_quality_status={processed.science_quality_status}"},
        {"name": "lst_manual_vs_pipeline_within_0.6C", "passed": recomputation["lst_within_tol_0.6C"],
         "detail": f"delta={recomputation['abs_delta_lst_c']}"},
        {"name": "ndvi_manual_vs_pipeline_within_0.05", "passed": recomputation["ndvi_within_tol_0.05"],
         "detail": f"delta={recomputation['abs_delta_ndvi']}"},
        {"name": "lst_values_in_physical_range", "passed": bool(lst_finite.size and lst_finite.min() >= -30.0 and lst_finite.max() <= 80.0),
         "detail": f"min={float(lst_finite.min()):.2f} max={float(lst_finite.max()):.2f}" if lst_finite.size else "no finite lst"},
        {"name": "zones_aggregated", "passed": len(zone_rows) > 0, "detail": zone_error or f"{len(zone_rows)} zones"},
        {"name": "temporal_pair_within_match_window", "passed": processed.temporal_diff_days is None or processed.temporal_diff_days <= settings.stac_temporal_match_days,
         "detail": f"temporal_diff_days={processed.temporal_diff_days} status={processed.science_quality_status}"},
    ]

    report: dict[str, Any] = {
        "phase": "2.2",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "offline" if args.offline else "genuine",
        "genuine_data": not args.offline,
        "city": CITY,
        "bbox": {"west": bbox.west, "south": bbox.south, "east": bbox.east, "north": bbox.north},
        "settings": {"stac_lookback_days": settings.stac_lookback_days, "stac_temporal_match_days": settings.stac_temporal_match_days,
                     "min_zone_valid_coverage_pct": settings.min_zone_valid_coverage_pct, "stac_max_cloud_cover_pct": settings.stac_max_cloud_cover_pct},
        "primary_scene": _scene_report(acquisition.primary_scene),
        "supplemental_scene": _scene_report(acquisition.supplemental_scene),
        "processing": {
            "science_quality_status": processed.science_quality_status,
            "warnings": list(processed.warnings),
            "optical_acquisition_date": processed.optical_acquisition_date,
            "temporal_diff_days": processed.temporal_diff_days,
            "processing_resolution_m": processed.processing_resolution_m,
            "thermal_native_resolution_m": processed.thermal_native_resolution_m,
            "grid_height": processed.height, "grid_width": processed.width,
            "quality_counts": processed.quality_counts,
            "mean_lst_c": processed.mean_lst_c, "mean_ndvi": processed.mean_ndvi, "mean_ndbi": processed.mean_ndbi,
            "vegetation_pct": processed.vegetation_pct, "built_up_pct": processed.built_up_pct,
        },
        "qa_fractions_pct": qa_fractions,
        "independent_recomputation": recomputation,
        "zones": zone_rows,
        "zones_requested": len(zones),
        "zones_excluded": len(zones) - len(zone_rows),
        "previews": preview_names,
        "checks": checks,
        "all_checks_passed": all(c["passed"] for c in checks),
        "note": "Redacted report: no signed hrefs retained. Historical observations for the acquisition dates shown; not current temperature.",
    }
    MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
    manifest_path = MANIFEST_DIR / f"phase22-{ts}.json"
    manifest_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")

    print(f"mode={'offline' if args.offline else 'genuine'} genuine_data={not args.offline}")
    print(f"primary={acquisition.primary_scene.scene_id} date={acquisition.primary_scene.acquisition_date}")
    supp = acquisition.supplemental_scene
    print(f"supplemental={supp.scene_id if supp else None} date={supp.acquisition_date if supp else None}")
    print(f"status={processed.science_quality_status} temporal_diff_days={processed.temporal_diff_days}")
    print(f"mean_lst_c={processed.mean_lst_c} mean_ndvi={processed.mean_ndvi} mean_ndbi={processed.mean_ndbi}")
    print(f"delta_lst_c={recomputation['abs_delta_lst_c']} delta_ndvi={recomputation['abs_delta_ndvi']} delta_ndbi={recomputation['abs_delta_ndbi']}")
    print(f"qa={json.dumps(qa_fractions, sort_keys=True)}")
    print(f"zones_returned={len(zone_rows)} zones_excluded={len(zones) - len(zone_rows)}")
    for c in checks:
        print(f"check {c['name']}: {'PASS' if c['passed'] else 'FAIL'} {c['detail']}")
    print(f"report={manifest_path}")
    print(f"previews={preview_names}")
    if tmp_ctx is not None:
        tmp_ctx.cleanup()
    return 0 if report["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
