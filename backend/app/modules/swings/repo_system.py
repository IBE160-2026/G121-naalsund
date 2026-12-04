"""Cross-user swings database access (AR-18).

Only the startup hook (`swings/startup.py`) and, from Story 3.3, the worker
(`swings/analysis/worker.py`) may import this module; `tests/test_architecture.py` asserts it.
Request code always goes through `repo.py`, whose functions are scoped to one `user_id`.
"""

from uuid import UUID

from sqlalchemy import Uuid, column, select, table
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.swings.models import Analysis, Clip

# The `users` table by name only: a slice never imports another slice's models.
_users = table("users", column("id", Uuid()))


async def list_ids_for_sweep(session: AsyncSession) -> tuple[set[UUID], set[UUID], set[UUID]]:
    """Every existing `(user_ids, clip_ids, analysis_ids)`, for the startup orphan sweep."""
    user_ids = set((await session.scalars(select(_users.c.id))).all())
    clip_ids = set((await session.scalars(select(Clip.id))).all())
    analysis_ids = set((await session.scalars(select(Analysis.id))).all())
    return user_ids, clip_ids, analysis_ids
