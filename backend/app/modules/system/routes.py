"""System slice: runtime config and health check (public routes)."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.errors import ApiError, ErrorCode, error_responses
from app.core.settings import Settings, get_settings
from app.modules.system import service
from app.modules.system.schemas import ConfigOut, HealthOut

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["system"])


async def config(settings: Annotated[Settings, Depends(get_settings)]) -> ConfigOut:
    return service.get_config(settings)


async def health(session: Annotated[AsyncSession, Depends(get_session)]) -> HealthOut:
    try:
        await session.execute(text("SELECT 1"))
    except Exception as exc:  # DB unreachable: never leak the URL or a stack trace
        log.warning("event=health_check status=unavailable error=%s", type(exc).__name__)
        raise ApiError(503, ErrorCode.DATABASE_UNAVAILABLE, "The database is not reachable.") from None
    return HealthOut(status="ok")


# GET is in the schema; HEAD answers the same way but stays out of it (no duplicate operation IDs).
router.add_api_route(
    "/config", config, methods=["GET"], response_model=ConfigOut, responses=error_responses(500),
    operation_id="get_config",
)  # fmt: skip
router.add_api_route("/config", config, methods=["HEAD"], response_model=ConfigOut, include_in_schema=False)
router.add_api_route(
    "/health", health, methods=["GET"], response_model=HealthOut, responses=error_responses(500, 503),
    operation_id="get_health",
)  # fmt: skip
router.add_api_route("/health", health, methods=["HEAD"], response_model=HealthOut, include_in_schema=False)
