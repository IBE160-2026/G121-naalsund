"""Stories 7.2 and 7.3: `GET /api/analyses/compare` (FR-17, SM-12, FR-2), with `bands_differ`.

Rows are written straight into the database (the `test_library_list` helpers), so the compare logic
is tested without uploads or the worker.
"""

import json
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from aicoach_engine import SCHEMA_VERSION
from httpx import AsyncClient

from app.core.errors import MESSAGES, ErrorCode
from app.export_openapi import render
from tests.conftest import PlayerClient
from tests.history.test_history import _set_flag
from tests.test_library_list import T0, _add, _fault, _no_fault, _rejection, _user_id

URL = "/api/analyses/compare"


@pytest.fixture(autouse=True)
def _history_on(monkeypatch: pytest.MonkeyPatch) -> None:
    _set_flag(monkeypatch, "true")


async def _compare(client: AsyncClient, a: UUID | str | None, b: UUID | str | None) -> Any:
    params = {k: str(v) for k, v in (("a", a), ("b", b)) if v is not None}
    return await client.get(URL, params=params)


def _assert_error(response: Any, status: int, code: ErrorCode) -> None:
    assert response.status_code == status, response.text
    assert response.json() == {"error": {"code": code.value, "message": MESSAGES[code]}}


async def _two_results(user_id: UUID) -> tuple[UUID, UUID, dict[str, Any], dict[str, Any]]:
    """(older ID, newer ID, older stored result, newer stored result); the newer one's clip is deleted."""
    older_result, newer_result = _fault(), _no_fault()
    newer_result["measurements"][0]["band"] = "low"  # each side keeps its own band
    _, older = await _add(user_id, at=T0, result=older_result)
    _, newer = await _add(user_id, at=T0 + timedelta(days=3), result=newer_result, clip=False)
    assert older is not None and newer is not None
    return older, newer, older_result, newer_result


# --- Happy path -----------------------------------------------------------------------------------


@pytest.mark.parametrize("newer_first", [True, False])
async def test_both_sides_with_every_shared_measurement_as_stored(
    player_client: PlayerClient, newer_first: bool
) -> None:
    client = await player_client()
    older, newer, older_result, newer_result = await _two_results(_user_id(client))

    response = await (_compare(client, newer, older) if newer_first else _compare(client, older, newer))

    assert response.status_code == 200, response.text
    body = response.json()
    fault = next(f for f in older_result["faults"] if f["key"] == older_result["main_finding"])
    assert body["older"] == {
        "analysis_id": str(older),
        "created_at": "2026-11-11T09:30:00Z",
        "main_finding_label": fault["label"],
        "clip_deleted": False,
    }
    assert body["newer"] == {
        "analysis_id": str(newer),
        "created_at": "2026-11-14T09:30:00Z",
        "main_finding_label": "No verified fault found",
        "clip_deleted": True,
    }
    # Order = the older result's order; each side is the stored item, unchanged.
    assert [m["key"] for m in body["measurements"]] == [m["key"] for m in older_result["measurements"]]
    newer_by_key = {m["key"]: m for m in newer_result["measurements"]}
    for entry, stored in zip(body["measurements"], older_result["measurements"], strict=True):
        assert entry["older"] == stored
        assert entry["newer"] == newer_by_key[entry["key"]]
        assert entry["bands_differ"] is (stored["band"] != newer_by_key[entry["key"]]["band"])
    # SM-12: at least one measurement with both bands present.
    assert any(m["older"]["band"] and m["newer"]["band"] for m in body["measurements"])
    assert body["measurements"][0]["newer"]["band"] == "low"
    assert body["measurements"][0]["older"]["band"] == "high"
    assert body["measurements"][0]["bands_differ"] is True


async def test_only_keys_both_results_share_in_the_older_order(player_client: PlayerClient) -> None:
    client = await player_client()
    user_id = _user_id(client)
    older_result, newer_result = _fault(), _fault()
    keys = [m["key"] for m in older_result["measurements"]]
    assert len(keys) >= 3
    older_result["measurements"] = list(reversed(older_result["measurements"]))
    newer_result["measurements"] = [m for m in newer_result["measurements"] if m["key"] != keys[1]]
    _, older = await _add(user_id, at=T0, result=older_result)
    _, newer = await _add(user_id, at=T0 + timedelta(minutes=1), result=newer_result)

    body = (await _compare(client, older, newer)).json()

    assert [m["key"] for m in body["measurements"]] == [k for k in reversed(keys) if k != keys[1]]


async def test_no_common_key_is_an_empty_list(player_client: PlayerClient) -> None:
    client = await player_client()
    user_id = _user_id(client)
    older_result, newer_result = _fault(), _fault()
    older_result["measurements"] = older_result["measurements"][:1]
    newer_result["measurements"] = newer_result["measurements"][1:]
    _, older = await _add(user_id, at=T0, result=older_result)
    _, newer = await _add(user_id, at=T0 + timedelta(minutes=1), result=newer_result)

    response = await _compare(client, older, newer)

    assert response.status_code == 200, response.text
    assert response.json()["measurements"] == []


async def test_a_created_at_tie_is_broken_by_id(player_client: PlayerClient) -> None:
    client = await player_client()
    user_id = _user_id(client)
    _, x = await _add(user_id, at=T0, result=_fault())
    _, y = await _add(user_id, at=T0, result=_no_fault())
    low, high = sorted([str(x), str(y)])

    body = (await _compare(client, high, low)).json()

    assert (body["older"]["analysis_id"], body["newer"]["analysis_id"]) == (low, high)


# --- Story 7.3: bands_differ ---------------------------------------------------------------------

BANDS = ["high", "medium", "low"]


@pytest.mark.parametrize(
    ("older_band", "newer_band"),
    [(band, band) for band in BANDS] + [(x, y) for x in BANDS for y in BANDS if x != y],
)
async def test_bands_differ_is_true_only_when_the_bands_differ(
    player_client: PlayerClient, older_band: str, newer_band: str
) -> None:
    client = await player_client()
    user_id = _user_id(client)
    older_result, newer_result = _fault(), _fault()
    for result, band in ((older_result, older_band), (newer_result, newer_band)):
        for measurement in result["measurements"]:
            measurement["band"] = band
    _, older = await _add(user_id, at=T0, result=older_result)
    _, newer = await _add(user_id, at=T0 + timedelta(minutes=1), result=newer_result)

    response = await _compare(client, newer, older)

    assert response.status_code == 200, response.text
    measurements = response.json()["measurements"]
    assert measurements
    for entry in measurements:
        assert (entry["older"]["band"], entry["newer"]["band"]) == (older_band, newer_band)
        assert entry["bands_differ"] is (older_band != newer_band)


# --- Errors ---------------------------------------------------------------------------------------


async def test_flag_off_is_feature_disabled(player_client: PlayerClient, monkeypatch: pytest.MonkeyPatch) -> None:
    client = await player_client()
    older, newer, _, _ = await _two_results(_user_id(client))
    _set_flag(monkeypatch, "false")

    _assert_error(await _compare(client, older, newer), 404, ErrorCode.FEATURE_DISABLED)


@pytest.mark.parametrize("flag", ["true", "false"])
async def test_compare_is_routed_before_the_analysis_id_route(
    player_client: PlayerClient, monkeypatch: pytest.MonkeyPatch, flag: str
) -> None:
    client = await player_client()
    older, newer, _, _ = await _two_results(_user_id(client))
    _set_flag(monkeypatch, flag)

    response = await _compare(client, older, newer)

    # Never the UUID-parse 422 of `GET /api/analyses/{analysis_id}`.
    if flag == "true":
        assert response.status_code == 200, response.text
    else:
        _assert_error(response, 404, ErrorCode.FEATURE_DISABLED)


@pytest.mark.parametrize("foreign_slot", ["a", "b"])
async def test_a_foreign_id_in_either_slot_is_not_found_with_no_data(
    player_client: PlayerClient, foreign_slot: str
) -> None:
    me = await player_client()
    other = await player_client()
    _, mine = await _add(_user_id(me), at=T0, result=_fault())
    _, theirs = await _add(_user_id(other), at=T0 + timedelta(minutes=1), result=_no_fault())

    a, b = (theirs, mine) if foreign_slot == "a" else (mine, theirs)
    response = await _compare(me, a, b)

    _assert_error(response, 404, ErrorCode.NOT_FOUND)
    assert list(response.json()) == ["error"]
    assert str(mine) not in response.text and str(theirs) not in response.text


async def test_an_unknown_id_is_not_found(player_client: PlayerClient) -> None:
    client = await player_client()
    _, mine = await _add(_user_id(client), result=_fault())

    _assert_error(await _compare(client, mine, uuid4()), 404, ErrorCode.NOT_FOUND)


async def test_a_foreign_id_never_reveals_its_status(player_client: PlayerClient) -> None:
    me = await player_client()
    other = await player_client()
    _, mine = await _add(_user_id(me), result=_fault())
    _, theirs = await _add(_user_id(other), status="queued")

    _assert_error(await _compare(me, mine, theirs), 404, ErrorCode.NOT_FOUND)


async def test_the_same_id_twice_is_compare_same_analysis(player_client: PlayerClient) -> None:
    client = await player_client()
    _, mine = await _add(_user_id(client), result=_fault())

    _assert_error(await _compare(client, mine, mine), 422, ErrorCode.COMPARE_SAME_ANALYSIS)


@pytest.mark.parametrize(("a", "b"), [(None, str(uuid4())), (str(uuid4()), None), (str(uuid4()), "abc"), (None, None)])
async def test_missing_or_bad_params_are_validation_errors(
    player_client: PlayerClient, a: str | None, b: str | None
) -> None:
    client = await player_client()

    _assert_error(await _compare(client, a, b), 422, ErrorCode.VALIDATION_ERROR)


@pytest.mark.parametrize("status", ["queued", "running", "rejection", "failed"])
async def test_a_side_without_a_result_is_compare_not_available(player_client: PlayerClient, status: str) -> None:
    client = await player_client()
    user_id = _user_id(client)
    _, done = await _add(user_id, at=T0, result=_fault())
    _, other = await _add(
        user_id, at=T0 + timedelta(minutes=1), status=status, result=_rejection() if status == "rejection" else None
    )

    response = await _compare(client, done, other)

    _assert_error(response, 409, ErrorCode.COMPARE_NOT_AVAILABLE)


async def test_an_outdated_result_is_result_outdated(player_client: PlayerClient) -> None:
    client = await player_client()
    user_id = _user_id(client)
    outdated = _no_fault()
    outdated["schema_version"] = f"{SCHEMA_VERSION}-old"
    _, done = await _add(user_id, at=T0, result=_fault())
    _, old = await _add(user_id, at=T0 + timedelta(minutes=1), result=outdated)

    _assert_error(await _compare(client, old, done), 409, ErrorCode.RESULT_OUTDATED)


async def test_signed_out_is_not_authenticated(client: AsyncClient) -> None:
    response = await _compare(client, uuid4(), uuid4())

    assert response.status_code == 401


# --- Contract -------------------------------------------------------------------------------------


def test_compare_is_in_the_contract() -> None:
    spec = json.loads(render())
    op = spec["paths"]["/api/analyses/compare"]["get"]
    assert op["operationId"] == "compare_analyses"
    assert {p["name"] for p in op["parameters"]} == {"a", "b"}
    assert all(p["required"] for p in op["parameters"])
    assert set(op["responses"]) == {"200", "401", "404", "409", "422", "500"}
    assert op["responses"]["200"]["content"]["application/json"]["schema"] == {"$ref": "#/components/schemas/CompareOut"}
    measurement = spec["components"]["schemas"]["CompareMeasurement"]["properties"]
    assert measurement["older"] == {"$ref": "#/components/schemas/MeasurementItem"}
    assert measurement["newer"] == {"$ref": "#/components/schemas/MeasurementItem"}
    assert measurement["bands_differ"]["type"] == "boolean"
    assert "bands_differ" in spec["components"]["schemas"]["CompareMeasurement"]["required"]
