"""`POST /api/clips` (Story 3.2): check order, refusals leave nothing, the accepted clip is stored and queued."""

import logging
import socket
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select

from app.core import db, security
from app.core.files import FileStore
from app.core.settings import get_settings
from app.modules.identity import service as identity_service
from app.modules.identity.consent import CONSENT_VERSION
from app.modules.identity.models import User
from app.modules.swings.models import Analysis, Clip
from app.modules.swings.upload import probe as probe_module
from tests.conftest import CSRF, PlayerClient

CLIPS = "/api/clips"
STEP_IDS = ["pose", "events", "measurements", "rules", "explanation"]


def _user_id(client: AsyncClient) -> UUID:
    return UUID(security.decode_session_token(client.cookies[security.SESSION_COOKIE])["sub"])


def _data_dir() -> Path:
    return Path(get_settings().DATA_DIR)


def _uploads_left() -> list[Path]:
    folder = _data_dir() / "tmp" / "uploads"
    return list(folder.iterdir()) if folder.exists() else []


def _user_files() -> list[Path]:
    users = _data_dir() / "users"
    return [p for p in users.rglob("*") if p.is_file()] if users.exists() else []


async def _rows() -> tuple[int, int]:
    async with db.get_sessionmaker()() as session:
        clips = await session.scalar(select(func.count()).select_from(Clip)) or 0
        analyses = await session.scalar(select(func.count()).select_from(Analysis)) or 0
    return clips, analyses


async def _fill_library(user_id: UUID, n: int) -> None:
    async with db.get_sessionmaker()() as session:
        now = db.utcnow()
        session.add_all(
            Clip(
                id=uuid4(), user_id=user_id, original_filename="old.mp4", ext="mp4",
                size_bytes=1, duration_ms=1000, created_at=now,
            )  # fmt: skip
            for _ in range(n)
        )
        await session.commit()


async def _upload(client: AsyncClient, name: str, content: bytes, **kwargs: Any) -> Any:
    headers = kwargs.pop("headers", CSRF)
    return await client.post(CLIPS, files={"file": (name, content, "video/mp4")}, headers=headers, **kwargs)


def _assert_refused(response: Any, status: int, code: str) -> None:
    assert response.status_code == status, response.text
    assert response.json()["error"]["code"] == code


async def _assert_nothing_stored() -> None:
    assert await _rows() == (0, 0)
    assert _uploads_left() == []
    assert _user_files() == []


@pytest.fixture
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Any outbound socket connection fails the test (the clip never leaves the laptop)."""

    def refuse(*_: object, **__: object) -> None:
        raise AssertionError("outbound network call during upload")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket.socket, "connect_ex", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


# --- Accepted --------------------------------------------------------------------------------


async def test_happy_mp4_is_stored_and_queued(
    player_client: PlayerClient,
    clip_files: dict[str, Path],
    no_network: None,
    caplog: pytest.LogCaptureFixture,
) -> None:
    player = await player_client(email="uploader@example.com")
    user_id = _user_id(player)
    content = clip_files["mp4_4s"].read_bytes()
    caplog.set_level(logging.INFO)

    response = await _upload(player, "My Secret Swing.mp4", content)

    assert response.status_code == 201, response.text
    body = response.json()
    assert set(body) == {"analysis_id", "clip_id"}
    clip_id, analysis_id = UUID(body["clip_id"]), UUID(body["analysis_id"])

    async with db.get_sessionmaker()() as session:
        clip = (await session.scalars(select(Clip))).one()
        analysis = (await session.scalars(select(Analysis))).one()
        user = (await session.scalars(select(User).where(User.id == user_id))).one()
    assert clip.id == clip_id and clip.user_id == user_id
    assert clip.ext == "mp4"
    assert clip.original_filename == "My Secret Swing.mp4"
    assert clip.size_bytes == len(content)
    assert abs(clip.duration_ms - 4000) <= 100
    assert clip.playback_state == "pending"
    assert analysis.id == analysis_id and analysis.user_id == user_id and analysis.clip_id == clip_id
    assert analysis.status == "queued"
    assert analysis.result is None and analysis.error is None
    assert analysis.started_at is None and analysis.finished_at is None
    assert analysis.progress == {
        "steps": [{"id": step, "state": "pending", "detail": None} for step in STEP_IDS],
        "partial_evidence": [],
        "fps": None,
        "fps_warning": None,
    }
    # FR-18: every stored clip belongs to an account with a stored consent version.
    assert user.consent_version == CONSENT_VERSION

    stored = _data_dir() / "users" / str(user_id) / "clips" / str(clip_id) / "original.mp4"
    assert stored.read_bytes() == content
    assert _user_files() == [stored]
    assert _uploads_left() == []

    lines = [r.getMessage() for r in caplog.records if r.name == "app.swings.upload"]
    assert lines == [
        f"event=upload outcome=accepted user_id={user_id} clip_id={clip_id} analysis_id={analysis_id} "
        f"size_bytes={len(content)}"
    ]
    for secret in ("My Secret Swing", "uploader@example.com"):
        assert secret not in caplog.text

    me = (await player.get("/api/me")).json()
    assert (me["clips_count"], me["analyses_count"]) == (1, 1)


async def test_upper_case_mov_is_stored_lowercase(player_client: PlayerClient, clip_files: dict[str, Path]) -> None:
    player = await player_client()
    response = await _upload(player, "swing.MOV", clip_files["mov_4s"].read_bytes())

    assert response.status_code == 201, response.text
    clip_id = response.json()["clip_id"]
    async with db.get_sessionmaker()() as session:
        clip = (await session.scalars(select(Clip))).one()
    assert clip.ext == "mov"
    assert (_data_dir() / "users" / str(_user_id(player)) / "clips" / clip_id / "original.mov").is_file()


# --- Refusals ----------------------------------------------------------------------------------


async def test_library_full_is_refused_before_the_body_is_written(
    player_client: PlayerClient, clip_files: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    player = await player_client()
    await _fill_library(_user_id(player), 50)

    def no_temp(_: FileStore) -> Path:
        raise AssertionError("a temp file was created for a full library")

    monkeypatch.setattr(FileStore, "new_upload_temp", no_temp)
    response = await _upload(player, "swing.mp4", clip_files["mp4_4s"].read_bytes())

    _assert_refused(response, 409, "library_full")
    assert response.json()["error"]["message"].startswith("Your swing library is full (50 clips).")
    assert await _rows() == (50, 0)
    assert _uploads_left() == [] and _user_files() == []


async def test_library_full_comes_before_the_extension(
    player_client: PlayerClient, clip_files: dict[str, Path]
) -> None:
    player = await player_client()
    await _fill_library(_user_id(player), 50)
    _assert_refused(await _upload(player, "swing.avi", clip_files["mp4_4s"].read_bytes()), 409, "library_full")


@pytest.mark.parametrize("name", ["swing.avi", "swing", "swing.mp4.txt", "SWING.AVI"])
async def test_wrong_extension_is_unsupported_format(
    player_client: PlayerClient, clip_files: dict[str, Path], name: str
) -> None:
    player = await player_client()
    response = await _upload(player, name, clip_files["mp4_4s"].read_bytes())
    _assert_refused(response, 415, "unsupported_format")
    assert response.json()["error"]["message"] == "Send an mp4 or mov clip."
    await _assert_nothing_stored()


async def test_extension_comes_before_the_duration(player_client: PlayerClient, clip_files: dict[str, Path]) -> None:
    player = await player_client()
    _assert_refused(await _upload(player, "long.avi", clip_files["mp4_16s"].read_bytes()), 415, "unsupported_format")
    await _assert_nothing_stored()


@pytest.mark.parametrize("clip", ["text", "audio_mp4"])
async def test_not_a_video_is_no_video_stream(
    player_client: PlayerClient, clip_files: dict[str, Path], clip: str
) -> None:
    player = await player_client()
    response = await _upload(player, "swing.mp4", clip_files[clip].read_bytes())
    _assert_refused(response, 422, "no_video_stream")
    await _assert_nothing_stored()


async def test_too_long_is_clip_too_long(player_client: PlayerClient, clip_files: dict[str, Path]) -> None:
    player = await player_client()
    response = await _upload(player, "swing.mp4", clip_files["mp4_16s"].read_bytes())
    _assert_refused(response, 422, "clip_too_long")
    await _assert_nothing_stored()


async def test_unknown_duration_is_no_video_stream(
    player_client: PlayerClient, clip_files: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    player = await player_client()
    monkeypatch.setattr(probe_module, "run_ffprobe", lambda _: {"streams": [{"codec_type": "video"}], "format": {}})
    response = await _upload(player, "swing.mp4", clip_files["mp4_4s"].read_bytes())
    _assert_refused(response, 422, "no_video_stream")
    await _assert_nothing_stored()


async def test_too_big_is_upload_too_large(player_client: PlayerClient, monkeypatch: pytest.MonkeyPatch) -> None:
    player = await player_client()
    monkeypatch.setenv("MAX_UPLOAD_MB", "1")
    get_settings.cache_clear()
    temp_sizes: list[int] = []
    real_delete = FileStore.delete_file

    def spy(store: FileStore, path: Path) -> None:
        # The temp file's size when it is deleted: reading stopped at the limit.
        if path.suffix == ".part" and path.exists():
            temp_sizes.append(path.stat().st_size)
        real_delete(store, path)

    monkeypatch.setattr(FileStore, "delete_file", spy)
    response = await _upload(player, "swing.mp4", b"x" * 1_200_000)

    _assert_refused(response, 413, "upload_too_large")
    assert len(temp_sizes) == 1
    assert temp_sizes[0] <= 1_000_000
    await _assert_nothing_stored()


async def test_missing_file_field_is_validation_error(player_client: PlayerClient) -> None:
    player = await player_client()
    response = await player.post(CLIPS, files={"clip": ("swing.mp4", b"x", "video/mp4")}, headers=CSRF)
    _assert_refused(response, 422, "validation_error")
    await _assert_nothing_stored()


async def test_two_file_parts_is_validation_error(player_client: PlayerClient, clip_files: dict[str, Path]) -> None:
    player = await player_client()
    content = clip_files["mp4_4s"].read_bytes()
    files = [("file", ("a.mp4", content, "video/mp4")), ("file", ("b.mp4", content, "video/mp4"))]
    response = await player.post(CLIPS, files=files, headers=CSRF)
    _assert_refused(response, 422, "validation_error")
    await _assert_nothing_stored()


async def test_not_multipart_is_validation_error(player_client: PlayerClient) -> None:
    player = await player_client()
    response = await player.post(CLIPS, json={"file": "swing.mp4"}, headers=CSRF)
    _assert_refused(response, 422, "validation_error")
    empty = await player.post(CLIPS, headers=CSRF)
    _assert_refused(empty, 422, "validation_error")
    await _assert_nothing_stored()


async def test_truncated_multipart_is_validation_error(player_client: PlayerClient) -> None:
    player = await player_client()
    body = b'--b\r\nContent-Disposition: form-data; name="file"; filename="a.mp4"\r\n\r\nabc'
    response = await player.post(
        CLIPS, content=body, headers={**CSRF, "Content-Type": "multipart/form-data; boundary=b"}
    )
    _assert_refused(response, 422, "validation_error")
    await _assert_nothing_stored()


async def test_signed_out_is_not_authenticated_and_writes_nothing(
    client: AsyncClient, clip_files: dict[str, Path]
) -> None:
    response = await _upload(client, "swing.mp4", clip_files["mp4_4s"].read_bytes())
    _assert_refused(response, 401, "not_authenticated")
    await _assert_nothing_stored()


async def test_missing_csrf_header_is_refused_and_writes_nothing(
    player_client: PlayerClient, clip_files: dict[str, Path]
) -> None:
    player = await player_client()
    response = await _upload(player, "swing.mp4", clip_files["mp4_4s"].read_bytes(), headers={})
    _assert_refused(response, 403, "csrf_header_missing")
    await _assert_nothing_stored()


async def test_account_deleted_mid_upload_is_not_found(
    player_client: PlayerClient, clip_files: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    player = await player_client()

    async def gone(*_: object) -> bool:
        return False

    monkeypatch.setattr(identity_service, "lock_user", gone)
    response = await _upload(player, "swing.mp4", clip_files["mp4_4s"].read_bytes())
    _assert_refused(response, 404, "not_found")
    await _assert_nothing_stored()


async def test_a_failed_commit_removes_the_moved_file(
    player_client: PlayerClient, clip_files: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    from sqlalchemy.ext.asyncio import AsyncSession

    player = await player_client()

    async def broken_commit(_: AsyncSession) -> None:
        raise RuntimeError("commit failed")

    monkeypatch.setattr(AsyncSession, "commit", broken_commit)
    response = await _upload(player, "swing.mp4", clip_files["mp4_4s"].read_bytes())
    assert response.status_code == 500
    monkeypatch.undo()
    await _assert_nothing_stored()
    clips_dir = _data_dir() / "users" / str(_user_id(player)) / "clips"
    assert not clips_dir.exists() or list(clips_dir.iterdir()) == []


async def test_refusals_log_the_code_and_never_the_filename_or_email(
    player_client: PlayerClient, clip_files: dict[str, Path], caplog: pytest.LogCaptureFixture
) -> None:
    player = await player_client(email="refused@example.com")
    user_id = _user_id(player)
    caplog.set_level(logging.INFO)

    await _upload(player, "Private Name.avi", b"abc")
    await _upload(player, "Private Name.mp4", clip_files["text"].read_bytes())

    lines = [r.getMessage() for r in caplog.records if r.name == "app.swings.upload"]
    assert lines == [
        f"event=upload outcome=unsupported_format user_id={user_id} size_bytes=0",
        f"event=upload outcome=no_video_stream user_id={user_id} size_bytes={clip_files['text'].stat().st_size}",
    ]
    for secret in ("Private Name", "refused@example.com"):
        assert secret not in caplog.text


async def test_each_player_sees_only_their_own_counts(
    player_client: PlayerClient, clip_files: dict[str, Path]
) -> None:
    a = await player_client()
    b = await player_client()
    assert (await _upload(a, "swing.mp4", clip_files["mp4_4s"].read_bytes())).status_code == 201
    me_b = (await b.get("/api/me")).json()
    assert (me_b["clips_count"], me_b["analyses_count"]) == (0, 0)


@pytest.mark.parametrize("name", ["Sving ø.mov", "スイング.mp4", "swing 🏌.MP4"])
async def test_non_ascii_file_names_are_stored_exactly(
    player_client: PlayerClient, clip_files: dict[str, Path], name: str
) -> None:
    player = await player_client()
    clip = clip_files["mov_4s"] if name.lower().endswith(".mov") else clip_files["mp4_4s"]
    response = await _upload(player, name, clip.read_bytes())
    assert response.status_code == 201, response.text
    async with db.get_sessionmaker()() as session:
        stored = (await session.scalars(select(Clip))).one()
    assert stored.original_filename == name


async def test_the_count_is_rechecked_under_the_lock(
    player_client: PlayerClient, clip_files: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.modules.swings.upload import service as upload_service

    player = await player_client()
    user_id = _user_id(player)
    real_probe = upload_service.probe

    async def fill_then_probe(path: Path):  # noqa: ANN202
        # Another upload filled the library after this one passed the pre-check.
        await _fill_library(user_id, 50)
        return await real_probe(path)

    monkeypatch.setattr(upload_service, "probe", fill_then_probe)
    response = await _upload(player, "swing.mp4", clip_files["mp4_4s"].read_bytes())

    _assert_refused(response, 409, "library_full")
    assert await _rows() == (50, 0)
    assert _uploads_left() == [] and _user_files() == []


@pytest.mark.parametrize(
    ("stream", "has_video"),
    [
        ({"codec_type": "video", "disposition": {"attached_pic": 1}}, False),
        ({"codec_type": "video", "disposition": {"attached_pic": 0}}, True),
        ({"codec_type": "video"}, True),
        ({"codec_type": "audio"}, False),
    ],
)
def test_read_probe_ignores_cover_art(stream: dict[str, Any], has_video: bool) -> None:
    probed = probe_module.read_probe({"streams": [stream], "format": {"duration": "4.0"}})
    assert probed.has_video is has_video
    assert probed.duration_s == 4.0
