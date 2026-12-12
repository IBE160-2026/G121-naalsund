"""`GET /api/analyses/{analysis_id}/keyframes/{event}` (Story 4.4): owner-only JPEG, 404 for everything else."""

from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update

from app.core import db
from app.core.errors import ApiError
from app.core.files import FileStore, get_file_store
from app.core.rules import get_rule_table
from app.modules.swings.analysis import service
from app.modules.swings.models import Analysis
from tests import swings_stub_engine as stub
from tests.conftest import CSRF, PlayerClient

NOT_FOUND = {"error": {"code": "not_found", "message": "Not found."}}


async def _upload(client: AsyncClient, clip: Path) -> str:
    response = await client.post(
        "/api/clips", files={"file": ("swing.mp4", clip.read_bytes(), "video/mp4")}, headers=CSRF
    )
    assert response.status_code == 201, response.text
    return response.json()["analysis_id"]


async def _set(analysis_id: str, **values: Any) -> None:
    async with db.get_sessionmaker()() as session:
        await session.execute(
            update(Analysis)
            .where(Analysis.id == UUID(analysis_id))
            .values(**values)
            .execution_options(synchronize_session=False)
        )
        await session.commit()


async def _owner_id(analysis_id: str) -> UUID:
    async with db.get_sessionmaker()() as session:
        return (await session.execute(select(Analysis.user_id).where(Analysis.id == UUID(analysis_id)))).scalar_one()


async def _store_frames(analysis_id: str, events: tuple[str, ...] = stub.EVENTS) -> dict[str, bytes]:
    folder = get_file_store().keyframes_dir(await _owner_id(analysis_id), UUID(analysis_id))
    folder.mkdir(parents=True, exist_ok=True)
    stored = {}
    for n, event in enumerate(events):
        data = stub.TINY_JPEG + bytes([n])  # distinct bytes per frame
        (folder / f"{event}.jpg").write_bytes(data)
        stored[event] = data
    return stored


async def _result_with_frames(player: AsyncClient, clip: Path, events: tuple[str, ...] = stub.EVENTS) -> tuple[str, dict]:
    analysis_id = await _upload(player, clip)
    result = stub.fault_result(get_rule_table()).model_dump(mode="json")
    await _set(analysis_id, status="result", result=result)
    return analysis_id, await _store_frames(analysis_id, events)


async def test_the_owner_gets_the_stored_jpeg(player_client: PlayerClient, clip_files: dict[str, Path]) -> None:
    player = await player_client()
    analysis_id, stored = await _result_with_frames(player, clip_files["mp4_4s"])

    for event in stub.EVENTS:
        response = await player.get(f"/api/analyses/{analysis_id}/keyframes/{event}")
        assert response.status_code == 200, response.text
        assert response.headers["content-type"] == "image/jpeg"
        assert response.headers["cache-control"] == "private, no-cache"
        assert response.content == stored[event]


async def test_another_player_gets_not_found(player_client: PlayerClient, clip_files: dict[str, Path]) -> None:
    owner = await player_client()
    other = await player_client()
    analysis_id, stored = await _result_with_frames(owner, clip_files["mp4_4s"])

    response = await other.get(f"/api/analyses/{analysis_id}/keyframes/impact")

    assert response.status_code == 404
    assert response.json() == NOT_FOUND
    assert stored["impact"] not in response.content


async def test_an_unknown_analysis_is_not_found(player_client: PlayerClient) -> None:
    player = await player_client()
    response = await player.get(f"/api/analyses/{uuid4()}/keyframes/impact")
    assert response.status_code == 404
    assert response.json() == NOT_FOUND


@pytest.mark.parametrize("status", ["queued", "running", "failed", "rejection"])
async def test_an_analysis_that_is_not_a_result_is_not_found(
    status: str, player_client: PlayerClient, clip_files: dict[str, Path]
) -> None:
    player = await player_client()
    analysis_id = await _upload(player, clip_files["mp4_4s"])
    values: dict[str, Any] = {"status": status}
    if status == "rejection":
        values["result"] = stub.rejection_result(get_rule_table()).model_dump(mode="json")
    await _set(analysis_id, **values)
    await _store_frames(analysis_id)  # JPEGs on disk do not matter

    response = await player.get(f"/api/analyses/{analysis_id}/keyframes/impact")

    assert response.status_code == 404
    assert response.json() == NOT_FOUND


async def test_a_missing_frame_is_not_found(player_client: PlayerClient, clip_files: dict[str, Path]) -> None:
    player = await player_client()
    analysis_id, _ = await _result_with_frames(player, clip_files["mp4_4s"], events=("address", "impact"))

    response = await player.get(f"/api/analyses/{analysis_id}/keyframes/top")

    assert response.status_code == 404
    assert response.json() == NOT_FOUND


# A literal `..` is normalised away by the HTTP client before it leaves; its encoded form reaches the route
# and the service test below passes `..` itself.
async def test_a_frame_removed_after_the_status_check_is_not_found(
    player_client: PlayerClient, clip_files: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    player = await player_client()
    analysis_id, _ = await _result_with_frames(player, clip_files["mp4_4s"])
    original = FileStore.key_frame

    def vanish(self: FileStore, *args: Any, **kwargs: Any) -> Path:
        path = original(self, *args, **kwargs)
        path.unlink()  # a retry removes the frame between the status check and the read
        return path

    monkeypatch.setattr(FileStore, "key_frame", vanish)

    response = await player.get(f"/api/analyses/{analysis_id}/keyframes/impact")

    assert response.status_code == 404
    assert response.json() == NOT_FOUND


@pytest.mark.parametrize("event", ["club", "IMPACT", "address.jpg", "%2e%2e", "impact%2f..%2f..", " impact"])
async def test_a_bad_event_is_not_found_and_builds_no_path(
    event: str, player_client: PlayerClient, clip_files: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    player = await player_client()
    analysis_id, _ = await _result_with_frames(player, clip_files["mp4_4s"])
    calls: list[str] = []

    def spy(self: FileStore, *args: Any, **kwargs: Any) -> Path:
        calls.append("key_frame")
        raise AssertionError("FileStore.key_frame must not be called for a bad event")

    monkeypatch.setattr(FileStore, "key_frame", spy)

    response = await player.get(f"/api/analyses/{analysis_id}/keyframes/{event}")

    assert response.status_code == 404, (event, response.text)
    assert response.json() == NOT_FOUND
    assert calls == []


@pytest.mark.parametrize("event", ["..", "../impact", "club", "IMPACT", "address.jpg"])
async def test_the_service_refuses_a_bad_event_before_any_lookup(event: str, monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("nothing may be looked up for a bad event")

    monkeypatch.setattr(service.repo, "get_analysis_with_clip", refuse)
    monkeypatch.setattr(FileStore, "key_frame", refuse)

    with pytest.raises(ApiError) as raised:
        await service.key_frame_bytes(None, user_id=uuid4(), analysis_id=uuid4(), event=event)  # type: ignore[arg-type]

    assert raised.value.status == 404 and raised.value.code == "not_found"


async def test_signed_out_is_not_authenticated(client: AsyncClient) -> None:
    response = await client.get(f"/api/analyses/{uuid4()}/keyframes/impact")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


# --------------------------------------------------------------------------- FileStore.key_frame


def test_file_store_builds_the_key_frame_path(tmp_path: Path) -> None:
    store = FileStore(tmp_path)
    user_id, analysis_id = uuid4(), uuid4()
    for event in ("address", "top", "impact"):
        assert store.key_frame(user_id, analysis_id, event) == (
            tmp_path / "users" / str(user_id) / "analyses" / str(analysis_id) / "keyframes" / f"{event}.jpg"
        )


@pytest.mark.parametrize("event", ["club", "..", "IMPACT", "address.jpg", "../impact", ""])
def test_file_store_refuses_an_unknown_event(tmp_path: Path, event: str) -> None:
    with pytest.raises(ValueError):
        FileStore(tmp_path).key_frame(uuid4(), uuid4(), event)


def test_file_store_key_frame_needs_uuids(tmp_path: Path) -> None:
    with pytest.raises(TypeError):
        FileStore(tmp_path).key_frame("../x", uuid4(), "impact")  # type: ignore[arg-type]
