"""Postgres-only checks (`pytest -m pg` with TEST_DATABASE_URL on a scratch database, never the dev one)."""

import asyncio
import os
import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from httpx import AsyncClient
from sqlalchemy import delete, func, select

from app.core import db, security
from app.modules.identity import service
from app.modules.identity.models import User
from app.modules.swings import repo as swings_repo
from app.modules.swings import service as swings_service
from app.modules.swings.models import Analysis, Clip
from tests.conftest import CSRF, signup_body

pytestmark = pytest.mark.pg

BACKEND_DIR = Path(__file__).parents[1]


async def test_health_on_postgres(pg_client: AsyncClient) -> None:
    response = await pg_client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_migrations_upgrade_downgrade_upgrade() -> None:
    # Sync test: env.py runs its own event loop (asyncio.run).
    url = os.environ["TEST_DATABASE_URL"]
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "app" / "migrations"))
    cfg.attributes["database_url"] = url
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


async def test_concurrent_signups_with_one_email_give_201_and_409(pg_client: AsyncClient) -> None:
    email = f"race-{uuid.uuid4().hex}@example.com"
    responses = await asyncio.gather(
        *(pg_client.post("/api/auth/signup", json=signup_body(email=email), headers=CSRF) for _ in range(2))
    )
    assert sorted(r.status_code for r in responses) == [201, 409]
    async with db.get_sessionmaker()() as session:
        count = await session.scalar(select(func.count()).select_from(User).where(User.email == email))
    assert count == 1


async def test_signup_stores_aware_utc_timestamps_on_postgres(pg_client: AsyncClient) -> None:
    email = f"pg-{uuid.uuid4().hex}@example.com"
    response = await pg_client.post("/api/auth/signup", json=signup_body(email=email.upper()), headers=CSRF)
    assert response.status_code == 201
    async with db.get_sessionmaker()() as session:
        user = (await session.scalars(select(User).where(User.email == email))).one()
    assert user.password_hash.startswith("$2b$")
    assert user.created_at.utcoffset().total_seconds() == 0


async def _signed_up_user_id(client: AsyncClient) -> uuid.UUID:
    email = f"pg-{uuid.uuid4().hex}@example.com"
    response = await client.post("/api/auth/signup", json=signup_body(email=email), headers=CSRF)
    assert response.status_code == 201
    return uuid.UUID(security.decode_session_token(client.cookies[security.SESSION_COOKIE])["sub"])


async def test_lock_user_makes_a_second_caller_wait_until_the_first_commits(pg_client: AsyncClient) -> None:
    user_id = await _signed_up_user_id(pg_client)
    maker = db.get_sessionmaker()
    async with maker() as a, maker() as b:
        assert await service.lock_user(a, user_id) is True

        async def second() -> bool:
            locked = await service.lock_user(b, user_id)
            await b.commit()
            return locked

        task = asyncio.create_task(second())
        try:
            await asyncio.sleep(0.3)
            assert not task.done(), "the second lock_user did not wait for the first transaction"

            await a.commit()
            assert await asyncio.wait_for(task, timeout=5) is True
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)


async def _counts(user_id: uuid.UUID) -> tuple[int, int, int]:
    async with db.get_sessionmaker()() as session:
        users = await session.scalar(select(func.count()).select_from(User).where(User.id == user_id))
        clips = await session.scalar(select(func.count()).select_from(Clip).where(Clip.user_id == user_id))
        analyses = await session.scalar(select(func.count()).select_from(Analysis).where(Analysis.user_id == user_id))
    return users or 0, clips or 0, analyses or 0


async def _upload(client: AsyncClient, clip: Path):  # noqa: ANN202
    return await client.post(
        "/api/clips", files={"file": ("swing.mp4", clip.read_bytes(), "video/mp4")}, headers=CSRF
    )


async def test_delete_account_on_postgres(pg_client: AsyncClient, clip_files: dict[str, Path]) -> None:
    user_id = await _signed_up_user_id(pg_client)
    assert (await _upload(pg_client, clip_files["mp4_4s"])).status_code == 201
    folder = Path(os.environ["DATA_DIR"]) / "users" / str(user_id)
    assert folder.is_dir()
    assert await _counts(user_id) == (1, 1, 1)

    response = await pg_client.delete("/api/me", headers=CSRF)

    assert response.status_code == 204
    # The cascade removes the player's clips and analyses with the users row.
    assert await _counts(user_id) == (0, 0, 0)
    assert not folder.exists()
    assert (await pg_client.get("/api/me")).status_code == 401


async def test_deleting_a_clip_sets_the_analysis_clip_to_null(pg_client: AsyncClient, clip_files: dict[str, Path]) -> None:
    user_id = await _signed_up_user_id(pg_client)
    response = await _upload(pg_client, clip_files["mp4_4s"])
    assert response.status_code == 201
    clip_id, analysis_id = uuid.UUID(response.json()["clip_id"]), uuid.UUID(response.json()["analysis_id"])
    async with db.get_sessionmaker()() as session:
        await session.execute(delete(Clip).where(Clip.id == clip_id))
        await session.commit()
        analysis = (await session.scalars(select(Analysis).where(Analysis.id == analysis_id))).one()
    assert analysis.clip_id is None and analysis.user_id == user_id
    assert analysis.progress["steps"][0] == {"id": "pose", "state": "pending", "detail": None}


async def test_two_concurrent_uploads_at_49_clips_give_201_and_409(
    pg_client: AsyncClient, clip_files: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.modules.swings.upload import service as upload_service

    # Both uploads pass the count pre-check and the probe before either takes the lock, so the
    # re-check under `lock_user` is what refuses the second one.
    barrier = asyncio.Barrier(2)
    real_probe = upload_service.probe

    async def probe_together(path: Path):  # noqa: ANN202
        result = await real_probe(path)
        await asyncio.wait_for(barrier.wait(), timeout=30)
        return result

    monkeypatch.setattr(upload_service, "probe", probe_together)
    user_id = await _signed_up_user_id(pg_client)
    async with db.get_sessionmaker()() as session:
        for _ in range(49):
            await swings_repo.insert_clip_and_analysis(
                session, user_id=user_id, clip_id=uuid.uuid4(), analysis_id=uuid.uuid4(), original_filename="a.mp4",
                ext="mp4", size_bytes=1, duration_ms=1000, progress=swings_service.initial_progress(),
                now=db.utcnow(),
            )  # fmt: skip
        await session.commit()

    responses = await asyncio.gather(*(_upload(pg_client, clip_files["mp4_4s"]) for _ in range(2)))

    assert sorted(r.status_code for r in responses) == [201, 409]
    loser = next(r for r in responses if r.status_code == 409)
    assert loser.json()["error"]["code"] == "library_full"
    assert await _counts(user_id) == (1, 50, 50)
    uploads = Path(os.environ["DATA_DIR"]) / "tmp" / "uploads"
    assert list(uploads.iterdir()) == []
    stored = list((Path(os.environ["DATA_DIR"]) / "users" / str(user_id) / "clips").iterdir())
    assert len(stored) == 1


async def test_two_concurrent_claims_take_two_different_jobs(pg_client: AsyncClient) -> None:
    from sqlalchemy import update

    from app.modules.swings import repo_system
    from app.modules.swings.models import AnalysisStatus

    user_id = await _signed_up_user_id(pg_client)
    maker = db.get_sessionmaker()
    async with maker() as session:
        # A scratch database: earlier tests may have left queued rows; take them out of the queue.
        await session.execute(
            update(Analysis).where(Analysis.status == AnalysisStatus.QUEUED.value).values(status="failed")
        )
        queued = [uuid.uuid4(), uuid.uuid4()]
        for analysis_id in queued:
            await swings_repo.insert_clip_and_analysis(
                session, user_id=user_id, clip_id=uuid.uuid4(), analysis_id=analysis_id, original_filename="a.mp4",
                ext="mp4", size_bytes=1, duration_ms=1000, progress=swings_service.initial_progress(),
                now=db.utcnow(),
            )  # fmt: skip
        await session.commit()

    async with maker() as a, maker() as b:
        # Both claims run inside open transactions: the first holds its row lock while the second claims.
        first = await repo_system.claim_next_queued(a, db.utcnow())
        second = await asyncio.wait_for(repo_system.claim_next_queued(b, db.utcnow()), timeout=5)
        await a.commit()
        await b.commit()
    assert first is not None and second is not None
    assert {first.analysis_id, second.analysis_id} == set(queued)
    assert first.ext == "mp4" and first.user_id == user_id

    async with maker() as c:
        assert await repo_system.claim_next_queued(c, db.utcnow()) is None
        await c.rollback()
        statuses = (await c.scalars(select(Analysis.status).where(Analysis.id.in_(queued)))).all()
    assert sorted(statuses) == ["running", "running"]


async def test_parallel_claims_from_gathered_sessions_never_share_a_job(pg_client: AsyncClient) -> None:
    from sqlalchemy import update

    from app.modules.swings import repo_system
    from app.modules.swings.models import AnalysisStatus

    user_id = await _signed_up_user_id(pg_client)
    maker = db.get_sessionmaker()
    async with maker() as session:
        await session.execute(
            update(Analysis).where(Analysis.status == AnalysisStatus.QUEUED.value).values(status="failed")
        )
        queued = [uuid.uuid4(), uuid.uuid4()]
        for analysis_id in queued:
            await swings_repo.insert_clip_and_analysis(
                session, user_id=user_id, clip_id=uuid.uuid4(), analysis_id=analysis_id, original_filename="a.mp4",
                ext="mp4", size_bytes=1, duration_ms=1000, progress=swings_service.initial_progress(),
                now=db.utcnow(),
            )  # fmt: skip
        await session.commit()

    async def claim() -> uuid.UUID | None:
        async with maker() as s:
            job = await repo_system.claim_next_queued(s, db.utcnow())
            await asyncio.sleep(0.2)  # hold the lock while the other claimer runs
            await s.commit()
        return job.analysis_id if job is not None else None

    claimed = await asyncio.gather(claim(), claim())
    assert sorted(map(str, claimed)) == sorted(map(str, queued))


async def test_fail_running_on_startup_and_reset_for_retry_on_postgres(pg_client: AsyncClient) -> None:
    from sqlalchemy import text, update

    from app.modules.swings import repo_system
    from app.modules.swings.models import AnalysisStatus

    user_id = await _signed_up_user_id(pg_client)
    other_id = await _signed_up_user_id(pg_client)
    maker = db.get_sessionmaker()
    running, queued = uuid.uuid4(), uuid.uuid4()
    progress = swings_service.initial_progress()
    progress["steps"][0]["state"] = "done"
    progress["steps"][1]["state"] = "running"
    async with maker() as session:
        for analysis_id in (running, queued):
            await swings_repo.insert_clip_and_analysis(
                session, user_id=user_id, clip_id=uuid.uuid4(), analysis_id=analysis_id, original_filename="a.mp4",
                ext="mp4", size_bytes=1, duration_ms=1000, progress=progress, now=db.utcnow(),
            )  # fmt: skip
        await session.execute(
            update(Analysis)
            .where(Analysis.id == running)
            .values(status=AnalysisStatus.RUNNING.value, started_at=db.utcnow(), result={"x": 1})
        )
        await session.commit()

    now = db.utcnow()
    async with maker() as session:
        failed = await repo_system.fail_running_on_startup(session, now)
        await session.commit()
    assert (running, "events") in failed
    assert queued not in {aid for aid, _ in failed}

    async with maker() as session:
        row = (await session.scalars(select(Analysis).where(Analysis.id == running))).one()
        assert row.status == "failed" and row.error == "restart" and row.finished_at == now
        assert [s["state"] for s in row.progress["steps"]][:3] == ["done", "stopped", "pending"]
        sql_null = await session.scalar(text("SELECT result IS NULL FROM analyses WHERE id = :id"), {"id": running})
        assert sql_null is True
        assert (await session.scalars(select(Analysis.status).where(Analysis.id == queued))).one() == "queued"

    # Retry: another player's call matches nothing; the owner's resets it; a second one matches nothing.
    async with maker() as session:
        initial = swings_service.initial_progress()
        assert not await swings_repo.reset_for_retry(session, user_id=other_id, analysis_id=running, progress=initial)
        assert await swings_repo.reset_for_retry(session, user_id=user_id, analysis_id=running, progress=initial)
        await session.commit()
        assert not await swings_repo.reset_for_retry(session, user_id=user_id, analysis_id=running, progress=initial)
        assert not await swings_repo.reset_for_retry(session, user_id=user_id, analysis_id=queued, progress=initial)
        await session.rollback()
    async with maker() as session:
        row = (await session.scalars(select(Analysis).where(Analysis.id == running))).one()
        assert row.status == "queued" and row.error is None and row.started_at is None and row.finished_at is None
        assert row.progress == swings_service.initial_progress()
        sql_null = await session.scalar(text("SELECT result IS NULL FROM analyses WHERE id = :id"), {"id": running})
        assert sql_null is True
        # Keep the scratch database's queue empty for the claim tests.
        await session.execute(update(Analysis).where(Analysis.id.in_([running, queued])).values(status="failed"))
        await session.commit()


# --- Delete a clip vs the worker's claim and a retry (Story 5.5) ------------------------------------


async def _clip_with_analysis(user_id: uuid.UUID, status: str) -> tuple[uuid.UUID, uuid.UUID]:
    """One clip with its analysis in `status`, after taking every other queued row out of the queue."""
    from sqlalchemy import update

    from app.modules.swings.models import AnalysisStatus

    clip_id, analysis_id = uuid.uuid4(), uuid.uuid4()
    async with db.get_sessionmaker()() as session:
        await session.execute(
            update(Analysis).where(Analysis.status == AnalysisStatus.QUEUED.value).values(status="failed")
        )
        await swings_repo.insert_clip_and_analysis(
            session, user_id=user_id, clip_id=clip_id, analysis_id=analysis_id, original_filename="a.mp4",
            ext="mp4", size_bytes=1, duration_ms=1000, progress=swings_service.initial_progress(),
            now=db.utcnow(),
        )  # fmt: skip
        await session.execute(update(Analysis).where(Analysis.id == analysis_id).values(status=status))
        await session.commit()
    return clip_id, analysis_id


async def _analysis(analysis_id: uuid.UUID) -> Analysis | None:
    async with db.get_sessionmaker()() as session:
        return await session.get(Analysis, analysis_id)


async def _clip_exists(clip_id: uuid.UUID) -> bool:
    async with db.get_sessionmaker()() as session:
        return await session.get(Clip, clip_id) is not None


async def test_delete_clip_waits_for_a_held_claim_then_is_409(pg_client: AsyncClient) -> None:
    from app.modules.swings import repo_system

    user_id = await _signed_up_user_id(pg_client)
    clip_id, analysis_id = await _clip_with_analysis(user_id, "queued")

    async with db.get_sessionmaker()() as claim:
        job = await repo_system.claim_next_queued(claim, db.utcnow())
        assert job is not None and job.analysis_id == analysis_id
        task = asyncio.create_task(pg_client.delete(f"/api/clips/{clip_id}?keep_analysis=false", headers=CSRF))
        try:
            await asyncio.sleep(0.3)
            assert not task.done(), "the delete did not wait for the claim's row lock"
            await claim.commit()
            response = await asyncio.wait_for(task, timeout=5)
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "analysis_in_progress"
    analysis = await _analysis(analysis_id)
    assert analysis is not None and analysis.status == "running" and analysis.clip_id == clip_id
    assert await _clip_exists(clip_id)
    async with db.get_sessionmaker()() as session:
        await session.execute(delete(Analysis).where(Analysis.id == analysis_id))
        await session.commit()


async def test_delete_clip_on_a_queued_job_is_409_and_the_claim_still_takes_it(pg_client: AsyncClient) -> None:
    from app.modules.swings import repo_system

    user_id = await _signed_up_user_id(pg_client)
    clip_id, analysis_id = await _clip_with_analysis(user_id, "queued")

    for keep in ("true", "false"):
        response = await pg_client.delete(f"/api/clips/{clip_id}?keep_analysis={keep}", headers=CSRF)
        assert response.status_code == 409, response.text
        assert response.json()["error"]["code"] == "analysis_in_progress"

    async with db.get_sessionmaker()() as claim:
        job = await repo_system.claim_next_queued(claim, db.utcnow())
        await claim.commit()
    assert job is not None and (job.analysis_id, job.clip_id) == (analysis_id, clip_id)
    async with db.get_sessionmaker()() as session:
        await session.execute(delete(Analysis).where(Analysis.id == analysis_id))
        await session.commit()


async def test_a_retry_that_commits_first_makes_the_delete_409(pg_client: AsyncClient) -> None:
    user_id = await _signed_up_user_id(pg_client)
    clip_id, analysis_id = await _clip_with_analysis(user_id, "failed")

    async with db.get_sessionmaker()() as retry:
        assert await swings_repo.reset_for_retry(
            retry, user_id=user_id, analysis_id=analysis_id, progress=swings_service.initial_progress()
        )
        task = asyncio.create_task(pg_client.delete(f"/api/clips/{clip_id}?keep_analysis=true", headers=CSRF))
        try:
            await asyncio.sleep(0.3)
            assert not task.done(), "the delete did not wait for the retry's row lock"
            await retry.commit()
            response = await asyncio.wait_for(task, timeout=5)
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "analysis_in_progress"
    analysis = await _analysis(analysis_id)
    assert analysis is not None and analysis.status == "queued" and analysis.clip_id == clip_id
    assert await _clip_exists(clip_id)
    async with db.get_sessionmaker()() as session:
        await session.execute(delete(Analysis).where(Analysis.id == analysis_id))
        await session.commit()


async def test_a_delete_that_commits_first_makes_the_retry_match_nothing(
    pg_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    user_id = await _signed_up_user_id(pg_client)
    clip_id, analysis_id = await _clip_with_analysis(user_id, "failed")

    # Hold the delete's transaction open after its row delete, so the retry runs against it.
    reached, release = asyncio.Event(), asyncio.Event()
    real_delete_clip_row = swings_repo.delete_clip_row

    async def held(session, **kwargs):  # noqa: ANN001, ANN003, ANN202
        deleted = await real_delete_clip_row(session, **kwargs)
        reached.set()
        await release.wait()
        return deleted

    monkeypatch.setattr(swings_repo, "delete_clip_row", held)
    deleting = asyncio.create_task(pg_client.delete(f"/api/clips/{clip_id}?keep_analysis=true", headers=CSRF))

    async def retry() -> bool:
        async with db.get_sessionmaker()() as session:
            matched = await swings_repo.reset_for_retry(
                session, user_id=user_id, analysis_id=analysis_id, progress=swings_service.initial_progress()
            )
            await session.commit()
        return matched

    retrying: asyncio.Task[bool] | None = None
    try:
        await asyncio.wait_for(reached.wait(), timeout=5)
        retrying = asyncio.create_task(retry())
        await asyncio.sleep(0.3)
        assert not retrying.done(), "the retry did not wait for the delete's row lock"
        release.set()
        response = await asyncio.wait_for(deleting, timeout=5)
        matched = await asyncio.wait_for(retrying, timeout=5)
    finally:
        release.set()
        for task in (deleting, retrying):
            if task is not None and not task.done():
                task.cancel()
        await asyncio.gather(*(t for t in (deleting, retrying) if t is not None), return_exceptions=True)

    assert response.status_code == 204, response.text
    assert matched is False
    analysis = await _analysis(analysis_id)
    assert analysis is not None and analysis.status == "failed" and analysis.clip_id is None
    assert not await _clip_exists(clip_id)


# --- Delete an analysis vs the worker's claim and a retry (Story 5.6) -------------------------------


async def test_delete_analysis_waits_for_a_held_claim_then_is_409(pg_client: AsyncClient) -> None:
    from app.modules.swings import repo_system

    user_id = await _signed_up_user_id(pg_client)
    clip_id, analysis_id = await _clip_with_analysis(user_id, "queued")

    async with db.get_sessionmaker()() as claim:
        job = await repo_system.claim_next_queued(claim, db.utcnow())
        assert job is not None and job.analysis_id == analysis_id
        task = asyncio.create_task(pg_client.delete(f"/api/analyses/{analysis_id}", headers=CSRF))
        try:
            await asyncio.sleep(0.3)
            assert not task.done(), "the delete did not wait for the claim's row lock"
            await claim.commit()
            response = await asyncio.wait_for(task, timeout=5)
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "analysis_in_progress"
    analysis = await _analysis(analysis_id)
    assert analysis is not None and analysis.status == "running" and analysis.clip_id == clip_id
    async with db.get_sessionmaker()() as session:
        await session.execute(delete(Analysis).where(Analysis.id == analysis_id))
        await session.commit()


async def test_a_retry_that_commits_first_makes_the_analysis_delete_409(pg_client: AsyncClient) -> None:
    user_id = await _signed_up_user_id(pg_client)
    clip_id, analysis_id = await _clip_with_analysis(user_id, "failed")

    async with db.get_sessionmaker()() as retry:
        assert await swings_repo.reset_for_retry(
            retry, user_id=user_id, analysis_id=analysis_id, progress=swings_service.initial_progress()
        )
        task = asyncio.create_task(pg_client.delete(f"/api/analyses/{analysis_id}", headers=CSRF))
        try:
            await asyncio.sleep(0.3)
            assert not task.done(), "the delete did not wait for the retry's row lock"
            await retry.commit()
            response = await asyncio.wait_for(task, timeout=5)
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "analysis_in_progress"
    analysis = await _analysis(analysis_id)
    assert analysis is not None and analysis.status == "queued" and analysis.clip_id == clip_id
    assert await _clip_exists(clip_id)
    async with db.get_sessionmaker()() as session:
        await session.execute(delete(Analysis).where(Analysis.id == analysis_id))
        await session.commit()


async def test_an_analysis_delete_that_commits_first_makes_the_retry_match_nothing(
    pg_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    user_id = await _signed_up_user_id(pg_client)
    clip_id, analysis_id = await _clip_with_analysis(user_id, "failed")

    # Hold the delete's transaction open after its row delete, so the retry runs against it.
    reached, release = asyncio.Event(), asyncio.Event()
    real_delete_analysis_row = swings_repo.delete_analysis_row

    async def held(session, **kwargs):  # noqa: ANN001, ANN003, ANN202
        deleted = await real_delete_analysis_row(session, **kwargs)
        reached.set()
        await release.wait()
        return deleted

    monkeypatch.setattr(swings_repo, "delete_analysis_row", held)
    deleting = asyncio.create_task(pg_client.delete(f"/api/analyses/{analysis_id}", headers=CSRF))

    async def retry() -> bool:
        async with db.get_sessionmaker()() as session:
            matched = await swings_repo.reset_for_retry(
                session, user_id=user_id, analysis_id=analysis_id, progress=swings_service.initial_progress()
            )
            await session.commit()
        return matched

    retrying: asyncio.Task[bool] | None = None
    try:
        await asyncio.wait_for(reached.wait(), timeout=5)
        retrying = asyncio.create_task(retry())
        await asyncio.sleep(0.3)
        assert not retrying.done(), "the retry did not wait for the delete's row lock"
        release.set()
        response = await asyncio.wait_for(deleting, timeout=5)
        matched = await asyncio.wait_for(retrying, timeout=5)
    finally:
        release.set()
        for task in (deleting, retrying):
            if task is not None and not task.done():
                task.cancel()
        await asyncio.gather(*(t for t in (deleting, retrying) if t is not None), return_exceptions=True)

    assert response.status_code == 204, response.text
    assert matched is False
    assert await _analysis(analysis_id) is None
    assert await _clip_exists(clip_id)
    async with db.get_sessionmaker()() as session:
        await session.execute(delete(Clip).where(Clip.id == clip_id))
        await session.commit()


# --- Delete the account while its analysis runs (Story 5.7) -----------------------------------------


async def test_delete_account_while_its_analysis_runs_leaves_no_files(
    pg_client: AsyncClient,
    clip_files: dict[str, Path],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """`DELETE /api/me` answers 204 while the engine waits; once the worker returns the rows, the
    player's folder and the scratch are gone and no after-terminal hook ran."""
    import logging

    from sqlalchemy import update

    from app.core.files import get_file_store
    from app.core.rules import get_rule_table
    from app.modules.swings.analysis.worker import AnalysisWorker
    from app.modules.swings.models import AnalysisStatus
    from tests import swings_stub_engine as stub

    caplog.set_level(logging.INFO)
    waiting, go = tmp_path / "stub-waiting", tmp_path / "stub-go"
    monkeypatch.setenv("STUB_WAITING_FILE", str(waiting))
    monkeypatch.setenv("STUB_GO_FILE", str(go))
    hooks: list[uuid.UUID] = []

    async def hook(analysis_id: uuid.UUID, user_id: uuid.UUID, status: str) -> None:
        hooks.append(analysis_id)

    monkeypatch.setattr(swings_service, "_after_terminal_hooks", [hook])

    user_id = await _signed_up_user_id(pg_client)
    # The worker must claim this player's job: take every other queued row out of the queue.
    async with db.get_sessionmaker()() as session:
        await session.execute(
            update(Analysis).where(Analysis.status == AnalysisStatus.QUEUED.value).values(status="failed")
        )
        await session.commit()
    response = await _upload(pg_client, clip_files["mp4_4s"])
    assert response.status_code == 201, response.text
    analysis_id = uuid.UUID(response.json()["analysis_id"])
    data = Path(os.environ["DATA_DIR"])
    folder, scratch = data / "users" / str(user_id), data / "tmp" / str(analysis_id)

    worker = AnalysisWorker(
        db.get_sessionmaker(), get_file_store(), get_rule_table(), engine_fn=stub.slow_fault, poll_interval=0.05
    )
    task = asyncio.create_task(worker.run_once())
    try:
        deadline = asyncio.get_running_loop().time() + 60
        while not waiting.exists():
            assert asyncio.get_running_loop().time() < deadline, "the stub engine never started"
            assert not task.done(), "the worker finished before the stub engine waited"
            await asyncio.sleep(0.05)
        assert (await _analysis(analysis_id)).status == "running"  # type: ignore[union-attr]

        deleted = await pg_client.delete("/api/me", headers=CSRF)
        assert deleted.status_code == 204, deleted.text
        assert not task.done()
        assert await _counts(user_id) == (0, 0, 0)
    finally:
        go.write_text("go", encoding="utf-8")
        try:
            assert await asyncio.wait_for(task, 60) is True
        finally:
            await worker.stop()

    assert await _analysis(analysis_id) is None
    assert not folder.exists()
    assert not scratch.exists()
    assert hooks == []
    messages = [r.getMessage() for r in caplog.records]
    assert any(f"event=analysis_discarded analysis_id={analysis_id}" in m for m in messages)
    assert not any("event=analysis_finished" in m and str(analysis_id) in m for m in messages)
    assert (await pg_client.get("/api/me")).status_code == 401


# --- Chat rows cascade (Story 6.4) ----------------------------------------------------------------


async def _seed_chat(user_id: uuid.UUID, analysis_id: uuid.UUID) -> None:
    from app.modules.coach import repo as coach_repo
    from app.modules.coach.chat.service import ChatReply
    from app.modules.coach.grounding import BasedOnFact

    reply = ChatReply(
        kind="answer", refusal_class=None, text="Three things.", source="mock", attempts=1,
        based_on=[BasedOnFact(type="fact", key="rule_table")],
    )  # fmt: skip
    async with db.get_sessionmaker()() as session:
        await coach_repo.add_exchange(
            session, user_id=user_id, analysis_id=analysis_id, question="What did you check?", reply=reply
        )
        await session.commit()


async def _chat_rows(analysis_id: uuid.UUID) -> int:
    from app.modules.coach.models import ChatMessage

    async with db.get_sessionmaker()() as session:
        stmt = select(func.count()).select_from(ChatMessage).where(ChatMessage.analysis_id == analysis_id)
        return int(await session.scalar(stmt) or 0)


@pytest.mark.parametrize(
    ("target", "kept"),
    [("analysis", False), ("clip_with_analysis", False), ("clip_keep_analysis", True), ("account", False)],
)
async def test_chat_rows_follow_their_analysis_on_postgres(pg_client: AsyncClient, target: str, kept: bool) -> None:
    user_id = await _signed_up_user_id(pg_client)
    clip_id, analysis_id = await _clip_with_analysis(user_id, "failed")
    await _seed_chat(user_id, analysis_id)
    assert await _chat_rows(analysis_id) == 2

    if target == "analysis":
        response = await pg_client.delete(f"/api/analyses/{analysis_id}", headers=CSRF)
    elif target == "clip_with_analysis":
        response = await pg_client.delete(f"/api/clips/{clip_id}?keep_analysis=false", headers=CSRF)
    elif target == "clip_keep_analysis":
        response = await pg_client.delete(f"/api/clips/{clip_id}?keep_analysis=true", headers=CSRF)
    else:
        response = await pg_client.delete("/api/me", headers=CSRF)

    assert response.status_code == 204, response.text
    assert await _chat_rows(analysis_id) == (2 if kept else 0)
    assert (await _analysis(analysis_id) is not None) is kept
