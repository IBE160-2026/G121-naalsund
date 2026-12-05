"""The coach's explanation writer (Story 4.3): every I/O matrix row, the SM-7 Mock run, no database.

Sockets are blocked for the whole folder (`conftest.py`); fakes stand in for the real model.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from typing import Any
from uuid import UUID

import pytest
from aicoach_engine import AnalysisResult

from app.core.settings import Settings
from app.modules.coach.explanation import writer as writer_module
from app.modules.coach.explanation.service import build_coach_explanation_writer
from app.modules.coach.explanation.writer import CoachExplanationWriter
from app.modules.coach.facts import CoachFacts, build_coach_facts
from app.modules.coach.grounding import ExplainOut, grounding_check
from app.modules.coach.llm import CoachLLMError, MockCoachLLM, OpenRouterCoachLLM
from app.modules.swings import service as swings_service
from tests.coach.fixtures import SM7, rules

LOGGER = "app.coach.explanation"
ANALYSIS_ID = UUID("a1b2c3d4-0000-4000-8000-feedbeefcafe")
SECRET = "SECRETTEXT"


class FakeLLM:
    """Returns `make(facts)`, raises `error`, or sleeps `delay` seconds first."""

    def __init__(
        self,
        make: Callable[[CoachFacts], ExplainOut] | None = None,
        *,
        error: BaseException | None = None,
        delay: float = 0.0,
    ) -> None:
        self._make = make or (lambda facts: MockCoachLLM(rules()).render(facts))
        self._error = error
        self._delay = delay
        self.calls: list[str | None] = []

    async def explain(self, facts: CoachFacts, *, analysis_id: str | None = None) -> ExplainOut:
        self.calls.append(analysis_id)
        if self._delay:
            await asyncio.sleep(self._delay)
        if self._error is not None:
            raise self._error
        return self._make(facts)


def make_writer(llm: Any, *, source: str = "llm", timeout: float = 5.0) -> CoachExplanationWriter:
    return CoachExplanationWriter(llm, rules(), source=source, timeout_seconds=timeout)  # type: ignore[arg-type]


def template(result: AnalysisResult) -> swings_service.ExplanationOut:
    return swings_service.TemplateExplanationWriter(rules()).render(result)


def mock_out(result: AnalysisResult) -> ExplainOut:
    return MockCoachLLM(rules()).render(build_coach_facts(result, rules()))


def fallback_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == LOGGER]


def expect_lines(caplog: pytest.LogCaptureFixture, *pairs: tuple[str, str], analysis_id: object = None) -> None:
    assert fallback_lines(caplog) == [
        f"event=explanation_fallback analysis_id={analysis_id} part={part} reason={reason}" for part, reason in pairs
    ]


@pytest.fixture(autouse=True)
def _info_logs(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)


# --- The LLM passes ------------------------------------------------------------------------------


async def test_a_passing_model_output_is_the_body_and_the_feel_cues_in_fault_order(
    caplog: pytest.LogCaptureFixture,
) -> None:
    result = SM7["two_verified"]()
    good = mock_out(result)
    reversed_cues = good.model_copy(update={"feel_cues": list(reversed(good.feel_cues))})
    assert [c.fault_key for c in reversed_cues.feel_cues] != [c.fault_key for c in good.feel_cues]

    out = await make_writer(FakeLLM(lambda _: reversed_cues)).write(result)

    fault_order = [f.key for f in result.faults if f.outcome == "verified"]
    assert [c.fault_key for c in good.feel_cues] == fault_order
    assert out.explanation_text == "\n\n".join([good.body, *(c.text for c in good.feel_cues)])
    assert out.source == "llm"
    assert out.observation_text is None
    assert fallback_lines(caplog) == []


async def test_a_single_verified_fault_joins_body_and_cue_with_a_blank_line() -> None:
    result = SM7["ee_high"]()
    good = mock_out(result)
    out = await make_writer(FakeLLM()).write(result)
    assert out.explanation_text == good.body + "\n\n" + good.feel_cues[0].text
    assert out.source == "llm"


@pytest.mark.parametrize("name", list(SM7))
async def test_mock_mode_on_every_sm7_fixture(name: str, caplog: pytest.LogCaptureFixture) -> None:
    result = SM7[name]()
    facts = build_coach_facts(result, rules())
    out = await make_writer(MockCoachLLM(rules()), source="mock").write(result)

    assert out.source == "mock"
    expected = MockCoachLLM(rules()).render(facts)
    verified = [f.key for f in facts.faults if f.outcome == "verified"]
    assert [c.fault_key for c in expected.feel_cues] == verified  # exactly one cue per verified fault, in order
    assert out.explanation_text == "\n\n".join([expected.body, *(c.text for c in expected.feel_cues)])
    checked = ExplainOut(body=expected.body, feel_cues=expected.feel_cues, based_on=expected.based_on)
    assert grounding_check(checked, facts, "explanation").passed
    if result.observation is None:
        assert out.observation_text is None
    else:
        assert out.observation_text == result.observation.template_text
    assert fallback_lines(caplog) == []


async def test_mock_mode_keeps_the_template_observation_even_if_the_model_returns_another() -> None:
    result = SM7["no_fault_with_observation"]()
    other = mock_out(result).model_copy(update={"observation_text": "Something else entirely."})
    out = await make_writer(FakeLLM(lambda _: other), source="mock").write(result)
    assert result.observation is not None
    assert out.observation_text == result.observation.template_text
    assert out.source == "mock"


# --- The LLM fails -------------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["unavailable", "timeout", "invalid_output"])
async def test_a_gateway_error_is_the_template_for_both_parts(kind: str, caplog: pytest.LogCaptureFixture) -> None:
    result = SM7["no_fault_with_observation"]()
    out = await make_writer(FakeLLM(error=CoachLLMError(kind))).write(result)  # type: ignore[arg-type]
    assert out == template(result)
    assert out.source == "template"
    assert result.observation is not None and out.observation_text == result.observation.template_text
    expect_lines(caplog, ("explanation", f"llm_{kind}"), ("observation", f"llm_{kind}"))


async def test_any_other_exception_is_the_template_and_logs_no_message(caplog: pytest.LogCaptureFixture) -> None:
    result = SM7["ee_high"]()
    out = await make_writer(FakeLLM(error=RuntimeError(SECRET))).write(result)
    assert out == template(result)
    expect_lines(caplog, ("explanation", "error"))
    assert SECRET not in caplog.text


async def test_a_slow_model_times_out_to_the_template(caplog: pytest.LogCaptureFixture) -> None:
    result = SM7["ee_high"]()
    started = asyncio.get_running_loop().time()
    out = await make_writer(FakeLLM(delay=5.0), timeout=0.05).write(result)
    assert asyncio.get_running_loop().time() - started < 2.0
    assert out == template(result)
    expect_lines(caplog, ("explanation", "timeout"))


async def test_a_cancelled_write_is_re_raised() -> None:
    task = asyncio.ensure_future(make_writer(FakeLLM(delay=5.0)).write(SM7["ee_high"]()))
    await asyncio.sleep(0.05)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


async def test_a_key_without_a_model_falls_back_with_llm_unavailable(caplog: pytest.LogCaptureFixture) -> None:
    settings = Settings(_env_file=None, LLM_MODE="auto", OPENROUTER_API_KEY="sk-test-not-real", OPENROUTER_MODEL="")
    built = build_coach_explanation_writer(settings, rules())
    assert isinstance(built.llm, OpenRouterCoachLLM)
    assert built.source == "llm"
    assert built.timeout_seconds == settings.LLM_TIMEOUT_SECONDS

    result = SM7["ee_high"]()
    out = await built.write(result)
    assert out == template(result)
    assert out.source == "template"
    expect_lines(caplog, ("explanation", "llm_unavailable"))
    assert "sk-test-not-real" not in caplog.text


async def test_mock_settings_build_a_mock_writer() -> None:
    built = build_coach_explanation_writer(Settings(_env_file=None, LLM_MODE="mock"), rules())
    assert isinstance(built.llm, MockCoachLLM)
    assert built.source == "mock"


# --- Grounding and word limit --------------------------------------------------------------------


async def test_a_no_fault_body_naming_a_fault_falls_back_to_the_no_fault_template(
    caplog: pytest.LogCaptureFixture,
) -> None:
    result = SM7["no_fault_without_observation"]()
    bad = ExplainOut(body=f"{SECRET} Your early extension is the problem.", feel_cues=[])
    out = await make_writer(FakeLLM(lambda _: bad)).write(result)
    assert out == template(result)
    assert out.explanation_text.startswith("No verified fault found")
    expect_lines(caplog, ("explanation", "grounding"))
    assert SECRET not in caplog.text


async def test_body_and_cues_over_the_word_limit_fall_back(caplog: pytest.LogCaptureFixture) -> None:
    result = SM7["ee_high"]()
    good = mock_out(result)
    facts = build_coach_facts(result, rules())
    limit = facts.rule_table.word_limits.explanation
    padding = limit - 2 - len(good.body.split())
    long = good.model_copy(update={"body": good.body + " " + " ".join(["Good"] * padding)})
    # The body alone passes the grounding check; body plus feel cue is over the limit.
    assert grounding_check(
        ExplainOut(body=long.body, feel_cues=long.feel_cues, based_on=long.based_on), facts, "explanation"
    ).passed

    out = await make_writer(FakeLLM(lambda _: long)).write(result)
    assert out == template(result)
    expect_lines(caplog, ("explanation", "word_limit"))


@pytest.mark.parametrize("name", ["ee_high", "no_fault_without_observation"])
@pytest.mark.parametrize("blank", ["", "   "])
async def test_a_blank_body_falls_back_to_the_template(
    name: str, blank: str, caplog: pytest.LogCaptureFixture
) -> None:
    result = SM7[name]()
    empty = mock_out(result).model_copy(update={"body": blank})
    out = await make_writer(FakeLLM(lambda _: empty)).write(result)
    assert out == template(result)
    expect_lines(caplog, ("explanation", "missing"))


# --- The observation -----------------------------------------------------------------------------


async def test_a_failing_observation_falls_back_alone(caplog: pytest.LogCaptureFixture) -> None:
    result = SM7["no_fault_with_observation"]()
    good = mock_out(result)
    bad = good.model_copy(update={"observation_text": "Your hips slid 99% of your body height."})

    out = await make_writer(FakeLLM(lambda _: bad)).write(result)

    assert out.explanation_text == good.body
    assert out.source == "llm"
    assert result.observation is not None and out.observation_text == result.observation.template_text
    expect_lines(caplog, ("observation", "grounding"))


async def test_a_passing_observation_is_kept() -> None:
    result = SM7["no_fault_with_observation"]()
    assert result.observation is not None
    good = mock_out(result).model_copy(update={"observation_text": result.observation.template_text + " "})
    out = await make_writer(FakeLLM(lambda _: good)).write(result)
    assert out.observation_text == result.observation.template_text + " "


async def test_a_failing_explanation_falls_back_alone(caplog: pytest.LogCaptureFixture) -> None:
    result = SM7["no_fault_with_observation"]()
    assert result.observation is not None
    model_observation = result.observation.template_text + " "
    bad = mock_out(result).model_copy(
        update={"body": "Your early extension is the problem.", "observation_text": model_observation}
    )

    out = await make_writer(FakeLLM(lambda _: bad)).write(result)

    assert out.explanation_text == template(result).explanation_text
    assert out.source == "template"
    assert out.observation_text == model_observation
    expect_lines(caplog, ("explanation", "grounding"))


@pytest.mark.parametrize("missing", [None, "   "])
async def test_a_missing_observation_is_the_template_text(
    missing: str | None, caplog: pytest.LogCaptureFixture
) -> None:
    result = SM7["no_fault_with_observation"]()
    out_model = mock_out(result).model_copy(update={"observation_text": missing})
    out = await make_writer(FakeLLM(lambda _: out_model)).write(result)
    assert result.observation is not None and out.observation_text == result.observation.template_text
    assert out.source == "llm"
    expect_lines(caplog, ("observation", "missing"))


async def test_no_observation_in_the_result_means_none_even_if_the_model_returns_one(
    caplog: pytest.LogCaptureFixture,
) -> None:
    result = SM7["no_fault_without_observation"]()
    with_obs = mock_out(result).model_copy(update={"observation_text": "An observation."})
    out = await make_writer(FakeLLM(lambda _: with_obs)).write(result)
    assert out.observation_text is None
    assert out.source == "llm"
    assert fallback_lines(caplog) == []


# --- Facts, analysis ID, no database -------------------------------------------------------------


async def test_a_facts_error_is_the_template_for_both_parts(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def broken(*_: object) -> CoachFacts:
        raise ValueError(SECRET)

    monkeypatch.setattr(writer_module, "build_coach_facts", broken)
    result = SM7["no_fault_with_observation"]()
    llm = FakeLLM()
    out = await make_writer(llm).write(result)
    assert out == template(result)
    assert llm.calls == []
    expect_lines(caplog, ("explanation", "facts"), ("observation", "facts"))
    assert SECRET not in caplog.text


async def test_the_current_analysis_id_reaches_the_log_and_the_gateway_call(caplog: pytest.LogCaptureFixture) -> None:
    llm = FakeLLM(error=CoachLLMError("unavailable"))
    token = swings_service.set_current_analysis_id(ANALYSIS_ID)
    try:
        await make_writer(llm).write(SM7["ee_high"]())
    finally:
        swings_service.reset_current_analysis_id(token)
    assert llm.calls == [str(ANALYSIS_ID)]
    expect_lines(caplog, ("explanation", "llm_unavailable"), analysis_id=ANALYSIS_ID)
    assert swings_service.current_analysis_id() is None


async def test_the_writer_needs_no_database(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core import db

    def no_db(*_: object, **__: object) -> None:
        raise AssertionError("the writer opened a database session")

    monkeypatch.setattr(db, "get_sessionmaker", no_db)
    out = await make_writer(MockCoachLLM(rules()), source="mock").write(SM7["ee_high"]())
    assert out.source == "mock"


async def test_the_writer_does_not_change_its_input() -> None:
    result = SM7["no_fault_with_observation"]()
    before = result.model_dump(mode="json")
    await make_writer(MockCoachLLM(rules()), source="mock").write(result)
    assert result.model_dump(mode="json") == before
