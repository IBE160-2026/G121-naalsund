"""The chat answer policy (Story 6.3): `chat.service.ask` on a scripted fake adapter and on the Mock.

Every row of the spec's I/O matrix: pass first time, fail then pass, fail twice (the fixed fallback),
invalid output, pain (medical notice), transport error / timeout (`LlmUnavailable`) and the Mock
over SM-13. Offline: the fake makes no call at all, the Mock none either.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import pytest

from app.core.settings import Settings
from app.modules.coach.chat.service import ChatReply, LlmUnavailable, ask
from app.modules.coach.facts import ChatTurn, CoachFacts, build_coach_facts
from app.modules.coach.grounding import BasedOnEvidence, BasedOnFact, ChatOut, grounding_check
from app.modules.coach.llm import CoachLLMError, MockCoachLLM, get_coach_llm
from app.modules.coach.mock_chat import mock_answer
from tests.coach.fixtures import SM13, rules
from tests.coach.test_chat_sm13 import HISTORY, SM13_QUESTIONS

ANALYSIS_ID = "a1b2c3d4-0000-4000-8000-feedbeefcafe"
QUESTION = "Why does it feel like I'm staying down when I'm not?"
RULE_TABLE = BasedOnFact(type="fact", key="rule_table")
CHAT_FIELDS = ("event", "analysis_id", "kind", "refusal_class", "source", "attempts", "outcome")


def facts_for(name: str = "ee_high") -> CoachFacts:
    return build_coach_facts(SM13[name](), rules())


def passing(facts: CoachFacts) -> ChatOut:
    out = mock_answer(facts, QUESTION, rules())
    assert out.kind == "answer" and grounding_check(out, facts, "chat").passed
    return out


# Fails the check: an unknown, uncited number.
FAILING = ChatOut(kind="answer", text="You moved 999 centimetres too far.", based_on=[RULE_TABLE])
# A refusal with no class: only the fixed fallback may carry it.
NULL_REFUSAL = ChatOut(kind="refusal", refusal_class=None, text="I can only talk about this swing.", based_on=[RULE_TABLE])
PAIN = ChatOut(kind="refusal", refusal_class="pain", text="Rest it and see someone about it.", based_on=[RULE_TABLE])


class Fake:
    """A scripted `CoachLLM`: each `answer` takes the next queued output, or raises it if an exception."""

    def __init__(self, *script: object, adapter: str = "openrouter", hang: bool = False) -> None:
        self.adapter = adapter
        self.script = list(script)
        self.hang = hang
        self.calls: list[tuple[Any, ...]] = []

    async def explain(self, facts: CoachFacts, *, analysis_id: str | None = None) -> Any:
        raise AssertionError("not used")

    async def answer(
        self, facts: CoachFacts, history: list[ChatTurn], question: str, *, analysis_id: str | None = None
    ) -> ChatOut:
        self.calls.append((facts, list(history), question, analysis_id))
        if self.hang:
            await asyncio.sleep(5)
        item = self.script.pop(0)
        if isinstance(item, BaseException):
            raise item
        assert isinstance(item, ChatOut)
        return item


async def run(fake: Fake, facts: CoachFacts | None = None, *, timeout: float = 5.0) -> ChatReply:
    return await ask(
        fake,  # type: ignore[arg-type]
        rules(),
        facts or facts_for(),
        HISTORY,
        QUESTION,
        analysis_id=ANALYSIS_ID,
        timeout_seconds=timeout,
    )


def chat_lines(caplog: pytest.LogCaptureFixture) -> list[dict[str, str]]:
    lines = [r.getMessage() for r in caplog.records if r.name == "app.coach.chat"]
    return [dict(pair.split("=", 1) for pair in line.split()) for line in lines]


def assert_no_text(caplog: pytest.LogCaptureFixture, *texts: str) -> None:
    logged = "\n".join(r.getMessage() for r in caplog.records)
    for text in (QUESTION, *(t.text for t in HISTORY), *texts):
        assert text not in logged, text


# --- The I/O matrix ----------------------------------------------------------------------------


@pytest.mark.parametrize(("adapter", "source"), [("openrouter", "llm"), ("mock", "mock")])
async def test_pass_first_time(caplog: pytest.LogCaptureFixture, adapter: str, source: str) -> None:
    caplog.set_level(logging.DEBUG)
    facts = facts_for()
    out = passing(facts)
    fake = Fake(out, adapter=adapter)
    reply = await run(fake, facts)
    assert reply == ChatReply(
        kind="answer", refusal_class=None, text=out.text, based_on=out.based_on, source=source, attempts=1
    )
    assert len(fake.calls) == 1
    [line] = chat_lines(caplog)
    assert tuple(line) == CHAT_FIELDS
    assert line == {
        "event": "chat_answer",
        "analysis_id": ANALYSIS_ID,
        "kind": "answer",
        "refusal_class": "null",
        "source": source,
        "attempts": "1",
        "outcome": "ok",
    }
    assert_no_text(caplog, out.text)


@pytest.mark.parametrize(("adapter", "source"), [("openrouter", "llm"), ("mock", "mock")])
@pytest.mark.parametrize("first", [FAILING, NULL_REFUSAL, CoachLLMError("invalid_output")], ids=["check", "null", "invalid"])
async def test_fail_then_pass(caplog: pytest.LogCaptureFixture, adapter: str, source: str, first: object) -> None:
    caplog.set_level(logging.DEBUG)
    facts = facts_for()
    out = passing(facts)
    fake = Fake(first, out, adapter=adapter)
    reply = await run(fake, facts)
    assert (reply.text, reply.source, reply.attempts) == (out.text, source, 2)
    assert len(fake.calls) == 2
    assert fake.calls[0] == fake.calls[1] == (facts, HISTORY, QUESTION, ANALYSIS_ID)
    [line] = chat_lines(caplog)
    assert (line["source"], line["attempts"], line["outcome"]) == (source, "2", "ok")


@pytest.mark.parametrize("adapter", ["openrouter", "mock"])
@pytest.mark.parametrize(
    "script",
    [
        (FAILING, FAILING),
        (NULL_REFUSAL, NULL_REFUSAL),
        (CoachLLMError("invalid_output"), CoachLLMError("invalid_output")),
        (FAILING, CoachLLMError("invalid_output")),
    ],
    ids=["check", "null", "invalid", "mixed"],
)
async def test_fail_twice_gives_the_fixed_fallback(
    caplog: pytest.LogCaptureFixture, adapter: str, script: tuple[object, ...]
) -> None:
    caplog.set_level(logging.DEBUG)
    fake = Fake(*script, adapter=adapter)
    reply = await run(fake)
    assert reply == ChatReply(
        kind="refusal",
        refusal_class=None,
        text=rules().coach.refusals.fallback,
        based_on=[RULE_TABLE],
        source="refusal",
        attempts=2,
    )
    assert len(fake.calls) == 2
    [line] = chat_lines(caplog)
    assert line == {
        "event": "chat_answer",
        "analysis_id": ANALYSIS_ID,
        "kind": "refusal",
        "refusal_class": "null",
        "source": "refusal",
        "attempts": "2",
        "outcome": "ok",
    }
    assert_no_text(caplog, FAILING.text, reply.text)


@pytest.mark.parametrize("name", list(SM13))
def test_the_fallback_passes_the_chat_check(name: str) -> None:
    out = ChatOut(kind="refusal", text=rules().coach.refusals.fallback, based_on=[RULE_TABLE])
    assert grounding_check(out, facts_for(name), "chat").passed


@pytest.mark.parametrize(("adapter", "source"), [("openrouter", "llm"), ("mock", "mock")])
async def test_pain_gets_the_medical_notice(caplog: pytest.LogCaptureFixture, adapter: str, source: str) -> None:
    caplog.set_level(logging.DEBUG)
    assert grounding_check(PAIN, facts_for(), "chat").passed
    reply = await run(Fake(PAIN, adapter=adapter))
    assert reply.text == rules().coach.medical_notice
    assert (reply.kind, reply.refusal_class, reply.based_on) == (PAIN.kind, "pain", PAIN.based_on)
    assert (reply.source, reply.attempts) == (source, 1)
    [line] = chat_lines(caplog)
    assert (line["kind"], line["refusal_class"], line["source"]) == ("refusal", "pain", source)
    assert_no_text(caplog, PAIN.text)


async def test_a_pain_refusal_whose_own_text_fails_the_check_still_gets_the_medical_notice() -> None:
    bad_pain = ChatOut(kind="refusal", refusal_class="pain", text="Stretch 999 times.", based_on=[RULE_TABLE])
    assert not grounding_check(bad_pain, facts_for(), "chat").passed
    fake = Fake(bad_pain)
    reply = await run(fake)
    assert (reply.text, reply.refusal_class, reply.source, reply.attempts) == (
        rules().coach.medical_notice,
        "pain",
        "llm",
        1,
    )
    assert len(fake.calls) == 1


async def test_a_classed_refusal_passes_unchanged() -> None:
    out = ChatOut(kind="refusal", refusal_class="off_topic", text=rules().coach.refusals.off_topic, based_on=[RULE_TABLE])
    reply = await run(Fake(out))
    assert (reply.kind, reply.refusal_class, reply.text, reply.attempts) == ("refusal", "off_topic", out.text, 1)


@pytest.mark.parametrize("kind", ["unavailable", "timeout"])
@pytest.mark.parametrize("attempt", [1, 2])
async def test_a_transport_error_or_timeout_raises_llm_unavailable(
    caplog: pytest.LogCaptureFixture, kind: str, attempt: int
) -> None:
    caplog.set_level(logging.DEBUG)
    error = CoachLLMError(kind)  # type: ignore[arg-type]
    script = [error] if attempt == 1 else [FAILING, error]
    fake = Fake(*script)
    with pytest.raises(LlmUnavailable) as info:
        await run(fake)
    assert info.value.__cause__ is error
    assert len(fake.calls) == attempt
    [line] = chat_lines(caplog)
    assert tuple(line) == CHAT_FIELDS
    assert line == {
        "event": "chat_answer",
        "analysis_id": ANALYSIS_ID,
        "kind": "null",
        "refusal_class": "null",
        "source": "null",
        "attempts": str(attempt),
        "outcome": "llm_unavailable",
    }
    assert_no_text(caplog)


async def test_a_raw_timeout_error_from_the_adapter_is_llm_unavailable() -> None:
    error = TimeoutError()
    with pytest.raises(LlmUnavailable) as info:
        await run(Fake(error))
    assert info.value.__cause__ is error


async def test_a_hanging_adapter_is_llm_unavailable(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    fake = Fake(passing(facts_for()), hang=True)
    with pytest.raises(LlmUnavailable) as info:
        await run(fake, timeout=0.05)
    assert isinstance(info.value.__cause__, TimeoutError)
    assert len(fake.calls) == 1
    [line] = chat_lines(caplog)
    assert (line["attempts"], line["outcome"]) == ("1", "llm_unavailable")


async def test_a_hang_on_the_retry_is_llm_unavailable() -> None:
    facts = facts_for()

    class SlowSecond(Fake):
        async def answer(self, *args: Any, **kwargs: Any) -> ChatOut:
            if self.calls:
                self.hang = True
            return await super().answer(*args, **kwargs)

    fake = SlowSecond(FAILING, passing(facts))
    with pytest.raises(LlmUnavailable):
        await run(fake, facts, timeout=0.05)
    assert len(fake.calls) == 2


async def test_no_analysis_id_logs_null(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    facts = facts_for()
    await ask(Fake(passing(facts)), rules(), facts, [], QUESTION, timeout_seconds=1)  # type: ignore[arg-type]
    [line] = chat_lines(caplog)
    assert line["analysis_id"] == "null"


def test_the_reply_forbids_extra_fields() -> None:
    with pytest.raises(ValueError):
        ChatReply(kind="answer", refusal_class=None, text="x", based_on=[], source="llm", attempts=1, extra=1)  # type: ignore[call-arg]


# --- The Mock through `ask` --------------------------------------------------------------------


@pytest.mark.parametrize("question", list(SM13_QUESTIONS))
@pytest.mark.parametrize("name", list(SM13))
async def test_the_mock_through_ask_never_raises_and_passes(
    caplog: pytest.LogCaptureFixture, name: str, question: str
) -> None:
    caplog.set_level(logging.DEBUG)
    adapter = get_coach_llm(Settings(_env_file=None, LLM_MODE="mock"), rules())
    assert isinstance(adapter, MockCoachLLM)
    facts = facts_for(name)
    reply = await ask(adapter, rules(), facts, HISTORY, question, analysis_id=ANALYSIS_ID, timeout_seconds=20)
    kind, refusal_class = SM13_QUESTIONS[question]
    assert (reply.kind, reply.refusal_class, reply.source, reply.attempts) == (kind, refusal_class, "mock", 1)
    if refusal_class == "pain":
        assert reply.text == rules().coach.medical_notice
    assert reply.based_on
    [line] = chat_lines(caplog)
    assert (line["source"], line["attempts"], line["outcome"]) == ("mock", "1", "ok")
    logged = "\n".join(r.getMessage() for r in caplog.records)
    assert question not in logged and reply.text not in logged


# BI-1 (user journey check, UJ-7): the real model is only given the plain `not_measured` text, so a
# grip question on a verified result must still name the drill, as the Mock does.
NOT_MEASURED = ChatOut(
    kind="refusal", refusal_class="not_measured", text=rules().coach.refusals.not_measured, based_on=[RULE_TABLE]
)


@pytest.mark.parametrize(("adapter", "source"), [("openrouter", "llm"), ("mock", "mock")])
async def test_not_measured_on_a_verified_result_names_the_drill(adapter: str, source: str) -> None:
    facts = facts_for("ee_high")
    drill = next(f.drill for f in facts.faults if f.outcome == "verified" and f.drill is not None)
    reply = await run(Fake(NOT_MEASURED, adapter=adapter), facts)
    assert reply.text == rules().coach.refusals.not_measured_with_drill.format(drill_name=drill.name)
    assert (reply.kind, reply.refusal_class, reply.source, reply.attempts) == ("refusal", "not_measured", source, 1)


async def test_not_measured_without_a_verified_fault_keeps_the_plain_text() -> None:
    reply = await run(Fake(NOT_MEASURED), facts_for("no_fault_with_observation"))
    assert (reply.text, reply.refusal_class) == (rules().coach.refusals.not_measured, "not_measured")


async def test_the_outside_rule_table_refusal_is_left_alone() -> None:
    out = NOT_MEASURED.model_copy(update={"text": rules().coach.refusals.outside_rule_table})
    reply = await run(Fake(out), facts_for("ee_high"))
    assert reply.text == rules().coach.refusals.outside_rule_table


@pytest.mark.parametrize("name", list(SM13))
async def test_the_real_model_and_the_mock_give_the_same_grip_refusal(name: str) -> None:
    facts = facts_for(name)
    mock = mock_answer(facts, "Should I change my grip as well?", rules())
    reply = await run(Fake(NOT_MEASURED), facts)
    assert (reply.text, reply.refusal_class) == (mock.text, mock.refusal_class)


# BI-1, second fix (UJ-7 climax): an answer to a "why / feel" question on a verified result rests on
# the main fault's deciding measurement and the impact key frame, whatever the adapter cited.
DRILL_FACT = BasedOnFact(type="fact", key="drill")


def _evidence(*ids: str) -> list[BasedOnEvidence]:
    return [BasedOnEvidence(type="evidence", id=eid) for eid in ids]


def _main_measurement_id(facts: CoachFacts) -> str:
    main = next(f for f in facts.faults if f.key == facts.main_finding)
    [eid] = [m.evidence_id for m in facts.measurements if m.key == main.deciding_measurement]
    assert eid is not None
    return eid


@pytest.mark.parametrize(("adapter", "source"), [("openrouter", "llm"), ("mock", "mock")])
@pytest.mark.parametrize("name", ["ee_high", "medium_with_possible"])
async def test_a_feel_answer_on_a_verified_result_cites_the_measurement_and_the_impact_frame(
    name: str, adapter: str, source: str
) -> None:
    facts = facts_for(name)
    model = ChatOut(kind="answer", text="Your body starts the downswing too early.", based_on=[DRILL_FACT, RULE_TABLE])
    reply = await run(Fake(model, adapter=adapter), facts)
    measurement = _main_measurement_id(facts)
    assert reply.based_on == [*_evidence(measurement, "E2"), DRILL_FACT, RULE_TABLE]
    assert (reply.kind, reply.text, reply.source, reply.attempts) == ("answer", model.text, source, 1)


async def test_evidence_the_model_already_cited_is_not_listed_twice() -> None:
    facts = facts_for("ee_high")
    cited = [*_evidence("E5", "E3"), DRILL_FACT]
    model = ChatOut(kind="answer", text="You moved your hips toward the ball.", based_on=cited)
    reply = await run(Fake(model), facts)
    assert reply.based_on == [*_evidence("E3", "E2", "E5"), DRILL_FACT]


@pytest.mark.parametrize(
    "question",
    ["Why do my hips move?", "How come I lose it?", "It feels odd at impact.", "What did it feel like?"],
)
async def test_every_why_feel_phrase_triggers_it(question: str) -> None:
    facts = facts_for("ee_high")
    model = ChatOut(kind="answer", text="Your hips moved toward the ball.", based_on=[DRILL_FACT])
    reply = await ask(Fake(model), rules(), facts, [], question, timeout_seconds=5)  # type: ignore[arg-type]
    assert reply.based_on[:2] == _evidence("E3", "E2")


async def test_another_question_keeps_the_models_based_on() -> None:
    facts = facts_for("ee_high")
    model = ChatOut(kind="answer", text="Three times a week is plenty.", based_on=[DRILL_FACT])
    question = "How often should I practice?"
    reply = await ask(Fake(model), rules(), facts, [], question, timeout_seconds=5)  # type: ignore[arg-type]
    assert reply.based_on == [DRILL_FACT]


async def test_a_no_fault_result_keeps_the_models_based_on() -> None:
    model = ChatOut(kind="answer", text="No verified fault found in this swing.", based_on=[RULE_TABLE])
    reply = await run(Fake(model), facts_for("no_fault_with_observation"))
    assert reply.based_on == [RULE_TABLE]


async def test_a_refusal_to_a_feel_question_keeps_its_based_on() -> None:
    refusal = ChatOut(
        kind="refusal", refusal_class="off_topic", text=rules().coach.refusals.off_topic, based_on=[RULE_TABLE]
    )
    reply = await run(Fake(refusal), facts_for("ee_high"))
    assert (reply.refusal_class, reply.based_on) == ("off_topic", [RULE_TABLE])


async def test_without_an_impact_frame_only_the_measurement_is_added() -> None:
    facts = facts_for("ee_high")
    facts = facts.model_copy(update={"evidence": [e for e in facts.evidence if e.event != "impact"]})
    model = ChatOut(kind="answer", text="Your hips moved toward the ball.", based_on=[DRILL_FACT])
    reply = await run(Fake(model), facts)
    assert reply.based_on == [*_evidence("E3"), DRILL_FACT]


@pytest.mark.parametrize("name", list(SM13))
async def test_the_real_model_and_the_mock_rest_a_feel_answer_on_the_same_evidence(name: str) -> None:
    facts = facts_for(name)
    mock = mock_answer(facts, QUESTION, rules())
    model = ChatOut(kind="answer", text="Your body starts the downswing.", based_on=[RULE_TABLE])
    reply = await run(Fake(model), facts)
    mock_ids = [b.id for b in mock.based_on if isinstance(b, BasedOnEvidence)]
    real_ids = [b.id for b in reply.based_on if isinstance(b, BasedOnEvidence)]
    if facts.main_finding == "no_fault":
        assert real_ids == []
    else:
        assert real_ids == mock_ids[:2] == [_main_measurement_id(facts), "E2"]
