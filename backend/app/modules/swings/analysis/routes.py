"""Analysis route: `GET /api/analyses/{analysis_id}` (the thread page polls it)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CurrentUser
from app.core.db import get_session
from app.core.errors import error_responses
from app.modules.swings.analysis import service
from app.modules.swings.analysis.schemas import AnalysisView

router = APIRouter(prefix="/api", tags=["swings"])


@router.get(
    "/analyses/{analysis_id}",
    response_model=AnalysisView,
    responses=error_responses(401, 404, 409, 422, 500),
    operation_id="get_analysis",
)
async def get_analysis(
    analysis_id: UUID,
    user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AnalysisView:
    return await service.get_analysis_view(session, user_id=user.id, analysis_id=analysis_id)
