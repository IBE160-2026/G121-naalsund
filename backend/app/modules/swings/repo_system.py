"""Cross-user swings database access (AR-18).

Only the startup hook (`swings/startup.py`) and the worker (`swings/analysis/worker.py`) may import
this module; `tests/test_architecture.py` asserts it. Request code always goes through `repo.py`,
whose functions are scoped to one `user_id`. No function here commits: the caller does.
"""

from copy import deepcopy
from datetime import datetime
from typing import Any, NamedTuple
from uuid import UUID

from sqlalchemy import Uuid, column, null, select, table, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.swings.models import Analysis, AnalysisError, AnalysisStatus, Clip, ClipPlayback

# The `users` table by name only: a slice never imports another slice's models.
_users = table("users", column("id", Uuid()))


class ClaimedJob(NamedTuple):
    """A job the worker just claimed: the analysis, its player and its clip (None once deleted)."""

    analysis_id: UUID
    user_id: UUID
    clip_id: UUID | None
    ext: str | None


async def user_exists(session: AsyncSession, user_id: UUID) -> bool:
    """True while the `users` row is there (the worker's discard removes a deleted player's whole folder)."""
    found = await session.scalar(select(_users.c.id).where(_users.c.id == user_id))
    return found is not None


async def list_ids_for_sweep(session: AsyncSession) -> tuple[set[UUID], set[UUID], set[UUID]]:
    """Every existing `(user_ids, clip_ids, analysis_ids)`, for the startup orphan sweep."""
    user_ids = set((await session.scalars(select(_users.c.id))).all())
    clip_ids = set((await session.scalars(select(Clip.id))).all())
    analysis_ids = set((await session.scalars(select(Analysis.id))).all())
    return user_ids, clip_ids, analysis_ids


async def claim_next_queued(session: AsyncSession, now: datetime) -> ClaimedJob | None:
    """Claim the oldest `queued` analysis: one `UPDATE … WHERE id = (SELECT … FOR UPDATE SKIP LOCKED)`.

    A row another session holds is skipped, so two claimers never get the same job (Postgres;
    SQLite ignores the lock clause and has one writer anyway). Then one read of the job's clip.
    """
    oldest = (
        select(Analysis.id)
        .where(Analysis.status == AnalysisStatus.QUEUED.value)
        .order_by(Analysis.created_at, Analysis.id)
        .limit(1)
        .with_for_update(skip_locked=True)
        .scalar_subquery()
    )
    stmt = (
        update(Analysis)
        .where(Analysis.id == oldest, Analysis.status == AnalysisStatus.QUEUED.value)
        .values(status=AnalysisStatus.RUNNING.value, started_at=now)
        .returning(Analysis.id)
        .execution_options(synchronize_session=False)
    )
    analysis_id = (await session.execute(stmt)).scalar_one_or_none()
    if analysis_id is None:
        return None
    row = (
        await session.execute(
            select(Analysis.user_id, Analysis.clip_id, Clip.ext)
            .outerjoin(Clip, Clip.id == Analysis.clip_id)
            .where(Analysis.id == analysis_id)
        )
    ).one()
    return ClaimedJob(analysis_id=analysis_id, user_id=row[0], clip_id=row[1], ext=row[2])


async def update_progress(session: AsyncSession, analysis_id: UUID, progress: dict[str, Any]) -> bool:
    """Write `progress` while the analysis is still `running`; False when it is gone or no longer running."""
    stmt = (
        update(Analysis)
        .where(Analysis.id == analysis_id, Analysis.status == AnalysisStatus.RUNNING.value)
        .values(progress=progress)
        .execution_options(synchronize_session=False)
    )
    return ((await session.execute(stmt)).rowcount or 0) > 0  # type: ignore[attr-defined]


async def finish_job(
    session: AsyncSession,
    analysis_id: UUID,
    *,
    status: AnalysisStatus,
    result: dict[str, Any] | None,
    progress: dict[str, Any],
    error: str | None,
    finished_at: datetime,
) -> bool:
    """The one terminal write, only while the row is `running`; False when it matched no row."""
    stmt = (
        update(Analysis)
        .where(Analysis.id == analysis_id, Analysis.status == AnalysisStatus.RUNNING.value)
        .values(
            status=status.value,
            # SQL NULL, not the JSON `null`, for "no result".
            result=result if result is not None else null(),
            progress=progress,
            error=error,
            finished_at=finished_at,
        )
        .execution_options(synchronize_session=False)
    )
    return ((await session.execute(stmt)).rowcount or 0) > 0  # type: ignore[attr-defined]


async def fail_running_on_startup(session: AsyncSession, now: datetime) -> list[tuple[UUID, str | None]]:
    """At startup, turn every `running` analysis into `failed` / `error='restart'` (AR-16).

    Its `running` step(s) in `progress` become `stopped`, `finished_at=now`, `result` SQL NULL. Each
    update is conditional on `status='running'`; `queued` rows are untouched. Returns
    `(analysis_id, stopped_step_id | None)` per row changed (the first step that was running).
    """
    rows = (
        await session.execute(
            select(Analysis.id, Analysis.progress)
            .where(Analysis.status == AnalysisStatus.RUNNING.value)
            .order_by(Analysis.created_at, Analysis.id)
        )
    ).all()
    changed: list[tuple[UUID, str | None]] = []
    for analysis_id, stored in rows:
        progress = deepcopy(stored) if isinstance(stored, dict) else {}
        stopped: str | None = None
        for step in progress.get("steps") or []:
            if isinstance(step, dict) and step.get("state") == "running":
                step["state"] = "stopped"
                if stopped is None:
                    stopped = str(step.get("id"))
        stmt = (
            update(Analysis)
            .where(Analysis.id == analysis_id, Analysis.status == AnalysisStatus.RUNNING.value)
            .values(
                status=AnalysisStatus.FAILED.value,
                error=AnalysisError.RESTART.value,
                result=null(),
                progress=progress,
                finished_at=now,
            )
            .execution_options(synchronize_session=False)
        )
        if ((await session.execute(stmt)).rowcount or 0) > 0:  # type: ignore[attr-defined]
            changed.append((analysis_id, stopped))
    return changed


class PendingPlayback(NamedTuple):
    """A clip still waiting for its playback copy: its player and its analysis (None once deleted)."""

    clip_id: UUID
    user_id: UUID
    analysis_id: UUID | None


async def list_pending_playback(session: AsyncSession) -> list[PendingPlayback]:
    """Every `pending` clip whose analysis is not `queued`/`running` (or that has none), oldest first.

    For the startup catch-up only: the clips the worker's after-terminal hook missed (a stop between
    the terminal write and the transcode, or clips from before Story 5.1).
    """
    active = (AnalysisStatus.QUEUED.value, AnalysisStatus.RUNNING.value)
    stmt = (
        select(Clip.id, Clip.user_id, Analysis.id)
        .outerjoin(Analysis, Analysis.clip_id == Clip.id)
        .where(
            Clip.playback_state == ClipPlayback.PENDING.value,
            (Analysis.id.is_(None)) | (Analysis.status.not_in(active)),
        )
        .order_by(Clip.created_at, Clip.id)
    )
    return [PendingPlayback(clip_id=row[0], user_id=row[1], analysis_id=row[2]) for row in (await session.execute(stmt)).all()]
