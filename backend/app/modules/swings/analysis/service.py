"""Analysis read model: `GET /api/analyses/{analysis_id}` (AR-16).

Only the player's own analysis is found; another player's or an unknown ID is `404 not_found`.
A stored result written under another `SCHEMA_VERSION` is `409 result_outdated`.
"""

from typing import Any
from uuid import UUID

from aicoach_engine import SCHEMA_VERSION, AnalysisResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import MESSAGES, ApiError, ErrorCode, not_found
from app.modules.swings import repo
from app.modules.swings.analysis.schemas import AnalysisProgress, AnalysisView, ClipSummary
from app.modules.swings.models import AnalysisStatus

# Statuses whose stored result the read model shows.
_RESULT_STATUSES = frozenset({AnalysisStatus.RESULT.value, AnalysisStatus.REJECTION.value})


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
        result=result,
    )
