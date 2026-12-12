"""One clip's library row `GET /api/clips/{clip_id}` (Story 5.4).

The row is built by the same code as the list, so for an own clip it equals that clip's row in
`GET /api/clips`. Rows are written straight into the database (helpers from the list tests).
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient, Response

from app.core.files import get_file_store
from tests.conftest import PlayerClient
from tests.test_library_list import JPEG, _add, _fault, _list, _rejection, _user_id


def _error(response: Response, status: int, code: str) -> None:
    assert response.status_code == status, response.text
    assert set(response.json()) == {"error"}
    assert response.json()["error"]["code"] == code


async def _row_in_list(client: AsyncClient, clip_id: UUID) -> dict[str, Any]:
    return next(r for r in (await _list(client))["rows"] if r["clip_id"] == str(clip_id))


@pytest.mark.parametrize(
    ("status", "result", "playback_state", "state"),
    [
        ("result", _fault, "ready", "result"),
        ("queued", None, "pending", "analysing"),
        ("rejection", _rejection, "ready", "rejection"),
        ("failed", None, "failed", "failed"),
        (None, None, "ready", "analysis_deleted"),
    ],
)
async def test_an_own_clip_is_its_list_row(
    player_client: PlayerClient, status: str | None, result: Any, playback_state: str, state: str
) -> None:
    client = await player_client()
    user_id = _user_id(client)
    clip_id, analysis_id = await _add(
        user_id, status=status, result=result() if result else None, playback_state=playback_state
    )
    assert clip_id is not None
    # Other rows in the library do not change the one clip's row.
    await _add(user_id, result=_fault())
    await _add(user_id, result=_fault(), clip=False)

    response = await client.get(f"/api/clips/{clip_id}")

    assert response.status_code == 200, response.text
    row = response.json()
    assert row == await _row_in_list(client, clip_id)
    assert (row["state"], row["playback_state"]) == (state, playback_state)
    assert row["analysis_id"] == (str(analysis_id) if analysis_id else None)


async def test_a_result_row_has_its_finding_and_thumbnail(player_client: PlayerClient) -> None:
    client = await player_client()
    user_id = _user_id(client)
    clip_id, _ = await _add(user_id, result=_fault())
    assert clip_id is not None
    thumb = get_file_store().clip_thumb(user_id, clip_id)
    thumb.parent.mkdir(parents=True, exist_ok=True)
    thumb.write_bytes(JPEG)

    row = (await client.get(f"/api/clips/{clip_id}")).json()

    assert (row["main_finding_label"], row["band"]) == ("Early extension", "high")
    assert row["thumbnail_url"] == f"/api/clips/{clip_id}/thumb"
    assert row == await _row_in_list(client, clip_id)


async def test_the_id_is_case_insensitive(player_client: PlayerClient) -> None:
    client = await player_client()
    clip_id, _ = await _add(_user_id(client), result=_fault())

    response = await client.get(f"/api/clips/{str(clip_id).upper()}")

    assert response.status_code == 200
    assert response.json()["clip_id"] == str(clip_id)


async def test_another_players_clip_is_404(player_client: PlayerClient) -> None:
    a, b = await player_client(), await player_client()
    b_clip, _ = await _add(_user_id(b), result=_fault())

    _error(await a.get(f"/api/clips/{b_clip}"), 404, "not_found")
    assert (await b.get(f"/api/clips/{b_clip}")).status_code == 200


async def test_an_unknown_clip_is_404(player_client: PlayerClient) -> None:
    client = await player_client()

    _error(await client.get(f"/api/clips/{uuid4()}"), 404, "not_found")


async def test_an_analysis_id_is_404(player_client: PlayerClient) -> None:
    client = await player_client()
    user_id = _user_id(client)
    _, clipless = await _add(user_id, result=_fault(), clip=False)
    _, with_clip = await _add(user_id, result=_fault())

    _error(await client.get(f"/api/clips/{clipless}"), 404, "not_found")
    _error(await client.get(f"/api/clips/{with_clip}"), 404, "not_found")


async def test_no_session_is_401(player_client: PlayerClient, client: AsyncClient) -> None:
    owner = await player_client()
    clip_id, _ = await _add(_user_id(owner), result=_fault())

    _error(await client.get(f"/api/clips/{clip_id}"), 401, "not_authenticated")


async def test_a_malformed_id_is_422(player_client: PlayerClient) -> None:
    client = await player_client()

    _error(await client.get("/api/clips/not-a-uuid"), 422, "validation_error")


async def test_the_original_filename_is_never_in_the_row(player_client: PlayerClient) -> None:
    client = await player_client()
    clip_id, _ = await _add(_user_id(client), result=_fault())

    response = await client.get(f"/api/clips/{clip_id}")

    assert "Private Name" not in response.text
