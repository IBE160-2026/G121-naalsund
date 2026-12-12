"""`GET /api/analyses/{analysis_id}` (Story 3.3): the read model, privacy, outdated results, the contract."""

import json
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from httpx import AsyncClient
from sqlalchemy import update

from app.core import db
from app.core.rules import get_rule_table
from app.core.settings import get_settings
from app.export_openapi import render
from app.modules.swings.models import Analysis
from tests import swings_stub_engine as stub
from tests.conftest import CSRF, PlayerClient

STEP_IDS = ["pose", "events", "measurements", "rules", "explanation"]


async def _upload(client: AsyncClient, clip: Path, name: str = "Rory swing.mp4") -> tuple[str, str]:
    response = await client.post("/api/clips", files={"file": (name, clip.read_bytes(), "video/mp4")}, headers=CSRF)
    assert response.status_code == 201, response.text
    return response.json()["analysis_id"], response.json()["clip_id"]


async def _set(analysis_id: str, **values: Any) -> None:
    async with db.get_sessionmaker()() as session:
        await session.execute(
            update(Analysis)
            .where(Analysis.id == UUID(analysis_id))
            .values(**values)
            .execution_options(synchronize_session=False)
        )
        await session.commit()


def _done_progress(**extra: Any) -> dict[str, Any]:
    return {
        "steps": [{"id": s, "state": "done", "detail": None} for s in STEP_IDS],
        "partial_evidence": [],
        "fps": None,
        "fps_warning": None,
    } | extra


async def test_a_queued_analysis_reads_with_five_pending_steps(
    player_client: PlayerClient, clip_files: dict[str, Path]
) -> None:
    player = await player_client()
    analysis_id, clip_id = await _upload(player, clip_files["mp4_4s"])

    response = await player.get(f"/api/analyses/{analysis_id}")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["id"] == analysis_id and body["status"] == "queued"
    assert body["result"] is None and body["fps"] is None and body["fps_warning"] is None
    assert body["started_at"] is None and body["finished_at"] is None
    assert body["created_at"].endswith("Z")
    assert body["progress"] == {
        "steps": [{"id": s, "state": "pending", "detail": None} for s in STEP_IDS],
        "partial_evidence": [],
        "fps": None,
        "fps_warning": None,
    }
    assert body["clip"] == {"clip_id": clip_id, "original_filename": "Rory swing.mp4", "duration_ms": 4000}


async def test_a_3_2_row_without_fps_keys_still_reads(player_client: PlayerClient, clip_files: dict[str, Path]) -> None:
    player = await player_client()
    analysis_id, _ = await _upload(player, clip_files["mp4_4s"])
    await _set(
        analysis_id,
        progress={"steps": [{"id": s, "state": "pending", "detail": None} for s in STEP_IDS], "partial_evidence": []},
    )

    response = await player.get(f"/api/analyses/{analysis_id}")

    assert response.status_code == 200
    assert response.json()["progress"]["fps"] is None


async def test_a_result_reads_typed_with_its_clip_and_fps(
    player_client: PlayerClient, clip_files: dict[str, Path]
) -> None:
    player = await player_client()
    analysis_id, clip_id = await _upload(player, clip_files["mp4_4s"])
    result = stub.fault_result(get_rule_table()).model_dump(mode="json")
    now = db.utcnow()
    await _set(
        analysis_id, status="result", result=result, started_at=now, finished_at=now,
        progress=_done_progress(fps=60, fps_warning="Filmed at 60 fps — nothing can be rated 'high'."),
    )  # fmt: skip

    response = await player.get(f"/api/analyses/{analysis_id}")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "result"
    assert body["result"] == result
    assert body["fps"] == 60 and body["fps_warning"] == "Filmed at 60 fps — nothing can be rated 'high'."
    assert body["clip"]["clip_id"] == clip_id
    assert body["started_at"].endswith("Z") and body["finished_at"].endswith("Z")


async def test_fps_falls_back_to_the_stored_result(player_client: PlayerClient, clip_files: dict[str, Path]) -> None:
    player = await player_client()
    analysis_id, _ = await _upload(player, clip_files["mp4_4s"])
    result = stub.rejection_result(get_rule_table()).model_dump(mode="json")
    await _set(analysis_id, status="rejection", result=result, progress=_done_progress())

    body = (await player.get(f"/api/analyses/{analysis_id}")).json()

    assert body["status"] == "rejection"
    assert body["fps"] == 10 and body["fps_warning"] is None
    assert body["result"]["main_finding"] == "cannot_analyse"


async def test_fps_and_its_warning_fall_back_to_the_stored_result(
    player_client: PlayerClient, clip_files: dict[str, Path]
) -> None:
    player = await player_client()
    analysis_id, _ = await _upload(player, clip_files["mp4_4s"])
    warning = get_rule_table().coach.fps_warning.format(fps="60")
    result = stub.fault_result(get_rule_table()).model_dump(mode="json")
    result["clip"]["fps"] = 60
    result["fps_warning"] = warning
    await _set(analysis_id, status="result", result=result, progress=_done_progress())

    body = (await player.get(f"/api/analyses/{analysis_id}")).json()

    assert body["fps"] == 60 and body["fps_warning"] == warning


async def test_a_failed_analysis_shows_no_result(player_client: PlayerClient, clip_files: dict[str, Path]) -> None:
    player = await player_client()
    analysis_id, _ = await _upload(player, clip_files["mp4_4s"])
    await _set(analysis_id, status="failed", error="engine_error")

    body = (await player.get(f"/api/analyses/{analysis_id}")).json()

    assert body["status"] == "failed" and body["result"] is None


async def test_another_players_or_an_unknown_analysis_is_not_found(
    player_client: PlayerClient, clip_files: dict[str, Path]
) -> None:
    owner = await player_client()
    other = await player_client()
    analysis_id, _ = await _upload(owner, clip_files["mp4_4s"])

    for path in (f"/api/analyses/{analysis_id}", f"/api/analyses/{uuid4()}"):
        response = await other.get(path)
        assert response.status_code == 404, path
        assert response.json() == {"error": {"code": "not_found", "message": "Not found."}}

    malformed = await other.get("/api/analyses/abc")
    assert malformed.status_code in (404, 422)
    assert set(malformed.json()) == {"error"}
    assert analysis_id not in malformed.text


async def test_a_queued_analysis_is_not_slow(player_client: PlayerClient, clip_files: dict[str, Path]) -> None:
    player = await player_client()
    analysis_id, _ = await _upload(player, clip_files["mp4_4s"])

    body = (await player.get(f"/api/analyses/{analysis_id}")).json()

    assert body["status"] == "queued" and body["slow"] is False


async def test_a_running_analysis_turns_slow_at_the_threshold_by_the_server_clock(
    player_client: PlayerClient, clip_files: dict[str, Path]
) -> None:
    player = await player_client()
    analysis_id, _ = await _upload(player, clip_files["mp4_4s"])

    threshold = get_settings().SLOW_ANALYSIS_SECONDS

    await _set(analysis_id, status="running", started_at=db.utcnow() - timedelta(seconds=threshold - 5))
    assert (await player.get(f"/api/analyses/{analysis_id}")).json()["slow"] is False

    await _set(analysis_id, started_at=db.utcnow() - timedelta(seconds=threshold))
    assert (await player.get(f"/api/analyses/{analysis_id}")).json()["slow"] is True

    await _set(analysis_id, started_at=db.utcnow() - timedelta(seconds=threshold + 720))
    assert (await player.get(f"/api/analyses/{analysis_id}")).json()["slow"] is True


async def test_a_terminal_analysis_is_never_slow(player_client: PlayerClient, clip_files: dict[str, Path]) -> None:
    player = await player_client()
    analysis_id, _ = await _upload(player, clip_files["mp4_4s"])
    long_ago = db.utcnow() - timedelta(hours=1)
    await _set(analysis_id, status="failed", error="engine_error", started_at=long_ago, finished_at=db.utcnow())

    body = (await player.get(f"/api/analyses/{analysis_id}")).json()

    assert body["status"] == "failed" and body["slow"] is False


async def test_signed_out_is_not_authenticated(client: AsyncClient) -> None:
    response = await client.get(f"/api/analyses/{uuid4()}")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


async def test_an_outdated_result_is_409_result_outdated(
    player_client: PlayerClient, clip_files: dict[str, Path]
) -> None:
    player = await player_client()
    analysis_id, _ = await _upload(player, clip_files["mp4_4s"])
    result = stub.fault_result(get_rule_table()).model_dump(mode="json") | {"schema_version": 0}
    await _set(analysis_id, status="result", result=result, progress=_done_progress())

    response = await player.get(f"/api/analyses/{analysis_id}")

    assert response.status_code == 409
    assert response.json() == {
        "error": {
            "code": "result_outdated",
            "message": "This result was made by an older version of AIcoach and can't be shown.",
        }
    }


def test_get_analysis_is_in_the_contract() -> None:
    schema = json.loads(render())
    operation = schema["paths"]["/api/analyses/{analysis_id}"]["get"]
    # DELETE on the same path is Story 5.6's `delete_analysis`.
    assert set(schema["paths"]["/api/analyses/{analysis_id}"]) == {"get", "delete"}
    assert operation["operationId"] == "get_analysis"
    responses = operation["responses"]
    assert set(responses) == {"200", "401", "404", "409", "422", "500"}
    assert responses["200"]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/AnalysisView"
    assert "result_outdated" in responses["409"]["description"]
    components = schema["components"]["schemas"]
    view = components["AnalysisView"]
    assert set(view["properties"]) == {
        "id", "status", "created_at", "started_at", "finished_at", "clip", "progress", "fps", "fps_warning", "slow",
        "result",
    }  # fmt: skip
    assert view["properties"]["slow"]["type"] == "boolean"
    assert set(view["required"]) == set(view["properties"])
    assert view["properties"]["status"]["enum"] == ["queued", "running", "result", "rejection", "failed"]
    assert {"$ref": "#/components/schemas/AnalysisResult"} in view["properties"]["result"]["anyOf"]
    assert set(components["AnalysisProgress"]["properties"]) == {"steps", "partial_evidence", "fps", "fps_warning"}
    assert set(components["StepProgress"]["properties"]) == {"id", "state", "detail"}
    assert set(components["ClipSummary"]["properties"]) == {"clip_id", "original_filename", "duration_ms"}
    assert "result_outdated" in components["ErrorCode"]["enum"]
