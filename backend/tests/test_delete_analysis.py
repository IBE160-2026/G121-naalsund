"""The player's analyses `GET /api/analyses` and deleting one `DELETE /api/analyses/{analysis_id}` (Story 5.6).

Rows are written straight into the database (helpers from the list tests) and the clip / analysis
folders are made by hand, so the list and the delete are tested without uploads or the worker.
"""

import logging
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient, Response

from app.core.files import FileStore, get_file_store
from app.core.settings import get_settings
from app.modules.swings.startup import run_startup_sweep
from tests.conftest import CSRF, PlayerClient
from tests.test_delete_clip import _error, _files, _rows
from tests.test_library_list import T0, _add, _fault, _list, _no_fault, _rejection, _user_id

MESSAGE = "You can delete this once the analysis has finished."
JPEG = bytes.fromhex("ffd8ffe000104a46494600010100000100010000ffd9")


async def _analyses(client: AsyncClient) -> dict[str, Any]:
    response = await client.get("/api/analyses")
    assert response.status_code == 200, response.text
    return response.json()


async def _delete(client: AsyncClient, analysis_id: UUID | str, **kwargs: Any) -> Response:
    headers = kwargs.pop("headers", CSRF)
    return await client.delete(f"/api/analyses/{analysis_id}", headers=headers, **kwargs)


async def _own(
    client: AsyncClient, **kwargs: Any
) -> tuple[UUID, UUID | None, UUID, Path | None, Path]:
    """The player's analysis (with its clip unless `clip=False`) and its folders, key frame included."""
    user_id = _user_id(client)
    clip_id, analysis_id = await _add(user_id, **kwargs)
    assert analysis_id is not None
    clip_dir, analysis_dir = _files(user_id, clip_id, analysis_id)
    assert analysis_dir is not None
    (analysis_dir / "keyframes" / "top.jpg").write_bytes(JPEG)
    return user_id, clip_id, analysis_id, clip_dir, analysis_dir


# --- List -----------------------------------------------------------------------------------------


async def test_the_list_holds_only_own_rows_newest_first_with_labels(player_client: PlayerClient) -> None:
    client = await player_client()
    other = await player_client()
    user_id = _user_id(client)
    at = [T0 + timedelta(minutes=i) for i in range(6)]
    _, fault = await _add(user_id, at=at[0], result=_fault())
    _, rejection = await _add(user_id, at=at[1], status="rejection", result=_rejection())
    _, failed = await _add(user_id, at=at[2], status="failed")
    queued_clip, queued = await _add(user_id, at=at[3], status="queued", playback_state="pending")
    _, clipless = await _add(user_id, at=at[4], result=_no_fault(), clip=False)
    _, running = await _add(user_id, at=at[5], status="running", playback_state="pending")
    _, outdated = await _add(user_id, at=at[0], result=_fault() | {"schema_version": "0.0"})
    await _add(_user_id(other), at=at[5], result=_fault())
    # Clip rows (and a clip without analysis) never show up on their own.
    await _add(user_id, at=at[5], status=None)

    body = await _analyses(client)

    assert set(body) == {"rows"}
    rows = body["rows"]
    tied = sorted([str(fault), str(outdated)], reverse=True)
    assert [r["analysis_id"] for r in rows] == [
        str(running), str(clipless), str(queued), str(failed), str(rejection), *tied
    ]  # fmt: skip
    by_id = {r["analysis_id"]: r for r in rows}
    assert by_id[str(fault)] | {"clip_id": None} == {
        "analysis_id": str(fault),
        "clip_id": None,
        "created_at": "2026-11-11T09:30:00Z",
        "status": "result",
        "main_finding_label": "Early extension",
        "band": "high",
    }
    assert by_id[str(fault)]["clip_id"] is not None
    assert (by_id[str(rejection)]["status"], by_id[str(rejection)]["main_finding_label"]) == (
        "rejection",
        "Cannot analyse",
    )
    assert [by_id[str(a)]["main_finding_label"] for a in (failed, queued, running, outdated)] == [None] * 4
    assert [by_id[str(a)]["band"] for a in (rejection, failed, queued, running, outdated, clipless)] == [None] * 6
    assert by_id[str(queued)]["clip_id"] == str(queued_clip)
    assert by_id[str(clipless)] == {
        "analysis_id": str(clipless),
        "clip_id": None,
        "created_at": "2026-11-11T09:34:00Z",
        "status": "result",
        "main_finding_label": "No verified fault found",
        "band": None,
    }


async def test_the_list_labels_match_the_library_rows(player_client: PlayerClient) -> None:
    client = await player_client()
    user_id = _user_id(client)
    await _add(user_id, result=_fault())
    await _add(user_id, status="rejection", result=_rejection(), at=T0 + timedelta(minutes=1))
    await _add(user_id, result=_no_fault(), clip=False, at=T0 + timedelta(minutes=2))

    library = {r["analysis_id"]: (r["main_finding_label"], r["band"]) for r in (await _list(client))["rows"]}
    analyses = {r["analysis_id"]: (r["main_finding_label"], r["band"]) for r in (await _analyses(client))["rows"]}

    assert analyses == library


async def test_an_empty_list(player_client: PlayerClient) -> None:
    client = await player_client()
    assert await _analyses(client) == {"rows": []}


@pytest.mark.parametrize("flag", ["true", "false"])
async def test_the_list_answers_whatever_feature_history_is(
    player_client: PlayerClient, monkeypatch: pytest.MonkeyPatch, flag: str
) -> None:
    client = await player_client()
    await _add(_user_id(client), result=_fault())
    monkeypatch.setenv("FEATURE_HISTORY", flag)
    get_settings.cache_clear()
    assert get_settings().FEATURE_HISTORY is (flag == "true")

    assert len((await _analyses(client))["rows"]) == 1


async def test_the_list_without_a_cookie_is_401(client: AsyncClient) -> None:
    _error(await client.get("/api/analyses"), 401, "not_authenticated")


# --- Delete ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(("status", "result"), [("result", _fault), ("rejection", _rejection), ("failed", None)])
async def test_delete_an_analysis_keeps_its_clip(player_client: PlayerClient, status: str, result: Any) -> None:
    client = await player_client()
    user_id, clip_id, analysis_id, clip_dir, analysis_dir = await _own(
        client, status=status, result=result() if result else None
    )
    assert clip_id is not None and clip_dir is not None
    scratch = get_file_store().scratch_dir(analysis_id)
    scratch.mkdir(parents=True)
    (scratch / "frame.jpg").write_bytes(b"x")
    if status == "result":
        assert (await client.get(f"/api/analyses/{analysis_id}/keyframes/top")).status_code == 200
    assert (await _list(client))["count"] == 1

    response = await _delete(client, analysis_id)

    assert response.status_code == 204, response.text
    assert response.content == b""
    clip, analysis = await _rows(clip_id, analysis_id)
    assert clip is not None and analysis is None
    assert not analysis_dir.exists()
    assert not scratch.exists()
    assert sorted(p.name for p in clip_dir.iterdir()) == ["original.mp4", "playback.mp4", "thumb.jpg"]
    _error(await client.get(f"/api/analyses/{analysis_id}"), 404, "not_found")
    _error(await client.get(f"/api/analyses/{analysis_id}/keyframes/top"), 404, "not_found")
    body = await _list(client)
    assert body["count"] == 1
    assert [(r["row_id"], r["analysis_id"], r["state"]) for r in body["rows"]] == [
        (str(clip_id), None, "analysis_deleted")
    ]
    assert await _analyses(client) == {"rows": []}
    assert get_file_store().user_dir(user_id).is_dir()


@pytest.mark.parametrize(("status", "result"), [("result", _fault), ("rejection", _rejection), ("failed", None)])
async def test_delete_a_clip_deleted_analysis_leaves_the_library(
    player_client: PlayerClient, status: str, result: Any
) -> None:
    client = await player_client()
    _, clip_id, analysis_id, _, analysis_dir = await _own(
        client, status=status, result=result() if result else None, clip=False
    )
    assert clip_id is None
    assert [r["state"] for r in (await _list(client))["rows"]] == ["clip_deleted"]

    response = await _delete(client, analysis_id)

    assert response.status_code == 204, response.text
    assert (await _rows(uuid4(), analysis_id))[1] is None
    assert not analysis_dir.exists()
    assert await _list(client) == {"rows": [], "count": 0, "limit": 50}
    assert await _analyses(client) == {"rows": []}


async def test_other_analyses_are_untouched(player_client: PlayerClient) -> None:
    client = await player_client()
    _, _, analysis_id, _, _ = await _own(client, result=_fault())
    _, other_clip, other_analysis, other_dir, other_keyframes = await _own(client, result=_fault())

    assert (await _delete(client, analysis_id)).status_code == 204

    clip, analysis = await _rows(other_clip, other_analysis)  # type: ignore[arg-type]
    assert clip is not None and analysis is not None and analysis.clip_id == other_clip
    assert other_dir is not None and other_dir.is_dir() and other_keyframes.is_dir()
    assert [r["analysis_id"] for r in (await _analyses(client))["rows"]] == [str(other_analysis)]


@pytest.mark.parametrize("status", ["queued", "running"])
async def test_an_analysis_in_progress_is_409_and_nothing_changes(player_client: PlayerClient, status: str) -> None:
    client = await player_client()
    _, clip_id, analysis_id, clip_dir, analysis_dir = await _own(client, status=status, playback_state="pending")
    assert clip_id is not None and clip_dir is not None

    error = _error(await _delete(client, analysis_id), 409, "analysis_in_progress")

    assert error["message"] == MESSAGE
    clip, analysis = await _rows(clip_id, analysis_id)
    assert clip is not None
    assert analysis is not None and analysis.clip_id == clip_id and analysis.status == status
    assert analysis_dir.is_dir() and clip_dir.is_dir()


async def test_a_malformed_analysis_id_is_422(player_client: PlayerClient) -> None:
    client = await player_client()
    _error(await _delete(client, "not-a-uuid"), 422, "validation_error")


async def test_another_players_analysis_unknown_ids_and_clip_ids_are_404(player_client: PlayerClient) -> None:
    owner = await player_client()
    other = await player_client()
    _, clip_id, analysis_id, _, analysis_dir = await _own(owner, result=_fault())
    assert clip_id is not None
    # The other player's own clip ID is no analysis ID either.
    own_clip, _ = await _add(_user_id(other), result=_fault())
    assert own_clip is not None

    for target in (analysis_id, uuid4(), clip_id, own_clip):
        error = _error(await _delete(other, target), 404, "not_found")
        assert error["message"] == "Not found."

    clip, analysis = await _rows(clip_id, analysis_id)
    assert clip is not None and analysis is not None and analysis.clip_id == clip_id
    assert analysis_dir.is_dir() and (analysis_dir / "keyframes" / "top.jpg").is_file()
    assert (await owner.get(f"/api/analyses/{analysis_id}/keyframes/top")).status_code == 200


async def test_no_cookie_is_401_and_no_csrf_header_is_403(player_client: PlayerClient, client: AsyncClient) -> None:
    player = await player_client()
    _, clip_id, analysis_id, _, analysis_dir = await _own(player, result=_fault())
    assert clip_id is not None

    _error(await _delete(client, analysis_id), 401, "not_authenticated")
    _error(await _delete(player, analysis_id, headers={}), 403, "csrf_header_missing")

    assert (await _rows(clip_id, analysis_id))[1] is not None
    assert analysis_dir.is_dir()


# --- File delete fails ----------------------------------------------------------------------------


async def test_a_failed_file_delete_is_still_204_logged_once_and_swept_on_the_next_start(
    player_client: PlayerClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    client = await player_client()
    user_id, clip_id, analysis_id, clip_dir, analysis_dir = await _own(client, result=_fault())
    assert clip_dir is not None
    calls: list[Path] = []

    def locked(self: FileStore, path: Path) -> None:
        calls.append(path)
        raise PermissionError(13, "locked", str(path))

    real_delete_tree = FileStore.delete_tree
    monkeypatch.setattr(FileStore, "delete_tree", locked)
    caplog.set_level(logging.INFO)

    response = await _delete(client, analysis_id)

    assert response.status_code == 204, response.text
    # It went on past the first failure (key frames, then scratch).
    assert len(calls) == 2
    lines = [r.getMessage() for r in caplog.records if "event=delete_analysis" in r.getMessage()]
    assert lines == [f"event=delete_analysis outcome=file_delete_failed analysis_id={analysis_id} exc=PermissionError"]
    for name in ("Private Name", "top.jpg", "keyframes", str(analysis_dir)):
        assert name not in caplog.text
    assert analysis_dir.is_dir()

    # The next start's orphan sweep removes the folder that no longer has a row; the clip stays.
    monkeypatch.setattr(FileStore, "delete_tree", real_delete_tree)
    await run_startup_sweep()
    assert not analysis_dir.exists()
    assert clip_dir.is_dir()
    assert get_file_store().user_dir(user_id).is_dir()


async def test_a_successful_delete_logs_the_id_only(player_client: PlayerClient, caplog: pytest.LogCaptureFixture) -> None:
    client = await player_client()
    _, _, analysis_id, _, _ = await _own(client, result=_fault())
    caplog.set_level(logging.INFO)

    assert (await _delete(client, analysis_id)).status_code == 204

    lines = [r.getMessage() for r in caplog.records if "event=delete_analysis" in r.getMessage()]
    assert lines == [f"event=delete_analysis outcome=deleted analysis_id={analysis_id}"]
    assert "Private Name" not in caplog.text
