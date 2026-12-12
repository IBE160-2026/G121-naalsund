"""Chat routes (Story 6.4): `GET`/`POST /api/analyses/{analysis_id}/chat`."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CurrentUser
from app.core.db import get_session
from app.core.errors import error_responses
from app.modules.coach.chat import api
from app.modules.coach.chat.schemas import ChatExchangeOut, ChatHistoryOut, ChatQuestionIn
from app.modules.coach.llm import CoachLLM

router = APIRouter(prefix="/api", tags=["coach"])


@router.get(
    "/analyses/{analysis_id}/chat",
    response_model=ChatHistoryOut,
    responses=error_responses(401, 404, 409, 422, 500),
    operation_id="get_chat",
)
async def get_chat(
    analysis_id: UUID,
    user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ChatHistoryOut:
    """The chat on the player's own result, oldest first."""
    return await api.get_history(session, user_id=user.id, analysis_id=analysis_id)


@router.post(
    "/analyses/{analysis_id}/chat",
    response_model=ChatExchangeOut,
    status_code=201,
    responses=error_responses(401, 403, 404, 409, 422, 500, 503),
    operation_id="ask_coach",
)
async def ask_coach(
    analysis_id: UUID,
    body: ChatQuestionIn,
    user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
    llm: Annotated[CoachLLM, Depends(api.get_chat_llm)],
) -> ChatExchangeOut:
    """Ask the coach one question about the player's own result; the question and answer are stored."""
    return await api.post_question(session, llm, user_id=user.id, analysis_id=analysis_id, question=body.question)
