"""Delete one of the player's clips, keeping or deleting its analysis (Story 5.5), and delete one
analysis on its own (Story 5.6).

One transaction: lock the clip row, then (in a separate SELECT) its analysis row, so the in-progress
check and the delete are atomic against the worker's claim (`FOR UPDATE SKIP LOCKED`) and against a
retry's conditional UPDATE. A `queued`/`running` analysis is `409 analysis_in_progress` and nothing
changes. The files go after the commit, in a worker thread; a failed file delete never fails the
request: it is logged with the clip ID only and the startup orphan sweep removes the folder.

Deleting an analysis locks only the analysis row (never the clip), so there is no lock-order cycle
with `delete_clip` (clip, then analysis). The clip row and its files are never touched.
"""

import asyncio
import logging
from pathlib import Path
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import MESSAGES, ApiError, ErrorCode, not_found
from app.core.files import FileStore, get_file_store
from app.modules.swings import repo
from app.modules.swings.models import AnalysisStatus

log = logging.getLogger("app.swings.library")

_IN_PROGRESS = frozenset({AnalysisStatus.QUEUED.value, AnalysisStatus.RUNNING.value})


async def delete_clip(session: AsyncSession, *, user_id: UUID, clip_id: UUID, keep_analysis: bool) -> None:
    """Delete the player's clip; with `keep_analysis=False` its analysis too. 404 / 409 otherwise."""
    clip = await repo.lock_clip(session, user_id=user_id, clip_id=clip_id)
    if clip is None:
        await session.rollback()
        raise not_found()
    analysis = await repo.lock_clip_analysis(session, user_id=user_id, clip_id=clip_id)
    if analysis is not None and analysis.status in _IN_PROGRESS:
        await session.rollback()
        raise ApiError(409, ErrorCode.ANALYSIS_IN_PROGRESS, MESSAGES[ErrorCode.ANALYSIS_IN_PROGRESS])

    analysis_id = analysis.id if analysis is not None else None
    delete_analysis = analysis_id is not None and not keep_analysis
    if delete_analysis:
        assert analysis_id is not None
        await repo.delete_analysis_row(session, user_id=user_id, analysis_id=analysis_id)
    await repo.delete_clip_row(session, user_id=user_id, clip_id=clip_id)
    await session.commit()

    # --- Post-commit: the files (paths from IDs only; never a file name in the log) -------------
    outcome = "none" if analysis_id is None else ("deleted" if delete_analysis else "kept")
    store = get_file_store()
    folders = [store.clip_dir(user_id, clip_id)]
    if delete_analysis:
        assert analysis_id is not None
        folders.append(store.analysis_dir(user_id, analysis_id))
    failure = await asyncio.to_thread(_delete_folders, store, folders)
    if failure is not None:
        log.warning(
            "event=delete_clip outcome=file_delete_failed clip_id=%s analysis=%s exc=%s", clip_id, outcome, failure
        )
        return
    log.info("event=delete_clip outcome=deleted clip_id=%s analysis=%s", clip_id, outcome)


async def delete_analysis(session: AsyncSession, *, user_id: UUID, analysis_id: UUID) -> None:
    """Delete the player's analysis (its clip stays); 404 when it is not theirs, 409 while in progress."""
    analysis = await repo.lock_analysis(session, user_id=user_id, analysis_id=analysis_id)
    if analysis is None:
        await session.rollback()
        raise not_found()
    if analysis.status in _IN_PROGRESS:
        await session.rollback()
        raise ApiError(409, ErrorCode.ANALYSIS_IN_PROGRESS, MESSAGES[ErrorCode.ANALYSIS_IN_PROGRESS])
    await repo.delete_analysis_row(session, user_id=user_id, analysis_id=analysis_id)
    await session.commit()

    # --- Post-commit: key frames and any engine scratch left by a restart-failed run ------------
    store = get_file_store()
    folders = [store.analysis_dir(user_id, analysis_id), store.scratch_dir(analysis_id)]
    failure = await asyncio.to_thread(_delete_folders, store, folders)
    if failure is not None:
        log.warning("event=delete_analysis outcome=file_delete_failed analysis_id=%s exc=%s", analysis_id, failure)
        return
    log.info("event=delete_analysis outcome=deleted analysis_id=%s", analysis_id)


def _delete_folders(store: FileStore, folders: list[Path]) -> str | None:
    """Delete each folder, going on past a failure; the first failure's exception type name, else None."""
    failure: str | None = None
    for folder in folders:
        try:
            store.delete_tree(folder)
        except OSError as exc:
            failure = failure or type(exc).__name__
    return failure
