"""The playback transcode (Story 5.1): the after-terminal hook, its fallbacks, the clip-deleted race,
the startup catch-up and `repo_system.list_pending_playback`.

Clips are made with ffmpeg `testsrc` (H.264 mp4, a rotated HEVC mov); never `samples/` or `EVAL_DATA_DIR`.
The worker runs a real one-process spawn pool with the stub engines from `tests/swings_stub_engine.py`.
"""

import json
import logging
import shutil
import struct
import subprocess
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from aicoach_engine import AnalysisResult
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import delete, update

from app.core import db, security
from app.core.files import get_file_store
from app.core.rules import get_rule_table
from app.modules.swings import repo_system
from app.modules.swings import service as swings_service
from app.modules.swings import startup as swings_startup
from app.modules.swings.analysis.worker import AnalysisWorker
from app.modules.swings.library import playback
from app.modules.swings.models import Analysis, Clip
from tests import swings_stub_engine as stub
from tests.conftest import CSRF, PlayerClient

LOGGER = "app.swings.library"
SECRET_NAME = "Private Name"


# --- Fixtures and helpers ------------------------------------------------------------------------


def _ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *args], check=True, capture_output=True)


@pytest.fixture(scope="module")
def media(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """`h264`: 4 s H.264 mp4 160x96; `hevc`: 4 s HEVC mov 160x96 with a 90° display rotation (skipped
    without libx265)."""
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        pytest.skip("ffmpeg/ffprobe is not on PATH")
    folder = tmp_path_factory.mktemp("playback-clips")
    clips = {"h264": folder / "a.mp4", "large": folder / "large.mp4"}
    source = ["-f", "lavfi", "-i", "testsrc=s=160x96:r=30", "-t", "4", "-pix_fmt", "yuv420p"]
    _ffmpeg(*source, "-c:v", "libx264", str(clips["h264"]))
    # Wider than 1920 px at 120 fps, with a 90° display rotation (thin, so it encodes fast).
    wide = folder / "wide.mp4"
    _ffmpeg("-f", "lavfi", "-i", "testsrc=s=2400x96:r=120", "-t", "1", "-pix_fmt", "yuv420p", "-c:v", "libx264", str(wide))
    _ffmpeg("-display_rotation", "90", "-i", str(wide), "-c", "copy", str(clips["large"]))
    encoders = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    if "libx265" in encoders:
        plain = folder / "plain.mov"
        _ffmpeg(*source, "-c:v", "libx265", "-x265-params", "log-level=error", "-tag:v", "hvc1", "-f", "mov", str(plain))
        clips["hevc"] = folder / "b.mov"
        _ffmpeg("-display_rotation", "90", "-i", str(plain), "-c", "copy", "-f", "mov", str(clips["hevc"]))
    return clips


def _hevc(media: dict[str, Path]) -> Path:
    if "hevc" not in media:
        pytest.skip("ffmpeg has no libx265 encoder")
    return media["hevc"]


@pytest.fixture(autouse=True)
def clean_registrations(monkeypatch: pytest.MonkeyPatch) -> None:
    # The lifespan registers the playback hook into this fresh list.
    monkeypatch.setattr(swings_service, "_explanation_writer", None)
    monkeypatch.setattr(swings_service, "_after_terminal_hooks", [])


@pytest.fixture
async def make_worker(api_app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[Callable[..., AnalysisWorker]]:
    monkeypatch.setattr(swings_service, "_explanation_writer", None)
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


def _user_id(client: AsyncClient) -> UUID:
    return UUID(security.decode_session_token(client.cookies[security.SESSION_COOKIE])["sub"])


async def _upload(player_client: PlayerClient, clip: Path) -> tuple[UUID, UUID, UUID]:
    """Sign up and send `clip`: (user_id, analysis_id, clip_id)."""
    client = await player_client()
    name = f"{SECRET_NAME}{clip.suffix}"
    kind = "video/quicktime" if clip.suffix == ".mov" else "video/mp4"
    response = await client.post("/api/clips", files={"file": (name, clip.read_bytes(), kind)}, headers=CSRF)
    assert response.status_code == 201, response.text
    body = response.json()
    return _user_id(client), UUID(body["analysis_id"]), UUID(body["clip_id"])


async def _clip(clip_id: UUID) -> Clip | None:
    async with db.get_sessionmaker()() as session:
        return await session.get(Clip, clip_id)


def _analysis_snapshot(row: Analysis) -> dict[str, Any]:
    return {
        "status": row.status,
        "result": json.dumps(row.result, sort_keys=True),
        "progress": json.dumps(row.progress, sort_keys=True),
        "error": row.error,
        "started_at": row.started_at,
        "finished_at": row.finished_at,
        "clip_id": row.clip_id,
    }


async def _analysis(analysis_id: UUID) -> dict[str, Any]:
    async with db.get_sessionmaker()() as session:
        row = await session.get(Analysis, analysis_id)
        assert row is not None
        return _analysis_snapshot(row)


def _probe(path: Path) -> dict[str, Any]:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(path)],
        capture_output=True, check=True,
    )  # fmt: skip
    return json.loads(out.stdout)


def _video(data: dict[str, Any]) -> dict[str, Any]:
    return next(s for s in data["streams"] if s["codec_type"] == "video")


def _top_level_boxes(path: Path) -> list[str]:
    """The MP4 top-level box types, in file order."""
    data = path.read_bytes()
    boxes: list[str] = []
    offset = 0
    while offset + 8 <= len(data):
        size, kind = struct.unpack(">I4s", data[offset : offset + 8])
        if size == 1:
            size = struct.unpack(">Q", data[offset + 8 : offset + 16])[0]
        elif size == 0:
            size = len(data) - offset
        boxes.append(kind.decode("latin-1"))
        offset += size
    return boxes


def _lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == LOGGER and "event=playback_transcode" in r.getMessage()]


def _assert_playback_ok(user_id: UUID, clip_id: UUID, *, width: int, height: int) -> None:
    store = get_file_store()
    path = store.clip_playback(user_id, clip_id)
    assert path.is_file()
    info = _probe(path)
    stream = _video(info)
    assert stream["codec_name"] == "h264"
    assert stream["pix_fmt"] == "yuv420p"
    assert (stream["width"], stream["height"]) == (width, height)
    assert stream["width"] % 2 == 0 and stream["height"] % 2 == 0
    # No rotation is left for a player to apply.
    assert not [d for d in stream.get("side_data_list") or [] if d.get("rotation")]
    assert "rotate" not in (stream.get("tags") or {})
    assert [s for s in info["streams"] if s["codec_type"] == "audio"] == []
    boxes = _top_level_boxes(path)
    assert boxes.index("moov") < boxes.index("mdat"), boxes  # +faststart


def _thumb_size(user_id: UUID, clip_id: UUID) -> tuple[int, int]:
    stream = _video(_probe(get_file_store().clip_thumb(user_id, clip_id)))
    return stream["width"], stream["height"]


# --- Registration ----------------------------------------------------------------------------------


async def test_the_lifespan_registers_the_hook_once(api_app: FastAPI) -> None:
    assert swings_service.after_terminal_hooks() == (playback.playback_after_terminal,)
    playback.register_playback_hook()
    assert swings_service.after_terminal_hooks() == (playback.playback_after_terminal,)


# --- The hook after each terminal status --------------------------------------------------------


@pytest.mark.parametrize(
    ("engine", "status"), [(stub.fault, "result"), (stub.rejection, "rejection"), (stub.raising, "failed")]
)
async def test_the_hook_transcodes_after_every_terminal_status(
    player_client: PlayerClient,
    media: dict[str, Path],
    make_worker: Callable[..., AnalysisWorker],
    caplog: pytest.LogCaptureFixture,
    engine: Callable[..., AnalysisResult],
    status: str,
) -> None:
    caplog.set_level(logging.INFO)
    user_id, analysis_id, clip_id = await _upload(player_client, media["h264"])
    # A hook before the transcode records the analysis as the terminal write left it.
    seen: dict[str, Any] = {}

    async def snapshot(aid: UUID, uid: UUID, st: str) -> None:
        seen.update(await _analysis(aid))

    swings_service._after_terminal_hooks.insert(0, snapshot)

    assert await make_worker(engine).run_once() is True

    clip = await _clip(clip_id)
    assert clip is not None and clip.playback_state == "ready"
    _assert_playback_ok(user_id, clip_id, width=160, height=96)
    assert _thumb_size(user_id, clip_id) == (320, 192)
    after = await _analysis(analysis_id)
    assert after["status"] == status
    assert after == seen  # the transcode never touches `analyses`
    assert not get_file_store().playback_scratch(clip_id).exists()
    assert _lines(caplog) == [
        f"event=playback_transcode outcome=ready clip_id={clip_id} analysis_id={analysis_id} thumb=yes"
    ]
    assert SECRET_NAME not in caplog.text


async def test_an_hevc_rotated_clip_becomes_upright_h264(
    player_client: PlayerClient, media: dict[str, Path], make_worker: Callable[..., AnalysisWorker]
) -> None:
    user_id, _, clip_id = await _upload(player_client, _hevc(media))

    assert await make_worker(stub.fault).run_once() is True

    clip = await _clip(clip_id)
    assert clip is not None and clip.playback_state == "ready"
    _assert_playback_ok(user_id, clip_id, width=96, height=160)
    width, height = _thumb_size(user_id, clip_id)
    assert width == 320 and height > width  # upright portrait, never cropped


async def test_the_thumbnail_is_taken_at_the_address_event_else_the_first_frame(
    player_client: PlayerClient,
    media: dict[str, Path],
    make_worker: Callable[..., AnalysisWorker],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seeks: list[float | None] = []
    original = playback.thumb_command

    def spy(src: Path, dest: Path, at_ms: float | None) -> list[str]:
        seeks.append(at_ms)
        return original(src, dest, at_ms)

    monkeypatch.setattr(playback, "thumb_command", spy)
    assert original(Path("in.mp4"), Path("out.jpg"), 10.0)[5:7] == ["-ss", "0.010"]
    assert "-ss" not in original(Path("in.mp4"), Path("out.jpg"), None)

    await _upload(player_client, media["h264"])
    assert await make_worker(stub.fault).run_once() is True
    assert seeks == [10.0]  # the stub result's address event

    await _upload(player_client, media["h264"])
    assert await make_worker(stub.rejection).run_once() is True
    assert seeks == [10.0, None]  # a rejection has no events


# --- Failure and fallback -------------------------------------------------------------------------


def _failing_transcode(src: Path, dest: Path) -> list[str]:
    return ["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(dest.parent / "missing.mp4"), str(dest)]


async def test_a_failed_transcode_of_an_h264_original_falls_back_to_the_original(
    player_client: PlayerClient,
    media: dict[str, Path],
    make_worker: Callable[..., AnalysisWorker],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    monkeypatch.setattr(playback, "transcode_command", _failing_transcode)
    user_id, analysis_id, clip_id = await _upload(player_client, media["h264"])

    assert await make_worker(stub.fault).run_once() is True

    clip = await _clip(clip_id)
    assert clip is not None and clip.playback_state == "ready"
    store = get_file_store()
    assert not store.clip_playback(user_id, clip_id).exists()
    assert store.clip_thumb(user_id, clip_id).is_file()
    assert not store.playback_scratch(clip_id).exists()
    lines = _lines(caplog)
    assert len(lines) == 1
    assert lines[0].startswith(
        f"event=playback_transcode outcome=fallback clip_id={clip_id} analysis_id={analysis_id} exit="
    )
    exit_code, thumb = lines[0].rsplit("exit=", 1)[1].split(" ")
    assert exit_code not in ("0", "timeout") and thumb == "thumb=yes"
    assert SECRET_NAME not in caplog.text and str(store.root) not in caplog.text
    assert (await _analysis(analysis_id))["status"] == "result"


async def test_a_failed_transcode_of_an_hevc_original_is_failed(
    player_client: PlayerClient,
    media: dict[str, Path],
    make_worker: Callable[..., AnalysisWorker],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    monkeypatch.setattr(playback, "transcode_command", _failing_transcode)
    user_id, analysis_id, clip_id = await _upload(player_client, _hevc(media))
    seen: dict[str, Any] = {}

    async def snapshot(aid: UUID, uid: UUID, st: str) -> None:
        seen.update(await _analysis(aid))

    swings_service._after_terminal_hooks.insert(0, snapshot)

    assert await make_worker(stub.fault).run_once() is True

    clip = await _clip(clip_id)
    assert clip is not None and clip.playback_state == "failed"
    store = get_file_store()
    assert not store.clip_playback(user_id, clip_id).exists()
    assert not store.clip_thumb(user_id, clip_id).exists()
    assert not store.playback_scratch(clip_id).exists()
    lines = _lines(caplog)
    assert len(lines) == 1
    assert lines[0].startswith(f"event=playback_transcode outcome=failed clip_id={clip_id} analysis_id={analysis_id} exit=")
    assert SECRET_NAME not in caplog.text
    assert await _analysis(analysis_id) == seen


async def test_a_transcode_past_its_timeout_is_killed(
    player_client: PlayerClient, media: dict[str, Path], monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    hanging = ["ffmpeg", "-v", "error", "-nostdin", "-re", "-f", "lavfi", "-i", "testsrc", "-f", "null", "-"]
    monkeypatch.setattr(playback, "transcode_command", lambda src, dest: hanging)
    real = playback.run_command

    def run(args: list[str], timeout: float, stop: Any = None) -> int | None:
        return real(args, 0.5 if args is hanging else timeout, stop)

    monkeypatch.setattr(playback, "run_command", run)
    user_id, _, clip_id = await _upload(player_client, _hevc(media))

    state = await playback.transcode_clip(
        db.get_sessionmaker(), get_file_store(), user_id=user_id, clip_id=clip_id, analysis_id=None
    )

    assert state is not None and state.value == "failed"
    assert _lines(caplog) == [f"event=playback_transcode outcome=failed clip_id={clip_id} analysis_id=none exit=timeout"]


def test_run_command_returns_the_exit_code_or_none_when_killed() -> None:
    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg is not on PATH")
    assert playback.run_command(["ffmpeg", "-v", "error", "-nostdin", "-version"], 30) == 0
    assert playback.run_command(["ffmpeg", "-v", "error", "-nostdin", "-i", "no-such-file.mp4"], 30) not in (0, None)
    hanging = ["ffmpeg", "-v", "error", "-nostdin", "-re", "-f", "lavfi", "-i", "testsrc", "-f", "null", "-"]
    assert playback.run_command(hanging, 0.5) is None


# --- Skips and races ------------------------------------------------------------------------------


async def test_a_clip_deleted_during_the_transcode_gets_nothing(
    player_client: PlayerClient, media: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    user_id, _, clip_id = await _upload(player_client, media["h264"])
    real = playback._run
    deleted: list[bool] = []

    async def run_then_delete(args: list[str]) -> int | None:
        code = await real(args)
        if not deleted:
            async with db.get_sessionmaker()() as session:
                await session.execute(update(Analysis).where(Analysis.clip_id == clip_id).values(clip_id=None))
                await session.execute(delete(Clip).where(Clip.id == clip_id))
                await session.commit()
            deleted.append(True)
        return code

    monkeypatch.setattr(playback, "_run", run_then_delete)

    state = await playback.transcode_clip(
        db.get_sessionmaker(), get_file_store(), user_id=user_id, clip_id=clip_id, analysis_id=None
    )

    assert state is None
    store = get_file_store()
    assert not store.clip_playback(user_id, clip_id).exists()
    assert not store.clip_thumb(user_id, clip_id).exists()
    assert not store.playback_scratch(clip_id).exists()


async def test_a_clip_deleted_after_the_move_in_is_cleaned_up(
    player_client: PlayerClient, media: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    user_id, _, clip_id = await _upload(player_client, media["h264"])

    async def gone(*args: Any, **kwargs: Any) -> bool:
        return False

    monkeypatch.setattr(playback.repo, "set_playback_state", gone)

    state = await playback.transcode_clip(
        db.get_sessionmaker(), get_file_store(), user_id=user_id, clip_id=clip_id, analysis_id=None
    )

    assert state is None
    store = get_file_store()
    assert not store.clip_dir(user_id, clip_id).exists()
    assert not store.playback_scratch(clip_id).exists()


async def test_a_ready_clip_is_skipped(
    player_client: PlayerClient, media: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    user_id, analysis_id, clip_id = await _upload(player_client, media["h264"])
    async with db.get_sessionmaker()() as session:
        await session.execute(update(Clip).where(Clip.id == clip_id).values(playback_state="ready"))
        await session.commit()
    calls: list[list[str]] = []
    monkeypatch.setattr(playback, "run_command", lambda args, *rest: calls.append(args) or 0)

    await playback.playback_after_terminal(analysis_id, user_id, "result")

    assert calls == []
    assert not get_file_store().clip_playback(user_id, clip_id).exists()


async def test_the_hook_skips_an_analysis_without_a_clip(
    player_client: PlayerClient, media: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    user_id, analysis_id, clip_id = await _upload(player_client, media["h264"])
    async with db.get_sessionmaker()() as session:
        await session.execute(update(Analysis).where(Analysis.id == analysis_id).values(clip_id=None))
        await session.commit()
    calls: list[list[str]] = []
    monkeypatch.setattr(playback, "run_command", lambda args, *rest: calls.append(args) or 0)

    await playback.playback_after_terminal(analysis_id, user_id, "result")

    assert calls == []


# --- Startup catch-up -----------------------------------------------------------------------------


async def _set_status(analysis_id: UUID, status: str) -> None:
    async with db.get_sessionmaker()() as session:
        await session.execute(update(Analysis).where(Analysis.id == analysis_id).values(status=status))
        await session.commit()


async def test_list_pending_playback_excludes_active_analyses(
    player_client: PlayerClient, media: dict[str, Path]
) -> None:
    rows = {}
    for status in ("queued", "running", "result", "rejection", "failed", "orphan", "ready"):
        rows[status] = await _upload(player_client, media["h264"])
    for status in ("running", "result", "rejection", "failed"):
        await _set_status(rows[status][1], status)
    async with db.get_sessionmaker()() as session:
        await session.execute(delete(Analysis).where(Analysis.id == rows["orphan"][1]))
        await session.execute(update(Analysis).where(Analysis.id == rows["ready"][1]).values(status="result"))
        await session.execute(update(Clip).where(Clip.id == rows["ready"][2]).values(playback_state="ready"))
        await session.commit()
        pending = await repo_system.list_pending_playback(session)

    expected = [
        (rows[s][2], rows[s][0], rows[s][1] if s != "orphan" else None)
        for s in ("result", "rejection", "failed", "orphan")
    ]
    assert [(p.clip_id, p.user_id, p.analysis_id) for p in pending] == expected  # oldest first


async def test_the_startup_catch_up_transcodes_pending_clips_and_survives_a_failing_one(
    player_client: PlayerClient,
    media: dict[str, Path],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    first = await _upload(player_client, media["h264"])
    second = await _upload(player_client, media["h264"])
    active = await _upload(player_client, media["h264"])
    for row in (first, second):
        await _set_status(row[1], "result")
    real = playback.transcode_clip

    async def transcode(*args: Any, **kwargs: Any) -> Any:
        if kwargs["clip_id"] == first[2]:
            raise RuntimeError("boom")
        return await real(*args, **kwargs)

    monkeypatch.setattr(playback, "transcode_clip", transcode)

    assert await swings_startup.transcode_pending_playback() == 2

    assert (await _clip(first[2])).playback_state == "pending"  # type: ignore[union-attr]
    assert (await _clip(second[2])).playback_state == "ready"  # type: ignore[union-attr]
    assert (await _clip(active[2])).playback_state == "pending"  # type: ignore[union-attr]
    assert get_file_store().clip_playback(second[0], second[2]).is_file()
    failed = [r.getMessage() for r in caplog.records if "event=playback_catchup outcome=failed" in r.getMessage()]
    assert failed == [f"event=playback_catchup outcome=failed clip_id={first[2]} analysis_id={first[1]} exc=RuntimeError"]
    assert SECRET_NAME not in caplog.text


async def test_the_lifespan_catches_up_before_the_worker_claims(
    app_env: None, database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    import asyncio

    from app import main
    from app.modules.swings.analysis import worker as worker_module

    order: list[str] = []
    real = swings_startup.transcode_pending_playback

    async def catch_up() -> int:
        handled = await real()
        order.append("catch_up")  # only once the catch-up has finished
        return handled

    async def run_once(self: AnalysisWorker) -> bool:
        order.append("claim")
        return False

    monkeypatch.setattr(main.swings_startup, "transcode_pending_playback", catch_up)
    monkeypatch.setattr(worker_module.AnalysisWorker, "run_once", run_once)

    app = main.create_app(start_worker=True)
    async with app.router.lifespan_context(app):
        for _ in range(200):
            if "claim" in order:
                break
            await asyncio.sleep(0.01)
    assert order[:2] == ["catch_up", "claim"]


# --- Review follow-ups ------------------------------------------------------------------------------


async def test_a_large_fast_clip_is_capped_to_1920_and_60_fps(
    player_client: PlayerClient, media: dict[str, Path], make_worker: Callable[..., AnalysisWorker]
) -> None:
    user_id, _, clip_id = await _upload(player_client, media["large"])

    assert await make_worker(stub.fault).run_once() is True

    clip = await _clip(clip_id)
    assert clip is not None and clip.playback_state == "ready"
    stream = _video(_probe(get_file_store().clip_playback(user_id, clip_id)))
    width, height = stream["width"], stream["height"]
    assert max(width, height) <= 1920 and height == 1920  # upright: the long side is vertical
    assert width % 2 == 0 and height % 2 == 0
    assert width == 76  # 96 * 1920 / 2400 = 76.8, aspect kept, never cropped
    num, den = (int(x) for x in stream["avg_frame_rate"].split("/"))
    assert num / den <= 60
    assert stream["profile"] == "High"
    assert "-fpsmax" in playback.transcode_command(Path("a"), Path("b"))


async def test_a_cancelled_run_kills_ffmpeg_and_waits_for_it(monkeypatch: pytest.MonkeyPatch) -> None:
    import asyncio
    import time

    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg is not on PATH")
    processes: list[subprocess.Popen[bytes]] = []
    real_popen = subprocess.Popen

    def popen(*args: Any, **kwargs: Any) -> subprocess.Popen[bytes]:
        process = real_popen(*args, **kwargs)
        processes.append(process)
        return process

    monkeypatch.setattr(playback.subprocess, "Popen", popen)
    hanging = ["ffmpeg", "-v", "error", "-nostdin", "-re", "-f", "lavfi", "-i", "testsrc", "-f", "null", "-"]
    task = asyncio.create_task(playback._run(hanging))
    while not processes:
        await asyncio.sleep(0.05)
    await asyncio.sleep(0.3)

    started = time.monotonic()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert time.monotonic() - started < 5
    assert processes[0].poll() is not None  # gone before `_run` gave up


async def test_the_thumbnail_falls_back_to_the_first_frame_past_the_clip_end(
    player_client: PlayerClient,
    media: dict[str, Path],
    make_worker: Callable[..., AnalysisWorker],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seeks: list[float | None] = []
    original = playback.thumb_command

    def spy(src: Path, dest: Path, at_ms: float | None) -> list[str]:
        seeks.append(at_ms)
        return original(src, dest, at_ms)

    monkeypatch.setattr(playback, "thumb_command", spy)
    monkeypatch.setattr(playback, "address_ms", lambda result: 60_000.0)  # well past the 4 s clip
    user_id, _, clip_id = await _upload(player_client, media["h264"])

    assert await make_worker(stub.fault).run_once() is True

    assert seeks == [60_000.0, None]
    assert get_file_store().clip_thumb(user_id, clip_id).is_file()


async def test_a_transcoded_hevc_clip_is_served_by_the_media_endpoints(
    player_client: PlayerClient, media: dict[str, Path], make_worker: Callable[..., AnalysisWorker]
) -> None:
    clip = _hevc(media)
    client = await player_client()
    response = await client.post(
        "/api/clips", files={"file": (f"{SECRET_NAME}.mov", clip.read_bytes(), "video/quicktime")}, headers=CSRF
    )
    assert response.status_code == 201, response.text
    user_id, clip_id = _user_id(client), UUID(response.json()["clip_id"])

    assert await make_worker(stub.fault).run_once() is True

    store = get_file_store()
    video = await client.get(f"/api/clips/{clip_id}/video")
    assert video.status_code == 200
    assert video.headers["content-type"] == "video/mp4"
    assert video.content == store.clip_playback(user_id, clip_id).read_bytes()
    thumb = await client.get(f"/api/clips/{clip_id}/thumb")
    assert thumb.status_code == 200
    assert thumb.headers["content-type"] == "image/jpeg"
    assert thumb.content == store.clip_thumb(user_id, clip_id).read_bytes()
