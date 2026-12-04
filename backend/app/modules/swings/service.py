"""Swings public interface for other slices: library counts, the account purge and the initial progress.

Other slices use only this module. Logs carry IDs only, never a file name, email or file contents.
"""

import logging
from typing import Any
from uuid import UUID

from aicoach_engine import STEP_IDS
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.files import get_file_store
from app.modules.swings import repo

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
    }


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
