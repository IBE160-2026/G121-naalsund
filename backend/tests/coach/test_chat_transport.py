"""The chat request on the wire (Story 6.3, NFR-9): the real `OpenRouterModel` over a recording transport.

`OpenRouterProvider` gets a fake key and an `httpx.AsyncClient` on `httpx.MockTransport`, which records
every request and answers with an OpenAI-style tool-call completion. Nothing leaves the process
(`conftest.py` blocks sockets). The recorded body must hold the facts and the question and nothing
personal, clip-, image- or path-like; each `answer` makes exactly one HTTP request.
"""

from __future__ import annotations

import json
import re
from typing import Any

import httpx
import pytest
from pydantic_ai.models.openrouter import OpenRouterModel
from pydantic_ai.providers.openrouter import OpenRouterProvider

from app.core.settings import Settings
from app.modules.coach.facts import ChatTurn, build_coach_facts
from app.modules.coach.grounding import ChatOut
from app.modules.coach.llm import CoachLLMError, OpenRouterCoachLLM, chat_instructions_for
from app.modules.coach.mock_chat import mock_answer
from tests.coach.fixtures import SM13, rules

FAKE_KEY = "sk-test-not-real"
MODEL = "test/model-not-real"
ANALYSIS_ID = "a1b2c3d4-0000-4000-8000-feedbeefcafe"
QUESTION = "Why does it feel like I'm staying down when I'm not?"
HISTORY = [ChatTurn(role="player", text="What did you check in my swing?"), ChatTurn(role="coach", text="Three things.")]
# The spec names `httpx.AsyncClient` + `MockTransport`; pydantic-ai 2.x warns it moves to httpx2 in v3.
pytestmark = pytest.mark.filterwarnings("ignore:.*httpx.AsyncClient.*:UserWarning")
BASE64_RUN = re.compile(r"[A-Za-z0-9+/]{120,}={0,2}")


class Recorder:
    """A `MockTransport` handler: keeps each request body and returns one tool-call completion."""

    def __init__(self, output: dict[str, Any]) -> None:
        self.output = output
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        body = json.loads(request.content)
        tool_name = body["tools"][0]["function"]["name"]
        return httpx.Response(
            200,
            json={
                "id": "gen-test",
                "object": "chat.completion",
                "created": 1_765_000_000,
                "model": MODEL,
                "provider": "test",
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "tool_calls",
                        "native_finish_reason": "tool_calls",
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call_1",
                                    "type": "function",
                                    "function": {"name": tool_name, "arguments": json.dumps(self.output)},
                                }
                            ],
                        },
                    }
                ],
                "usage": {"prompt_tokens": 1500, "completion_tokens": 60, "total_tokens": 1560, "cost": 0.00017},
            },
        )


def adapter_with(recorder: Recorder) -> OpenRouterCoachLLM:
    client = httpx.AsyncClient(transport=httpx.MockTransport(recorder))
    provider = OpenRouterProvider(api_key=FAKE_KEY, http_client=client)
    settings = Settings(_env_file=None, LLM_MODE="auto", OPENROUTER_API_KEY=FAKE_KEY, OPENROUTER_MODEL=MODEL)
    return OpenRouterCoachLLM(settings, rules(), model=OpenRouterModel(MODEL, provider=provider))


@pytest.mark.parametrize("name", list(SM13))
async def test_the_wire_request_holds_the_facts_and_question_and_nothing_personal(name: str) -> None:
    result = SM13[name]()
    facts = build_coach_facts(result, rules())
    recorder = Recorder(mock_answer(facts, QUESTION, rules()).model_dump())
    out = await adapter_with(recorder).answer(facts, HISTORY, QUESTION, analysis_id=ANALYSIS_ID)

    assert isinstance(out, ChatOut)
    assert len(recorder.requests) == 1
    [request] = recorder.requests
    raw = request.content.decode()
    body = json.loads(raw)

    messages = body["messages"]
    assert [m["role"] for m in messages] == ["system", "user"]
    assert messages[0]["content"] == chat_instructions_for(rules())
    user = messages[1]["content"]
    assert isinstance(user, str)  # a plain string: no image, file or binary part
    sent = json.loads(user)
    assert set(sent) == {"facts", "history", "question"}
    assert sent["question"] == QUESTION
    assert sent["facts"] == json.loads(facts.model_dump_json())
    assert sent["history"] == [t.model_dump() for t in HISTORY]

    # Nothing personal, clip-, image- or path-like anywhere in the body; the key only in the header.
    for banned in (
        "@",
        "email",
        "user_id",
        "analysis_id",
        ANALYSIS_ID,
        "clip_id",
        "original_filename",
        ".mp4",
        ".jpg",
        "/data",
        "image_url",
        '"image"',
        "base64",
        "data:",
        FAKE_KEY,
    ):
        assert banned not in raw, banned
    for frame in result.key_frames:
        assert str(frame.image) not in raw
    assert not BASE64_RUN.search(raw)
    assert request.headers["authorization"] == f"Bearer {FAKE_KEY}"


async def test_each_answer_is_exactly_one_http_request() -> None:
    facts = build_coach_facts(SM13["ee_high"](), rules())
    recorder = Recorder(mock_answer(facts, QUESTION, rules()).model_dump())
    adapter = adapter_with(recorder)
    for expected in (1, 2, 3):
        await adapter.answer(facts, [], QUESTION)
        assert len(recorder.requests) == expected


async def test_a_bad_tool_call_is_one_request_and_invalid_output() -> None:
    facts = build_coach_facts(SM13["ee_high"](), rules())
    recorder = Recorder({"kind": "answer", "refusal_class": "pain", "text": "x", "based_on": []})
    with pytest.raises(CoachLLMError) as info:
        await adapter_with(recorder).answer(facts, [], QUESTION)
    assert info.value.kind == "invalid_output"
    assert len(recorder.requests) == 1
