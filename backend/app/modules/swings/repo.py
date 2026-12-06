"""Swings database access for one player. Every function takes a keyword-required `user_id` (AR-18).

Cross-user functions live only in `repo_system.py`.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, null, select, update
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


async def get_analysis_with_clip(
    session: AsyncSession, *, user_id: UUID, analysis_id: UUID
) -> tuple[Analysis, Clip | None] | None:
    """The player's analysis and its clip (None once the clip is gone); None when it is not theirs."""
    stmt = (
        select(Analysis, Clip)
        .outerjoin(Clip, Clip.id == Analysis.clip_id)
        .where(Analysis.id == analysis_id, Analysis.user_id == user_id)
    )
    row = (await session.execute(stmt)).one_or_none()
    if row is None:
        return None
    return row[0], row[1]


async def analysis_exists(session: AsyncSession, *, user_id: UUID, analysis_id: UUID) -> bool:
    """True when the analysis exists and is the player's."""
    stmt = select(Analysis.id).where(Analysis.id == analysis_id, Analysis.user_id == user_id)
    return (await session.scalar(stmt)) is not None


async def reset_for_retry(session: AsyncSession, *, user_id: UUID, analysis_id: UUID, progress: dict[str, Any]) -> bool:
    """Put the player's `failed` analysis that still has its clip back to `queued`, in one UPDATE.

    `progress` becomes the initial one; `result`, `error`, `started_at` and `finished_at` are cleared.
    False when no row matched (not theirs, unknown, not `failed`, or no clip). The caller commits.
    """
    stmt = (
        update(Analysis)
        .where(
            Analysis.id == analysis_id,
            Analysis.user_id == user_id,
            Analysis.status == AnalysisStatus.FAILED.value,
            Analysis.clip_id.is_not(None),
        )
        .values(
            status=AnalysisStatus.QUEUED.value,
            progress=progress,
            # SQL NULL, not the JSON `null`.
            result=null(),
            error=None,
            started_at=None,
            finished_at=None,
        )
        .execution_options(synchronize_session=False)
    )
    return ((await session.execute(stmt)).rowcount or 0) > 0  # type: ignore[attr-defined]


async def get_clip(session: AsyncSession, *, user_id: UUID, clip_id: UUID) -> Clip | None:
    """The player's clip, else None (unknown or another player's)."""
    stmt = select(Clip).where(Clip.id == clip_id, Clip.user_id == user_id)
    return (await session.execute(stmt)).scalar_one_or_none()


async def set_playback_state(session: AsyncSession, *, user_id: UUID, clip_id: UUID, state: ClipPlayback) -> bool:
    """Set the player's clip `playback_state` in one conditional UPDATE; False when no row matched
    (the clip is gone or not theirs). The caller commits."""
    stmt = (
        update(Clip)
        .where(Clip.id == clip_id, Clip.user_id == user_id)
        .values(playback_state=state.value)
        .execution_options(synchronize_session=False)
    )
    return ((await session.execute(stmt)).rowcount or 0) > 0  # type: ignore[attr-defined]


async def list_clips_with_analysis(session: AsyncSession, *, user_id: UUID) -> list[tuple[Clip, Analysis | None]]:
    """Every clip of the player with its analysis (None once the analysis is gone)."""
    stmt = select(Clip, Analysis).outerjoin(Analysis, Analysis.clip_id == Clip.id).where(Clip.user_id == user_id)
    return [(row[0], row[1]) for row in (await session.execute(stmt)).all()]


async def get_clip_with_analysis(
    session: AsyncSession, *, user_id: UUID, clip_id: UUID
) -> tuple[Clip, Analysis | None] | None:
    """The player's clip with its analysis (None once the analysis is gone), else None (unknown or
    another player's clip)."""
    stmt = (
        select(Clip, Analysis)
        .outerjoin(Analysis, Analysis.clip_id == Clip.id)
        .where(Clip.id == clip_id, Clip.user_id == user_id)
    )
    row = (await session.execute(stmt)).first()
    return None if row is None else (row[0], row[1])


async def list_clipless_analyses(session: AsyncSession, *, user_id: UUID) -> list[Analysis]:
    """The player's analyses whose clip was deleted (`clip_id` NULL)."""
    stmt = select(Analysis).where(Analysis.user_id == user_id, Analysis.clip_id.is_(None))
    return list((await session.execute(stmt)).scalars().all())
