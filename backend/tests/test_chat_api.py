"""Ask, store and reopen the chat through the API (Story 6.4) on SQLite (`PRAGMA foreign_keys=ON`).

Rows are written straight into the database (`_add`), so the chat is tested without uploads or the
worker. Every test runs in mock mode, or with a fake `CoachLLM` through a dependency override.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import AsyncClient, Response
from sqlalchemy import delete, func, select

from app.core import db
from app.core.rules import get_rule_table
from app.core.settings import get_settings
from app.modules.coach.chat.api import get_chat_llm
from app.modules.coach.facts import ChatTurn, CoachFacts, build_coach_facts
from app.modules.coach.grounding import ChatOut
from app.modules.coach.llm import CoachLLMError, MockCoachLLM
from app.modules.coach.models import ChatMessage
from app.modules.swings.models import Analysis
from tests import swings_stub_engine as stub
from tests.conftest import CSRF, PlayerClient
from tests.test_library_list import _add, _fault, _no_fault, _rejection, _user_id

ON_TOPIC = "Why does it feel like I'm staying down when I'm not?"
PAIN = "My lower back hurts after the wall drill. What should I do?"
OBSERVATION_DRILL = "Can you give me a drill for the hip movement?"
VERIFIED_PROMPTS = [
    "How do I know the drill is working?",
    "What does 'likely cause' mean?",
    "Can I do this drill in a net?",
]
NO_FAULT_PROMPTS = ["What did you check in my swing?"]


@pytest.fixture(autouse=True)
def _chat_on(app_env: None, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("FEATURE_CHAT", "true")
    get_settings.cache_clear()
    yield


def _url(analysis_id: UUID | str) -> str:
    return f"/api/analyses/{analysis_id}/chat"


async def _ask(client: AsyncClient, analysis_id: UUID | str, question: str, *, headers: dict[str, str] | None = CSRF) -> Response:
    return await client.post(_url(analysis_id), json={"question": question}, headers=headers or {})


async def _rows(analysis_id: UUID | None = None) -> int:
    async with db.get_sessionmaker()() as session:
        stmt = select(func.count()).select_from(ChatMessage)
        if analysis_id is not None:
            stmt = stmt.where(ChatMessage.analysis_id == analysis_id)
        return int(await session.scalar(stmt) or 0)


def _observation() -> dict[str, Any]:
    return stub.fault_with_observation_result(get_rule_table()).model_dump(mode="json")


def _facts(result: dict[str, Any]) -> CoachFacts:
    from aicoach_engine import AnalysisResult

    return build_coach_facts(AnalysisResult.model_validate(result), get_rule_table())


async def _mock_text(result: dict[str, Any], question: str) -> str:
    out = await MockCoachLLM(get_rule_table()).answer(_facts(result), [], question)
    return out.text


def _error(response: Response, status: int, code: str) -> None:
    assert response.status_code == status, response.text
    assert response.json() == {"error": {"code": code, "message": response.json()["error"]["message"]}}
    assert set(response.json()) == {"error"}


# --- Ask and reopen ------------------------------------------------------------------------------


async def test_ask_in_mock_mode_stores_and_returns_both_messages(player_client: PlayerClient) -> None:
    client = await player_client()
    result = _fault()
    _, aid = await _add(_user_id(client), result=result)

    response = await _ask(client, aid, ON_TOPIC)

    assert response.status_code == 201, response.text
    body = response.json()
    assert set(body) == {"question", "answer", "suggested_prompts"}
    question, answer = body["question"], body["answer"]
    assert question["role"] == "player" and question["text"] == ON_TOPIC
    assert (question["kind"], question["refusal_class"], question["source"], question["based_on"]) == (None, None, None, [])
    assert answer["role"] == "coach" and answer["source"] == "mock" and answer["kind"] == "answer"
    assert answer["text"] == await _mock_text(result, ON_TOPIC)
    assert answer["based_on"]
    assert await _rows(aid) == 2


async def test_based_on_labels_are_resolved_from_the_result(player_client: PlayerClient) -> None:
    client = await player_client()
    result = _fault()
    _, aid = await _add(_user_id(client), result=result)

    answer = (await _ask(client, aid, ON_TOPIC)).json()["answer"]

    evidence = {e["id"]: e["label"] for e in result["evidence"]}
    verified = next(f for f in result["faults"] if f["outcome"] == "verified")
    for item in answer["based_on"]:
        assert set(item) == {"type", "id", "key", "label"}
        if item["type"] == "evidence":
            assert item["key"] is None
            expected = evidence[item["id"]]
            assert item["label"] == expected[:1].lower() + expected[1:]
        else:
            assert item["id"] is None
            assert item["key"] in {"drill", "rule_table"}
            if item["key"] == "drill":
                assert item["label"] == verified["drill"]["name"]
    assert any(i["type"] == "evidence" for i in answer["based_on"])

    refusal = (await _ask(client, aid, PAIN)).json()["answer"]
    assert refusal["kind"] == "refusal" and refusal["refusal_class"] == "pain"
    assert refusal["text"] == get_rule_table().coach.medical_notice
    assert {"type": "fact", "id": None, "key": "rule_table", "label": "rule table"} in refusal["based_on"]


async def test_observation_fact_label(player_client: PlayerClient) -> None:
    client = await player_client()
    _, aid = await _add(_user_id(client), result=_observation())

    answer = (await _ask(client, aid, OBSERVATION_DRILL)).json()["answer"]

    assert answer["refusal_class"] == "not_measured"
    assert {
        "type": "fact", "id": None, "key": "observation", "label": "unverified observation (confidence: low)",
    } in answer["based_on"]  # fmt: skip


async def test_reopen_lists_messages_oldest_first(player_client: PlayerClient) -> None:
    client = await player_client()
    _, aid = await _add(_user_id(client), result=_fault())
    first = (await _ask(client, aid, ON_TOPIC)).json()
    second = (await _ask(client, aid, PAIN)).json()

    response = await client.get(_url(aid))

    assert response.status_code == 200
    messages = response.json()["messages"]
    assert [m["role"] for m in messages] == ["player", "coach", "player", "coach"]
    assert messages == [first["question"], first["answer"], second["question"], second["answer"]]


async def test_a_new_result_has_no_messages(player_client: PlayerClient) -> None:
    client = await player_client()
    _, aid = await _add(_user_id(client), result=_no_fault())
    response = await client.get(_url(aid))
    assert response.status_code == 200
    assert response.json() == {"messages": [], "suggested_prompts": NO_FAULT_PROMPTS}


async def test_a_no_fault_result_can_be_asked(player_client: PlayerClient) -> None:
    client = await player_client()
    result = _no_fault()
    _, aid = await _add(_user_id(client), result=result)
    response = await _ask(client, aid, ON_TOPIC)
    assert response.status_code == 201, response.text
    assert response.json()["answer"]["text"] == await _mock_text(result, ON_TOPIC)


async def test_the_question_is_stored_exactly_as_sent_and_500_chars_is_allowed(player_client: PlayerClient) -> None:
    client = await player_client()
    _, aid = await _add(_user_id(client), result=_fault())
    question = ("  swing " + "x" * 500)[:500]
    assert len(question) == 500

    response = await _ask(client, aid, question)

    assert response.status_code == 201, response.text
    assert response.json()["question"]["text"] == question
    assert (await client.get(_url(aid))).json()["messages"][0]["text"] == question


# --- Refusals that store nothing -----------------------------------------------------------------


async def test_another_players_or_an_unknown_analysis_is_404(player_client: PlayerClient) -> None:
    owner = await player_client()
    other = await player_client()
    _, aid = await _add(_user_id(owner), result=_fault())

    for analysis_id in (aid, uuid4()):
        _error(await other.get(_url(analysis_id)), 404, "not_found")
        _error(await _ask(other, analysis_id, ON_TOPIC), 404, "not_found")
    assert await _rows() == 0


@pytest.mark.parametrize(
    ("status", "result"),
    [("queued", None), ("running", None), ("failed", None), ("rejection", "rejection")],
)
async def test_chat_is_not_available_before_a_result(player_client: PlayerClient, status: str, result: str | None) -> None:
    client = await player_client()
    _, aid = await _add(_user_id(client), status=status, result=_rejection() if result else None)

    _error(await client.get(_url(aid)), 409, "chat_not_available")
    _error(await _ask(client, aid, ON_TOPIC), 409, "chat_not_available")
    assert await _rows() == 0


async def test_an_outdated_result_is_409(player_client: PlayerClient) -> None:
    client = await player_client()
    _, aid = await _add(_user_id(client), result={**_fault(), "schema_version": "0.0-old"})

    _error(await client.get(_url(aid)), 409, "result_outdated")
    _error(await _ask(client, aid, ON_TOPIC), 409, "result_outdated")
    assert await _rows() == 0


@pytest.mark.parametrize("question", ["", "   \n\t ", "x" * 501])
async def test_an_invalid_question_is_422(player_client: PlayerClient, question: str) -> None:
    client = await player_client()
    _, aid = await _add(_user_id(client), result=_fault())

    response = await _ask(client, aid, question)

    _error(response, 422, "question_invalid")
    assert response.json()["error"]["message"] == "Ask a question of 1 to 500 characters."
    assert await _rows() == 0


async def test_csrf_and_signed_out(player_client: PlayerClient, client: AsyncClient) -> None:
    player = await player_client()
    _, aid = await _add(_user_id(player), result=_fault())

    _error(await _ask(player, aid, ON_TOPIC, headers=None), 403, "csrf_header_missing")
    _error(await client.get(_url(aid)), 401, "not_authenticated")
    _error(await _ask(client, aid, ON_TOPIC), 401, "not_authenticated")
    assert await _rows() == 0


# --- Fake models ---------------------------------------------------------------------------------


class Recording:
    """Mock answers, recording each call's history; `before` runs first (e.g. deletes the analysis)."""

    def __init__(self, before: Any = None, error: BaseException | None = None) -> None:
        self.mock = MockCoachLLM(get_rule_table())
        self.histories: list[list[ChatTurn]] = []
        self.analysis_ids: list[str | None] = []
        self.before = before
        self.error = error

    async def explain(self, facts: CoachFacts, *, analysis_id: str | None = None) -> Any:
        raise AssertionError("not used")

    async def answer(
        self, facts: CoachFacts, history: list[ChatTurn], question: str, *, analysis_id: str | None = None
    ) -> ChatOut:
        self.histories.append(list(history))
        self.analysis_ids.append(analysis_id)
        if self.before is not None:
            await self.before()
        if self.error is not None:
            raise self.error
        return await self.mock.answer(facts, history, question)


@pytest.fixture
def use_llm(api_app: FastAPI) -> Iterator[Any]:
    def install(fake: Recording) -> Recording:
        api_app.dependency_overrides[get_chat_llm] = lambda: fake
        return fake

    yield install
    api_app.dependency_overrides.pop(get_chat_llm, None)


async def test_model_down_is_503_and_stores_nothing(player_client: PlayerClient, use_llm: Any) -> None:
    client = await player_client()
    _, aid = await _add(_user_id(client), result=_fault())
    use_llm(Recording(error=CoachLLMError("unavailable")))

    response = await _ask(client, aid, ON_TOPIC)

    _error(response, 503, "llm_unavailable")
    assert response.json()["error"]["message"] == "The coach can't answer questions right now. Your result is complete."
    assert await _rows() == 0


async def test_the_second_ask_gets_the_first_exchange_as_history(player_client: PlayerClient, use_llm: Any) -> None:
    client = await player_client()
    _, aid = await _add(_user_id(client), result=_fault())
    fake = use_llm(Recording())

    first = (await _ask(client, aid, ON_TOPIC)).json()
    assert (await _ask(client, aid, PAIN)).status_code == 201

    assert fake.histories[0] == []
    assert fake.histories[1] == [
        ChatTurn(role="player", text=ON_TOPIC),
        ChatTurn(role="coach", text=first["answer"]["text"]),
    ]
    assert fake.analysis_ids == [str(aid), str(aid)]
    assert first["answer"]["source"] == "llm"  # a fake that is not the Mock


async def test_an_analysis_deleted_during_the_answer_is_404_with_no_rows(
    player_client: PlayerClient, use_llm: Any
) -> None:
    client = await player_client()
    _, aid = await _add(_user_id(client), result=_fault())

    async def delete_it() -> None:
        async with db.get_sessionmaker()() as session:
            await session.execute(delete(Analysis).where(Analysis.id == aid))
            await session.commit()

    use_llm(Recording(before=delete_it))

    _error(await _ask(client, aid, ON_TOPIC), 404, "not_found")
    assert await _rows() == 0


# --- Logs ----------------------------------------------------------------------------------------


async def test_logs_carry_ids_and_never_the_question_or_answer(
    player_client: PlayerClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    caplog.set_level(logging.DEBUG, logger="app")  # driver debug lines (SQL parameters) stay out
    client = await player_client()
    _, aid = await _add(_user_id(client), result=_fault())
    question = f"Why does my swing feel odd {uuid4().hex}?"

    response = await _ask(client, aid, question)
    assert response.status_code == 201
    answer_text = response.json()["answer"]["text"]

    messages = [r.getMessage() for r in caplog.records]
    assert not [m for m in messages if question in m or answer_text in m]
    answer_lines = [m for m in messages if m.startswith("event=chat_answer")]
    assert len(answer_lines) == 1
    for field in ("analysis_id=", "kind=", "refusal_class=", "source=", "attempts="):
        assert field in answer_lines[0]
    assert f"analysis_id={aid}" in answer_lines[0]
    assert f"event=chat_stored analysis_id={aid} messages=2" in messages


# --- The cut -------------------------------------------------------------------------------------


async def test_feature_chat_false_disables_only_the_chat(
    player_client: PlayerClient, monkeypatch: pytest.MonkeyPatch, use_llm: Any
) -> None:
    client = await player_client()
    _, aid = await _add(_user_id(client), result=_fault())
    fake = use_llm(Recording())
    monkeypatch.setenv("FEATURE_CHAT", "false")
    get_settings.cache_clear()

    for analysis_id in (aid, uuid4()):
        _error(await client.get(_url(analysis_id)), 404, "feature_disabled")
        _error(await _ask(client, analysis_id, ON_TOPIC), 404, "feature_disabled")
    assert fake.histories == [] and await _rows() == 0

    assert (await client.get("/api/config")).json()["chat_enabled"] is False
    assert (await client.get(f"/api/analyses/{aid}")).status_code == 200
    assert (await client.delete(f"/api/analyses/{aid}", headers=CSRF)).status_code == 204
    assert (await client.get(f"/api/analyses/{aid}")).status_code == 404


async def test_deleting_the_analysis_deletes_its_chat(player_client: PlayerClient) -> None:
    client = await player_client()
    _, aid = await _add(_user_id(client), result=_fault())
    assert (await _ask(client, aid, ON_TOPIC)).status_code == 201
    assert await _rows(aid) == 2

    assert (await client.delete(f"/api/analyses/{aid}", headers=CSRF)).status_code == 204

    assert await _rows(aid) == 0


# --- Suggested prompts (Story 6.6) ---------------------------------------------------------------


async def _prompts(client: AsyncClient, analysis_id: UUID) -> list[str]:
    response = await client.get(_url(analysis_id))
    assert response.status_code == 200, response.text
    prompts: list[str] = response.json()["suggested_prompts"]
    return prompts


async def test_suggested_prompts_follow_the_result_type(player_client: PlayerClient) -> None:
    client = await player_client()
    _, fault_id = await _add(_user_id(client), result=_fault())
    _, no_fault_id = await _add(_user_id(client), result=_no_fault())

    assert await _prompts(client, fault_id) == VERIFIED_PROMPTS
    assert await _prompts(client, no_fault_id) == NO_FAULT_PROMPTS
    rules = get_rule_table().coach.suggested_prompts
    assert (rules.verified_fault, rules.no_fault) == (VERIFIED_PROMPTS, NO_FAULT_PROMPTS)


async def test_an_asked_prompt_is_left_out_of_post_and_get(player_client: PlayerClient) -> None:
    client = await player_client()
    _, aid = await _add(_user_id(client), result=_fault())

    response = await _ask(client, aid, VERIFIED_PROMPTS[1])

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["answer"]["kind"] == "answer"
    assert body["suggested_prompts"] == [VERIFIED_PROMPTS[0], VERIFIED_PROMPTS[2]]
    assert await _prompts(client, aid) == [VERIFIED_PROMPTS[0], VERIFIED_PROMPTS[2]]


async def test_another_question_keeps_every_prompt(player_client: PlayerClient) -> None:
    client = await player_client()
    _, aid = await _add(_user_id(client), result=_fault())
    assert (await _ask(client, aid, ON_TOPIC)).json()["suggested_prompts"] == VERIFIED_PROMPTS
    assert await _prompts(client, aid) == VERIFIED_PROMPTS


async def test_asking_every_prompt_leaves_none(player_client: PlayerClient) -> None:
    client = await player_client()
    _, aid = await _add(_user_id(client), result=_fault())
    last: list[str] | None = None
    for prompt in VERIFIED_PROMPTS:
        last = (await _ask(client, aid, prompt)).json()["suggested_prompts"]
    assert last == []
    assert await _prompts(client, aid) == []

    _, no_fault_id = await _add(_user_id(client), result=_no_fault())
    assert (await _ask(client, no_fault_id, NO_FAULT_PROMPTS[0])).json()["suggested_prompts"] == []
    assert await _prompts(client, no_fault_id) == []


async def test_a_prompt_in_other_case_and_spacing_counts_as_asked(player_client: PlayerClient) -> None:
    client = await player_client()
    _, aid = await _add(_user_id(client), result=_no_fault())
    response = await _ask(client, aid, "  what did you   CHECK in my swing?\n")
    assert response.status_code == 201, response.text
    assert response.json()["suggested_prompts"] == []
    assert await _prompts(client, aid) == []

    _, fault_id = await _add(_user_id(client), result=_fault())
    body = (await _ask(client, fault_id, "can i do this drill in a NET?")).json()
    assert body["suggested_prompts"] == VERIFIED_PROMPTS[:2]
