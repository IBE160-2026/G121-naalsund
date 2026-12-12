"""The analysis worker (Stories 3.3, 3.4): claim, run the engine in the spawn pool, progress, terminal
write, the per-job timeout and the unified failure log line.

Every test runs a real one-process spawn pool with a stub engine from `tests/swings_stub_engine.py`
on SQLite, through `AnalysisWorker.run_once()`.
"""

import asyncio
import logging
import shutil
import subprocess
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from aicoach_engine import AnalysisResult
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete

from app.core import db, security
from app.core.files import get_file_store
from app.core.rules import get_rule_table
from app.core.settings import get_settings
from app.modules.identity.models import User
from app.modules.swings import service as swings_service
from app.modules.swings.analysis.explanation import TemplateExplanationWriter
from app.modules.swings.analysis.schemas import ExplanationOut
from app.modules.swings.analysis.worker import AnalysisWorker
from app.modules.swings.models import Analysis, Clip
from tests import swings_stub_engine as stub
from tests.conftest import CSRF, PlayerClient

STEP_IDS = ["pose", "events", "measurements", "rules", "explanation"]
LOGGER = "app.swings.analysis"


# --- Fixtures and helpers ------------------------------------------------------------------------


@pytest.fixture(scope="module")
def fps_clips(tmp_path_factory: pytest.TempPathFactory) -> dict[int, Path]:
    """1 s testsrc clips at 60 and 120 fps (the child reads their fps with the engine's `ingest`)."""
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        pytest.skip("ffmpeg/ffprobe is not on PATH")
    folder = tmp_path_factory.mktemp("fps-clips")
    clips: dict[int, Path] = {}
    for fps in (60, 120):
        clips[fps] = folder / f"clip{fps}.mp4"
        subprocess.run(
            [
                "ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "lavfi", "-i", f"testsrc=s=64x48:r={fps}",
                "-t", "1", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(clips[fps]),
            ],  # fmt: skip
            check=True,
            capture_output=True,
        )
    return clips


@pytest.fixture(autouse=True)
def clean_registrations(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(swings_service, "_explanation_writer", None)
    monkeypatch.setattr(swings_service, "_after_terminal_hooks", [])


@pytest.fixture
async def make_worker(
    api_app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[Callable[..., AnalysisWorker]]:
    # The lifespan registered the coach writer (Story 4.3); these tests start from the swings
    # template default and register their own writer where they need one.
    monkeypatch.setattr(swings_service, "_explanation_writer", None)
    # It also registered the playback transcode (Story 5.1, own tests in test_playback.py).
    monkeypatch.setattr(swings_service, "_after_terminal_hooks", [])
    workers: list[AnalysisWorker] = []

    def make(engine_fn: Callable[..., AnalysisResult], *, analysis_timeout: float | None = None) -> AnalysisWorker:
        worker = AnalysisWorker(
            db.get_sessionmaker(),
            get_file_store(),
            get_rule_table(),
            engine_fn=engine_fn,
            poll_interval=0.05,
            analysis_timeout=analysis_timeout,
        )
        workers.append(worker)
        return worker

    yield make
    for worker in workers:
        await worker.stop()


def _user_id(client: AsyncClient) -> UUID:
    return UUID(security.decode_session_token(client.cookies[security.SESSION_COOKIE])["sub"])


async def _queue(player_client: PlayerClient, clip: Path, *, name: str = "Private Name.mp4") -> tuple[UUID, UUID, UUID]:
    """Sign up, upload `clip`: (user_id, analysis_id, clip_id) of the queued analysis."""
    client = await player_client()
    response = await client.post("/api/clips", files={"file": (name, clip.read_bytes(), "video/mp4")}, headers=CSRF)
    assert response.status_code == 201, response.text
    body = response.json()
    return _user_id(client), UUID(body["analysis_id"]), UUID(body["clip_id"])


async def _row(analysis_id: UUID) -> Analysis | None:
    async with db.get_sessionmaker()() as session:
        return await session.get(Analysis, analysis_id)


def _states(row: Analysis) -> list[str]:
    assert [s["id"] for s in row.progress["steps"]] == STEP_IDS
    return [s["state"] for s in row.progress["steps"]]


def _data() -> Path:
    return Path(get_settings().DATA_DIR)


def _keyframes(user_id: UUID, analysis_id: UUID) -> Path:
    return _data() / "users" / str(user_id) / "analyses" / str(analysis_id) / "keyframes"


def _scratch(analysis_id: UUID) -> Path:
    return _data() / "tmp" / str(analysis_id)


def _jpegs(user_id: UUID, analysis_id: UUID) -> list[str]:
    folder = _keyframes(user_id, analysis_id)
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


def _failed_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if "event=analysis_failed" in r.getMessage()]


def _finished_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage() for r in caplog.records if r.name == LOGGER and "event=analysis_finished" in r.getMessage()
    ]


async def _wait_for(predicate: Callable[[], Any], timeout: float = 60.0) -> None:
    deadline = asyncio.get_running_loop().time() + timeout
    while not await predicate():
        assert asyncio.get_running_loop().time() < deadline, "timed out"
        await asyncio.sleep(0.05)


# --- Outcomes ------------------------------------------------------------------------------------


async def test_verified_fault_is_a_result_with_key_frames_and_the_template_text(
    player_client: PlayerClient,
    fps_clips: dict[int, Path],
    make_worker: Callable[..., AnalysisWorker],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    user_id, analysis_id, clip_id = await _queue(player_client, fps_clips[120])
    worker = make_worker(stub.fault)

    assert await worker.run_once() is True

    row = await _row(analysis_id)
    assert row is not None and row.status == "result" and row.error is None
    assert _states(row) == ["done"] * 5
    assert row.progress["fps"] == 120 and row.progress["fps_warning"] is None
    result = AnalysisResult.model_validate(row.result)
    assert result.explanation is not None and result.explanation.source == "template"
    expected = TemplateExplanationWriter(get_rule_table()).render(stub.fault_result(get_rule_table()))
    assert result.explanation.text == expected.explanation_text
    rules = get_rule_table()
    fault = rules.faults[stub.FAULT_KEY]
    for part in (fault.label, rules.coach.band_phrases.high, fault.cause, fault.mechanism, fault.drill.name, "[E3]"):
        assert part in result.explanation.text
    assert "{" not in result.explanation.text
    assert [t.step for t in result.step_timings][-1] == "explanation"
    assert _jpegs(user_id, analysis_id) == ["address.jpg", "impact.jpg", "top.jpg"]
    assert not _scratch(analysis_id).exists()
    assert row.started_at is not None and row.finished_at is not None and row.finished_at >= row.started_at
    lines = _finished_lines(caplog)
    assert len(lines) == 1
    assert lines[0].startswith(f"event=analysis_finished analysis_id={analysis_id} status=result total_ms=")
    assert "Private Name" not in caplog.text and "@example.com" not in caplog.text
    # The clip stays linked.
    assert row.clip_id == clip_id
    # Nothing more to claim.
    assert await worker.run_once() is False


async def test_no_fault_is_a_result_with_the_no_fault_text(
    player_client: PlayerClient, fps_clips: dict[int, Path], make_worker: Callable[..., AnalysisWorker]
) -> None:
    _, analysis_id, _ = await _queue(player_client, fps_clips[120])

    assert await make_worker(stub.no_fault).run_once() is True

    row = await _row(analysis_id)
    assert row is not None and row.status == "result"
    result = AnalysisResult.model_validate(row.result)
    rules = get_rule_table()
    assert result.explanation is not None
    # The no-fault template names no fault (AD-19): the approved EXPERIENCE.md line.
    assert result.explanation.text == rules.coach.templates.no_fault == (
        "No verified fault found. None of my three rules fired. That's a real answer, so I won't invent a drill."
    )
    assert result.explanation.source == "template"


async def test_rejection_keeps_the_engine_steps_and_never_calls_the_writer(
    player_client: PlayerClient, fps_clips: dict[int, Path], make_worker: Callable[..., AnalysisWorker]
) -> None:
    calls: list[AnalysisResult] = []

    class Spy:
        async def write(self, result: AnalysisResult) -> ExplanationOut:
            calls.append(result)
            return ExplanationOut(explanation_text="spy", source="mock")

    swings_service.register_explanation_writer(Spy())
    user_id, analysis_id, clip_id = await _queue(player_client, fps_clips[120])

    assert await make_worker(stub.rejection).run_once() is True

    row = await _row(analysis_id)
    assert row is not None and row.status == "rejection" and row.error is None
    assert _states(row) == ["stopped", "skipped", "skipped", "skipped", "skipped"]
    assert row.progress["steps"][0]["detail"] == "Filmed at 10 fps"
    assert calls == []
    assert row.result == stub.rejection_result(get_rule_table()).model_dump(mode="json")
    assert [r["code"] for r in row.result["reasons"]] == ["fps_below_30"]
    async with db.get_sessionmaker()() as session:
        clip = await session.get(Clip, clip_id)
    assert clip is not None and row.clip_id == clip_id
    assert (_data() / "users" / str(user_id) / "clips" / str(clip_id) / "original.mp4").is_file()


async def test_an_engine_exception_is_failed_with_the_running_step_stopped(
    player_client: PlayerClient,
    fps_clips: dict[int, Path],
    make_worker: Callable[..., AnalysisWorker],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    user_id, analysis_id, clip_id = await _queue(player_client, fps_clips[120])

    assert await make_worker(stub.raising).run_once() is True

    row = await _row(analysis_id)
    assert row is not None and row.status == "failed" and row.error == "engine_error"
    assert _states(row) == ["done", "stopped", "pending", "pending", "pending"]
    assert row.result is None
    assert row.clip_id == clip_id
    assert (_data() / "users" / str(user_id) / "clips" / str(clip_id) / "original.mp4").is_file()
    assert _jpegs(user_id, analysis_id) == []
    assert not _scratch(analysis_id).exists()
    assert _failed_lines(caplog) == [
        f"event=analysis_failed analysis_id={analysis_id} error=engine_error step=events exc=StubEngineError"
    ]
    assert "secret engine message" not in caplog.text and "Private Name" not in caplog.text
    assert len(_finished_lines(caplog)) == 1


async def test_a_crashed_child_is_failed_and_the_next_job_gets_a_fresh_pool(
    player_client: PlayerClient, fps_clips: dict[int, Path], make_worker: Callable[..., AnalysisWorker]
) -> None:
    _, first, _ = await _queue(player_client, fps_clips[120])
    worker = make_worker(stub.crashing)

    assert await worker.run_once() is True

    row = await _row(first)
    assert row is not None and row.status == "failed" and row.error == "engine_error"
    assert _states(row)[0] == "stopped"

    # The broken pool is replaced: the next job runs.
    _, second, _ = await _queue(player_client, fps_clips[120])
    worker._engine_fn = stub.fault  # noqa: SLF001 - swap the stub for the second job
    assert await worker.run_once() is True
    row = await _row(second)
    assert row is not None and row.status == "result"


# --- The explanation writer ---------------------------------------------------------------------


async def test_a_registered_writer_replaces_the_template(
    player_client: PlayerClient, fps_clips: dict[int, Path], make_worker: Callable[..., AnalysisWorker]
) -> None:
    class Writer:
        async def write(self, result: AnalysisResult) -> ExplanationOut:
            return ExplanationOut(explanation_text="Mock text [E3].", observation_text=None, source="mock")

    swings_service.register_explanation_writer(Writer())
    _, analysis_id, _ = await _queue(player_client, fps_clips[120])

    assert await make_worker(stub.fault).run_once() is True

    row = await _row(analysis_id)
    assert row is not None and row.status == "result"
    assert row.result["explanation"] == {"text": "Mock text [E3].", "source": "mock"}


async def test_a_raising_writer_falls_back_to_the_template(
    player_client: PlayerClient, fps_clips: dict[int, Path], make_worker: Callable[..., AnalysisWorker]
) -> None:
    class Broken:
        async def write(self, result: AnalysisResult) -> ExplanationOut:
            raise RuntimeError("the model said no")

    swings_service.register_explanation_writer(Broken())
    _, analysis_id, _ = await _queue(player_client, fps_clips[120])

    assert await make_worker(stub.fault).run_once() is True

    row = await _row(analysis_id)
    assert row is not None and row.status == "result"
    assert _states(row)[-1] == "done"
    assert row.result["explanation"]["source"] == "template"


async def test_a_hanging_writer_times_out_to_the_template(
    player_client: PlayerClient,
    fps_clips: dict[int, Path],
    make_worker: Callable[..., AnalysisWorker],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "1")
    get_settings.cache_clear()

    class Hanging:
        async def write(self, result: AnalysisResult) -> ExplanationOut:
            await asyncio.sleep(30)
            raise AssertionError("not reached")

    swings_service.register_explanation_writer(Hanging())
    _, analysis_id, _ = await _queue(player_client, fps_clips[120])

    started = asyncio.get_running_loop().time()
    assert await make_worker(stub.fault).run_once() is True
    assert asyncio.get_running_loop().time() - started < 25

    row = await _row(analysis_id)
    assert row is not None and row.status == "result"
    assert _states(row)[-1] == "done"
    assert row.result["explanation"]["source"] == "template"


# --- Mid-run -------------------------------------------------------------------------------------


@pytest.fixture
def stub_flags(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    """(waiting, go) flag files for `stub.slow_fault`; set before the pool is created."""
    waiting, go = tmp_path / "stub-waiting", tmp_path / "stub-go"
    monkeypatch.setenv("STUB_WAITING_FILE", str(waiting))
    monkeypatch.setenv("STUB_GO_FILE", str(go))
    return waiting, go


async def test_progress_and_fps_are_written_while_the_run_goes_on(
    player_client: PlayerClient,
    fps_clips: dict[int, Path],
    make_worker: Callable[..., AnalysisWorker],
    stub_flags: tuple[Path, Path],
) -> None:
    waiting, go = stub_flags
    _, analysis_id, _ = await _queue(player_client, fps_clips[60])
    task = asyncio.create_task(make_worker(stub.slow_fault).run_once())
    try:

        async def events_done() -> bool:
            row = await _row(analysis_id)
            return row is not None and row.progress["steps"][1]["state"] == "done"

        await _wait_for(events_done)
        row = await _row(analysis_id)
        assert row is not None and row.status == "running"
        assert _states(row) == ["done", "done", "pending", "pending", "pending"]
        assert row.progress["steps"][0]["detail"] == "Read 20 frames at 120 fps"
        # The engine-read fps of the 60 fps clip, and the server-written warning text.
        assert row.progress["fps"] == 60
        assert row.progress["fps_warning"] == get_rule_table().coach.fps_warning.format(fps="60")
        assert [e["id"] for e in row.progress["partial_evidence"]] == ["E1", "E2", "E6"]
        assert waiting.exists()
    finally:
        go.write_text("go", encoding="utf-8")
        assert await asyncio.wait_for(task, 60) is True
    row = await _row(analysis_id)
    assert row is not None and row.status == "result"
    assert row.progress["fps"] == 60 and row.progress["fps_warning"]


async def test_an_account_deleted_mid_run_leaves_no_user_folder_and_calls_no_hook(
    player_client: PlayerClient,
    fps_clips: dict[int, Path],
    make_worker: Callable[..., AnalysisWorker],
    stub_flags: tuple[Path, Path],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Story 5.7: `DELETE /api/me` while the engine runs answers 204 at once; once the worker is done
    no `users/{u}/` (the key-frame import ran after the purge) and no `tmp/{a}/` remain."""
    caplog.set_level(logging.INFO)
    waiting, go = stub_flags
    hooks: list[tuple[UUID, UUID, str]] = []

    async def hook(analysis_id: UUID, user_id: UUID, status: str) -> None:
        hooks.append((analysis_id, user_id, status))

    swings_service.register_after_terminal_hook(hook)
    client = await player_client()
    response = await client.post(
        "/api/clips", files={"file": ("Private Name.mp4", fps_clips[120].read_bytes(), "video/mp4")}, headers=CSRF
    )
    assert response.status_code == 201, response.text
    user_id, analysis_id = _user_id(client), UUID(response.json()["analysis_id"])
    task = asyncio.create_task(make_worker(stub.slow_fault).run_once())
    try:

        async def stub_waiting() -> bool:
            return waiting.exists()

        await _wait_for(stub_waiting)
        deleted = await client.delete("/api/me", headers=CSRF)
        assert deleted.status_code == 204, deleted.text
        assert not task.done()
        assert await _row(analysis_id) is None
        async with db.get_sessionmaker()() as session:
            assert await session.get(User, user_id) is None
    finally:
        go.write_text("go", encoding="utf-8")
        assert await asyncio.wait_for(task, 60) is True

    assert not (_data() / "users" / str(user_id)).exists()
    assert not _scratch(analysis_id).exists()
    assert hooks == []
    assert _finished_lines(caplog) == []
    assert any(f"event=analysis_discarded analysis_id={analysis_id}" in r.getMessage() for r in caplog.records)
    assert not any("Private Name" in r.getMessage() for r in caplog.records)


async def test_an_analysis_deleted_mid_run_removes_only_its_folder(
    player_client: PlayerClient,
    fps_clips: dict[int, Path],
    make_worker: Callable[..., AnalysisWorker],
    stub_flags: tuple[Path, Path],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The player stays: only `users/{u}/analyses/{a}/` goes; the clip folder is kept."""
    caplog.set_level(logging.INFO)
    waiting, go = stub_flags
    hooks: list[tuple[UUID, UUID, str]] = []

    async def hook(analysis_id: UUID, user_id: UUID, status: str) -> None:
        hooks.append((analysis_id, user_id, status))

    swings_service.register_after_terminal_hook(hook)
    user_id, analysis_id, clip_id = await _queue(player_client, fps_clips[120])
    clip_dir = _data() / "users" / str(user_id) / "clips" / str(clip_id)
    assert [p for p in clip_dir.rglob("*") if p.is_file()]
    task = asyncio.create_task(make_worker(stub.slow_fault).run_once())
    try:

        async def stub_waiting() -> bool:
            return waiting.exists()

        await _wait_for(stub_waiting)
        async with db.get_sessionmaker()() as session:
            await session.execute(delete(Analysis).where(Analysis.id == analysis_id))
            await session.commit()
        assert await _row(analysis_id) is None
    finally:
        go.write_text("go", encoding="utf-8")
        assert await asyncio.wait_for(task, 60) is True

    assert not (_data() / "users" / str(user_id) / "analyses" / str(analysis_id)).exists()
    assert not _scratch(analysis_id).exists()
    assert [p for p in clip_dir.rglob("*") if p.is_file()]
    assert hooks == []
    assert _finished_lines(caplog) == []
    assert any(f"event=analysis_discarded analysis_id={analysis_id}" in r.getMessage() for r in caplog.records)


async def test_hooks_run_after_the_terminal_write_and_a_failing_hook_is_logged(
    player_client: PlayerClient,
    fps_clips: dict[int, Path],
    make_worker: Callable[..., AnalysisWorker],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    seen: list[tuple[UUID, UUID, str, str]] = []

    async def broken(analysis_id: UUID, user_id: UUID, status: str) -> None:
        raise RuntimeError("hook broke")

    async def recorder(analysis_id: UUID, user_id: UUID, status: str) -> None:
        row = await _row(analysis_id)
        assert row is not None
        seen.append((analysis_id, user_id, status, row.status))

    swings_service.register_after_terminal_hook(broken)
    swings_service.register_after_terminal_hook(recorder)
    user_id, analysis_id, _ = await _queue(player_client, fps_clips[120])

    assert await make_worker(stub.fault).run_once() is True

    assert seen == [(analysis_id, user_id, "result", "result")]
    assert any("event=after_terminal_hook outcome=failed" in r.getMessage() for r in caplog.records)


async def test_stale_key_frames_are_removed_at_run_start(
    player_client: PlayerClient, fps_clips: dict[int, Path], make_worker: Callable[..., AnalysisWorker]
) -> None:
    user_id, analysis_id, _ = await _queue(player_client, fps_clips[120])
    stale = _keyframes(user_id, analysis_id) / "x.jpg"
    stale.parent.mkdir(parents=True)
    stale.write_bytes(b"old")
    leftover = _scratch(analysis_id) / "keyframes" / "old.jpg"
    leftover.parent.mkdir(parents=True)
    leftover.write_bytes(b"old")

    assert await make_worker(stub.fault).run_once() is True

    assert _jpegs(user_id, analysis_id) == ["address.jpg", "impact.jpg", "top.jpg"]
    assert not _scratch(analysis_id).exists()


async def test_jobs_are_claimed_oldest_first(
    player_client: PlayerClient, fps_clips: dict[int, Path], make_worker: Callable[..., AnalysisWorker]
) -> None:
    _, first, _ = await _queue(player_client, fps_clips[120])
    _, second, _ = await _queue(player_client, fps_clips[120])
    worker = make_worker(stub.no_fault)

    assert await worker.run_once() is True
    assert (await _row(first)).status == "result"  # type: ignore[union-attr]
    assert (await _row(second)).status == "queued"  # type: ignore[union-attr]


async def test_the_started_worker_loop_runs_queued_jobs(
    player_client: PlayerClient, fps_clips: dict[int, Path], make_worker: Callable[..., AnalysisWorker]
) -> None:
    _, analysis_id, _ = await _queue(player_client, fps_clips[120])
    worker = make_worker(stub.no_fault)
    worker.start()

    async def finished() -> bool:
        row = await _row(analysis_id)
        return row is not None and row.status == "result"

    await _wait_for(finished)
    await worker.stop()


# --- Lifespan ------------------------------------------------------------------------------------


async def test_the_lifespan_fails_running_rows_after_the_sweep_then_starts_the_worker(
    app_env: None, database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app import main
    from app.modules.swings.analysis import worker as worker_module

    order: list[str] = []

    async def sweep() -> None:
        order.append("sweep")

    def start(self: AnalysisWorker) -> None:
        order.append("start")

    async def stop(self: AnalysisWorker) -> None:
        order.append("stop")

    async def fail_running() -> int:
        order.append("fail_running")
        return 0

    async def catch_up() -> int:
        order.append("catch_up")
        return 0

    monkeypatch.setattr(main.swings_startup, "run_startup_sweep", sweep)
    monkeypatch.setattr(main.swings_startup, "fail_running_analyses", fail_running)
    monkeypatch.setattr(main.swings_startup, "transcode_pending_playback", catch_up)
    monkeypatch.setattr(worker_module.AnalysisWorker, "start", start)
    monkeypatch.setattr(worker_module.AnalysisWorker, "stop", stop)

    app = main.create_app(start_worker=True)
    async with app.router.lifespan_context(app):
        # The catch-up and the start run in a background task, so requests are served meanwhile.
        for _ in range(100):
            if "start" in order:
                break
            await asyncio.sleep(0.01)
        assert order == ["sweep", "fail_running", "catch_up", "start"]
    assert order == ["sweep", "fail_running", "catch_up", "start", "stop"]

    order.clear()
    app = main.create_app(start_worker=False)
    async with app.router.lifespan_context(app):
        await asyncio.sleep(0.05)
    assert order == ["sweep", "fail_running"]


async def test_the_lifespan_serves_requests_during_the_catch_up_and_cancels_it_on_shutdown(
    app_env: None, database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app import main
    from app.modules.swings.analysis import worker as worker_module

    started: list[str] = []
    cancelled = asyncio.Event()

    async def catch_up() -> int:
        try:
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            cancelled.set()
            raise
        return 0

    def start(self: AnalysisWorker) -> None:
        started.append("start")

    monkeypatch.setattr(main.swings_startup, "transcode_pending_playback", catch_up)
    monkeypatch.setattr(worker_module.AnalysisWorker, "start", start)

    app = main.create_app(start_worker=True)
    async with app.router.lifespan_context(app):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            assert (await client.get("/api/health")).status_code == 200
    assert cancelled.is_set()
    assert started == []


async def test_the_worker_starts_even_when_the_catch_up_raises(
    app_env: None, database_url: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    from app import main
    from app.modules.swings.analysis import worker as worker_module

    started: list[str] = []

    async def catch_up() -> int:
        raise RuntimeError("boom")

    def start(self: AnalysisWorker) -> None:
        started.append("start")

    async def stop(self: AnalysisWorker) -> None:
        pass

    monkeypatch.setattr(main.swings_startup, "transcode_pending_playback", catch_up)
    monkeypatch.setattr(worker_module.AnalysisWorker, "start", start)
    monkeypatch.setattr(worker_module.AnalysisWorker, "stop", stop)

    app = main.create_app(start_worker=True)
    async with app.router.lifespan_context(app):
        for _ in range(100):
            if started:
                break
            await asyncio.sleep(0.01)
    assert started == ["start"]
    assert "event=playback_catchup outcome=failed exc=RuntimeError" in caplog.text


def test_initial_progress_has_no_fps_yet() -> None:
    progress = swings_service.initial_progress()
    assert progress["fps"] is None and progress["fps_warning"] is None
    assert [s["state"] for s in progress["steps"]] == ["pending"] * 5


def test_the_template_writer_falls_back_when_a_value_is_missing() -> None:
    rules = get_rule_table()
    result = stub.fault_result(rules)
    data = result.model_dump(mode="json")
    for fault in data["faults"]:
        if fault["key"] == stub.FAULT_KEY:
            fault["drill"] = None
    out = TemplateExplanationWriter(rules).render(AnalysisResult.model_validate(data))
    label = rules.faults[stub.FAULT_KEY].label
    assert out.explanation_text == f"{label}, {rules.coach.band_phrases.high}."
    assert out.source == "template"

    data = stub.no_fault_result(rules).model_dump(mode="json")
    data["faults"] = []
    out = TemplateExplanationWriter(rules).render(AnalysisResult.model_validate(data))
    assert out.explanation_text == rules.coach.ui_copy.no_fault_title + "."



# --- Review follow-ups ---------------------------------------------------------------------------


async def test_a_writer_observation_text_is_stored_and_the_template_uses_the_template_text(
    player_client: PlayerClient, fps_clips: dict[int, Path], make_worker: Callable[..., AnalysisWorker]
) -> None:
    class Writer:
        async def write(self, result: AnalysisResult) -> ExplanationOut:
            return ExplanationOut(explanation_text="Mock text.", observation_text="X", source="mock")

    swings_service.register_explanation_writer(Writer())
    _, analysis_id, _ = await _queue(player_client, fps_clips[120])

    assert await make_worker(stub.fault_with_observation).run_once() is True

    row = await _row(analysis_id)
    assert row is not None and row.status == "result"
    result = AnalysisResult.model_validate(row.result)
    assert result.observation is not None and result.observation.text == "X"

    rules = get_rule_table()
    out = TemplateExplanationWriter(rules).render(stub.fault_with_observation_result(rules))
    assert out.observation_text == rules.observations["trail_hip_sway"].template


async def test_a_progress_write_error_fails_the_job_and_the_next_job_still_runs(
    player_client: PlayerClient,
    fps_clips: dict[int, Path],
    make_worker: Callable[..., AnalysisWorker],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.modules.swings import repo_system

    real = repo_system.update_progress

    async def broken(*_: object, **__: object) -> bool:
        raise RuntimeError("database went away")

    monkeypatch.setattr(repo_system, "update_progress", broken)
    _, first, _ = await _queue(player_client, fps_clips[120])
    worker = make_worker(stub.fault)

    assert await worker.run_once() is True

    row = await _row(first)
    assert row is not None and row.status == "failed" and row.error == "engine_error"
    assert row.result is None

    monkeypatch.setattr(repo_system, "update_progress", real)
    _, second, _ = await _queue(player_client, fps_clips[120])
    assert await asyncio.wait_for(worker.run_once(), 60) is True
    row = await _row(second)
    assert row is not None and row.status == "result"


async def test_a_key_frame_import_error_is_failed_with_no_files_left(
    player_client: PlayerClient,
    fps_clips: dict[int, Path],
    make_worker: Callable[..., AnalysisWorker],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.core.files import FileStore

    def broken(self: FileStore, src: Path, dest: Path) -> None:
        raise OSError("disk full")

    user_id, analysis_id, _ = await _queue(player_client, fps_clips[120])
    monkeypatch.setattr(FileStore, "move_in", broken)

    assert await make_worker(stub.fault).run_once() is True

    row = await _row(analysis_id)
    assert row is not None and row.status == "failed" and row.error == "engine_error"
    assert row.result is None
    assert _jpegs(user_id, analysis_id) == []
    assert not _scratch(analysis_id).exists()


async def test_stop_during_a_job_kills_the_child_and_leaves_the_row_running(
    player_client: PlayerClient,
    fps_clips: dict[int, Path],
    make_worker: Callable[..., AnalysisWorker],
    stub_flags: tuple[Path, Path],
) -> None:
    waiting, _go = stub_flags  # the go flag is never written
    _, analysis_id, _ = await _queue(player_client, fps_clips[120])
    worker = make_worker(stub.slow_fault)
    worker.start()

    async def stub_waiting() -> bool:
        return waiting.exists()

    await _wait_for(stub_waiting)
    pool = worker._pool  # noqa: SLF001 - the child to check
    assert pool is not None
    children = list(pool._processes.values())  # noqa: SLF001
    assert children

    await asyncio.wait_for(worker.stop(), 15)

    for child in children:
        child.join(10)
        assert not child.is_alive()
    row = await _row(analysis_id)
    assert row is not None and row.status == "running"


# --- The timeout (Story 3.4) ------------------------------------------------------------------------


async def test_a_hanging_engine_times_out_after_the_pool_is_replaced(
    player_client: PlayerClient,
    fps_clips: dict[int, Path],
    make_worker: Callable[..., AnalysisWorker],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    from app.modules.swings import repo_system

    caplog.set_level(logging.INFO)
    user_id, analysis_id, clip_id = await _queue(player_client, fps_clips[120])
    worker = make_worker(stub.hanging, analysis_timeout=1)
    # Spawn and import in the child first, so the 1 s deadline measures the engine call, not the start-up.
    old_pool, _ = worker._ensure_pool()  # noqa: SLF001
    await asyncio.wait_for(asyncio.wrap_future(old_pool.submit(stub.warm)), 60)
    old_children = list(old_pool._processes.values())  # noqa: SLF001

    real_finish = repo_system.finish_job
    pools_at_finish: list[object] = []

    async def spy(*args: Any, **kwargs: Any) -> bool:
        pools_at_finish.append(worker._pool)  # noqa: SLF001
        return await real_finish(*args, **kwargs)

    monkeypatch.setattr(repo_system, "finish_job", spy)

    started = asyncio.get_running_loop().time()
    assert await asyncio.wait_for(worker.run_once(), 30) is True
    assert asyncio.get_running_loop().time() - started < 15

    row = await _row(analysis_id)
    assert row is not None and row.status == "failed" and row.error == "timeout"
    assert _states(row) == ["stopped", "pending", "pending", "pending", "pending"]
    assert row.result is None and row.finished_at is not None
    assert row.clip_id == clip_id
    assert _jpegs(user_id, analysis_id) == []
    assert not _scratch(analysis_id).exists()
    # The new pool existed (and the old one was gone) when the terminal write ran.
    assert len(pools_at_finish) == 1
    assert pools_at_finish[0] is not None and pools_at_finish[0] is not old_pool
    for child in old_children:
        child.join(10)
        assert not child.is_alive()
    assert _failed_lines(caplog) == [
        f"event=analysis_failed analysis_id={analysis_id} error=timeout step=pose exc=none"
    ]
    assert "Private Name" not in caplog.text


async def test_the_next_job_after_a_timeout_runs_on_the_new_pool(
    player_client: PlayerClient, fps_clips: dict[int, Path], make_worker: Callable[..., AnalysisWorker]
) -> None:
    _, first, _ = await _queue(player_client, fps_clips[120])
    _, second, _ = await _queue(player_client, fps_clips[120])
    worker = make_worker(stub.hanging, analysis_timeout=1)

    assert await asyncio.wait_for(worker.run_once(), 30) is True
    row = await _row(first)
    assert row is not None and row.status == "failed" and row.error == "timeout"
    pool = worker._pool  # noqa: SLF001
    assert pool is not None

    worker._engine_fn = stub.fault  # noqa: SLF001
    worker._analysis_timeout = 60  # noqa: SLF001
    assert await asyncio.wait_for(worker.run_once(), 60) is True
    row = await _row(second)
    assert row is not None and row.status == "result"
    assert worker._pool is pool  # noqa: SLF001


async def test_an_engine_timeout_error_is_an_engine_error_and_keeps_the_pool(
    player_client: PlayerClient,
    fps_clips: dict[int, Path],
    make_worker: Callable[..., AnalysisWorker],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    _, analysis_id, _ = await _queue(player_client, fps_clips[120])
    worker = make_worker(stub.timing_out, analysis_timeout=600)
    pool, _ = worker._ensure_pool()  # noqa: SLF001

    assert await asyncio.wait_for(worker.run_once(), 60) is True

    row = await _row(analysis_id)
    assert row is not None and row.status == "failed" and row.error == "engine_error"
    assert worker._pool is pool  # noqa: SLF001
    assert _failed_lines(caplog) == [
        f"event=analysis_failed analysis_id={analysis_id} error=engine_error step=pose exc=TimeoutError"
    ]


async def test_a_crash_logs_one_failure_line_with_the_stopped_step(
    player_client: PlayerClient,
    fps_clips: dict[int, Path],
    make_worker: Callable[..., AnalysisWorker],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    _, analysis_id, _ = await _queue(player_client, fps_clips[120])

    assert await make_worker(stub.crashing).run_once() is True

    assert _failed_lines(caplog) == [
        f"event=analysis_failed analysis_id={analysis_id} error=engine_error step=pose exc=BrokenProcessPool"
    ]


async def test_the_default_timeout_comes_from_the_settings(api_app: FastAPI) -> None:
    worker = AnalysisWorker(db.get_sessionmaker(), get_file_store(), get_rule_table())
    assert worker._analysis_timeout == get_settings().ANALYSIS_TIMEOUT_SECONDS  # noqa: SLF001


# --- The coach writer (Story 4.3) ----------------------------------------------------------------


async def test_the_lifespan_registers_the_coach_writer(api_app: FastAPI) -> None:
    from app.modules.coach.explanation.writer import CoachExplanationWriter

    writer = swings_service.get_explanation_writer()
    assert isinstance(writer, CoachExplanationWriter)
    assert writer.source == "mock"


def _register_coach_writer(llm: Any = None) -> Any:
    from app.modules.coach.explanation.service import register_coach_explanation_writer
    from app.modules.coach.explanation.writer import CoachExplanationWriter

    if llm is None:
        return register_coach_explanation_writer(get_settings(), get_rule_table())
    writer = CoachExplanationWriter(
        llm, get_rule_table(), source="llm", timeout_seconds=get_settings().LLM_TIMEOUT_SECONDS
    )
    swings_service.register_explanation_writer(writer)
    return writer


async def test_mock_mode_upload_to_result_has_the_grounded_mock_explanation(
    player_client: PlayerClient,
    fps_clips: dict[int, Path],
    make_worker: Callable[..., AnalysisWorker],
    caplog: pytest.LogCaptureFixture,
) -> None:
    from app.modules.coach.facts import build_coach_facts
    from app.modules.coach.grounding import ExplainOut, FeelCue, grounding_check

    caplog.set_level(logging.INFO)
    _register_coach_writer()
    client = await player_client()
    response = await client.post(
        "/api/clips", files={"file": ("Private Name.mp4", fps_clips[120].read_bytes(), "video/mp4")}, headers=CSRF
    )
    assert response.status_code == 201, response.text
    analysis_id = response.json()["analysis_id"]

    assert await make_worker(stub.fault_with_observation).run_once() is True

    body = (await client.get(f"/api/analyses/{analysis_id}")).json()
    assert body["status"] == "result"
    assert [s["state"] for s in body["progress"]["steps"]] == ["done"] * 5
    result = AnalysisResult.model_validate(body["result"])
    assert result.explanation is not None and result.explanation.source == "mock"
    assert result.explanation.text
    assert result.observation is not None and result.observation.text == result.observation.template_text

    # The stored text is the mock body + one feel cue per verified fault, and it passes grounding.
    rules = get_rule_table()
    facts = build_coach_facts(result, rules)
    body_text, *cues = result.explanation.text.split("\n\n")
    verified = [f.key for f in facts.faults if f.outcome == "verified"]
    assert len(cues) == len(verified) >= 1
    checked = ExplainOut(
        body=body_text, feel_cues=[FeelCue(fault_key=k, text=t) for k, t in zip(verified, cues, strict=True)]
    )
    assert grounding_check(checked, facts, "explanation").passed

    timing = next(t for t in result.step_timings if t.step == "explanation")
    assert timing.ms < 1000
    assert [r.getMessage() for r in caplog.records if "event=explanation_fallback" in r.getMessage()] == []
    assert "Private Name" not in caplog.text and "@example.com" not in caplog.text


async def test_a_hanging_model_inside_the_coach_writer_ends_with_the_template(
    player_client: PlayerClient,
    fps_clips: dict[int, Path],
    make_worker: Callable[..., AnalysisWorker],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "1")
    get_settings.cache_clear()

    class HangingLLM:
        async def explain(self, facts: Any, *, analysis_id: str | None = None) -> Any:
            await asyncio.sleep(30)
            raise AssertionError("not reached")

    _register_coach_writer(HangingLLM())
    _, analysis_id, _ = await _queue(player_client, fps_clips[120])

    started = asyncio.get_running_loop().time()
    assert await make_worker(stub.fault).run_once() is True
    assert asyncio.get_running_loop().time() - started < 25

    row = await _row(analysis_id)
    assert row is not None and row.status == "result"
    assert _states(row)[-1] == "done"
    assert row.result["explanation"]["source"] == "template"
    expected = TemplateExplanationWriter(get_rule_table()).render(stub.fault_result(get_rule_table()))
    assert row.result["explanation"]["text"] == expected.explanation_text
    # The writer's own timeout won the race (the worker's outer timeout has a grace).
    fallbacks = [r.getMessage() for r in caplog.records if "event=explanation_fallback" in r.getMessage()]
    assert fallbacks == [f"event=explanation_fallback analysis_id={analysis_id} part=explanation reason=timeout"]


async def test_a_rejection_never_calls_the_coach_writer(
    player_client: PlayerClient, fps_clips: dict[int, Path], make_worker: Callable[..., AnalysisWorker]
) -> None:
    calls: list[str | None] = []

    class SpyLLM:
        async def explain(self, facts: Any, *, analysis_id: str | None = None) -> Any:
            calls.append(analysis_id)
            raise AssertionError("not called for a rejection")

    writer = _register_coach_writer(SpyLLM())
    write_calls: list[AnalysisResult] = []
    real_write = writer.write

    async def spy_write(result: AnalysisResult) -> ExplanationOut:
        write_calls.append(result)
        return await real_write(result)

    writer.write = spy_write
    _, analysis_id, _ = await _queue(player_client, fps_clips[120])

    assert await make_worker(stub.rejection).run_once() is True

    row = await _row(analysis_id)
    assert row is not None and row.status == "rejection"
    assert AnalysisResult.model_validate(row.result).explanation is None
    assert write_calls == [] and calls == []
