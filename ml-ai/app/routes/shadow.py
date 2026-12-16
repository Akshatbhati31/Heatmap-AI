"""Isolated experimental Shadow ML HTTP routes (`/api/v1/shadow/*`).

Strictly separated from `/api/v1/analyze` and `weighted_rule_based` scoring.
Disabled by default via `SHADOW_ML_ENABLED=false`.
"""

from __future__ import annotations

import hmac
import logging
import time

from fastapi import APIRouter, HTTPException, Request, status

from app.schemas.shadow import (
    ShadowHealthResponse,
    ShadowHeatRiskRequest,
    ShadowHeatRiskResponse,
    ShadowLSTEstimateRequest,
    ShadowLSTEstimateResponse,
)
from app.services.heat_risk import HeatRiskValidationError, assess_zone_heat_risk
from app.services.shadow_ml import ShadowMLService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/shadow", tags=["shadow-experimental"])


def _get_shadow_service(request: Request) -> ShadowMLService:
    svc = getattr(request.app.state, "shadow_ml", None)
    if svc is None:
        svc = ShadowMLService()
        request.app.state.shadow_ml = svc
    return svc


def _require_shadow_auth(request: Request, svc: ShadowMLService) -> None:
    """Enforce constant-time SHADOW_API_TOKEN check; fail closed if unconfigured."""
    if not svc.state.enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Shadow ML endpoints are disabled.",
        )

    expected = svc.state.expected_token
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Shadow ML endpoints require SHADOW_API_TOKEN to be configured.",
        )

    auth_header = request.headers.get("Authorization", "")
    token_header = request.headers.get("X-Shadow-Token", "")
    provided = ""
    if auth_header.lower().startswith("bearer "):
        provided = auth_header[7:].strip()
    elif token_header:
        provided = token_header.strip()

    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing shadow API credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )


@router.get(
    "/health",
    response_model=ShadowHealthResponse,
    summary="Experimental Shadow ML health & availability",
)
async def shadow_health(request: Request) -> ShadowHealthResponse:
    return _get_shadow_service(request).health()


@router.post(
    "/lst-estimate",
    response_model=ShadowLSTEstimateResponse,
    summary="Experimental Shadow LST estimation (Surface + ERA5)",
)
async def shadow_lst_estimate(
    payload: ShadowLSTEstimateRequest,
    request: Request,
) -> ShadowLSTEstimateResponse:
    svc = _get_shadow_service(request)
    _require_shadow_auth(request, svc)
    if not svc.state.lst_model_loaded:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=svc.state.unavailable_reason or "Experimental LST model is unavailable.",
        )

    try:
        return svc.estimate_lst(payload)
    except ValueError as exc:
        logger.warning("shadow_lst_estimate status=validation_error zones=%d", len(payload.zones))
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Invalid shadow LST input: {exc}",
        ) from exc
    except Exception as exc:  # noqa: BLE001 - never leak tracebacks or paths
        logger.warning("shadow_lst_estimate status=error type=%s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Experimental LST estimation failed.",
        ) from exc


@router.post(
    "/heat-risk",
    response_model=ShadowHeatRiskResponse,
    summary="Experimental Shadow Surface Heat-Risk Proxy",
)
async def shadow_heat_risk(
    payload: ShadowHeatRiskRequest,
    request: Request,
) -> ShadowHeatRiskResponse:
    svc = _get_shadow_service(request)
    _require_shadow_auth(request, svc)

    t0 = time.perf_counter()
    try:
        results = [
            assess_zone_heat_risk(
                z.model_dump(),
                scene_mean_lst_c=z.scene_mean_lst_c,
                lst_source=z.lst_source,
                lst_uncertainty_90_interval_c=z.lst_uncertainty_90_interval_c,
            )
            for z in payload.zones
        ]
    except HeatRiskValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except Exception as exc:  # noqa: BLE001
        logger.warning("shadow_heat_risk status=error type=%s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Experimental heat-risk assessment failed.",
        ) from exc

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    logger.info("shadow_heat_risk status=ok zones=%d latency_ms=%.2f", len(results), latency_ms)

    return ShadowHeatRiskResponse(
        is_experimental=True,
        eligible_for_production=False,
        risk_model_label="experimental_surface_heat_proxy",
        results=results,
        disclaimer=(
            "Experimental surface heat proxy only; not human health risk, medical risk, "
            "or a validated population risk score. Population exposure is unavailable "
            "unless validated population data is supplied."
        ),
    )
