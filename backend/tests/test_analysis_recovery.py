"""Recovery (Story 3.4): `running` rows after a restart become `failed`/`restart`, and a `failed`
analysis with its clip can be retried with `POST /api/analyses/{analysis_id}/retry`.
"""

import json
import logging
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import update

from app.core import db, security
from app.core.files import get_file_store
from app.core.rules import get_rule_table
from app.core.settings import get_settings
from app.export_openapi import render
from app.modules.swings import service as swings_service
from app.modules.swings import startup as swings_startup
from app.modules.swings.analysis.worker import AnalysisWorker
from app.modules.swings.models import Analysis
from tests import swings_stub_engine as stub
from tests.conftest import CSRF, PlayerClient

STEP_IDS = ["pose", "events", "measurements", "rules", "explanation"]
RETRY_MESSAGE = "This analysis can't be run again. Send the clip as a new swing."


# --- Helpers -------------------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def clean_registrations(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(swings_service, "_explanation_writer", None)
    monkeypatch.setattr(swings_service, "_after_terminal_hooks", [])


@pytest.fixture
async def make_worker(api_app: FastAPI) -> AsyncIterator[Callable[..., AnalysisWorker]]:
    workers: list[AnalysisWorker] = []

    def make(engine_fn: Callable[..., Any]) -> AnalysisWorker:
        worker = AnalysisWorker(
            db.get_sessionmaker(), get_file_store(), get_rule_table(), engine_fn=engine_fn, poll_interval=0.05
        )
        workers.append(worker)
        return worker

    yield make
    for worker in workers:
        await worker.stop()


def _user_id(client: AsyncClient) -> UUID:
    return UUID(security.decode_session_token(client.cookies[security.SESSION_COOKIE])["sub"])


async def _upload(client: AsyncClient, clip: Path) -> UUID:
    response = await client.post(
        "/api/clips", files={"file": ("Private Name.mp4", clip.read_bytes(), "video/mp4")}, headers=CSRF
    )
    assert response.status_code == 201, response.text
    return UUID(response.json()["analysis_id"])


async def _set(analysis_id: UUID, **values: Any) -> None:
    async with db.get_sessionmaker()() as session:
        await session.execute(
            update(Analysis).where(Analysis.id == analysis_id).values(**values).execution_options(synchronize_session=False)
        )
        await session.commit()


async def _row(analysis_id: UUID) -> Analysis | None:
    async with db.get_sessionmaker()() as session:
        return await session.get(Analysis, analysis_id)


async def _snapshot(analysis_id: UUID) -> tuple[Any, ...]:
    row = await _row(analysis_id)
    assert row is not None
    return (
        row.status, row.error, json.dumps(row.progress, sort_keys=True), json.dumps(row.result, sort_keys=True),
        row.started_at, row.finished_at, row.clip_id, row.created_at,
    )  # fmt: skip


def _progress(states: list[str]) -> dict[str, Any]:
    return {
        "steps": [{"id": s, "state": st, "detail": None} for s, st in zip(STEP_IDS, states, strict=True)],
        "partial_evidence": [{"id": "E1", "kind": "key_frame", "event": "address", "label": "Address"}],
        "fps": 120,
        "fps_warning": None,
    }


def _data() -> Path:
    return Path(get_settings().DATA_DIR)


def _scratch(analysis_id: UUID) -> Path:
    return _data() / "tmp" / str(analysis_id)


def _keyframes(user_id: UUID, analysis_id: UUID) -> Path:
    return _data() / "users" / str(user_id) / "analyses" / str(analysis_id) / "keyframes"


def _failed_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if "event=analysis_failed" in r.getMessage()]


async def _failed_with_clip(client: AsyncClient, clip: Path) -> UUID:
    analysis_id = await _upload(client, clip)
    now = db.utcnow()
    await _set(
        analysis_id, status="failed", error="engine_error", started_at=now, finished_at=now,
        progress=_progress(["done", "stopped", "pending", "pending", "pending"]),
    )  # fmt: skip
    return analysis_id


# --- Restart -------------------------------------------------------------------------------------


async def test_running_rows_become_failed_restart_at_startup(
    player_client: PlayerClient, clip_files: dict[str, Path], caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    player = await player_client()
    a = await _upload(player, clip_files["mp4_4s"])
    b = await _upload(player, clip_files["mp4_4s"])
    c = await _upload(player, clip_files["mp4_4s"])
    now = db.utcnow()
    await _set(a, status="running", started_at=now, progress=_progress(["done", "running", "pending", "pending", "pending"]))
    result = stub.fault_result(get_rule_table()).model_dump(mode="json")
    await _set(c, status="result", result=result, started_at=now, finished_at=now, progress=_progress(["done"] * 5))
    scratch = _scratch(a) / "keyframes"
    scratch.mkdir(parents=True)
    (scratch / "top.jpg").write_bytes(stub.TINY_JPEG)
    before_b, before_c = await _snapshot(b), await _snapshot(c)

    assert await swings_startup.fail_running_analyses() == 1

    row = await _row(a)
    assert row is not None and row.status == "failed" and row.error == "restart"
    assert [s["state"] for s in row.progress["steps"]] == ["done", "stopped", "pending", "pending", "pending"]
    assert row.result is None and row.finished_at is not None and row.started_at is not None
    assert row.clip_id is not None
    assert not _scratch(a).exists()
    assert await _snapshot(b) == before_b and (await _row(b)).status == "queued"  # type: ignore[union-attr]
    assert await _snapshot(c) == before_c
    assert _failed_lines(caplog) == [f"event=analysis_failed analysis_id={a} error=restart step=events exc=none"]
    assert "Private Name" not in caplog.text and "@example.com" not in caplog.text

    # Nothing left running: a second call changes nothing.
    assert await swings_startup.fail_running_analyses() == 0


async def test_a_failed_scratch_delete_at_startup_is_logged_and_never_raises(
    player_client: PlayerClient,
    clip_files: dict[str, Path],
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.core.files import FileStore

    caplog.set_level(logging.INFO)
    player = await player_client()
    ids = [await _upload(player, clip_files["mp4_4s"]) for _ in range(2)]
    for analysis_id in ids:
        await _set(analysis_id, status="running", started_at=db.utcnow(), progress=_progress(["running"] + ["pending"] * 4))

    def broken(self: FileStore, path: Path) -> None:
        raise OSError("locked")

    monkeypatch.setattr(FileStore, "delete_tree", broken)

    assert await swings_startup.fail_running_analyses() == 2

    for analysis_id in ids:
        row = await _row(analysis_id)
        assert row is not None and row.status == "failed" and row.error == "restart"
    assert sorted(_failed_lines(caplog)) == sorted(
        f"event=analysis_failed analysis_id={a} error=restart step=pose exc=none" for a in ids
    )
    cleanup = [r.getMessage() for r in caplog.records if "event=analysis_cleanup outcome=failed" in r.getMessage()]
    assert len(cleanup) == len(ids)
    assert all(line.endswith("exc=OSError") for line in cleanup)
    assert "locked" not in caplog.text


async def test_a_restart_failure_reads_as_failed_with_the_step_stopped(
    player_client: PlayerClient, clip_files: dict[str, Path]
) -> None:
    player = await player_client()
    analysis_id = await _upload(player, clip_files["mp4_4s"])
    await _set(analysis_id, status="running", started_at=db.utcnow(), progress=_progress(["running"] + ["pending"] * 4))

    assert await swings_startup.fail_running_analyses() == 1

    body = (await player.get(f"/api/analyses/{analysis_id}")).json()
    assert body["status"] == "failed" and body["result"] is None
    assert body["progress"]["steps"][0]["state"] == "stopped"
    assert body["finished_at"] is not None


async def test_a_queued_row_is_run_by_the_worker_after_the_restart_rule(
    player_client: PlayerClient, clip_files: dict[str, Path], make_worker: Callable[..., AnalysisWorker]
) -> None:
    player = await player_client()
    stuck = await _upload(player, clip_files["mp4_4s"])
    waiting = await _upload(player, clip_files["mp4_4s"])
    await _set(stuck, status="running", started_at=db.utcnow())

    assert await swings_startup.fail_running_analyses() == 1
    worker = make_worker(stub.no_fault)
    assert await worker.run_once() is True

    assert (await _row(waiting)).status == "result"  # type: ignore[union-attr]
    assert (await _row(stuck)).status == "failed"  # type: ignore[union-attr]
    assert await worker.run_once() is False


# --- Retry ---------------------------------------------------------------------------------------


async def test_retry_puts_a_failed_analysis_back_in_the_queue_and_the_worker_reruns_it(
    player_client: PlayerClient,
    clip_files: dict[str, Path],
    make_worker: Callable[..., AnalysisWorker],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    player = await player_client()
    user_id = _user_id(player)
    analysis_id = await _failed_with_clip(player, clip_files["mp4_4s"])
    old = _keyframes(user_id, analysis_id) / "old.jpg"
    old.parent.mkdir(parents=True)
    old.write_bytes(b"old")
    clip_before = (await player.get(f"/api/analyses/{analysis_id}")).json()["clip"]

    response = await player.post(f"/api/analyses/{analysis_id}/retry", headers=CSRF)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["id"] == str(analysis_id) and body["status"] == "queued"
    assert body["progress"] == {
        "steps": [{"id": s, "state": "pending", "detail": None} for s in STEP_IDS],
        "partial_evidence": [],
        "fps": None,
        "fps_warning": None,
    }
    assert body["result"] is None and body["started_at"] is None and body["finished_at"] is None
    assert body["fps"] is None and body["fps_warning"] is None
    assert body["clip"] == clip_before
    row = await _row(analysis_id)
    assert row is not None and row.error is None and row.result is None
    retried = [r.getMessage() for r in caplog.records if "event=analysis_retried" in r.getMessage()]
    assert retried == [f"event=analysis_retried analysis_id={analysis_id}"]

    assert await make_worker(stub.fault).run_once() is True

    row = await _row(analysis_id)
    assert row is not None and row.status == "result" and row.error is None
    assert sorted(p.name for p in _keyframes(user_id, analysis_id).iterdir()) == ["address.jpg", "impact.jpg", "top.jpg"]
    # The clip was not copied: still the one original.
    clips = list((_data() / "users" / str(user_id) / "clips").iterdir())
    assert len(clips) == 1


@pytest.mark.parametrize("status", ["queued", "running", "result", "rejection"])
async def test_retry_is_refused_unless_failed(
    player_client: PlayerClient, clip_files: dict[str, Path], status: str
) -> None:
    player = await player_client()
    analysis_id = await _upload(player, clip_files["mp4_4s"])
    if status == "result":
        result = stub.fault_result(get_rule_table()).model_dump(mode="json")
        await _set(analysis_id, status=status, result=result, finished_at=db.utcnow())
    elif status == "rejection":
        result = stub.rejection_result(get_rule_table()).model_dump(mode="json")
        await _set(analysis_id, status=status, result=result, finished_at=db.utcnow())
    elif status == "running":
        await _set(analysis_id, status=status, started_at=db.utcnow())
    before = await _snapshot(analysis_id)

    response = await player.post(f"/api/analyses/{analysis_id}/retry", headers=CSRF)

    assert response.status_code == 409
    assert response.json() == {"error": {"code": "retry_not_allowed", "message": RETRY_MESSAGE}}
    assert await _snapshot(analysis_id) == before


async def test_retry_is_refused_without_the_clip(player_client: PlayerClient, clip_files: dict[str, Path]) -> None:
    player = await player_client()
    analysis_id = await _failed_with_clip(player, clip_files["mp4_4s"])
    await _set(analysis_id, clip_id=None)
    before = await _snapshot(analysis_id)

    response = await player.post(f"/api/analyses/{analysis_id}/retry", headers=CSRF)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "retry_not_allowed"
    assert await _snapshot(analysis_id) == before


async def test_retry_of_another_players_or_an_unknown_analysis_is_not_found(
    player_client: PlayerClient, clip_files: dict[str, Path]
) -> None:
    owner = await player_client()
    other = await player_client()
    analysis_id = await _failed_with_clip(owner, clip_files["mp4_4s"])
    before = await _snapshot(analysis_id)

    for target in (analysis_id, uuid4()):
        response = await other.post(f"/api/analyses/{target}/retry", headers=CSRF)
        assert response.status_code == 404
        assert response.json() == {"error": {"code": "not_found", "message": "Not found."}}
    assert await _snapshot(analysis_id) == before


async def test_retry_without_the_csrf_header_is_refused(
    player_client: PlayerClient, clip_files: dict[str, Path]
) -> None:
    player = await player_client()
    analysis_id = await _failed_with_clip(player, clip_files["mp4_4s"])
    before = await _snapshot(analysis_id)

    response = await player.post(f"/api/analyses/{analysis_id}/retry")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_header_missing"
    assert await _snapshot(analysis_id) == before


async def test_retry_signed_out_is_not_authenticated(client: AsyncClient) -> None:
    response = await client.post(f"/api/analyses/{uuid4()}/retry", headers=CSRF)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


def test_retry_analysis_is_in_the_contract() -> None:
    schema = json.loads(render())
    item = schema["paths"]["/api/analyses/{analysis_id}/retry"]
    assert set(item) == {"post"}
    operation = item["post"]
    assert operation["operationId"] == "retry_analysis"
    responses = operation["responses"]
    assert set(responses) == {"200", "401", "403", "404", "409", "422", "500"}
    assert responses["200"]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/AnalysisView"
    assert "retry_not_allowed" in responses["409"]["description"]
    assert "retry_not_allowed" in schema["components"]["schemas"]["ErrorCode"]["enum"]
    assert "requestBody" not in operation
