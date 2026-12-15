"""Phase 3.3 — Reusable Feature Engineering & Leakage-Safe Preprocessing Pipeline.

Validates zone-level environmental records, enforces physical bounds, preserves
zone identifiers and provenance metadata separately from model feature matrices,
and prepares deterministic feature sets for:
  1. `lst_regression`: predicting `land_surface_temp_c` (thermal target excluded
     from predictors).
  2. `heat_classification`: predicting `priority_level` (excludes target-derived
     scores/labels such as `priority_score`, `priority_level`, `drivers`, and
     `recommendations`).

No model training is performed here; the existing `weighted_rule_based` scoring
pipeline in `app.services.scoring` remains unchanged.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Mapping, Sequence

import numpy as np
import pandas as pd

TaskType = Literal["lst_regression", "heat_classification"]
MissingPolicy = Literal["raise", "drop", "impute_with_indicator"]

CORE_METRIC_BOUNDS: dict[str, tuple[float, float]] = {
    "land_surface_temp_c": (-30.0, 80.0),
    "ndvi": (-1.0, 1.0),
    "ndbi": (-1.0, 1.0),
    "vegetation_pct": (0.0, 100.0),
    "built_up_pct": (0.0, 100.0),
}

WEATHER_BOUNDS: dict[str, tuple[float, float]] = {
    "air_temp_c": (-50.0, 60.0),
    "relative_humidity_pct": (0.0, 100.0),
    "wind_speed_mps": (0.0, 75.0),
}

IDENTIFIER_AND_PROVENANCE_COLS: tuple[str, ...] = (
    "zone_id",
    "id",
    "name",
    "city",
    "data_source",
    "data_quality",
    "acquisition_date",
    "is_synthetic",
)

FORBIDDEN_LEAKAGE_COLS: frozenset[str] = frozenset(
    {
        "priority_score",
        "priority_level",
        "drivers",
        "recommendations",
        "ai_insight",
        "insight_source",
    }
)

RAW_COORDINATE_COLS: frozenset[str] = frozenset(
    {"lat", "lon", "lng", "latitude", "longitude", "centroid_lat", "centroid_lon"}
)

SEASONS: tuple[str, ...] = ("winter", "spring", "summer", "autumn")


class FeatureValidationError(ValueError):
    """Raised when input records fail schema, missing-value, or bounds checks."""


class FeatureLeakageError(ValueError):
    """Raised when a configuration or input would leak targets or identifiers."""


@dataclass(frozen=True)
class FeatureEngineeringConfig:
    """Configuration for leakage-safe feature extraction and preprocessing."""

    task: TaskType = "lst_regression"
    missing_policy: MissingPolicy = "raise"
    scale_features: bool = False
    include_temporal: bool = False
    include_spatial: bool = False
    include_raw_coordinates: bool = False
    include_weather: bool = False
    allow_lst_in_classification: bool = True


@dataclass(frozen=True)
class EngineeredDataset:
    """Output container separating numeric features, optional target, and metadata."""

    X: pd.DataFrame
    y: pd.Series | None
    metadata: pd.DataFrame
    feature_names: list[str]
    task: TaskType
    is_synthetic_only: bool


def _is_finite_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _flatten_record(record: Mapping[str, Any]) -> dict[str, Any]:
    """Normalize either flat zone dicts or nested `ZoneAnalysis`-shaped dicts."""
    flat = dict(record)
    metrics = flat.get("metrics")
    if isinstance(metrics, Mapping):
        for key, val in metrics.items():
            flat.setdefault(key, val)
    if "zone_id" not in flat and "id" in flat:
        flat["zone_id"] = flat["id"]
    return flat


def _validate_single_record(
    raw: Mapping[str, Any],
    index: int,
    required_metrics: Sequence[str],
    missing_policy: MissingPolicy,
) -> tuple[dict[str, Any], list[str]]:
    """Validate schema, numeric types, and physical bounds for one zone record."""
    rec = _flatten_record(raw)
    zone_id = rec.get("zone_id")
    if not isinstance(zone_id, str) or not zone_id.strip():
        raise FeatureValidationError(
            f"Record {index}: 'zone_id' (or 'id') must be a non-empty string."
        )

    name = rec.get("name")
    if not isinstance(name, str) or not name.strip():
        raise FeatureValidationError(
            f"Record {index} ({zone_id}): 'name' must be a non-empty string."
        )

    missing_cols: list[str] = []
    for col in required_metrics:
        val = rec.get(col)
        if val is None or (isinstance(val, float) and math.isnan(val)):
            if missing_policy == "raise":
                raise FeatureValidationError(
                    f"Record {index} ({zone_id}): missing required metric '{col}'."
                )
            missing_cols.append(col)
            rec[col] = np.nan
            continue

        if not _is_finite_number(val):
            raise FeatureValidationError(
                f"Record {index} ({zone_id}): '{col}' must be a finite number, got {val!r}."
            )

        fval = float(val)
        lo, hi = CORE_METRIC_BOUNDS[col]
        if not (lo <= fval <= hi):
            raise FeatureValidationError(
                f"Record {index} ({zone_id}): '{col}'={fval} outside valid bounds [{lo}, {hi}]."
            )
        rec[col] = fval

    veg = rec.get("vegetation_pct")
    built = rec.get("built_up_pct")
    if _is_finite_number(veg) and _is_finite_number(built):
        total = float(veg) + float(built)
        if total > 100.0 + 1e-6:
            raise FeatureValidationError(
                f"Record {index} ({zone_id}): vegetation_pct ({veg}) + built_up_pct ({built}) = {total:.2f}% exceeds 100%."
            )

    return rec, missing_cols


def _parse_temporal_features(acq_date: Any, zone_id: str) -> dict[str, float]:
    """Derive cyclical month/day-of-year and seasonal one-hot indicators."""
    if not isinstance(acq_date, str) or not acq_date.strip():
        raise FeatureValidationError(
            f"Zone '{zone_id}': 'acquisition_date' is required when include_temporal=True."
        )
    normalized = acq_date.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise FeatureValidationError(
            f"Zone '{zone_id}': invalid ISO 'acquisition_date' ({acq_date!r})."
        ) from exc

    month = dt.month
    doy = dt.timetuple().tm_yday
    month_angle = 2.0 * math.pi * (month - 1) / 12.0
    doy_angle = 2.0 * math.pi * (doy - 1) / 365.25

    if month in (12, 1, 2):
        season = "winter"
    elif month in (3, 4, 5):
        season = "spring"
    elif month in (6, 7, 8):
        season = "summer"
    else:
        season = "autumn"

    feats: dict[str, float] = {
        "month_sin": math.sin(month_angle),
        "month_cos": math.cos(month_angle),
        "day_of_year_sin": math.sin(doy_angle),
        "day_of_year_cos": math.cos(doy_angle),
    }
    for s in SEASONS:
        feats[f"season_{s}"] = 1.0 if season == s else 0.0
    return feats


def _ring_area_and_perimeter_km(ring: Sequence[Sequence[float]]) -> tuple[float, float]:
    """Compute approximate planar area (km^2) and perimeter (km) for a GeoJSON ring."""
    if len(ring) < 4:
        raise FeatureValidationError("Polygon ring must contain at least 4 coordinates.")
    lons = np.array([float(pt[0]) for pt in ring], dtype=float)
    lats = np.array([float(pt[1]) for pt in ring], dtype=float)
    if not (np.all(np.isfinite(lons)) and np.all(np.isfinite(lats))):
        raise FeatureValidationError("Polygon coordinates contain non-finite values.")

    mean_lat_rad = math.radians(float(np.mean(lats)))
    km_per_deg_lat = 111.32
    km_per_deg_lon = 111.32 * max(0.01, math.cos(mean_lat_rad))

    xs = (lons - lons[0]) * km_per_deg_lon
    ys = (lats - lats[0]) * km_per_deg_lat

    area = 0.5 * abs(float(np.dot(xs[:-1], ys[1:]) - np.dot(ys[:-1], xs[1:])))
    diffs = np.hypot(np.diff(xs), np.diff(ys))
    perimeter = float(np.sum(diffs))
    return area, perimeter


def _parse_spatial_features(geometry: Any, zone_id: str) -> dict[str, float]:
    """Extract coordinate-free geometric features from GeoJSON Polygon/MultiPolygon."""
    if not isinstance(geometry, Mapping):
        raise FeatureValidationError(
            f"Zone '{zone_id}': GeoJSON 'geometry' is required when include_spatial=True."
        )
    gtype = geometry.get("type")
    coords = geometry.get("coordinates")
    if gtype == "Polygon" and isinstance(coords, Sequence) and coords:
        outer_area, outer_perim = _ring_area_and_perimeter_km(coords[0])
        hole_area = sum(_ring_area_and_perimeter_km(hole)[0] for hole in coords[1:])
        area_km2 = max(0.0, outer_area - hole_area)
        perim_km = outer_perim
    elif gtype == "MultiPolygon" and isinstance(coords, Sequence) and coords:
        area_km2 = 0.0
        perim_km = 0.0
        for poly in coords:
            if not poly:
                continue
            outer_area, outer_perim = _ring_area_and_perimeter_km(poly[0])
            hole_area = sum(_ring_area_and_perimeter_km(hole)[0] for hole in poly[1:])
            area_km2 += max(0.0, outer_area - hole_area)
            perim_km += outer_perim
    else:
        raise FeatureValidationError(
            f"Zone '{zone_id}': unsupported or empty GeoJSON geometry type {gtype!r}."
        )

    compactness = (
        (4.0 * math.pi * area_km2) / (perim_km ** 2) if perim_km > 1e-9 else 0.0
    )
    return {
        "zone_area_km2": area_km2,
        "zone_perimeter_km": perim_km,
        "zone_compactness": min(1.0, max(0.0, compactness)),
    }


def _parse_weather_features(rec: Mapping[str, Any], zone_id: str) -> dict[str, float]:
    """Validate and extract weather features ONLY for non-synthetic observations."""
    if bool(rec.get("is_synthetic", False)):
        raise FeatureLeakageError(
            f"Zone '{zone_id}': weather features cannot be enabled for synthetic data."
        )
    weather = rec.get("weather")
    source = weather if isinstance(weather, Mapping) else rec
    out: dict[str, float] = {}
    for col, (lo, hi) in WEATHER_BOUNDS.items():
        val = source.get(col)
        if not _is_finite_number(val):
            raise FeatureValidationError(
                f"Zone '{zone_id}': missing or invalid weather metric '{col}'."
            )
        fval = float(val)
        if not (lo <= fval <= hi):
            raise FeatureValidationError(
                f"Zone '{zone_id}': weather '{col}'={fval} outside [{lo}, {hi}]."
            )
        out[col] = fval
    return out


class UrbanHeatFeaturePipeline:
    """Leakage-safe fit/transform pipeline for HEATMAP AI tabular ML features."""

    def __init__(self, config: FeatureEngineeringConfig | None = None) -> None:
        self.config = config or FeatureEngineeringConfig()
        self._is_fitted: bool = False
        self._impute_medians: dict[str, float] = {}
        self._scale_means: dict[str, float] = {}
        self._scale_stds: dict[str, float] = {}
        self._feature_columns: list[str] = []

    @property
    def is_fitted(self) -> bool:
        return self._is_fitted

    def _required_input_metrics(self) -> list[str]:
        base = ["ndvi", "ndbi", "vegetation_pct", "built_up_pct"]
        if (
            self.config.task == "heat_classification"
            and self.config.allow_lst_in_classification
        ):
            return ["land_surface_temp_c", *base]
        return base

    def _extract_raw_dataframe(
        self,
        records: Sequence[Mapping[str, Any]],
        *,
        require_target: bool = False,
    ) -> tuple[pd.DataFrame, pd.Series | None, pd.DataFrame]:
        if not records:
            raise FeatureValidationError("Input records sequence must not be empty.")

        req_metrics = self._required_input_metrics()
        feature_rows: list[dict[str, float]] = []
        meta_rows: list[dict[str, Any]] = []
        targets: list[Any] = []
        target_col = (
            "land_surface_temp_c"
            if self.config.task == "lst_regression"
            else "priority_level"
        )

        for idx, raw in enumerate(records):
            rec, missing_cols = _validate_single_record(
                raw, idx, req_metrics, self.config.missing_policy
            )
            if missing_cols and self.config.missing_policy == "drop":
                continue

            zone_id = str(rec["zone_id"])
            veg = rec["vegetation_pct"]
            built = rec["built_up_pct"]
            ndvi = rec["ndvi"]
            ndbi = rec["ndbi"]

            feats: dict[str, float] = {
                "ndvi": ndvi,
                "ndbi": ndbi,
                "vegetation_pct": veg,
                "built_up_pct": built,
                "vegetation_deficit_pct": (100.0 - veg) if pd.notna(veg) else np.nan,
                "other_cover_pct": (
                    max(0.0, 100.0 - veg - built)
                    if pd.notna(veg) and pd.notna(built)
                    else np.nan
                ),
                "built_to_veg_ratio": (
                    built / (veg + 1.0) if pd.notna(veg) and pd.notna(built) else np.nan
                ),
                "ndbi_ndvi_diff": (
                    ndbi - ndvi if pd.notna(ndbi) and pd.notna(ndvi) else np.nan
                ),
            }

            if (
                self.config.task == "heat_classification"
                and self.config.allow_lst_in_classification
            ):
                feats["land_surface_temp_c"] = rec["land_surface_temp_c"]

            if self.config.missing_policy == "impute_with_indicator":
                for col in req_metrics:
                    feats[f"{col}_is_missing"] = 1.0 if col in missing_cols else 0.0

            if self.config.include_temporal:
                feats.update(_parse_temporal_features(rec.get("acquisition_date"), zone_id))

            if self.config.include_spatial:
                feats.update(_parse_spatial_features(rec.get("geometry"), zone_id))

            if self.config.include_raw_coordinates:
                lat = rec.get("centroid_lat", rec.get("lat"))
                lon = rec.get("centroid_lon", rec.get("lon"))
                if not (_is_finite_number(lat) and _is_finite_number(lon)):
                    raise FeatureValidationError(
                        f"Zone '{zone_id}': raw coordinates requested but missing/invalid."
                    )
                feats["centroid_lat"] = float(lat)
                feats["centroid_lon"] = float(lon)

            if self.config.include_weather:
                feats.update(_parse_weather_features(rec, zone_id))

            # Explicit leakage guard on output feature keys
            overlap_forbidden = set(feats.keys()) & FORBIDDEN_LEAKAGE_COLS
            if overlap_forbidden:
                raise FeatureLeakageError(
                    f"Target-derived columns leaked into features: {sorted(overlap_forbidden)}"
                )
            if self.config.task == "lst_regression" and "land_surface_temp_c" in feats:
                raise FeatureLeakageError(
                    "Regression target 'land_surface_temp_c' must not be in regression features."
                )
            if not self.config.include_raw_coordinates:
                coord_leak = set(feats.keys()) & RAW_COORDINATE_COLS
                if coord_leak:
                    raise FeatureLeakageError(
                        f"Raw coordinates leaked into features: {sorted(coord_leak)}"
                    )

            feature_rows.append(feats)
            meta_rows.append(
                {
                    "zone_id": zone_id,
                    "name": rec["name"],
                    "city": rec.get("city"),
                    "data_source": rec.get("data_source"),
                    "data_quality": rec.get("data_quality"),
                    "acquisition_date": rec.get("acquisition_date"),
                    "is_synthetic": bool(rec.get("is_synthetic", False)),
                }
            )

            tval = rec.get(target_col)
            if require_target and tval is None:
                raise FeatureValidationError(
                    f"Zone '{zone_id}': required target '{target_col}' is missing."
                )
            targets.append(tval)

        if not feature_rows:
            raise FeatureValidationError(
                "All records were dropped due to missing values under missing_policy='drop'."
            )

        X = pd.DataFrame(feature_rows)
        metadata = pd.DataFrame(meta_rows)
        y = (
            pd.Series(targets, name=target_col)
            if any(v is not None for v in targets)
            else None
        )
        return X, y, metadata

    def fit(self, records: Sequence[Mapping[str, Any]]) -> "UrbanHeatFeaturePipeline":
        """Fit imputation medians and scaling parameters on training data only."""
        X, _, _ = self._extract_raw_dataframe(records, require_target=False)

        self._impute_medians = {}
        if self.config.missing_policy == "impute_with_indicator":
            for col in X.columns:
                if col.endswith("_is_missing"):
                    continue
                med = float(X[col].median(skipna=True))
                if not math.isfinite(med):
                    raise FeatureValidationError(
                        f"Cannot fit median imputer for column '{col}': all values are NaN."
                    )
                self._impute_medians[col] = med
            X = X.fillna(self._impute_medians)

        self._scale_means = {}
        self._scale_stds = {}
        if self.config.scale_features:
            for col in X.columns:
                if col.endswith("_is_missing") or col.startswith("season_"):
                    continue
                mean = float(X[col].mean())
                std = float(X[col].std(ddof=0))
                self._scale_means[col] = mean
                self._scale_stds[col] = std if std > 1e-12 else 1.0

        self._feature_columns = list(X.columns)
        self._is_fitted = True
        return self

    def transform(
        self,
        records: Sequence[Mapping[str, Any]],
        *,
        require_target: bool = False,
    ) -> EngineeredDataset:
        """Transform records using fitted training statistics (no target/test leakage)."""
        needs_fit = (
            self.config.scale_features
            or self.config.missing_policy == "impute_with_indicator"
        )
        if needs_fit and not self._is_fitted:
            raise RuntimeError(
                "Pipeline must be fit on training records before calling transform()."
            )

        X, y, metadata = self._extract_raw_dataframe(
            records, require_target=require_target
        )

        if self.config.missing_policy == "impute_with_indicator":
            X = X.fillna(self._impute_medians)

        if self.config.scale_features:
            for col, mean in self._scale_means.items():
                if col in X.columns:
                    X[col] = (X[col] - mean) / self._scale_stds[col]

        if self._is_fitted:
            X = X[self._feature_columns]

        is_synthetic_only = bool(metadata["is_synthetic"].all())
        return EngineeredDataset(
            X=X,
            y=y,
            metadata=metadata,
            feature_names=list(X.columns),
            task=self.config.task,
            is_synthetic_only=is_synthetic_only,
        )

    def fit_transform(
        self,
        records: Sequence[Mapping[str, Any]],
        *,
        require_target: bool = False,
    ) -> EngineeredDataset:
        """Fit on training records and return transformed training dataset."""
        return self.fit(records).transform(records, require_target=require_target)
