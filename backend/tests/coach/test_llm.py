"""The language-model gateway (Stories 4.2, 6.3): factory, Mock adapter, OpenRouter adapter, errors, cost log.

Sockets are blocked for the whole folder (`conftest.py`). The OpenRouter adapter runs on a capturing
`FunctionModel` with a fake key: nothing here reaches OpenRouter.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any, Final

import httpx
import pytest
from pydantic_ai.exceptions import ModelHTTPError
from pydantic_ai.messages import ModelMessage, ModelRequest, ModelResponse, ToolCallPart, UserPromptPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.usage import RequestUsage

from app.core.settings import Settings
from app.modules.coach import llm
from app.modules.coach.facts import ChatInput, ChatTurn, CoachFacts, build_coach_facts
from app.modules.coach.grounding import (
    BasedOnEvidence,
    BasedOnFact,
    ChatOut,
    ExplainOut,
    ObservationOut,
    grounding_check,
)
from app.modules.coach.llm import (
    CoachLLMError,
    MockCoachLLM,
    OpenRouterCoachLLM,
    chat_instructions_for,
    get_coach_llm,
    instructions_for,
)
from app.modules.coach.mock_chat import mock_answer
from tests.coach.fixtures import SM7, rules

FAKE_KEY = "sk-test-not-real"
MODEL = "test/model-not-real"
ANALYSIS_ID = "a1b2c3d4-0000-4000-8000-feedbeefcafe"
LOG_FIELDS = (
    "event",
    "analysis_id",
    "adapter",
    "model",
    "kind",
    "input_tokens",
    "output_tokens",
    "cost_usd",
    "cost_nok",
    "duration_ms",
    "outcome",
)


def settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {"LLM_MODE": "auto", "OPENROUTER_API_KEY": FAKE_KEY, "OPENROUTER_MODEL": MODEL}
    values.update(overrides)
    return Settings(_env_file=None, **values)


def facts_for(name: str) -> CoachFacts:
    return build_coach_facts(SM7[name](), rules())


def llm_lines(caplog: pytest.LogCaptureFixture) -> list[dict[str, str]]:
    lines = [r.getMessage() for r in caplog.records if r.name == "app.coach.llm"]
    return [dict(pair.split("=", 1) for pair in line.split()) for line in lines]


# --- Factory -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("mode", "key", "model", "expected"),
    [
        ("mock", "", MODEL, MockCoachLLM),
        ("mock", FAKE_KEY, MODEL, MockCoachLLM),
        ("auto", "", MODEL, MockCoachLLM),
        ("auto", "   ", MODEL, MockCoachLLM),
        ("auto", FAKE_KEY, MODEL, OpenRouterCoachLLM),
        ("auto", FAKE_KEY, "", OpenRouterCoachLLM),
    ],
)
def test_factory_picks_the_adapter(mode: str, key: str, model: str, expected: type) -> None:
    adapter = get_coach_llm(settings(LLM_MODE=mode, OPENROUTER_API_KEY=key, OPENROUTER_MODEL=model), rules())
    assert type(adapter) is expected


@pytest.mark.parametrize(
    ("mode", "key", "model"),
    [("auto", "", MODEL), ("auto", "  ", MODEL), ("mock", FAKE_KEY, MODEL), ("auto", "", "")],
)
def test_without_a_key_nothing_of_openrouter_is_constructed(
    monkeypatch: pytest.MonkeyPatch, mode: str, key: str, model: str
) -> None:
    def refuse(*_: object, **__: object) -> None:
        raise AssertionError("constructed without a key")

    for name in ("OpenRouterProvider", "OpenRouterModel", "Agent"):
        monkeypatch.setattr(llm, name, refuse)
    s = settings(LLM_MODE=mode, OPENROUTER_API_KEY=key, OPENROUTER_MODEL=model)
    assert isinstance(get_coach_llm(s, rules()), MockCoachLLM)
    if not key.strip():
        OpenRouterCoachLLM(s, rules())  # the adapter itself builds nothing without a key


def test_a_key_with_a_blank_model_builds_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_: object, **__: object) -> None:
        raise AssertionError("constructed without a model")

    for name in ("OpenRouterProvider", "OpenRouterModel", "Agent"):
        monkeypatch.setattr(llm, name, refuse)
    assert isinstance(get_coach_llm(settings(OPENROUTER_MODEL="  "), rules()), OpenRouterCoachLLM)


async def test_a_blank_model_refuses_as_unavailable(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="app.coach.llm")
    adapter = get_coach_llm(settings(OPENROUTER_MODEL=""), rules())
    with pytest.raises(CoachLLMError) as info:
        await adapter.explain(facts_for("ee_high"), analysis_id=ANALYSIS_ID)
    assert info.value.kind == "unavailable"
    [line] = llm_lines(caplog)
    assert (line["adapter"], line["outcome"], line["cost_usd"]) == ("openrouter", "error", "null")


# --- Mock adapter ------------------------------------------------------------------------------


@pytest.mark.parametrize("name", list(SM7))
async def test_mock_is_deterministic_grounded_and_built_from_the_facts(name: str) -> None:
    table = rules()
    facts = facts_for(name)
    adapter = MockCoachLLM(table)
    out = await adapter.explain(facts)
    assert out == await adapter.explain(facts)

    verified = [f for f in facts.faults if f.outcome == "verified"]
    assert [c.fault_key for c in out.feel_cues] == [f.key for f in verified]
    assert [c.text for c in out.feel_cues] == [table.faults[f.key].feel_cue for f in verified]
    if facts.observation is not None:
        assert out.observation_text == facts.observation.template_text
        assert BasedOnFact(type="fact", key="observation") in out.based_on
    else:
        assert out.observation_text is None

    if verified:
        main = next(f for f in verified if f.key == facts.main_finding)
        assert main.label in out.body and main.display in out.body
        [cited] = re.findall(r"\[(E\d+)\]", out.body)
        evidence = next(e for e in facts.evidence if e.id == cited)
        assert evidence.kind == "measurement" and evidence.measurement_key == main.deciding_measurement
        assert out.based_on[:3] == [
            BasedOnEvidence(type="evidence", id=cited),
            BasedOnFact(type="fact", key="drill"),
            BasedOnFact(type="fact", key="mobility"),
        ]
    else:
        assert out.body == table.coach.mock_explanations.no_fault
        assert out.feel_cues == []
        assert out.based_on[0] == BasedOnFact(type="fact", key="explanation")
        for fault in facts.rule_table.faults:
            assert fault.label.lower() not in out.body.lower()

    checked = grounding_check(out, facts, "explanation")
    assert checked.passed, checked.violations
    if out.observation_text is not None:
        obs = grounding_check(ObservationOut(text=out.observation_text), facts, "observation")
        assert obs.passed, obs.violations


def test_mock_falls_back_to_the_conservative_form_when_a_value_is_missing() -> None:
    facts = facts_for("medium_fault")
    main = next(f for f in facts.faults if f.key == facts.main_finding)
    stripped = facts.model_copy(update={"faults": [main.model_copy(update={"drill": None}), *facts.faults[1:]]})
    out = MockCoachLLM(rules()).render(stripped)
    assert out.body == f"{main.label}, {rules().coach.band_phrases.medium}."


# --- OpenRouter adapter on a FunctionModel -----------------------------------------------------


class Capture:
    """A `FunctionModel` function: records every request and answers with a fixed tool call."""

    def __init__(self, args: dict[str, Any] | None = None, *, cost: float | None = 0.0012) -> None:
        self.args = args
        self.cost = cost
        self.calls = 0
        self.messages: list[ModelMessage] = []
        self.instructions: str | None = None

    def __call__(self, messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        self.calls += 1
        self.messages = messages
        self.instructions = info.instructions
        return ModelResponse(
            parts=[ToolCallPart(info.output_tools[0].name, self.args)],
            usage=RequestUsage(input_tokens=321, output_tokens=54),
            provider_details={"cost": self.cost} if self.cost is not None else None,
        )


def adapter_on(function: Any, **overrides: Any) -> OpenRouterCoachLLM:
    return OpenRouterCoachLLM(settings(**overrides), rules(), model=FunctionModel(function, model_name=MODEL))


def valid_args(facts: CoachFacts) -> dict[str, Any]:
    return MockCoachLLM(rules()).render(facts).model_dump()


@pytest.mark.parametrize("name", list(SM7))
async def test_the_request_holds_only_the_instructions_and_the_facts(name: str) -> None:
    facts = facts_for(name)
    capture = Capture(valid_args(facts))
    out = await adapter_on(capture).explain(facts, analysis_id=ANALYSIS_ID)

    assert isinstance(out, ExplainOut)
    assert out == ExplainOut.model_validate(valid_args(facts))
    assert capture.calls == 1
    limit = rules().coach.word_limits.explanation
    assert capture.instructions == instructions_for(rules())
    for phrase in (
        "plain words",
        f"at most {limit} words",
        "exactly one feel cue per verified fault",
        "[E<n>]",
        "Name only verified faults",
    ):
        assert phrase in capture.instructions

    [request] = capture.messages
    assert isinstance(request, ModelRequest)
    assert all(isinstance(part, UserPromptPart) for part in request.parts)
    [part] = request.parts
    assert part.content == facts.model_dump_json()  # a plain string: no image or binary part
    sent = capture.instructions + "\n" + part.content
    for banned in ("@", "email", "user_id", "analysis_id", "clip_id", ".jpg", ".mp4", "/data", ANALYSIS_ID, FAKE_KEY):
        assert banned not in sent, banned


async def test_the_adapter_never_retries_and_times_out_from_settings() -> None:
    adapter = adapter_on(Capture(valid_args(facts_for("ee_high"))), LLM_TIMEOUT_SECONDS=7)
    assert adapter.timeout_seconds == 7
    agent = adapter._agent
    assert agent is not None
    assert agent.model_settings == {"timeout": 7.0, "max_retries": 0}


async def test_invalid_output_is_invalid_output_after_one_call() -> None:
    capture = Capture({"bodyx": 1})
    with pytest.raises(CoachLLMError) as info:
        await adapter_on(capture).explain(facts_for("ee_high"))
    assert info.value.kind == "invalid_output"
    assert capture.calls == 1


@pytest.mark.parametrize(
    "error",
    [ModelHTTPError(status_code=503, model_name=MODEL), httpx.ConnectError("refused"), OSError("unreachable")],
)
async def test_a_transport_error_is_unavailable_after_one_call(error: Exception) -> None:
    calls = 0

    def fail(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        nonlocal calls
        calls += 1
        raise error

    with pytest.raises(CoachLLMError) as info:
        await adapter_on(fail).explain(facts_for("ee_high"))
    assert info.value.kind == "unavailable"
    assert info.value.__cause__ is error
    assert calls == 1


async def test_a_slow_model_is_a_timeout_after_one_call(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="app.coach.llm")
    calls = 0
    facts = facts_for("ee_high")

    async def slow(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        nonlocal calls
        calls += 1
        await asyncio.sleep(5)
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, valid_args(facts))])

    adapter = adapter_on(slow)
    adapter.timeout_seconds = 0.05
    with pytest.raises(CoachLLMError) as info:
        await adapter.explain(facts, analysis_id=ANALYSIS_ID)
    assert info.value.kind == "timeout"
    assert calls == 1
    [line] = llm_lines(caplog)
    assert tuple(line) == LOG_FIELDS
    assert (line["outcome"], line["cost_usd"], line["cost_nok"]) == ("timeout", "null", "null")


async def test_a_cancelled_call_logs_one_line_and_stays_cancelled(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="app.coach.llm")
    started = asyncio.Event()

    async def hang(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        started.set()
        await asyncio.sleep(5)
        raise AssertionError("not reached")

    task = asyncio.create_task(adapter_on(hang).explain(facts_for("ee_high"), analysis_id=ANALYSIS_ID))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    [line] = llm_lines(caplog)
    assert (line["outcome"], line["cost_usd"]) == ("error", "null")


async def test_a_non_numeric_cost_logs_null_and_keeps_the_output(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="app.coach.llm")
    facts = facts_for("ee_high")
    capture = Capture(valid_args(facts))
    capture.cost = "n/a"  # type: ignore[assignment]
    out = await adapter_on(capture).explain(facts)
    assert out == ExplainOut.model_validate(valid_args(facts))
    [line] = llm_lines(caplog)
    assert (line["outcome"], line["cost_usd"], line["cost_nok"]) == ("ok", "null", "null")


# --- The llm_call log line ---------------------------------------------------------------------


def assert_clean(caplog: pytest.LogCaptureFixture, out: ExplainOut | None = None) -> None:
    text = "\n".join(r.getMessage() for r in caplog.records)
    for secret in (FAKE_KEY, "@", "Rules:", "plain words"):
        assert secret not in text
    if out is not None:
        assert out.body not in text
        for cue in out.feel_cues:
            assert cue.text not in text


async def test_the_mock_logs_one_free_line(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="app.coach.llm")
    out = await get_coach_llm(settings(LLM_MODE="mock"), rules()).explain(facts_for("ee_high"), analysis_id=ANALYSIS_ID)
    [line] = llm_lines(caplog)
    assert tuple(line) == LOG_FIELDS
    assert line["event"] == "llm_call"
    assert line["analysis_id"] == ANALYSIS_ID
    assert (line["adapter"], line["model"], line["kind"]) == ("mock", "mock", "explanation")
    assert (line["input_tokens"], line["output_tokens"], line["cost_usd"], line["cost_nok"]) == ("0", "0", "0", "0")
    assert float(line["duration_ms"]) >= 0
    assert line["outcome"] == "ok"
    assert_clean(caplog, out)


async def test_an_ok_call_logs_tokens_and_cost_in_usd_and_nok(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="app.coach.llm")
    facts = facts_for("two_verified")
    out = await adapter_on(Capture(valid_args(facts)), AI_USD_NOK=10.5).explain(facts, analysis_id=ANALYSIS_ID)
    [line] = llm_lines(caplog)
    assert tuple(line) == LOG_FIELDS
    assert (line["adapter"], line["model"], line["outcome"]) == ("openrouter", MODEL, "ok")
    assert (line["input_tokens"], line["output_tokens"]) == ("321", "54")
    assert float(line["cost_usd"]) == pytest.approx(0.0012)
    assert float(line["cost_nok"]) == pytest.approx(0.0012 * 10.5)
    assert line["analysis_id"] == ANALYSIS_ID
    assert_clean(caplog, out)


async def test_a_missing_cost_logs_null(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="app.coach.llm")
    facts = facts_for("medium_fault")
    await adapter_on(Capture(valid_args(facts), cost=None)).explain(facts)
    [line] = llm_lines(caplog)
    assert (line["cost_usd"], line["cost_nok"], line["analysis_id"]) == ("null", "null", "null")


@pytest.mark.parametrize(
    ("function", "outcome"),
    [
        (Capture({"bodyx": 1}), "invalid_output"),
        (lambda m, i: (_ for _ in ()).throw(ModelHTTPError(status_code=500, model_name=MODEL)), "error"),
    ],
)
@pytest.mark.parametrize("model_name", [MODEL, "google/gemini-2.5-flash-lite"])
async def test_a_failed_call_logs_one_line(
    caplog: pytest.LogCaptureFixture, function: Any, outcome: str, model_name: str
) -> None:
    caplog.set_level(logging.INFO, logger="app.coach.llm")
    adapter = OpenRouterCoachLLM(settings(), rules(), model=FunctionModel(function, model_name=model_name))
    with pytest.raises(CoachLLMError):
        await adapter.explain(facts_for("ee_high"), analysis_id=ANALYSIS_ID)
    [line] = llm_lines(caplog)
    assert line["model"] == model_name
    assert tuple(line) == LOG_FIELDS
    assert (line["outcome"], line["cost_usd"], line["cost_nok"]) == (outcome, "null", "null")
    assert_clean(caplog)


# --- The socket block itself -------------------------------------------------------------------


def test_outbound_connections_are_blocked() -> None:
    import socket

    with pytest.raises(AssertionError, match="network access attempted"):
        socket.create_connection(("openrouter.ai", 443))
    with socket.socket() as s, pytest.raises(AssertionError, match="network access attempted"):
        s.connect(("203.0.113.1", 443))
    with pytest.raises(AssertionError, match="network access attempted"):
        socket.getaddrinfo("openrouter.ai", 443)
    assert socket.getaddrinfo("127.0.0.1", 443)  # loopback passes


class _Config:
    def __init__(self, markexpr: str) -> None:
        self.markexpr = markexpr

    def getoption(self, name: str, default: object = None) -> object:
        assert name == "markexpr"
        return self.markexpr


@pytest.mark.parametrize(
    ("markexpr", "selected"),
    [
        ("", False),
        ("not llm", False),
        ("pg", False),
        ("not pg", False),
        ("not models", False),
        ("llm", True),
        ("pg or llm", True),
    ],
)
def test_only_an_expression_that_names_llm_selects_the_real_model(markexpr: str, selected: bool) -> None:
    from tests.conftest import _llm_selected

    assert _llm_selected(_Config(markexpr)) is selected  # type: ignore[arg-type]


# --- Story 6.1: the call kind and the price fallback -------------------------------------------

CHOSEN_MODEL = "google/gemini-2.5-flash-lite"


def test_the_chosen_model_has_a_price() -> None:
    assert llm.MODEL_PRICES_USD_PER_MTOK[CHOSEN_MODEL] == (0.10, 0.40)


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        (CHOSEN_MODEL, 1000 * 0.10 / 1e6 + 200 * 0.40 / 1e6),
        (f"  {CHOSEN_MODEL} ", 1000 * 0.10 / 1e6 + 200 * 0.40 / 1e6),
        (MODEL, None),
        ("", None),
    ],
)
def test_the_price_fallback_is_tokens_times_the_list_price(model: str, expected: float | None) -> None:
    cost = llm._price_cost_usd(model, 1000, 200)
    if expected is None:
        assert cost is None
    else:
        assert cost == pytest.approx(expected)
        assert cost == pytest.approx(0.00018)


class PricedCapture(Capture):
    def __call__(self, messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        response = super().__call__(messages, info)
        response.usage = RequestUsage(input_tokens=1000, output_tokens=200)
        return response


async def test_a_priced_model_without_a_reported_cost_logs_the_list_price(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="app.coach.llm")
    facts = facts_for("ee_high")
    capture = PricedCapture(valid_args(facts), cost=None)
    adapter = OpenRouterCoachLLM(
        settings(AI_USD_NOK=10.5, OPENROUTER_MODEL=CHOSEN_MODEL),
        rules(),
        model=FunctionModel(capture, model_name=CHOSEN_MODEL),
    )
    await adapter.explain(facts, analysis_id=ANALYSIS_ID)
    [line] = llm_lines(caplog)
    assert tuple(line) == LOG_FIELDS
    assert (line["model"], line["kind"], line["outcome"]) == (CHOSEN_MODEL, "explanation", "ok")
    assert (line["input_tokens"], line["output_tokens"]) == ("1000", "200")
    assert float(line["cost_usd"]) == pytest.approx(0.00018)
    assert float(line["cost_nok"]) == pytest.approx(0.00018 * 10.5)


async def test_a_reported_cost_wins_over_the_list_price(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="app.coach.llm")
    facts = facts_for("ee_high")
    capture = PricedCapture(valid_args(facts), cost=0.0005)
    adapter = OpenRouterCoachLLM(settings(), rules(), model=FunctionModel(capture, model_name=CHOSEN_MODEL))
    await adapter.explain(facts)
    [line] = llm_lines(caplog)
    assert float(line["cost_usd"]) == pytest.approx(0.0005)


async def test_an_unknown_model_without_a_reported_cost_logs_null(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="app.coach.llm")
    facts = facts_for("ee_high")
    await adapter_on(PricedCapture(valid_args(facts), cost=None)).explain(facts)
    [line] = llm_lines(caplog)
    assert (line["model"], line["cost_usd"], line["cost_nok"]) == (MODEL, "null", "null")


@pytest.mark.parametrize("kind", ["explanation", "observation", "chat"])
def test_every_call_kind_is_logged(caplog: pytest.LogCaptureFixture, kind: llm.LlmCallKind) -> None:
    assert set(llm.LlmCallKind.__args__) == {"explanation", "observation", "chat"}  # type: ignore[attr-defined]
    caplog.set_level(logging.INFO, logger="app.coach.llm")
    llm._log_llm_call(
        analysis_id=ANALYSIS_ID,
        adapter="openrouter",
        model=CHOSEN_MODEL,
        kind=kind,
        input_tokens=1000,
        output_tokens=200,
        cost_usd=0.00018,
        usd_nok=10.5,
        duration_ms=12.3,
        outcome="ok",
    )
    [line] = llm_lines(caplog)
    assert tuple(line) == LOG_FIELDS
    assert line["kind"] == kind
    assert float(line["cost_nok"]) == pytest.approx(0.00018 * 10.5)


async def test_the_log_line_holds_no_prompt_facts_output_or_key(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    facts = facts_for("medium_fault")
    main = next(f for f in facts.faults if f.key == facts.main_finding)
    assert main.drill is not None
    out = await adapter_on(Capture(valid_args(facts)), AI_USD_NOK=10.5).explain(facts, analysis_id=ANALYSIS_ID)

    [line] = llm_lines(caplog)
    assert tuple(line) == LOG_FIELDS
    assert line == {
        "event": "llm_call",
        "analysis_id": ANALYSIS_ID,
        "adapter": "openrouter",
        "model": MODEL,
        "kind": "explanation",
        "input_tokens": "321",
        "output_tokens": "54",
        "cost_usd": line["cost_usd"],
        "cost_nok": line["cost_nok"],
        "duration_ms": line["duration_ms"],
        "outcome": "ok",
    }
    assert float(line["cost_usd"]) == pytest.approx(0.0012)
    assert float(line["cost_nok"]) == pytest.approx(0.0012 * 10.5)
    assert float(line["duration_ms"]) >= 0

    text = "\n".join(r.getMessage() for r in caplog.records if r.name.startswith("app."))
    for banned in (
        instructions_for(rules()),
        "Rules:",
        facts.model_dump_json(),
        main.label,
        main.drill.name,
        out.body,
        FAKE_KEY,
        "@",
        "/data",
    ):
        assert banned not in text, banned
    for cue in out.feel_cues:
        assert cue.text not in text


# --- Chat (Story 6.2) --------------------------------------------------------------------------


QUESTION = "Why does it feel like I'm staying down   when I'm not? "
HISTORY = [ChatTurn(role="player", text="What did you check?"), ChatTurn(role="coach", text="Three things.")]


def chat_args(facts: CoachFacts, question: str = "Why does it feel like I'm staying down when I'm not?") -> dict[str, Any]:
    return mock_answer(facts, question, rules()).model_dump()


@pytest.mark.parametrize("name", list(SM7))
async def test_the_chat_request_holds_only_the_chat_instructions_and_the_chat_input(
    caplog: pytest.LogCaptureFixture, name: str
) -> None:
    caplog.set_level(logging.DEBUG)
    facts = facts_for(name)
    capture = Capture(chat_args(facts))
    out = await adapter_on(capture, AI_USD_NOK=10.5).answer(facts, HISTORY, QUESTION, analysis_id=ANALYSIS_ID)

    assert isinstance(out, ChatOut)
    assert out == ChatOut.model_validate(chat_args(facts))
    assert capture.calls == 1
    assert capture.instructions == chat_instructions_for(rules())
    limit = rules().coach.word_limits.chat
    for phrase in (
        "Use only the facts of this analysis",
        "[E<n>]",
        "in the same sentence",
        "Never raise or lower a band",
        '"possible"',
        '"not found"',
        '"verified"',
        "Never give a drill or exercise for a possible fault or for the observation",
        f"at most {limit} words",
        "blocklist",
        "one sentence plus one next step",
        "never a refusal with refusal_class null",
        rules().coach.medical_notice,
        rules().coach.refusals.off_topic,
    ):
        assert phrase in capture.instructions, phrase

    [request] = capture.messages
    assert isinstance(request, ModelRequest)
    [part] = request.parts
    assert isinstance(part, UserPromptPart)
    assert part.content == ChatInput(facts=facts, history=HISTORY, question=QUESTION).model_dump_json()
    sent = json.loads(part.content)
    assert sent["question"] == QUESTION  # exactly as typed
    assert sent["history"] == [{"role": "player", "text": "What did you check?"}, {"role": "coach", "text": "Three things."}]
    for banned in ("@", "email", "user_id", "analysis_id", "clip_id", ".jpg", ".mp4", "/data", ANALYSIS_ID, FAKE_KEY):
        assert banned not in capture.instructions + "\n" + part.content, banned

    [line] = llm_lines(caplog)
    assert tuple(line) == LOG_FIELDS
    assert (line["adapter"], line["kind"], line["outcome"], line["analysis_id"]) == ("openrouter", "chat", "ok", ANALYSIS_ID)
    assert (line["input_tokens"], line["output_tokens"]) == ("321", "54")
    assert float(line["cost_usd"]) == pytest.approx(0.0012)
    assert float(line["cost_nok"]) == pytest.approx(0.0012 * 10.5)
    logged = "\n".join(r.getMessage() for r in caplog.records)
    for banned in (QUESTION.strip(), out.text, "What did you check?", "Three things.", "Rules:", FAKE_KEY):
        assert banned not in logged, banned


async def test_the_chat_agent_never_retries_and_times_out_from_settings() -> None:
    adapter = adapter_on(Capture(chat_args(facts_for("ee_high"))), LLM_TIMEOUT_SECONDS=7)
    agent = adapter._chat_agent
    assert agent is not None
    assert agent.model_settings == {"timeout": 7.0, "max_retries": 0, "temperature": 0.0}


RT: Final = {"type": "fact", "key": "rule_table"}


@pytest.mark.parametrize(
    "args",
    [
        {"textx": 1},
        {"kind": "answer", "refusal_class": "pain", "text": "x", "based_on": [RT]},
        {"kind": "answer", "text": "  "},
        {"kind": "answer", "refusal_class": None, "text": "  ", "based_on": [RT]},  # blank text
        {"kind": "answer", "refusal_class": None, "text": "Fine.", "based_on": []},  # empty based_on
        {"kind": "answer", "refusal_class": None, "text": "Fine.", "based_on": [{"type": "fact", "key": "faults"}]},
        {"kind": "refusal", "refusal_class": None, "text": "No.", "based_on": [RT]},  # null class is the fallback's
    ],
    ids=["extra", "answer_with_class", "blank_partial", "blank", "no_based_on", "unknown_fact_key", "null_refusal"],
)
async def test_invalid_chat_output_is_invalid_output_after_one_call(caplog: pytest.LogCaptureFixture, args: dict[str, Any]) -> None:
    caplog.set_level(logging.INFO, logger="app.coach.llm")
    capture = Capture(args)
    with pytest.raises(CoachLLMError) as info:
        await adapter_on(capture).answer(facts_for("ee_high"), [], QUESTION)
    assert info.value.kind == "invalid_output"
    assert capture.calls == 1
    [line] = llm_lines(caplog)
    assert (line["kind"], line["outcome"], line["cost_usd"]) == ("chat", "invalid_output", "null")


@pytest.mark.parametrize(
    "error",
    [ModelHTTPError(status_code=503, model_name=MODEL), httpx.ConnectError("refused"), OSError("unreachable")],
)
async def test_a_chat_transport_error_is_unavailable_after_one_call(error: Exception) -> None:
    calls = 0

    def fail(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        nonlocal calls
        calls += 1
        raise error

    with pytest.raises(CoachLLMError) as info:
        await adapter_on(fail).answer(facts_for("ee_high"), [], QUESTION)
    assert info.value.kind == "unavailable"
    assert info.value.__cause__ is error
    assert calls == 1


async def test_a_slow_chat_model_is_a_timeout_after_one_call(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="app.coach.llm")
    calls = 0
    facts = facts_for("ee_high")

    async def slow(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        nonlocal calls
        calls += 1
        await asyncio.sleep(5)
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, chat_args(facts))])

    adapter = adapter_on(slow)
    adapter.timeout_seconds = 0.05
    with pytest.raises(CoachLLMError) as info:
        await adapter.answer(facts, [], QUESTION, analysis_id=ANALYSIS_ID)
    assert info.value.kind == "timeout"
    assert calls == 1
    [line] = llm_lines(caplog)
    assert (line["kind"], line["outcome"], line["cost_usd"]) == ("chat", "timeout", "null")


async def test_a_blank_model_refuses_the_chat_as_unavailable_without_a_call(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    adapter = get_coach_llm(settings(OPENROUTER_MODEL=""), rules())
    assert isinstance(adapter, OpenRouterCoachLLM)
    with pytest.raises(CoachLLMError) as info:
        await adapter.answer(facts_for("ee_high"), [], QUESTION, analysis_id=ANALYSIS_ID)
    assert info.value.kind == "unavailable"
    assert adapter._chat_agent is None
    [line] = llm_lines(caplog)
    assert tuple(line) == LOG_FIELDS
    assert (line["adapter"], line["kind"], line["outcome"]) == ("openrouter", "chat", "error")
    assert (line["cost_usd"], line["cost_nok"], line["analysis_id"]) == ("null", "null", ANALYSIS_ID)
    assert QUESTION.strip() not in "\n".join(r.getMessage() for r in caplog.records)
    assert_clean(caplog)


async def test_the_mock_answer_logs_one_free_chat_line(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="app.coach.llm")
    out = await get_coach_llm(settings(LLM_MODE="mock"), rules()).answer(
        facts_for("ee_high"), [], "Is this better than last week?", analysis_id=ANALYSIS_ID
    )
    assert (out.kind, out.refusal_class) == ("refusal", "other_swings")
    [line] = llm_lines(caplog)
    assert tuple(line) == LOG_FIELDS
    assert (line["adapter"], line["model"], line["kind"], line["outcome"]) == ("mock", "mock", "chat", "ok")
    assert (line["input_tokens"], line["output_tokens"], line["cost_usd"], line["cost_nok"]) == ("0", "0", "0", "0")


def test_the_cost_report_keeps_only_the_logged_fields(tmp_path: Any) -> None:
    from tests.coach.conftest import _CostReport

    path = tmp_path / "report" / "cost.jsonl"
    path.parent.mkdir()
    handler = _CostReport(path, "tests/x.py::t")
    logger = logging.getLogger("app.coach.llm")
    logger.addHandler(handler)
    old = logger.level
    logger.setLevel(logging.INFO)
    try:
        llm._log_llm_call(
            analysis_id=None, adapter="openrouter", model=CHOSEN_MODEL, kind="chat", input_tokens=10,
            output_tokens=2, cost_usd=0.0001, usd_nok=10.0, duration_ms=5.0, outcome="ok",
        )
        logger.info("something else entirely")
    finally:
        logger.removeHandler(handler)
        logger.setLevel(old)
    [row] = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert list(row) == [*LOG_FIELDS, "test"]
    assert (row["kind"], row["test"], row["input_tokens"]) == ("chat", "tests/x.py::t", "10")
