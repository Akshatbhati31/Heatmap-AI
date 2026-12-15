from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from app.services.dataset_ingestion import (
    ColumnMapping,
    DatasetIngestionError,
    IngestionConfig,
    ingest_zone_observations,
)
from app.services.dataset_splitting import (
    DatasetSplitError,
    SplitConfig,
    split_and_preprocess,
    split_dataset,
)
from app.services.feature_engineering import FeatureEngineeringConfig


def _sample_delhi_observations() -> list[dict]:
    """Small synthetic fixture mimicking repeated 100m Delhi grid observations."""
    return [
        {
            "zone_id": "delhi_r001_c001",
            "spatial_block_id": "block_nw",
            "city": "Delhi",
            "geometry": "POLYGON ((77.10 28.60, 77.101 28.60, 77.101 28.601, 77.10 28.601, 77.10 28.60))",
            "acquisition_date": "2023-05-10T05:10:00+00:00",
            "land_surface_temp_c": 41.5,
            "ndvi": 0.12,
            "ndbi": 0.44,
            "vegetation_pct": 14.0,
            "built_up_pct": 76.0,
            "valid_pixel_coverage": 0.92,
            "is_synthetic": False,
            "data_source": "Landsat C2 L2",
            "scene_id": "LC08_L2SP_146040_20230510",
        },
        {
            "zone_id": "delhi_r001_c001",
            "spatial_block_id": "block_nw",
            "city": "Delhi",
            "geometry": "POLYGON ((77.10 28.60, 77.101 28.60, 77.101 28.601, 77.10 28.601, 77.10 28.60))",
            "acquisition_date": "2025-05-15T05:10:00+00:00",
            "land_surface_temp_c": 42.1,
            "ndvi": 0.11,
            "ndbi": 0.46,
            "vegetation_pct": 13.0,
            "built_up_pct": 78.0,
            "valid_pixel_coverage": 0.88,
            "is_synthetic": False,
            "data_source": "Landsat C2 L2",
            "scene_id": "LC09_L2SP_146040_20250515",
        },
        {
            "zone_id": "delhi_r010_c010",
            "spatial_block_id": "block_se",
            "city": "Delhi",
            "geometry": "POLYGON ((77.25 28.52, 77.251 28.52, 77.251 28.521, 77.25 28.521, 77.25 28.52))",
            "acquisition_date": "2023-05-10T05:10:00+00:00",
            "land_surface_temp_c": 35.4,
            "ndvi": 0.46,
            "ndbi": 0.08,
            "vegetation_pct": 52.0,
            "built_up_pct": 30.0,
            "valid_pixel_coverage": 0.95,
            "is_synthetic": False,
            "data_source": "Landsat C2 L2",
            "scene_id": "LC08_L2SP_146040_20230510",
        },
        {
            "zone_id": "delhi_r010_c010",
            "spatial_block_id": "block_se",
            "city": "Delhi",
            "geometry": "POLYGON ((77.25 28.52, 77.251 28.52, 77.251 28.521, 77.25 28.521, 77.25 28.52))",
            "acquisition_date": "2025-05-15T05:10:00+00:00",
            "land_surface_temp_c": 36.0,
            "ndvi": 0.44,
            "ndbi": 0.10,
            "vegetation_pct": 50.0,
            "built_up_pct": 32.0,
            "valid_pixel_coverage": 0.90,
            "is_synthetic": False,
            "data_source": "Landsat C2 L2",
            "scene_id": "LC09_L2SP_146040_20250515",
        },
    ]


def test_csv_and_mock_parquet_ingestion_repeated_zones(tmp_path: Path) -> None:
    df = pd.DataFrame(_sample_delhi_observations())
    csv_path = tmp_path / "delhi_sample.csv"
    df.to_csv(csv_path, index=False)

    report = ingest_zone_observations(csv_path)
    assert report.total_rows == 4
    assert report.accepted_rows == 4
    assert report.unique_zones == 2
    assert report.unique_dates == 2
    assert report.real_rows == 4
    assert report.synthetic_rows == 0

    pq_path = tmp_path / "delhi_sample.parquet"
    pq_path.write_bytes(b"PAR1")
    pq_report = ingest_zone_observations(pq_path, parquet_reader=lambda _: df)
    assert pq_report.accepted_rows == 4


def test_column_mapping_and_low_coverage_filtering() -> None:
    rows = _sample_delhi_observations()
    rows[0]["valid_pixel_coverage"] = 0.25  # Below default 0.50 threshold
    df = pd.DataFrame(rows).rename(
        columns={"scene_id": "landsat_scene_id", "valid_pixel_coverage": "valid_frac"}
    )
    cfg = IngestionConfig(
        min_valid_pixel_coverage=0.5,
        column_mapping=ColumnMapping(
            aliases={"landsat_scene_id": "scene_id", "valid_frac": "valid_pixel_coverage"}
        ),
    )
    report = ingest_zone_observations(df, cfg)
    assert report.total_rows == 4
    assert report.rejected_low_coverage == 1
    assert report.accepted_rows == 3


@pytest.mark.parametrize(
    ("field", "bad_value"),
    [
        ("zone_id", ""),
        ("geometry", None),
        ("acquisition_date", "not-a-date"),
        ("land_surface_temp_c", 99.0),
        ("ndvi", 1.5),
        ("ndbi", -1.2),
        ("vegetation_pct", -5.0),
        ("built_up_pct", 101.0),
        ("valid_pixel_coverage", 1.5),
        ("is_synthetic", True),
        ("data_source", ""),
        ("scene_id", ""),
    ],
)
def test_ingestion_rejects_invalid_fields(field: str, bad_value: object) -> None:
    df = pd.DataFrame(_sample_delhi_observations())
    df.loc[0, field] = bad_value
    with pytest.raises(DatasetIngestionError):
        ingest_zone_observations(df, IngestionConfig(allow_synthetic=False))


def test_duplicate_zone_date_rejected() -> None:
    rows = _sample_delhi_observations()
    rows[1]["acquisition_date"] = rows[0]["acquisition_date"]
    with pytest.raises(DatasetIngestionError, match="duplicate observation"):
        ingest_zone_observations(pd.DataFrame(rows))


def test_spatial_block_and_spatial_temporal_with_repeated_zones() -> None:
    report = ingest_zone_observations(pd.DataFrame(_sample_delhi_observations()))
    records = report.records

    # Spatial block split keeps all 2 dates of each zone together
    sb = split_dataset(
        records,
        SplitConfig(strategy="spatial_block", allow_synthetic=False),
    )
    assert not (
        {r["zone_id"] for r in sb.train_records}
        & {r["zone_id"] for r in sb.test_records}
    )
    assert not (
        set(sb.train_summary.geographic_groups)
        & set(sb.test_summary.geographic_groups)
    )

    # Combined spatial-temporal holdout isolates both block and future date
    st_res, train_ds, test_ds = split_and_preprocess(
        records,
        SplitConfig(
            strategy="spatial_temporal_holdout",
            group_col="spatial_block_id",
            holdout_cities=("block_se",),
            cutoff_date="2024-01-01T00:00:00+00:00",
            allow_synthetic=False,
        ),
        FeatureEngineeringConfig(task="lst_regression", scale_features=True),
        require_target=True,
    )
    assert len(train_ds.X) == 1
    assert len(test_ds.X) == 1
    assert st_res.train_summary.date_range[1] < st_res.test_summary.date_range[0]
    assert "land_surface_temp_c" not in train_ds.X.columns

    # Missing spatial_block_id must raise rather than silently falling back
    broken = [dict(r) for r in records]
    broken[0]["spatial_block_id"] = ""
    with pytest.raises(DatasetSplitError, match="refusing to fall back to random"):
        split_dataset(broken, SplitConfig(strategy="spatial_block"))


def test_multicity_zone_id_collision_prevention() -> None:
    rows = _sample_delhi_observations()[:2]
    mumbai_row = dict(rows[0])
    mumbai_row["city"] = "Mumbai"
    # Same zone_id and acquisition_date as Delhi row, different city -> must not collide
    report = ingest_zone_observations(
        pd.DataFrame([rows[0], mumbai_row]),
        IngestionConfig(require_city=True),
    )
    assert report.accepted_rows == 2
    assert report.unique_zones == 2
    assert report.unique_cities == ["Delhi", "Mumbai"]

    no_city = dict(rows[0])
    no_city["city"] = ""
    with pytest.raises(DatasetIngestionError, match="'city' is required"):
        ingest_zone_observations(pd.DataFrame([no_city]), IngestionConfig(require_city=True))
