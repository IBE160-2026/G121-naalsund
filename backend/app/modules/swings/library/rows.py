"""The swing library list (Story 5.2): one row per clip, plus one per analysis whose clip was deleted,
and the single clip row for the clip detail (Story 5.4), built by the same code; also the account's
analysis list (Story 5.6), whose label and band come from the same `_finding`.

`state`, the finding label and the band are worked out here only, from the stored rows and the
`AnalysisResult` snapshot. An outdated or invalid snapshot never fails the list: its label and band
are null.
"""

from typing import Any
from uuid import UUID

from aicoach_engine import SCHEMA_VERSION, AnalysisResult
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import not_found
from app.core.files import get_file_store
from app.core.settings import get_settings
from app.modules.swings import repo
from app.modules.swings.library.schemas import (
    AnalysisListOut,
    AnalysisListRow,
    AnalysisStatusValue,
    BandValue,
    LibraryOut,
    LibraryRow,
    LibraryState,
)
from app.modules.swings.models import Analysis, AnalysisStatus, Clip

NO_FAULT_LABEL = "No verified fault found"
CANNOT_ANALYSE_LABEL = "Cannot analyse"

_STATE_BY_STATUS: dict[str, LibraryState] = {
    AnalysisStatus.QUEUED.value: "analysing",
    AnalysisStatus.RUNNING.value: "analysing",
    AnalysisStatus.RESULT.value: "result",
    AnalysisStatus.REJECTION.value: "rejection",
    AnalysisStatus.FAILED.value: "failed",
}


def _snapshot(stored: dict[str, Any] | None) -> AnalysisResult | None:
    """The stored result, or None when there is none, it is outdated or it does not validate."""
    if stored is None or stored.get("schema_version") != SCHEMA_VERSION:
        return None
    try:
        return AnalysisResult.model_validate(stored)
    except ValidationError:
        return None


def _finding(analysis: Analysis) -> tuple[str | None, BandValue | None]:
    """The main finding's label and band, by the analysis status."""
    if analysis.status == AnalysisStatus.REJECTION.value:
        return CANNOT_ANALYSE_LABEL, None
    if analysis.status != AnalysisStatus.RESULT.value:
        return None, None
    result = _snapshot(analysis.result)
    if result is None:
        return None, None
    if result.main_finding == "no_fault":
        return NO_FAULT_LABEL, None
    if result.main_finding == "cannot_analyse":
        return CANNOT_ANALYSE_LABEL, None
    fault = next((f for f in result.faults if f.key == result.main_finding), None)
    if fault is None:
        return None, None
    return fault.label, fault.band


def _clip_row(user_id: UUID, clip: Clip, analysis: Analysis | None) -> LibraryRow:
    thumb = get_file_store().clip_thumb(user_id, clip.id)
    if analysis is None:
        state: LibraryState = "analysis_deleted"
        label, band = None, None
    else:
        state = _STATE_BY_STATUS[analysis.status]
        label, band = _finding(analysis)
    return LibraryRow(
        row_id=clip.id,
        clip_id=clip.id,
        analysis_id=analysis.id if analysis is not None else None,
        created_at=clip.created_at,
        state=state,
        main_finding_label=label,
        band=band,
        playback_state=clip.playback_state,  # type: ignore[arg-type]
        thumbnail_url=f"/api/clips/{clip.id}/thumb" if thumb.is_file() else None,
    )


def _clipless_row(analysis: Analysis) -> LibraryRow:
    label, band = _finding(analysis)
    return LibraryRow(
        row_id=analysis.id,
        clip_id=None,
        analysis_id=analysis.id,
        created_at=analysis.created_at,
        state="clip_deleted",
        main_finding_label=label,
        band=band,
        playback_state=None,
        thumbnail_url=None,
    )


async def list_library(session: AsyncSession, *, user_id: UUID) -> LibraryOut:
    """The player's library rows, newest first (`row_id` breaks ties), with the clip count and limit."""
    clips = await repo.list_clips_with_analysis(session, user_id=user_id)
    # One pair per clip (`analyses.clip_id` is unique), so this is the `clips` row count the upload
    # limit check uses, read in the same query as the rows.
    count = len(clips)
    rows = [_clip_row(user_id, clip, analysis) for clip, analysis in clips]
    rows += [_clipless_row(analysis) for analysis in await repo.list_clipless_analyses(session, user_id=user_id)]
    rows.sort(key=lambda row: (row.created_at, str(row.row_id)), reverse=True)
    return LibraryOut(
        rows=rows,
        count=count,
        limit=get_settings().MAX_CLIPS_PER_PLAYER,
    )


async def get_library_row(session: AsyncSession, *, user_id: UUID, clip_id: UUID) -> LibraryRow:
    """The player's clip as its library row (equal to its row in the list); `404 not_found` for an
    unknown or another player's clip, and for an analysis ID (it is never a clip ID)."""
    found = await repo.get_clip_with_analysis(session, user_id=user_id, clip_id=clip_id)
    if found is None:
        raise not_found()
    clip, analysis = found
    return _clip_row(user_id, clip, analysis)


async def list_analyses(session: AsyncSession, *, user_id: UUID) -> AnalysisListOut:
    """The player's analyses, newest first (the analysis ID breaks ties); not gated by `FEATURE_HISTORY`."""
    rows: list[AnalysisListRow] = []
    for analysis in await repo.list_analyses(session, user_id=user_id):
        label, band = _finding(analysis)
        status: AnalysisStatusValue = analysis.status  # type: ignore[assignment]
        rows.append(
            AnalysisListRow(
                analysis_id=analysis.id,
                clip_id=analysis.clip_id,
                created_at=analysis.created_at,
                status=status,
                main_finding_label=label,
                band=band,
            )
        )
    rows.sort(key=lambda row: (row.created_at, str(row.analysis_id)), reverse=True)
    return AnalysisListOut(rows=rows)
