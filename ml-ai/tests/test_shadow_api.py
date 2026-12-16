from __future__ import annotations

import json
import logging
from pathlib import Path

import joblib
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import app
from app.services.meteorological_features import MET_FEATURE_NAMES
from app.services.shadow_ml import ShadowMLService, get_process_rss_mb


EXPECTED_27_FEATURES = [
    "ndvi",
    "ndbi",
    "vegetation_pct",
    "built_up_pct",
    "vegetation_deficit_pct",
    "other_cover_pct",
    "built_to_veg_ratio",
    "ndbi_ndvi_diff",
    "month_sin",
    "month_cos",
    "day_of_year_sin",
    "day_of_year_cos",
    "season_winter",
    "season_spring",
    "season_summer",
    "season_autumn",
    *MET_FEATURE_NAMES,
]


class _MockOrderCheckingModel:
    """Mock estimator that records column order and returns deterministic LST."""

    def __init__(self) -> None:
        self.seen_columns: list[str] | None = None

    def predict(self, X) -> np.ndarray:
        self.seen_columns = list(X.columns)
        return np.full(len(X), 38.45, dtype=float)


def _valid_lst_payload() -> dict:
    return {
        "city": "Delhi",
        "zones": [
            {
                "zone_id": "delhi_1km_r010_c010",
                "acquisition_date": "2025-05-15T05:18:00+00:00",
                "ndvi": 0.14,
                "ndbi": 0.41,
                "vegetation_pct": 18.0,
                "built_up_pct": 72.0,
                "is_synthetic": False,
                "meteorology": {
                    "met_air_temp_c": 35.0,
                    "met_dewpoint_c": 14.0,
                    "met_relative_humidity_pct": 28.5,
                    "met_solar_rad_wm2": 750.0,
                    "met_surface_pressure_hpa": 984.0,
                    "met_wind_speed_mps": 2.8,
                    "met_wind_u10_mps": -2.0,
                    "met_wind_v10_mps": -1.9,
                    "met_precip_24h_mm": 0.0,
                    "met_air_temp_24h_mean_c": 31.2,
                    "met_diurnal_temp_range_24h_c": 11.4,
                },
            }
        ],
    }


def _valid_heat_risk_payload() -> dict:
    return {
        "zones": [
            {
                "zone_id": "delhi_1km_r010_c010",
                "land_surface_temp_c": 42.1,
                "ndvi": 0.14,
                "ndbi": 0.41,
                "vegetation_pct": 18.0,
                "built_up_pct": 72.0,
                "scene_mean_lst_c": 37.0,
                "lst_source": "observed_satellite",
            }
        ]
    }


def test_shadow_disabled_by_default() -> None:
    svc = ShadowMLService()
    svc.initialize(Settings(shadow_ml_enabled=False))
    app.state.shadow_ml = svc

    client = TestClient(app)
    h = client.get("/api/v1/shadow/health")
    assert h.status_code == 200
    body = h.json()
    assert body["enabled"] is False
    assert body["lst_model_loaded"] is False
    assert body["experimental"] is True

    r_lst = client.post("/api/v1/shadow/lst-estimate", json=_valid_lst_payload())
    assert r_lst.status_code == 503

    r_hr = client.post("/api/v1/shadow/heat-risk", json=_valid_heat_risk_payload())
    assert r_hr.status_code == 503


def test_shadow_missing_and_corrupt_artifact_do_not_break_startup(tmp_path: Path) -> None:
    svc = ShadowMLService()
    missing_path = tmp_path / "does_not_exist.joblib"
    svc.initialize(
        Settings(
            shadow_ml_enabled=True,
            shadow_api_token="test-shadow-secret",
            shadow_model_path=str(missing_path),
        )
    )
    assert svc.state.enabled is True
    assert svc.state.lst_model_loaded is False
    assert "does_not_exist" not in (svc.state.unavailable_reason or "")

    corrupt_path = tmp_path / "corrupt.joblib"
    corrupt_path.write_bytes(b"not a joblib archive")
    svc.initialize(
        Settings(
            shadow_ml_enabled=True,
            shadow_api_token="test-shadow-secret",
            shadow_model_path=str(corrupt_path),
        )
    )
    assert svc.state.lst_model_loaded is False

    app.state.shadow_ml = svc
    client = TestClient(app)
    resp = client.post(
        "/api/v1/shadow/lst-estimate",
        json=_valid_lst_payload(),
        headers={"Authorization": "Bearer test-shadow-secret"},
    )
    assert resp.status_code == 503
    assert "corrupt.joblib" not in resp.json()["detail"]


def test_shadow_lst_estimate_feature_order_and_validation(tmp_path: Path) -> None:
    mock_est = _MockOrderCheckingModel()
    reversed_features = list(reversed(EXPECTED_27_FEATURES))
    art_path = tmp_path / "mock_lst.joblib"
    joblib.dump(
        {
            "model_version": "mock_delhi_lst_v1_experimental",
            "pipeline": mock_est,
            "feature_names": reversed_features,
            "conformal_calibration": {"q90_global_c": 5.5},
        },
        art_path,
    )

    svc = ShadowMLService()
    svc.initialize(
        Settings(
            shadow_ml_enabled=True,
            shadow_api_token="test-shadow-secret",
            shadow_model_path=str(art_path),
        )
    )
    app.state.shadow_ml = svc
    client = TestClient(app)
    auth = {"Authorization": "Bearer test-shadow-secret"}

    h = client.get("/api/v1/shadow/health").json()
    assert h["enabled"] is True
    assert h["lst_model_loaded"] is True
    assert h["model_version"] == "mock_delhi_lst_v1_experimental"

    r = client.post("/api/v1/shadow/lst-estimate", json=_valid_lst_payload(), headers=auth)
    assert r.status_code == 200
    body = r.json()
    assert body["is_experimental"] is True
    assert body["eligible_for_production"] is False
    assert body["model_version"] == "mock_delhi_lst_v1_experimental"
    res0 = body["results"][0]
    assert res0["estimated_lst_c"] == 38.45
    assert res0["unit"] == "°C"
    assert res0["is_observed_satellite"] is False
    assert res0["uncertainty_90_interval_c"] == [32.95, 43.95]
    assert res0["uncertainty_method"] == "global_split_conformal"
    # Verify exact model feature ordering was respected on the loaded pipeline
    assert svc.state.pipeline.seen_columns == reversed_features

    # Missing ERA5 meteorology -> 422
    no_met = _valid_lst_payload()
    del no_met["zones"][0]["meteorology"]
    assert client.post("/api/v1/shadow/lst-estimate", json=no_met, headers=auth).status_code == 422

    # Out-of-range NDVI -> 422
    bad_ndvi = _valid_lst_payload()
    bad_ndvi["zones"][0]["ndvi"] = 1.5
    assert client.post("/api/v1/shadow/lst-estimate", json=bad_ndvi, headers=auth).status_code == 422

    # Synthetic flag -> 422
    syn = _valid_lst_payload()
    syn["zones"][0]["is_synthetic"] = True
    assert client.post("/api/v1/shadow/lst-estimate", json=syn, headers=auth).status_code == 422

    # Unexpected extra field -> 422
    extra = _valid_lst_payload()
    extra["unexpected"] = 123
    assert client.post("/api/v1/shadow/lst-estimate", json=extra, headers=auth).status_code == 422


def test_shadow_heat_risk_endpoint_and_separation(tmp_path: Path) -> None:
    svc = ShadowMLService()
    svc.initialize(
        Settings(
            shadow_ml_enabled=True,
            shadow_api_token="test-shadow-secret",
            shadow_model_path=str(tmp_path / "none.joblib"),
        )
    )
    app.state.shadow_ml = svc
    client = TestClient(app)

    r = client.post(
        "/api/v1/shadow/heat-risk",
        json=_valid_heat_risk_payload(),
        headers={"X-Shadow-Token": "test-shadow-secret"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["is_experimental"] is True
    assert body["eligible_for_production"] is False
    assert body["risk_model_label"] == "experimental_surface_heat_proxy"
    z0 = body["results"][0]
    assert z0["surface_heat_intensity"]["status"] == "available"
    assert z0["urban_heat_vulnerability_proxy"]["status"] == "complete"
    assert z0["population_exposure"]["status"] == "unavailable"
    assert z0["population_exposure"]["exposure_index"] is None


def test_shadow_authentication_and_docker_config(tmp_path: Path) -> None:
    # 1. Enabled without SHADOW_API_TOKEN configured -> fail closed (503)
    svc_no_tok = ShadowMLService()
    svc_no_tok.initialize(
        Settings(
            shadow_ml_enabled=True,
            shadow_api_token="",
            shadow_model_path=str(tmp_path / "none.joblib"),
        )
    )
    app.state.shadow_ml = svc_no_tok
    client = TestClient(app)
    assert client.post("/api/v1/shadow/heat-risk", json=_valid_heat_risk_payload()).status_code == 503

    # 2. Enabled with SHADOW_API_TOKEN -> missing/invalid token returns 401, valid returns 200
    svc_tok = ShadowMLService()
    svc_tok.initialize(
        Settings(
            shadow_ml_enabled=True,
            shadow_api_token="strong-secret-token",
            shadow_model_path=str(tmp_path / "none.joblib"),
        )
    )
    app.state.shadow_ml = svc_tok
    assert client.post("/api/v1/shadow/heat-risk", json=_valid_heat_risk_payload()).status_code == 401
    assert (
        client.post(
            "/api/v1/shadow/heat-risk",
            json=_valid_heat_risk_payload(),
            headers={"Authorization": "Bearer wrong-token"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/shadow/heat-risk",
            json=_valid_heat_risk_payload(),
            headers={"Authorization": "Bearer strong-secret-token"},
        ).status_code
        == 200
    )
    # Production /health remains unaffected without shadow token
    assert client.get("/health").status_code == 200

        # 3. Verify isolated shadow Dockerfile & .dockerignore configuration
    ml_root = Path(__file__).resolve().parents[1]
    shadow_dockerfile_txt = (
        ml_root / "Dockerfile.shadow"
    ).read_text(encoding="utf-8")
    dockerignore_txt = (ml_root / ".dockerignore").read_text(encoding="utf-8")

    assert "SHADOW_ML_ENABLED=false" in shadow_dockerfile_txt
    assert (
        "SHADOW_MODEL_PATH=models/experimental/delhi_lst_v1/"
        "D_surface_era5_xgb.joblib"
    ) in shadow_dockerfile_txt
    assert "D_surface_era5_xgb.joblib" in shadow_dockerfile_txt
    assert "D_surface_era5_xgb.meta.json" in shadow_dockerfile_txt
    assert "--workers" in shadow_dockerfile_txt
    assert "data/" in dockerignore_txt


def test_dual_model_selection_and_no_silent_fallback(tmp_path: Path) -> None:
    ml_root = Path(__file__).resolve().parents[1]
    models_dir = ml_root / "models" / "experimental" / "delhi_lst_v1"

    # Verify committed artifacts and metadata.
    # RF binary is intentionally excluded from Git due to its size.
    for fname in (
        "B_surface_era5_rf.meta.json",
        "D_surface_era5_xgb.joblib",
        "D_surface_era5_xgb.meta.json",
    ):
        assert (models_dir / fname).exists(), f"Missing preserved artifact/meta: {fname}"

    # 1. Select XGBoost via SHADOW_MODEL_PATH and verify health + inference identity
    svc_xgb = ShadowMLService()
    svc_xgb.initialize(
        Settings(
            shadow_ml_enabled=True,
            shadow_api_token="dual-model-token",
            shadow_model_path="models/experimental/delhi_lst_v1/D_surface_era5_xgb.joblib",
        )
    )
    app.state.shadow_ml = svc_xgb
    client = TestClient(app)

    h = client.get("/api/v1/shadow/health")
    assert h.status_code == 200
    h_body = h.json()
    assert h_body["lst_model_loaded"] is True
    assert h_body["model_identifier"] == "D_surface_era5_xgb"
    assert h_body["model_version"] == "delhi_lst_xgb_era5_v1_experimental"
    assert "XGBRegressor" in (h_body["model_type"] or "")
    assert h_body["selected_model_path"] == "models/experimental/delhi_lst_v1/D_surface_era5_xgb.joblib"

    r = client.post(
        "/api/v1/shadow/lst-estimate",
        json=_valid_lst_payload(),
        headers={"Authorization": "Bearer dual-model-token"},
    )
    assert r.status_code == 200
    r_body = r.json()
    assert r_body["model_identifier"] == "D_surface_era5_xgb"
    assert r_body["model_version"] == "delhi_lst_xgb_era5_v1_experimental"
    assert "D_surface_era5_xgb" in r_body["limitations"][0]

    # 2. Metadata feature mismatch must fail closed without silently switching models
    bad_art = tmp_path / "B_surface_era5_rf.joblib"
    bad_meta = tmp_path / "B_surface_era5_rf.meta.json"
    joblib.dump(
        {
            "model_version": "delhi_lst_rf_era5_v1_experimental",
            "pipeline": _MockOrderCheckingModel(),
            "feature_names": EXPECTED_27_FEATURES,
        },
        bad_art,
    )
    bad_meta.write_text(
        json.dumps(
            {
                "model_version": "delhi_lst_rf_era5_v1_experimental",
                "feature_names": list(reversed(EXPECTED_27_FEATURES)),
            }
        ),
        encoding="utf-8",
    )
    svc_bad = ShadowMLService()
    svc_bad.initialize(
        Settings(
            shadow_ml_enabled=True,
            shadow_api_token="dual-model-token",
            shadow_model_path=str(bad_art),
        )
    )
    assert svc_bad.state.lst_model_loaded is False
    assert svc_bad.state.pipeline is None
    assert svc_bad.state.model_identifier is None

    # 3. Missing SHADOW_MODEL_PATH must fail closed and never silently fall back
    svc_missing = ShadowMLService()
    svc_missing.initialize(
        Settings(
            shadow_ml_enabled=True,
            shadow_api_token="dual-model-token",
            shadow_model_path=str(tmp_path / "nonexistent_model.joblib"),
        )
    )
    assert svc_missing.state.lst_model_loaded is False
    assert svc_missing.state.pipeline is None


def test_shadow_render_deployment_configs() -> None:
    ml_root = Path(__file__).resolve().parents[1]
    repo_root = ml_root.parent

    shadow_df = (ml_root / "Dockerfile.shadow").read_text(encoding="utf-8")
    assert "SHADOW_ML_ENABLED=false" in shadow_df
    assert "SHADOW_MODEL_PATH=models/experimental/delhi_lst_v1/D_surface_era5_xgb.joblib" in shadow_df
    assert "D_surface_era5_xgb.joblib" in shadow_df
    assert "D_surface_era5_xgb.meta.json" in shadow_df
    assert "B_surface_era5_rf.joblib" not in shadow_df.split("COPY models/")[1]
    assert "--workers 1" in shadow_df

    render_yaml = (repo_root / "render.shadow.yaml").read_text(encoding="utf-8")
    assert "plan: free" in render_yaml
    assert "rootDir: ml-ai" in render_yaml
    assert "dockerfilePath: ./Dockerfile.shadow" in render_yaml
    assert 'value: "false"' in render_yaml
    assert "models/experimental/delhi_lst_v1/D_surface_era5_xgb.joblib" in render_yaml
    assert "SHADOW_API_TOKEN" in render_yaml
    assert "sync: false" in render_yaml


def test_memory_diagnostic_helper_and_lifecycle_logs(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    # 1. Linux /proc/self/status VmRSS parsing
    fake_proc = tmp_path / "proc_status"
    fake_proc.write_text("Name:\tuvicorn\nVmRSS:\t  307200 kB\nThreads:\t1\n", encoding="utf-8")
    assert get_process_rss_mb(fake_proc) == 300.0

    # 2. Safe fallback when /proc/self/status does not exist
    fallback_rss = get_process_rss_mb(tmp_path / "missing_proc_status")
    assert fallback_rss is None or (isinstance(fallback_rss, float) and fallback_rss > 0.0)

    # 3. Lifecycle logging: before_shadow_init, after_shadow_init, and single after_first_inference
    art_path = tmp_path / "mock_model.joblib"
    joblib.dump(
        {
            "model_version": "mock_v1",
            "pipeline": _MockOrderCheckingModel(),
            "feature_names": EXPECTED_27_FEATURES,
        },
        art_path,
    )
    secret_token = "super-secret-shadow-token-123"
    svc = ShadowMLService()

    with caplog.at_level(logging.INFO, logger="app.services.shadow_ml"):
        svc.initialize(
            Settings(
                shadow_ml_enabled=True,
                shadow_api_token=secret_token,
                shadow_model_path=str(art_path),
            )
        )
        app.state.shadow_ml = svc
        client = TestClient(app)
        headers = {"Authorization": f"Bearer {secret_token}"}
        assert client.post("/api/v1/shadow/lst-estimate", json=_valid_lst_payload(), headers=headers).status_code == 200
        assert client.post("/api/v1/shadow/lst-estimate", json=_valid_lst_payload(), headers=headers).status_code == 200

    diag_logs = [rec.getMessage() for rec in caplog.records if "[MEMORY_DIAGNOSTIC]" in rec.getMessage()]
    assert any("stage=before_shadow_init" in msg for msg in diag_logs)
    assert any("stage=after_shadow_init" in msg and "model=mock_model" in msg for msg in diag_logs)
    first_infer_logs = [msg for msg in diag_logs if "stage=after_first_inference" in msg]
    assert len(first_infer_logs) == 1
    assert all(secret_token not in msg for msg in diag_logs)


def test_startup_memory_diagnostics_emitted_when_shadow_disabled(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Regression: startup [MEMORY_DIAGNOSTIC] logs must emit at INFO even when SHADOW_ML_ENABLED=false."""
    import app.main as app_main

    app_logger = logging.getLogger("app")
    assert app_logger.getEffectiveLevel() <= logging.INFO

    svc = ShadowMLService()
    app.state.shadow_ml = svc

    with caplog.at_level(logging.INFO, logger="app.services.shadow_ml"):
        with TestClient(app_main.app) as client:
            assert client.get("/health").status_code == 200

    diag_logs = [rec.getMessage() for rec in caplog.records if "[MEMORY_DIAGNOSTIC]" in rec.getMessage()]
    assert any("stage=before_shadow_init" in msg and "model=none" in msg for msg in diag_logs)
    assert any("stage=after_shadow_init" in msg and "model=none" in msg for msg in diag_logs)


def test_shadow_heat_risk_uncertainty_propagation_endpoint(tmp_path: Path) -> None:
    svc = ShadowMLService()
    svc.initialize(
        Settings(
            shadow_ml_enabled=True,
            shadow_api_token="heat-risk-unc-token",
            shadow_model_path=str(tmp_path / "none.joblib"),
        )
    )
    app.state.shadow_ml = svc
    client = TestClient(app)
    headers = {"Authorization": "Bearer heat-risk-unc-token"}

    # 1. Backward compatible when uncertainty omitted
    r_compat = client.post("/api/v1/shadow/heat-risk", json=_valid_heat_risk_payload(), headers=headers)
    assert r_compat.status_code == 200
    p_compat = r_compat.json()["results"][0]["urban_heat_vulnerability_proxy"]
    assert p_compat["uncertainty_propagated"] is False
    assert p_compat["classification_stability"] is None

    # 2. Valid model_estimated + interval -> propagated bounds & population_exposure still unavailable
    valid_unc_payload = {
        "zones": [
            {
                "zone_id": "delhi_1km_r010_c010",
                "land_surface_temp_c": 36.0,
                "ndvi": 0.25,
                "ndbi": 0.12,
                "vegetation_pct": 35.0,
                "built_up_pct": 48.0,
                "lst_source": "model_estimated",
                "lst_uncertainty_90_interval_c": [30.0, 44.0],
            }
        ]
    }
    r_unc = client.post("/api/v1/shadow/heat-risk", json=valid_unc_payload, headers=headers)
    assert r_unc.status_code == 200
    z0 = r_unc.json()["results"][0]
    p_unc = z0["urban_heat_vulnerability_proxy"]
    assert p_unc["uncertainty_propagated"] is True
    assert p_unc["score_lower_90"] < p_unc["score"] < p_unc["score_upper_90"]
    assert p_unc["classification_stability"] == "threshold_sensitive"
    assert z0["population_exposure"]["status"] == "unavailable"

    # 3. observed_satellite with model uncertainty interval -> 422
    obs_bad = {
        "zones": [
            {
                **valid_unc_payload["zones"][0],
                "lst_source": "observed_satellite",
            }
        ]
    }
    assert client.post("/api/v1/shadow/heat-risk", json=obs_bad, headers=headers).status_code == 422

    # 4. Inverted / non-containing interval -> 422
    inv_bad = {
        "zones": [
            {
                **valid_unc_payload["zones"][0],
                "lst_uncertainty_90_interval_c": [40.0, 44.0],
            }
        ]
    }
    assert client.post("/api/v1/shadow/heat-risk", json=inv_bad, headers=headers).status_code == 422
