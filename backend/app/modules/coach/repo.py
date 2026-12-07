"""Coach database access for one player. Every function takes a keyword-required `user_id` (AR-18)."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import utcnow
from app.modules.coach.models import ChatMessage

if TYPE_CHECKING:
    from app.modules.coach.chat.service import ChatReply

# The coach row is stamped this much after its question, so `ORDER BY created_at` is stable on both databases.
COACH_ROW_OFFSET = timedelta(microseconds=1)


async def list_messages(session: AsyncSession, *, user_id: UUID, analysis_id: UUID) -> list[ChatMessage]:
    """The player's chat on one analysis, oldest first (`player` before `coach` on a tie)."""
    stmt = (
        select(ChatMessage)
        .where(ChatMessage.analysis_id == analysis_id, ChatMessage.user_id == user_id)
        .order_by(ChatMessage.created_at, ChatMessage.role.desc())
    )
    return list((await session.execute(stmt)).scalars().all())


async def add_exchange(
    session: AsyncSession, *, user_id: UUID, analysis_id: UUID, question: str, reply: ChatReply
) -> tuple[ChatMessage, ChatMessage]:
    """Add the question and the coach's reply as two rows and flush. The caller commits.

    Raises `IntegrityError` on the flush when the analysis is gone (foreign key).
    """
    now = utcnow()
    player = ChatMessage(
        id=uuid4(),
        user_id=user_id,
        analysis_id=analysis_id,
        role="player",
        text=question,
        kind=None,
        refusal_class=None,
        source=None,
        based_on=[],
        created_at=now,
    )
    coach = ChatMessage(
        id=uuid4(),
        user_id=user_id,
        analysis_id=analysis_id,
        role="coach",
        text=reply.text,
        kind=reply.kind,
        refusal_class=reply.refusal_class,
        source=reply.source,
        based_on=[item.model_dump(mode="json") for item in reply.based_on],
        created_at=now + COACH_ROW_OFFSET,
    )
    session.add_all([player, coach])
    await session.flush()
    return player, coach
