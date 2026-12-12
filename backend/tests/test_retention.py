"""Retention (Story 5.8, SM-11): every clip a player sends stays in their swing library across sign-out
and sign-in until they delete it, and a refused sign-up stores nothing.

One clip follows the real path: upload -> stub-engine run in the worker (the lifespan's playback hook
makes the playback copy) -> sign out -> sign in -> list -> playback (200 and 206) -> delete.
Clips are made with the ffmpeg `testsrc` fixture (`clip_files`); never `samples/` or `EVAL_DATA_DIR`.
"""

from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from aicoach_engine import AnalysisResult
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import func, select

from app.core import db, security
from app.core.files import get_file_store
from app.core.rules import get_rule_table
from app.modules.identity.models import User
from app.modules.swings import service as swings_service
from app.modules.swings.analysis.worker import AnalysisWorker
from app.modules.swings.library import playback
from tests import swings_stub_engine as stub
from tests.conftest import CSRF, MISSING, PlayerClient, signup_body
from tests.test_library_list import _user_id

EMAIL = "keeper@example.com"
PASSWORD = signup_body()["password"]


@pytest.fixture
async def make_worker(api_app: FastAPI) -> AsyncIterator[Callable[..., AnalysisWorker]]:
    """Workers on the test app's database and DATA_DIR. The after-terminal hooks the lifespan
    registered (the playback transcode) stay as they are."""
    workers: list[AnalysisWorker] = []

    def make(engine_fn: Callable[..., AnalysisResult]) -> AnalysisWorker:
        worker = AnalysisWorker(
            db.get_sessionmaker(), get_file_store(), get_rule_table(), engine_fn=engine_fn, poll_interval=0.05
        )
        workers.append(worker)
        return worker

    yield make
    for worker in workers:
        await worker.stop()


async def _upload(client: AsyncClient, clip: Path) -> tuple[UUID, UUID]:
    """Send `clip`: (clip_id, analysis_id)."""
    response = await client.post(
        "/api/clips", files={"file": ("swing.mp4", clip.read_bytes(), "video/mp4")}, headers=CSRF
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return UUID(body["clip_id"]), UUID(body["analysis_id"])


async def _rows_by_clip(client: AsyncClient) -> dict[str, dict[str, Any]]:
    response = await client.get("/api/clips")
    assert response.status_code == 200, response.text
    return {row["clip_id"]: row for row in response.json()["rows"]}


async def _signed_in_again(client: AsyncClient) -> AsyncClient:
    """Sign `client` out, check the session is gone, then sign in again with the same credentials."""
    response = await client.post("/api/auth/signout", headers=CSRF)
    assert response.status_code == 204, response.text
    assert not client.cookies.get(security.SESSION_COOKIE)
    assert (await client.get("/api/clips")).status_code == 401
    response = await client.post("/api/auth/signin", json={"email": EMAIL, "password": PASSWORD}, headers=CSRF)
    assert response.status_code == 200, response.text
    return client


@pytest.mark.parametrize("keep_analysis", ["true", "false"])
async def test_clips_are_kept_across_sign_out_until_the_player_deletes_one(
    player_client: PlayerClient,
    clip_files: dict[str, Path],
    make_worker: Callable[..., AnalysisWorker],
    keep_analysis: str,
) -> None:
    assert playback.playback_after_terminal in swings_service.after_terminal_hooks()
    client = await player_client(email=EMAIL)
    user_id = _user_id(client)
    first, first_analysis = await _upload(client, clip_files["mp4_4s"])
    second, second_analysis = await _upload(client, clip_files["mp4_4s"])

    assert await make_worker(stub.fault).run_once() is True
    assert await make_worker(stub.rejection).run_once() is True

    client = await _signed_in_again(client)
    assert _user_id(client) == user_id

    rows = await _rows_by_clip(client)
    assert set(rows) == {str(first), str(second)}
    assert sorted(r["state"] for r in rows.values()) == ["rejection", "result"]
    assert {r["playback_state"] for r in rows.values()} == {"ready"}

    store = get_file_store()
    for clip_id in (first, second):
        size = store.clip_playback(user_id, clip_id).stat().st_size
        full = await client.get(f"/api/clips/{clip_id}/video")
        assert full.status_code == 200, full.text
        assert full.headers["accept-ranges"] == "bytes"
        assert len(full.content) == int(full.headers["content-length"]) == size
        part = await client.get(f"/api/clips/{clip_id}/video", headers={"Range": "bytes=0-99"})
        assert part.status_code == 206, part.text
        assert part.headers["content-range"] == f"bytes 0-99/{size}"
        assert part.content == full.content[:100]

    deleted, kept = (first, second)
    response = await client.delete(f"/api/clips/{deleted}?keep_analysis={keep_analysis}", headers=CSRF)

    assert response.status_code == 204, response.text
    assert not store.clip_dir(user_id, deleted).exists()
    assert store.clip_dir(user_id, kept).is_dir()
    assert store.clip_playback(user_id, kept).is_file()
    rows = await _rows_by_clip(client)
    assert str(kept) in rows and str(deleted) not in rows
    response = await client.get("/api/analyses")
    assert response.status_code == 200, response.text
    analyses = {row["analysis_id"]: row for row in response.json()["rows"]}
    assert str(second_analysis) in analyses
    if keep_analysis == "true":
        assert analyses[str(first_analysis)]["clip_id"] is None
    else:
        assert str(first_analysis) not in analyses
    assert (await client.get(f"/api/clips/{kept}/video")).status_code == 200


# --- A refused sign-up stores nothing -------------------------------------------------------------


@pytest.mark.parametrize(
    ("overrides", "code"),
    [
        ({"consent": MISSING}, "consent_required"),
        ({"consent": False}, "consent_required"),
        ({"consent_version": "2020-01-01"}, "consent_outdated"),
    ],
    ids=["consent-missing", "consent-false", "consent-outdated"],
)
async def test_a_sign_up_without_current_consent_stores_nothing(
    client: AsyncClient, overrides: dict[str, Any], code: str
) -> None:
    response = await client.post("/api/auth/signup", json=signup_body(email=EMAIL, **overrides), headers=CSRF)

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == code
    async with db.get_sessionmaker()() as session:
        assert await session.scalar(select(func.count()).select_from(User).where(User.email == EMAIL)) == 0
    users_root = get_file_store().users_root
    assert not users_root.exists() or not any(users_root.iterdir())
