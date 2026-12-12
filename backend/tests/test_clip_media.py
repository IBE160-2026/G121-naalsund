"""Clip media endpoints (Story 5.1): `GET /api/clips/{clip_id}/video` with HTTP Range and `/thumb`.

The clips are sent through the upload route (ffmpeg testsrc fixture); the playback files are written
straight into the clip folder and the state set in the database, so no transcode runs here.
"""

from pathlib import Path
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import update

from app.core import db, security
from app.core.files import get_file_store
from app.modules.swings.models import Clip
from tests.conftest import CSRF, PlayerClient

PLAYBACK = bytes(range(256)) * 16  # 4096 bytes, every offset distinguishable
SIZE = len(PLAYBACK)
JPEG = bytes.fromhex("ffd8ffe000104a46494600010100000100010000ffd9")


def _user_id(client: AsyncClient) -> UUID:
    return UUID(security.decode_session_token(client.cookies[security.SESSION_COOKIE])["sub"])


async def _clip(
    player_client: PlayerClient, clip: Path, *, state: str = "ready", playback: bool = True, thumb: bool = True
) -> tuple[AsyncClient, UUID, UUID]:
    client = await player_client()
    kind = "video/quicktime" if clip.suffix == ".mov" else "video/mp4"
    response = await client.post(
        "/api/clips", files={"file": (f"Private Name{clip.suffix}", clip.read_bytes(), kind)}, headers=CSRF
    )
    assert response.status_code == 201, response.text
    user_id, clip_id = _user_id(client), UUID(response.json()["clip_id"])
    store = get_file_store()
    if playback:
        store.clip_playback(user_id, clip_id).write_bytes(PLAYBACK)
    if thumb:
        store.clip_thumb(user_id, clip_id).write_bytes(JPEG)
    async with db.get_sessionmaker()() as session:
        await session.execute(update(Clip).where(Clip.id == clip_id).values(playback_state=state))
        await session.commit()
    return client, user_id, clip_id


def _error(response: object, status: int, code: str) -> None:
    assert response.status_code == status, response.text  # type: ignore[attr-defined]
    assert response.json()["error"]["code"] == code  # type: ignore[attr-defined]


# --- Video -----------------------------------------------------------------------------------------


async def test_the_whole_video_without_a_range(player_client: PlayerClient, clip_files: dict[str, Path]) -> None:
    client, _, clip_id = await _clip(player_client, clip_files["mp4_4s"])

    response = await client.get(f"/api/clips/{clip_id}/video")

    assert response.status_code == 200
    assert response.content == PLAYBACK
    assert response.headers["content-type"] == "video/mp4"
    assert response.headers["accept-ranges"] == "bytes"
    assert response.headers["content-length"] == str(SIZE)
    assert response.headers["cache-control"] == "private, no-cache"
    assert "content-range" not in response.headers


@pytest.mark.parametrize(
    ("header", "start", "end"),
    [
        ("bytes=0-1", 0, 1),
        ("bytes=1000-", 1000, SIZE - 1),
        ("bytes=-500", SIZE - 500, SIZE - 1),
        ("bytes=4000-999999", 4000, SIZE - 1),
        ("bytes=-999999", 0, SIZE - 1),
        (f"bytes={SIZE - 1}-{SIZE - 1}", SIZE - 1, SIZE - 1),
    ],
)
async def test_a_single_range_is_206(
    player_client: PlayerClient, clip_files: dict[str, Path], header: str, start: int, end: int
) -> None:
    client, _, clip_id = await _clip(player_client, clip_files["mp4_4s"])

    response = await client.get(f"/api/clips/{clip_id}/video", headers={"Range": header})

    assert response.status_code == 206
    assert response.content == PLAYBACK[start : end + 1]
    assert response.headers["content-range"] == f"bytes {start}-{end}/{SIZE}"
    assert response.headers["content-length"] == str(end - start + 1)
    assert response.headers["accept-ranges"] == "bytes"
    assert response.headers["content-type"] == "video/mp4"


@pytest.mark.parametrize("header", [f"bytes={SIZE}-", f"bytes={SIZE + 10}-{SIZE + 20}", "bytes=-0"])
async def test_an_unsatisfiable_range_is_416(
    player_client: PlayerClient, clip_files: dict[str, Path], header: str
) -> None:
    client, _, clip_id = await _clip(player_client, clip_files["mp4_4s"])

    response = await client.get(f"/api/clips/{clip_id}/video", headers={"Range": header})

    _error(response, 416, "range_not_satisfiable")
    assert response.headers["content-range"] == f"bytes */{SIZE}"
    assert response.json()["error"]["message"] == "The requested byte range is outside the file."


@pytest.mark.parametrize("header", ["bytes=0-1,5-6", "bytes=abc", "items=0-1", "bytes=5-2", "bytes=-"])
async def test_a_multi_or_malformed_range_is_the_whole_file(
    player_client: PlayerClient, clip_files: dict[str, Path], header: str
) -> None:
    client, _, clip_id = await _clip(player_client, clip_files["mp4_4s"])

    response = await client.get(f"/api/clips/{clip_id}/video", headers={"Range": header})

    assert response.status_code == 200
    assert response.content == PLAYBACK
    assert response.headers["content-length"] == str(SIZE)


@pytest.mark.parametrize(("clip", "media_type"), [("mp4_4s", "video/mp4"), ("mov_4s", "video/quicktime")])
async def test_the_h264_original_is_served_when_there_is_no_playback_copy(
    player_client: PlayerClient, clip_files: dict[str, Path], clip: str, media_type: str
) -> None:
    client, _, clip_id = await _clip(player_client, clip_files[clip], playback=False)
    original = clip_files[clip].read_bytes()

    response = await client.get(f"/api/clips/{clip_id}/video")
    assert response.status_code == 200
    assert response.content == original
    assert response.headers["content-type"] == media_type

    ranged = await client.get(f"/api/clips/{clip_id}/video", headers={"Range": "bytes=0-1"})
    assert ranged.status_code == 206 and ranged.content == original[:2]
    assert ranged.headers["content-range"] == f"bytes 0-1/{len(original)}"


async def test_a_pending_clip_is_409_not_ready(player_client: PlayerClient, clip_files: dict[str, Path]) -> None:
    client, _, clip_id = await _clip(player_client, clip_files["mp4_4s"], state="pending", playback=False, thumb=False)

    for kind in ("video", "thumb"):
        response = await client.get(f"/api/clips/{clip_id}/{kind}")
        _error(response, 409, "playback_not_ready")
        assert response.json()["error"]["message"] == "This clip is still being prepared for playback."


async def test_a_failed_clip_is_409_unavailable_even_with_files(
    player_client: PlayerClient, clip_files: dict[str, Path]
) -> None:
    client, _, clip_id = await _clip(player_client, clip_files["mp4_4s"], state="failed")

    for kind in ("video", "thumb"):
        response = await client.get(f"/api/clips/{clip_id}/{kind}")
        _error(response, 409, "playback_unavailable")
        assert response.json()["error"]["message"] == "This clip can't be played back."


# --- Thumbnail -------------------------------------------------------------------------------------


async def test_the_thumbnail(player_client: PlayerClient, clip_files: dict[str, Path]) -> None:
    client, _, clip_id = await _clip(player_client, clip_files["mp4_4s"])

    response = await client.get(f"/api/clips/{clip_id}/thumb")

    assert response.status_code == 200
    assert response.content == JPEG
    assert response.headers["content-type"] == "image/jpeg"
    assert response.headers["cache-control"] == "private, no-cache"


async def test_a_ready_clip_without_a_thumbnail_is_409_unavailable(
    player_client: PlayerClient, clip_files: dict[str, Path]
) -> None:
    client, _, clip_id = await _clip(player_client, clip_files["mp4_4s"], thumb=False)

    _error(await client.get(f"/api/clips/{clip_id}/thumb"), 409, "playback_unavailable")
    assert (await client.get(f"/api/clips/{clip_id}/video")).status_code == 200


@pytest.mark.parametrize("kind", ["video", "thumb"])
async def test_a_file_that_cannot_be_opened_is_409_unavailable(
    player_client: PlayerClient, clip_files: dict[str, Path], monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    client, _, clip_id = await _clip(player_client, clip_files["mp4_4s"])
    real_open, real_read = Path.open, Path.read_bytes

    def locked_open(self: Path, *args: object, **kwargs: object) -> object:
        if self.name in ("playback.mp4", "thumb.jpg"):
            raise PermissionError("locked")
        return real_open(self, *args, **kwargs)  # type: ignore[arg-type]

    def locked_read(self: Path) -> bytes:
        if self.name in ("playback.mp4", "thumb.jpg"):
            raise PermissionError("locked")
        return real_read(self)

    monkeypatch.setattr(Path, "open", locked_open)
    monkeypatch.setattr(Path, "read_bytes", locked_read)

    _error(await client.get(f"/api/clips/{clip_id}/{kind}"), 409, "playback_unavailable")


# --- Access ----------------------------------------------------------------------------------------


async def test_another_players_or_an_unknown_clip_is_404_without_bytes(
    player_client: PlayerClient, clip_files: dict[str, Path]
) -> None:
    _, _, clip_id = await _clip(player_client, clip_files["mp4_4s"])
    other = await player_client()

    for path in (f"/api/clips/{clip_id}/video", f"/api/clips/{clip_id}/thumb", f"/api/clips/{uuid4()}/video", f"/api/clips/{uuid4()}/thumb"):
        for headers in ({}, {"Range": "bytes=0-1"}):
            response = await other.get(path, headers=headers)
            _error(response, 404, "not_found")
            assert PLAYBACK[:16] not in response.content and JPEG not in response.content


async def test_no_session_is_401(client: AsyncClient, player_client: PlayerClient, clip_files: dict[str, Path]) -> None:
    _, _, clip_id = await _clip(player_client, clip_files["mp4_4s"])

    for kind in ("video", "thumb"):
        response = await client.get(f"/api/clips/{clip_id}/{kind}")
        assert response.status_code == 401
        assert response.json()["error"]["code"] in ("not_authenticated", "session_invalid")


async def test_a_bad_clip_id_is_422(player_client: PlayerClient) -> None:
    client = await player_client()
    _error(await client.get("/api/clips/not-a-uuid/video"), 422, "validation_error")
