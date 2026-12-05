"""Analysis read model `GET /api/analyses/{analysis_id}`, its key frames and retry (AR-16).

Only the player's own analysis is found; another player's or an unknown ID is `404 not_found`.
A stored result written under another `SCHEMA_VERSION` is `409 result_outdated`. A retry is allowed
only for a `failed` analysis that still has its clip, else `409 retry_not_allowed`.
"""

import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from aicoach_engine import SCHEMA_VERSION, AnalysisResult
from aicoach_engine.evidence import KEY_FRAME_EVENTS
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import MESSAGES, ApiError, ErrorCode, not_found
from app.core.files import get_file_store
from app.core.settings import get_settings
from app.modules.swings import repo
from app.modules.swings import service as swings_service
from app.modules.swings.analysis.schemas import AnalysisProgress, AnalysisView, ClipSummary
from app.modules.swings.models import AnalysisStatus

log = logging.getLogger("app.swings.analysis")

# Statuses whose stored result the read model shows.
_RESULT_STATUSES = frozenset({AnalysisStatus.RESULT.value, AnalysisStatus.REJECTION.value})


def _is_slow(status: str, started_at: datetime | None) -> bool:
    """True while `running` for at least `SLOW_ANALYSIS_SECONDS` by the server clock (UX-DR33)."""
    if status != AnalysisStatus.RUNNING.value or started_at is None:
        return False
    if started_at.tzinfo is None:  # SQLite can hand back a naive datetime; it is stored as UTC.
        started_at = started_at.replace(tzinfo=UTC)
    return datetime.now(UTC) - started_at >= timedelta(seconds=get_settings().SLOW_ANALYSIS_SECONDS)


def _result(stored: dict[str, Any] | None) -> AnalysisResult | None:
    if stored is None:
        return None
    if stored.get("schema_version") != SCHEMA_VERSION:
        raise ApiError(409, ErrorCode.RESULT_OUTDATED, MESSAGES[ErrorCode.RESULT_OUTDATED])
    return AnalysisResult.model_validate(stored)


async def get_analysis_view(session: AsyncSession, *, user_id: UUID, analysis_id: UUID) -> AnalysisView:
    found = await repo.get_analysis_with_clip(session, user_id=user_id, analysis_id=analysis_id)
    if found is None:
        raise not_found()
    analysis, clip = found
    result = _result(analysis.result) if analysis.status in _RESULT_STATUSES else None
    progress = AnalysisProgress.model_validate(analysis.progress)
    if progress.fps is not None:
        fps, fps_warning = progress.fps, progress.fps_warning
    elif result is not None:
        fps, fps_warning = (result.clip.fps if result.clip is not None else None), result.fps_warning
    else:
        fps, fps_warning = None, None
    return AnalysisView(
        id=analysis.id,
        status=analysis.status,  # type: ignore[arg-type]
        created_at=analysis.created_at,
        started_at=analysis.started_at,
        finished_at=analysis.finished_at,
        clip=(
            ClipSummary(clip_id=clip.id, original_filename=clip.original_filename, duration_ms=clip.duration_ms)
            if clip is not None
            else None
        ),
        progress=progress,
        fps=fps,
        fps_warning=fps_warning,
        slow=_is_slow(analysis.status, analysis.started_at),
        result=result,
    )


async def key_frame_bytes(session: AsyncSession, *, user_id: UUID, analysis_id: UUID, event: str) -> bytes:
    """The stored JPEG of one key frame of the player's own `result` analysis, else `404 not_found`.

    `event` is checked against `KEY_FRAME_EVENTS` before any path is built or the database is asked.
    The bytes are read here, so a frame removed meanwhile (a retry rewrites them) is a 404, not a
    failure while the response streams.
    """
    if event not in KEY_FRAME_EVENTS:
        raise not_found()
    found = await repo.get_analysis_with_clip(session, user_id=user_id, analysis_id=analysis_id)
    if found is None:
        raise not_found()
    analysis, _ = found
    if analysis.status != AnalysisStatus.RESULT.value:
        raise not_found()
    path = get_file_store().key_frame(user_id, analysis_id, event)
    try:
        return path.read_bytes()
    except (FileNotFoundError, IsADirectoryError) as exc:
        raise not_found() from exc


async def retry_analysis(session: AsyncSession, *, user_id: UUID, analysis_id: UUID) -> AnalysisView:
    """Reset the player's `failed` analysis back to `queued` (the worker re-runs the stored clip)."""
    reset = await repo.reset_for_retry(
        session, user_id=user_id, analysis_id=analysis_id, progress=swings_service.initial_progress()
    )
    if not reset:
        if await repo.analysis_exists(session, user_id=user_id, analysis_id=analysis_id):
            raise ApiError(409, ErrorCode.RETRY_NOT_ALLOWED, MESSAGES[ErrorCode.RETRY_NOT_ALLOWED])
        raise not_found()
    await session.commit()
    log.info("event=analysis_retried analysis_id=%s", analysis_id)
    return await get_analysis_view(session, user_id=user_id, analysis_id=analysis_id)
