"""Delete a clip, keeping or deleting its analysis: `DELETE /api/clips/{clip_id}?keep_analysis=…` (Story 5.5).

Rows are written straight into the database (helpers from the list tests) and the clip / analysis
folders are made by hand, so the delete is tested without uploads or the worker; the limit test
sends a real clip through upload.
"""

import logging
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient, Response

from app.core import db
from app.core.files import FileStore, get_file_store
from app.modules.swings.models import Analysis, Clip
from app.modules.swings.startup import run_startup_sweep
from tests.conftest import CSRF, PlayerClient
from tests.test_library_list import _add, _fault, _list, _rejection, _user_id

MESSAGE = "You can delete this once the analysis has finished."


def _url(clip_id: UUID | str, keep: str | None = "true") -> str:
    return f"/api/clips/{clip_id}" + ("" if keep is None else f"?keep_analysis={keep}")


async def _delete(client: AsyncClient, clip_id: UUID | str, keep: str | None = "true", **kwargs: Any) -> Response:
    headers = kwargs.pop("headers", CSRF)
    return await client.delete(_url(clip_id, keep), headers=headers, **kwargs)


def _error(response: Response, status: int, code: str) -> dict[str, Any]:
    assert response.status_code == status, response.text
    assert set(response.json()) == {"error"}
    assert response.json()["error"]["code"] == code
    return response.json()["error"]


def _files(user_id: UUID, clip_id: UUID | None, analysis_id: UUID | None) -> tuple[Path | None, Path | None]:
    """Make the clip folder (original, playback copy, thumbnail) and the analysis key frames."""
    store = get_file_store()
    clip_dir = analysis_dir = None
    if clip_id is not None:
        clip_dir = store.clip_dir(user_id, clip_id)
        clip_dir.mkdir(parents=True, exist_ok=True)
        for name in ("original.mp4", "playback.mp4", "thumb.jpg"):
            (clip_dir / name).write_bytes(b"x")
    if analysis_id is not None:
        analysis_dir = store.analysis_dir(user_id, analysis_id)
        (analysis_dir / "keyframes").mkdir(parents=True, exist_ok=True)
        (analysis_dir / "keyframes" / "top.jpg").write_bytes(b"x")
    return clip_dir, analysis_dir


async def _rows(clip_id: UUID, analysis_id: UUID | None) -> tuple[Clip | None, Analysis | None]:
    async with db.get_sessionmaker()() as session:
        clip = await session.get(Clip, clip_id)
        analysis = await session.get(Analysis, analysis_id) if analysis_id else None
    return clip, analysis


async def _own_clip(client: AsyncClient, **kwargs: Any) -> tuple[UUID, UUID, UUID | None, Path, Path | None]:
    user_id = _user_id(client)
    clip_id, analysis_id = await _add(user_id, **kwargs)
    assert clip_id is not None
    clip_dir, analysis_dir = _files(user_id, clip_id, analysis_id)
    assert clip_dir is not None
    return user_id, clip_id, analysis_id, clip_dir, analysis_dir


# --- Keep the analysis ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "result"), [("result", _fault), ("rejection", _rejection), ("failed", None)]
)
async def test_delete_keeping_the_analysis(player_client: PlayerClient, status: str, result: Any) -> None:
    client = await player_client()
    _, clip_id, analysis_id, clip_dir, analysis_dir = await _own_clip(
        client, status=status, result=result() if result else None
    )
    assert analysis_dir is not None
    assert (await _list(client))["count"] == 1

    response = await _delete(client, clip_id, "true")

    assert response.status_code == 204, response.text
    assert response.content == b""
    clip, analysis = await _rows(clip_id, analysis_id)
    assert clip is None
    assert analysis is not None and analysis.clip_id is None and analysis.status == status
    assert not clip_dir.exists()
    assert analysis_dir.is_dir()
    body = await _list(client)
    assert body["count"] == 0
    assert [(r["row_id"], r["clip_id"], r["state"]) for r in body["rows"]] == [
        (str(analysis_id), None, "clip_deleted")
    ]


# --- Delete both ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "result"), [("result", _fault), ("rejection", _rejection), ("failed", None)]
)
async def test_delete_clip_and_analysis(player_client: PlayerClient, status: str, result: Any) -> None:
    client = await player_client()
    _, clip_id, analysis_id, clip_dir, analysis_dir = await _own_clip(
        client, status=status, result=result() if result else None
    )
    assert analysis_dir is not None

    response = await _delete(client, clip_id, "false")

    assert response.status_code == 204, response.text
    assert await _rows(clip_id, analysis_id) == (None, None)
    assert not clip_dir.exists()
    assert not analysis_dir.exists()
    assert await _list(client) == {"rows": [], "count": 0, "limit": 50}


async def test_other_rows_are_untouched(player_client: PlayerClient) -> None:
    client = await player_client()
    user_id, clip_id, _, _, _ = await _own_clip(client, result=_fault())
    other_clip, other_analysis = await _add(user_id, result=_fault())
    other_dir, other_keyframes = _files(user_id, other_clip, other_analysis)
    assert other_clip is not None and other_dir is not None and other_keyframes is not None

    assert (await _delete(client, clip_id, "false")).status_code == 204

    clip, analysis = await _rows(other_clip, other_analysis)
    assert clip is not None and analysis is not None and analysis.clip_id == other_clip
    assert other_dir.is_dir() and other_keyframes.is_dir()


# --- No analysis ----------------------------------------------------------------------------------


@pytest.mark.parametrize("keep", ["true", "false"])
async def test_a_clip_without_analysis_is_deleted_with_either_value(player_client: PlayerClient, keep: str) -> None:
    client = await player_client()
    _, clip_id, analysis_id, clip_dir, _ = await _own_clip(client, status=None)
    assert analysis_id is None
    assert (await _list(client))["rows"][0]["state"] == "analysis_deleted"

    response = await _delete(client, clip_id, keep)

    assert response.status_code == 204, response.text
    assert (await _rows(clip_id, None))[0] is None
    assert not clip_dir.exists()
    assert await _list(client) == {"rows": [], "count": 0, "limit": 50}


# --- In progress ----------------------------------------------------------------------------------


@pytest.mark.parametrize("status", ["queued", "running"])
@pytest.mark.parametrize("keep", ["true", "false"])
async def test_an_analysis_in_progress_is_409_and_nothing_changes(
    player_client: PlayerClient, status: str, keep: str
) -> None:
    client = await player_client()
    _, clip_id, analysis_id, clip_dir, analysis_dir = await _own_clip(
        client, status=status, playback_state="pending"
    )
    assert analysis_dir is not None

    error = _error(await _delete(client, clip_id, keep), 409, "analysis_in_progress")

    assert error["message"] == MESSAGE
    clip, analysis = await _rows(clip_id, analysis_id)
    assert clip is not None
    assert analysis is not None and analysis.clip_id == clip_id and analysis.status == status
    assert sorted(p.name for p in clip_dir.iterdir()) == ["original.mp4", "playback.mp4", "thumb.jpg"]
    assert analysis_dir.is_dir()


# --- Bad parameter --------------------------------------------------------------------------------


@pytest.mark.parametrize("keep", [None, "maybe", ""])
async def test_a_missing_or_bad_keep_analysis_is_422_and_nothing_is_deleted(
    player_client: PlayerClient, keep: str | None
) -> None:
    client = await player_client()
    _, clip_id, analysis_id, clip_dir, analysis_dir = await _own_clip(client, result=_fault())

    _error(await _delete(client, clip_id, keep), 422, "validation_error")

    clip, analysis = await _rows(clip_id, analysis_id)
    assert clip is not None and analysis is not None and analysis.clip_id == clip_id
    assert clip_dir.is_dir() and analysis_dir is not None and analysis_dir.is_dir()


async def test_a_malformed_clip_id_is_422(player_client: PlayerClient) -> None:
    client = await player_client()
    _error(await _delete(client, "not-a-uuid"), 422, "validation_error")


# --- Not theirs / auth ----------------------------------------------------------------------------


async def test_another_players_clip_unknown_ids_and_analysis_ids_are_404(player_client: PlayerClient) -> None:
    owner = await player_client()
    other = await player_client()
    _, clip_id, analysis_id, clip_dir, analysis_dir = await _own_clip(owner, result=_fault())
    assert analysis_id is not None
    # The other player's own analysis ID is no clip ID either.
    _, own_analysis = await _add(_user_id(other), result=_fault())
    assert own_analysis is not None

    for target in (clip_id, uuid4(), analysis_id, own_analysis):
        for keep in ("true", "false"):
            error = _error(await _delete(other, target, keep), 404, "not_found")
            assert error["message"] == "Not found."

    clip, analysis = await _rows(clip_id, analysis_id)
    assert clip is not None and analysis is not None and analysis.clip_id == clip_id
    assert clip_dir.is_dir() and analysis_dir is not None and analysis_dir.is_dir()
    assert (await _list(owner))["count"] == 1


async def test_no_cookie_is_401_and_no_csrf_header_is_403(player_client: PlayerClient, client: AsyncClient) -> None:
    player = await player_client()
    _, clip_id, analysis_id, clip_dir, _ = await _own_clip(player, result=_fault())

    _error(await _delete(client, clip_id), 401, "not_authenticated")
    _error(await _delete(player, clip_id, headers={}), 403, "csrf_header_missing")

    clip, analysis = await _rows(clip_id, analysis_id)
    assert clip is not None and analysis is not None
    assert clip_dir.is_dir()


# --- File delete fails ----------------------------------------------------------------------------


@pytest.mark.parametrize("keep", ["true", "false"])
async def test_a_failed_file_delete_is_still_204_logged_once_and_swept_on_the_next_start(
    player_client: PlayerClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    keep: str,
) -> None:
    client = await player_client()
    user_id, clip_id, analysis_id, clip_dir, analysis_dir = await _own_clip(client, result=_fault())
    assert analysis_dir is not None

    def locked(self: FileStore, path: Path) -> None:
        raise PermissionError(13, "locked", str(path))

    real_delete_tree = FileStore.delete_tree
    monkeypatch.setattr(FileStore, "delete_tree", locked)
    caplog.set_level(logging.INFO)

    response = await _delete(client, clip_id, keep)

    assert response.status_code == 204, response.text
    lines = [r.getMessage() for r in caplog.records if "event=delete_clip" in r.getMessage()]
    analysis = "kept" if keep == "true" else "deleted"
    assert lines == [
        f"event=delete_clip outcome=file_delete_failed clip_id={clip_id} analysis={analysis} exc=PermissionError"
    ]
    assert "Private Name" not in caplog.text
    assert "original.mp4" not in caplog.text
    assert clip_dir.is_dir()

    # The next start's orphan sweep removes the folders that no longer have a row.
    monkeypatch.setattr(FileStore, "delete_tree", real_delete_tree)
    await run_startup_sweep()
    assert not clip_dir.exists()
    assert analysis_dir.is_dir() is (keep == "true")
    assert get_file_store().user_dir(user_id).is_dir()


async def test_a_successful_delete_logs_ids_only(player_client: PlayerClient, caplog: pytest.LogCaptureFixture) -> None:
    client = await player_client()
    _, clip_id, _, _, _ = await _own_clip(client, result=_fault())
    _, no_analysis, _, _, _ = await _own_clip(client, status=None)
    _, deleted_too, _, _, _ = await _own_clip(client, result=_fault())
    caplog.set_level(logging.INFO)

    assert (await _delete(client, clip_id, "true")).status_code == 204
    assert (await _delete(client, no_analysis, "false")).status_code == 204
    assert (await _delete(client, deleted_too, "false")).status_code == 204

    lines = [r.getMessage() for r in caplog.records if "event=delete_clip" in r.getMessage()]
    assert lines == [
        f"event=delete_clip outcome=deleted clip_id={clip_id} analysis=kept",
        f"event=delete_clip outcome=deleted clip_id={no_analysis} analysis=none",
        f"event=delete_clip outcome=deleted clip_id={deleted_too} analysis=deleted",
    ]
    assert "Private Name" not in caplog.text


# --- Limit ----------------------------------------------------------------------------------------


async def test_a_full_library_takes_an_upload_after_a_delete_keeping_the_analysis(
    player_client: PlayerClient, clip_files: dict[str, Path]
) -> None:
    client = await player_client()
    user_id = _user_id(client)
    clip_ids = [(await _add(user_id, result=_fault()))[0] for _ in range(50)]
    clip = clip_files["mp4_4s"]

    def upload() -> Any:
        return client.post("/api/clips", files={"file": ("swing.mp4", clip.read_bytes(), "video/mp4")}, headers=CSRF)

    _error(await upload(), 409, "library_full")
    first = clip_ids[0]
    assert first is not None
    assert (await _delete(client, first, "true")).status_code == 204
    assert (await _list(client))["count"] == 49

    response = await upload()

    assert response.status_code == 201, response.text
    body = await _list(client)
    assert body["count"] == 50
    assert sum(r["state"] == "clip_deleted" for r in body["rows"]) == 1
