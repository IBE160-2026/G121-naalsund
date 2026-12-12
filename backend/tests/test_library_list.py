"""Swing library list `GET /api/clips` (Story 5.2).

Rows are written straight into the database (and the thumbnail file into the clip folder), so the
list logic is tested without uploads or the worker; the limit test sends real clips through upload.
"""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient

from app.core import db, security
from app.core.files import get_file_store
from app.core.rules import get_rule_table
from app.core.settings import get_settings
from app.export_openapi import render
from app.modules.swings import repo
from app.modules.swings.models import Analysis, Clip
from tests import swings_stub_engine as stub
from tests.conftest import CSRF, PlayerClient

T0 = datetime(2026, 11, 11, 9, 30, tzinfo=UTC)
JPEG = bytes.fromhex("ffd8ffe000104a46494600010100000100010000ffd9")
PROGRESS: dict[str, Any] = {"steps": [], "partial_evidence": []}


def _user_id(client: AsyncClient) -> UUID:
    return UUID(security.decode_session_token(client.cookies[security.SESSION_COOKIE])["sub"])


def _fault() -> dict[str, Any]:
    return stub.fault_result(get_rule_table()).model_dump(mode="json")


def _no_fault() -> dict[str, Any]:
    return stub.no_fault_result(get_rule_table()).model_dump(mode="json")


def _rejection() -> dict[str, Any]:
    return stub.rejection_result(get_rule_table()).model_dump(mode="json")


async def _add(
    user_id: UUID,
    *,
    at: datetime = T0,
    status: str | None = "result",
    result: dict[str, Any] | None = None,
    clip: bool = True,
    playback_state: str = "ready",
    clip_id: UUID | None = None,
) -> tuple[UUID | None, UUID | None]:
    """A clip (unless `clip=False`) and its analysis (unless `status` is None). Returns their IDs."""
    cid = (clip_id or uuid4()) if clip else None
    aid = uuid4() if status is not None else None
    async with db.get_sessionmaker()() as session:
        if cid is not None:
            session.add(
                Clip(
                    id=cid, user_id=user_id, original_filename="Private Name.mp4", ext="mp4",
                    size_bytes=1, duration_ms=1000, playback_state=playback_state, created_at=at,
                )  # fmt: skip
            )
            await session.flush()
        if aid is not None:
            session.add(
                Analysis(
                    id=aid, user_id=user_id, clip_id=cid, status=status, progress=PROGRESS,
                    result=result, created_at=at,
                )  # fmt: skip
            )
        await session.commit()
    return cid, aid


async def _list(client: AsyncClient) -> dict[str, Any]:
    response = await client.get("/api/clips")
    assert response.status_code == 200, response.text
    return response.json()


async def _only_row(client: AsyncClient) -> dict[str, Any]:
    body = await _list(client)
    assert len(body["rows"]) == 1
    return body["rows"][0]


# --- The I/O matrix -------------------------------------------------------------------------------


@pytest.mark.parametrize("status", ["queued", "running"])
async def test_an_analysis_in_progress_is_analysing(player_client: PlayerClient, status: str) -> None:
    client = await player_client()
    clip_id, analysis_id = await _add(_user_id(client), status=status, playback_state="pending")

    row = await _only_row(client)

    assert row == {
        "row_id": str(clip_id),
        "clip_id": str(clip_id),
        "analysis_id": str(analysis_id),
        "created_at": "2026-11-11T09:30:00Z",
        "state": "analysing",
        "main_finding_label": None,
        "band": None,
        "playback_state": "pending",
        "thumbnail_url": None,
    }


async def test_a_fault_result_gives_its_label_and_band(player_client: PlayerClient) -> None:
    client = await player_client()
    result = _fault()
    fault = next(f for f in result["faults"] if f["key"] == result["main_finding"])
    await _add(_user_id(client), result=result)

    row = await _only_row(client)

    assert row["state"] == "result"
    assert row["main_finding_label"] == fault["label"] == "Early extension"
    assert row["band"] == fault["band"] == "high"


async def test_a_result_whose_fault_key_is_missing_has_no_label(player_client: PlayerClient) -> None:
    client = await player_client()
    await _add(_user_id(client), result=_fault() | {"main_finding": "no_such_fault"})

    row = await _only_row(client)

    assert (row["state"], row["main_finding_label"], row["band"]) == ("result", None, None)


async def test_a_no_fault_result(player_client: PlayerClient) -> None:
    client = await player_client()
    await _add(_user_id(client), result=_no_fault())

    row = await _only_row(client)

    assert (row["state"], row["main_finding_label"], row["band"]) == ("result", "No verified fault found", None)


async def test_a_rejection(player_client: PlayerClient) -> None:
    client = await player_client()
    await _add(_user_id(client), status="rejection", result=_rejection())

    row = await _only_row(client)

    assert (row["state"], row["main_finding_label"], row["band"]) == ("rejection", "Cannot analyse", None)


async def test_a_failed_analysis(player_client: PlayerClient) -> None:
    client = await player_client()
    await _add(_user_id(client), status="failed", playback_state="failed")

    row = await _only_row(client)

    assert (row["state"], row["main_finding_label"], row["band"]) == ("failed", None, None)
    assert row["playback_state"] == "failed"


@pytest.mark.parametrize(
    ("status", "result", "label", "band"),
    [
        ("result", _fault, "Early extension", "high"),
        ("result", _no_fault, "No verified fault found", None),
        ("rejection", _rejection, "Cannot analyse", None),
        ("failed", None, None, None),
    ],
)
async def test_an_analysis_whose_clip_is_deleted(
    player_client: PlayerClient, status: str, result: Any, label: str | None, band: str | None
) -> None:
    client = await player_client()
    _, analysis_id = await _add(_user_id(client), status=status, result=result() if result else None, clip=False)

    row = await _only_row(client)

    assert row == {
        "row_id": str(analysis_id),
        "clip_id": None,
        "analysis_id": str(analysis_id),
        "created_at": "2026-11-11T09:30:00Z",
        "state": "clip_deleted",
        "main_finding_label": label,
        "band": band,
        "playback_state": None,
        "thumbnail_url": None,
    }


async def test_a_clip_whose_analysis_is_deleted(player_client: PlayerClient) -> None:
    client = await player_client()
    clip_id, _ = await _add(_user_id(client), status=None)

    row = await _only_row(client)

    assert row["row_id"] == row["clip_id"] == str(clip_id)
    assert (row["state"], row["analysis_id"], row["main_finding_label"], row["band"]) == (
        "analysis_deleted", None, None, None,
    )  # fmt: skip
    assert row["playback_state"] == "ready"


async def test_the_thumbnail_url_only_when_the_file_exists(player_client: PlayerClient) -> None:
    client = await player_client()
    user_id = _user_id(client)
    with_thumb, _ = await _add(user_id, result=_fault(), at=T0 + timedelta(minutes=1))
    without_thumb, _ = await _add(user_id, result=_fault())
    assert with_thumb is not None
    thumb = get_file_store().clip_thumb(user_id, with_thumb)
    thumb.parent.mkdir(parents=True, exist_ok=True)
    thumb.write_bytes(JPEG)
    # A folder named like the thumbnail is not a file.
    assert without_thumb is not None
    get_file_store().clip_thumb(user_id, without_thumb).mkdir(parents=True)

    rows = (await _list(client))["rows"]

    assert [r["clip_id"] for r in rows] == [str(with_thumb), str(without_thumb)]
    assert rows[0]["thumbnail_url"] == f"/api/clips/{with_thumb}/thumb"
    assert rows[1]["thumbnail_url"] is None
    assert (await client.get(rows[0]["thumbnail_url"])).content == JPEG


@pytest.mark.parametrize(
    "result",
    [
        lambda: _fault() | {"schema_version": 0},
        lambda: _fault() | {"schema_version": 99},
        lambda: _fault() | {"faults": "not a list"},
        lambda: {"schema_version": 1},
    ],
)
@pytest.mark.parametrize("clip", [True, False])
async def test_an_old_or_invalid_snapshot_keeps_the_list_working(
    player_client: PlayerClient, result: Any, clip: bool
) -> None:
    client = await player_client()
    await _add(_user_id(client), result=result(), clip=clip)

    row = await _only_row(client)

    assert row["state"] == ("result" if clip else "clip_deleted")
    assert (row["main_finding_label"], row["band"]) == (None, None)


@pytest.mark.parametrize("clip", [True, False])
async def test_a_rejection_with_an_outdated_snapshot_still_cannot_analyse(
    player_client: PlayerClient, clip: bool
) -> None:
    client = await player_client()
    await _add(_user_id(client), status="rejection", result=_rejection() | {"schema_version": 0}, clip=clip)

    row = await _only_row(client)

    assert row["state"] == ("rejection" if clip else "clip_deleted")
    assert (row["main_finding_label"], row["band"]) == ("Cannot analyse", None)


# --- Order, count, limit ---------------------------------------------------------------------------


async def test_rows_are_newest_first_with_a_row_id_tie_break(player_client: PlayerClient) -> None:
    client = await player_client()
    user_id = _user_id(client)
    ids: list[UUID | None] = []
    ids.append((await _add(user_id, result=_fault(), at=T0 - timedelta(days=1)))[0])
    ids.append((await _add(user_id, status="result", result=_no_fault(), clip=False, at=T0 + timedelta(days=1)))[1])
    # Three rows at the same instant: one clip-deleted analysis and two clips.
    ids.append((await _add(user_id, status="rejection", result=_rejection(), clip=False))[1])
    ids.append((await _add(user_id, status="queued", playback_state="pending"))[0])
    ids.append((await _add(user_id, status=None))[0])

    rows = (await _list(client))["rows"]

    same_instant = sorted((str(i) for i in ids[2:]), reverse=True)
    assert [r["row_id"] for r in rows] == [str(ids[1]), *same_instant, str(ids[0])]
    assert all(r["created_at"].endswith("Z") for r in rows)
    assert rows[0]["created_at"] == "2026-11-12T09:30:00Z"


async def test_an_empty_library(player_client: PlayerClient) -> None:
    client = await player_client()

    assert await _list(client) == {"rows": [], "count": 0, "limit": 50}


async def test_count_is_the_clips_and_clip_deleted_rows_do_not_count(player_client: PlayerClient) -> None:
    client = await player_client()
    user_id = _user_id(client)
    for _ in range(3):
        await _add(user_id, result=_fault())
    await _add(user_id, result=_fault(), clip=False)

    body = await _list(client)

    async with db.get_sessionmaker()() as session:
        counted = await repo.count_clips(session, user_id=user_id)
    assert (len(body["rows"]), body["count"], body["limit"]) == (4, 3, 50)
    assert body["count"] == counted


async def test_count_and_limit_match_the_upload_limit_check(
    player_client: PlayerClient, clip_files: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MAX_CLIPS_PER_PLAYER", "3")
    get_settings.cache_clear()
    client = await player_client()
    clip = clip_files["mp4_4s"]
    for _ in range(3):
        response = await client.post(
            "/api/clips", files={"file": ("swing.mp4", clip.read_bytes(), "video/mp4")}, headers=CSRF
        )
        assert response.status_code == 201, response.text
    await _add(_user_id(client), result=_fault(), clip=False)

    body = await _list(client)
    assert (len(body["rows"]), body["count"], body["limit"]) == (4, 3, 3)

    refused = await client.post(
        "/api/clips", files={"file": ("swing.mp4", clip.read_bytes(), "video/mp4")}, headers=CSRF
    )
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "library_full"


# --- Privacy ---------------------------------------------------------------------------------------


async def test_a_player_sees_only_their_own_rows(player_client: PlayerClient) -> None:
    a, b = await player_client(), await player_client()
    a_clip, _ = await _add(_user_id(a), result=_fault())
    _, a_deleted = await _add(_user_id(a), result=_fault(), clip=False)
    await _add(_user_id(b), result=_fault())
    await _add(_user_id(b), result=_fault(), clip=False)
    await _add(_user_id(b), status=None)

    body = await _list(a)

    assert {r["row_id"] for r in body["rows"]} == {str(a_clip), str(a_deleted)}
    assert body["count"] == 1
    assert len((await _list(b))["rows"]) == 3


async def test_no_session_is_401(client: AsyncClient) -> None:
    response = await client.get("/api/clips")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


async def test_the_original_filename_is_never_in_the_list(player_client: PlayerClient) -> None:
    client = await player_client()
    await _add(_user_id(client), result=_fault())

    response = await client.get("/api/clips")

    assert "Private Name" not in response.text


# --- Contract --------------------------------------------------------------------------------------


def test_list_clips_is_in_the_contract() -> None:
    schema = json.loads(render())
    operation = schema["paths"]["/api/clips"]["get"]
    assert operation["operationId"] == "list_clips"
    responses = operation["responses"]
    assert set(responses) == {"200", "401", "422", "500"}
    assert responses["200"]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/LibraryOut"
    components = schema["components"]["schemas"]
    out = components["LibraryOut"]
    assert set(out["properties"]) == set(out["required"]) == {"rows", "count", "limit"}
    assert out["properties"]["rows"]["items"]["$ref"] == "#/components/schemas/LibraryRow"
    row = components["LibraryRow"]
    fields = {
        "row_id", "clip_id", "analysis_id", "created_at", "state", "main_finding_label", "band",
        "playback_state", "thumbnail_url",
    }  # fmt: skip
    assert set(row["properties"]) == set(row["required"]) == fields
    assert "additionalProperties" not in row
    for name, prop in row["properties"].items():
        assert prop not in ({}, {"title": prop.get("title")}), f"{name} is untyped"
    assert row["properties"]["state"]["enum"] == [
        "analysing", "result", "rejection", "failed", "clip_deleted", "analysis_deleted",
    ]  # fmt: skip
    band = row["properties"]["band"]["anyOf"]
    assert {"enum": ["high", "medium", "low"], "type": "string"} in band and {"type": "null"} in band
    playback = row["properties"]["playback_state"]["anyOf"]
    assert {"enum": ["pending", "ready", "failed"], "type": "string"} in playback and {"type": "null"} in playback
