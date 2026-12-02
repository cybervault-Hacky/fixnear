"""Versioned health-check endpoint."""

import logging

from fastapi import APIRouter

from app.schemas.health import HealthResponse
from app.services.health import get_health_response

router = APIRouter(tags=["health"])
logger = logging.getLogger(__name__)


@router.get("/health", response_model=HealthResponse)
def versioned_health_check() -> HealthResponse:
    return get_health_response()


@router.get("/ready", include_in_schema=False)
def readiness_check():
    """Coarse dependency probe, not an assertion that every integration is ready."""
    from fastapi.responses import JSONResponse
    from sqlalchemy import text

    from app.core.config import get_settings
    from app.core.rate_limit import get_rate_limit_store
    from app.db.session import get_engine

    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
            revision = (
                connection.execute(text("SELECT version_num FROM alembic_version"))
                .scalars()
                .all()
            )
            if revision != ["0021_household_seller_warranty"]:
                raise RuntimeError("Schema not ready")
        if not get_settings().rate_limit_enabled:
            raise RuntimeError("Limiter disabled")
        get_rate_limit_store().hit("readiness:shared", 60)
    except Exception as exc:  # noqa: BLE001 - never expose dependency details
        logger.warning(
            "Readiness dependency check failed",
            extra={"exception_type": type(exc).__name__},
        )
        return JSONResponse(
            {"status": "not_ready"},
            status_code=503,
            headers={"Cache-Control": "no-store", "Retry-After": "30"},
        )
    return JSONResponse({"status": "ready"}, headers={"Cache-Control": "no-store"})
