"""Swings database access for one player. Every function takes a keyword-required `user_id` (AR-18).

Cross-user functions live only in `repo_system.py`.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.swings.models import Analysis, AnalysisStatus, Clip, ClipPlayback


async def count_clips(session: AsyncSession, *, user_id: UUID) -> int:
    stmt = select(func.count()).select_from(Clip).where(Clip.user_id == user_id)
    return int(await session.scalar(stmt) or 0)


async def count_analyses(session: AsyncSession, *, user_id: UUID) -> int:
    stmt = select(func.count()).select_from(Analysis).where(Analysis.user_id == user_id)
    return int(await session.scalar(stmt) or 0)


async def insert_clip_and_analysis(
    session: AsyncSession,
    *,
    user_id: UUID,
    clip_id: UUID,
    analysis_id: UUID,
    original_filename: str,
    ext: str,
    size_bytes: int,
    duration_ms: int,
    progress: dict[str, Any],
    now: datetime,
) -> None:
    """Insert the `clips` row (`pending` playback) and its `queued` analysis together. The caller commits."""
    session.add(
        Clip(
            id=clip_id,
            user_id=user_id,
            original_filename=original_filename,
            ext=ext,
            size_bytes=size_bytes,
            duration_ms=duration_ms,
            playback_state=ClipPlayback.PENDING.value,
            created_at=now,
        )
    )
    # The clip row must exist before the analysis references it.
    await session.flush()
    session.add(
        Analysis(
            id=analysis_id,
            user_id=user_id,
            clip_id=clip_id,
            status=AnalysisStatus.QUEUED.value,
            progress=progress,
            created_at=now,
        )
    )
    await session.flush()
