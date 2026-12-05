"""Swings public interface for other slices: library counts, the account purge, the initial progress
and the two analysis hooks (`register_explanation_writer`, `register_after_terminal_hook`).

Other slices use only this module. The coach slice (Story 4.3) reaches swings only through it: the
re-exported `ExplanationOut` and `TemplateExplanationWriter`, `register_explanation_writer` and
`current_analysis_id()` (the ID of the analysis whose explanation is being written, set by the worker
around the writer call, used only for log lines). Logs carry IDs only, never a file name, email or file contents.
"""

import logging
from collections.abc import Awaitable, Callable
from contextvars import ContextVar, Token
from typing import Any
from uuid import UUID

from aicoach_engine import STEP_IDS
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.files import get_file_store
from app.modules.swings import repo
from app.modules.swings.analysis.explanation import ExplanationWriter, TemplateExplanationWriter
from app.modules.swings.analysis.schemas import ExplanationOut

__all__ = [
    "AfterTerminalHook",
    "ExplanationOut",
    "ExplanationWriter",
    "TemplateExplanationWriter",
    "after_terminal_hooks",
    "count_analyses",
    "count_clips",
    "current_analysis_id",
    "get_explanation_writer",
    "initial_progress",
    "purge_user_files",
    "register_after_terminal_hook",
    "register_explanation_writer",
    "reset_current_analysis_id",
    "set_current_analysis_id",
]

log = logging.getLogger("app.swings")


async def count_clips(session: AsyncSession, user_id: UUID) -> int:
    """The number of clips in the player's swing library."""
    return await repo.count_clips(session, user_id=user_id)


async def count_analyses(session: AsyncSession, user_id: UUID) -> int:
    """The number of analyses the player has."""
    return await repo.count_analyses(session, user_id=user_id)


def initial_progress() -> dict[str, Any]:
    """`progress` of a new `queued` analysis: all five steps `pending`, no evidence yet (AR-16)."""
    return {
        "steps": [{"id": step_id, "state": "pending", "detail": None} for step_id in STEP_IDS],
        "partial_evidence": [],
        "fps": None,
        "fps_warning": None,
    }


# --- Analysis hooks (Story 3.3) ------------------------------------------------------------------

# `hook(analysis_id, user_id, status)`, awaited after a terminal write that matched its row.
AfterTerminalHook = Callable[[UUID, UUID, str], Awaitable[None]]

_explanation_writer: ExplanationWriter | None = None
_after_terminal_hooks: list[AfterTerminalHook] = []


def register_explanation_writer(writer: ExplanationWriter) -> None:
    """Replace the explanation writer the worker uses (Epic 4 registers the LLM writer)."""
    global _explanation_writer
    _explanation_writer = writer


def get_explanation_writer() -> ExplanationWriter:
    """The registered writer, else the template writer (no database, no network)."""
    return _explanation_writer if _explanation_writer is not None else TemplateExplanationWriter()


# The analysis whose explanation is being written: set by the worker around the writer call, read by
# the writer for its log lines only (the writer interface takes only the result, AD-6).
_current_analysis_id: ContextVar[UUID | None] = ContextVar("current_analysis_id", default=None)


def current_analysis_id() -> UUID | None:
    """The ID of the analysis whose explanation is being written, else None."""
    return _current_analysis_id.get()


def set_current_analysis_id(analysis_id: UUID | None) -> Token[UUID | None]:
    return _current_analysis_id.set(analysis_id)


def reset_current_analysis_id(token: Token[UUID | None]) -> None:
    _current_analysis_id.reset(token)


def register_after_terminal_hook(hook: AfterTerminalHook) -> None:
    """Add a hook the worker awaits after each terminal write (Epic 5: the playback transcode)."""
    _after_terminal_hooks.append(hook)


def after_terminal_hooks() -> tuple[AfterTerminalHook, ...]:
    return tuple(_after_terminal_hooks)


def purge_user_files(user_id: UUID) -> None:
    """Remove `DATA_DIR/users/{user_id}/` after the account rows are gone (AR-14, AR-19).

    Never raises: a failed delete (e.g. a Windows file lock) is logged with the user ID only and the
    startup orphan sweep removes the folder on the next start.
    """
    store = get_file_store()
    try:
        store.delete_tree(store.user_dir(user_id))
    except OSError as exc:
        log.warning("event=purge_user_files outcome=failed user_id=%s exc=%s", user_id, type(exc).__name__)
        return
    log.info("event=purge_user_files outcome=purged user_id=%s", user_id)
