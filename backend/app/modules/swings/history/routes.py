"""History routes: `GET /api/analyses/compare` (Story 7.2, behind `FEATURE_HISTORY`).

Included in `app.main` before the analysis router, so `compare` is never read as an `{analysis_id}`.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CurrentUser
from app.core.db import get_session
from app.core.errors import error_responses
from app.modules.swings.history import service
from app.modules.swings.history.schemas import CompareOut

router = APIRouter(prefix="/api", tags=["swings"])


@router.get(
    "/analyses/compare",
    response_model=CompareOut,
    responses=error_responses(401, 404, 409, 422, 500),
    operation_id="compare_analyses",
)
async def compare_analyses(
    a: UUID,
    b: UUID,
    user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CompareOut:
    """Two of the player's `result` analyses side by side: the older first, each measurement both share."""
    return await service.compare(session, user_id=user.id, a=a, b=b)
