"""Analysis routes: `GET /api/analyses/{analysis_id}` (the thread page polls it), its key frames and its retry."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.responses import Response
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


@router.get(
    "/analyses/{analysis_id}/keyframes/{event}",
    response_class=Response,
    responses={
        200: {
            "description": "The key-frame JPEG (the full upright frame, never cropped)",
            "content": {"image/jpeg": {"schema": {"type": "string", "format": "binary"}}},
        },
        **error_responses(401, 404, 422, 500),
    },
    operation_id="get_key_frame",
)
async def get_key_frame(
    analysis_id: UUID,
    event: str,
    user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Response:
    """One key frame (`address`, `top` or `impact`) of the player's own result; cookie auth, so a plain `<img>` works."""
    jpeg = await service.key_frame_bytes(session, user_id=user.id, analysis_id=analysis_id, event=event)
    # A retry rewrites the files, so the browser must revalidate (private: never a shared cache).
    return Response(content=jpeg, media_type="image/jpeg", headers={"Cache-Control": "private, no-cache"})


@router.post(
    "/analyses/{analysis_id}/retry",
    response_model=AnalysisView,
    responses=error_responses(401, 403, 404, 409, 422, 500),
    operation_id="retry_analysis",
)
async def retry_analysis(
    analysis_id: UUID,
    user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AnalysisView:
    """Run a `failed` analysis again on its stored clip: it goes back to `queued`."""
    return await service.retry_analysis(session, user_id=user.id, analysis_id=analysis_id)
