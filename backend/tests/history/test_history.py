"""Story 7.1: the history flag on `GET /api/config` and the unchanged `GET /api/analyses` list.

`history_enabled` is `FEATURE_HISTORY` (default `false`, AR-24). The P1 list stays ungated: the same
rows under both flag values, and never another player's analyses (FR-2).
"""

from datetime import timedelta

import pytest
from httpx import AsyncClient

from app.core.settings import Settings, get_settings
from app.modules.system.service import get_config
from tests.conftest import PlayerClient
from tests.test_library_list import T0, _add, _fault, _no_fault, _user_id


def _set_flag(monkeypatch: pytest.MonkeyPatch, flag: str) -> None:
    monkeypatch.setenv("FEATURE_HISTORY", flag)
    get_settings.cache_clear()
    assert get_settings().FEATURE_HISTORY is (flag == "true")


def test_history_is_off_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FEATURE_HISTORY", raising=False)  # a shell export must not decide the default
    assert Settings(_env_file=None).FEATURE_HISTORY is False
    assert get_config(Settings(_env_file=None, LLM_MODE="mock")).history_enabled is False


@pytest.mark.parametrize(("flag", "expected"), [("false", False), ("true", True)])
async def test_config_history_enabled_equals_feature_history(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch, flag: str, expected: bool
) -> None:
    _set_flag(monkeypatch, flag)
    response = await client.get("/api/config")
    assert response.status_code == 200
    assert response.json()["history_enabled"] is expected


async def test_the_analyses_list_is_the_same_under_both_flag_values(
    player_client: PlayerClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = await player_client()
    user_id = _user_id(client)
    await _add(user_id, at=T0, result=_fault())
    await _add(user_id, at=T0 + timedelta(minutes=1), result=_no_fault(), clip=False)
    await _add(user_id, at=T0 + timedelta(minutes=2), status="failed")

    bodies = []
    for flag in ("false", "true"):
        _set_flag(monkeypatch, flag)
        response = await client.get("/api/analyses")
        assert response.status_code == 200, response.text
        bodies.append(response.json())

    assert bodies[0] == bodies[1]
    assert len(bodies[0]["rows"]) == 3


async def test_a_player_never_sees_another_players_analyses(
    player_client: PlayerClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_flag(monkeypatch, "true")
    a = await player_client()
    b = await player_client()
    _, a1 = await _add(_user_id(a), at=T0, result=_fault())
    _, a2 = await _add(_user_id(a), at=T0 + timedelta(minutes=1), result=_no_fault(), clip=False)
    _, b1 = await _add(_user_id(b), at=T0 + timedelta(minutes=2), result=_fault())

    a_ids = {r["analysis_id"] for r in (await a.get("/api/analyses")).json()["rows"]}
    b_ids = {r["analysis_id"] for r in (await b.get("/api/analyses")).json()["rows"]}

    assert a_ids == {str(a1), str(a2)}
    assert b_ids == {str(b1)}
    assert not a_ids & b_ids
