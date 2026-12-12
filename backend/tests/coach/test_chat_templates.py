"""Every mock chat text in `rules.yaml` passes `grounding_check(kind="chat")` on the SM-13 fixtures (Story 6.2).

The `mock_chat` on-topic answers (verified fault, no fault, each checked-fault line), every refusal
(the fallback and `not_measured_with_drill` included) and every `mock_answers` entry that applies to
the result type, so a mock reply can never fail the check at runtime (AD-19).
"""

from __future__ import annotations

import string

import pytest

from app.modules.coach.facts import CoachFacts, FactFault, build_coach_facts
from app.modules.coach.grounding import BasedOnEvidence, BasedOnFact, ChatOut, grounding_check
from app.modules.coach.mock_chat import mock_answer
from tests.coach.fixtures import SM13, rules

RULE_TABLE = BasedOnFact(type="fact", key="rule_table")
REFUSALS = ("not_measured", "other_swings", "pain", "competition", "off_topic", "outside_rule_table", "fallback")


def facts_for(name: str) -> CoachFacts:
    return build_coach_facts(SM13[name](), rules())


def main_fault(facts: CoachFacts) -> FactFault | None:
    verified = [f for f in facts.faults if f.outcome == "verified"]
    return next((f for f in verified if f.key == facts.main_finding), None)


def evidence_id(facts: CoachFacts, key: str) -> str:
    [eid] = [m.evidence_id for m in facts.measurements if m.key == key]
    assert eid is not None
    return eid


def fields(text: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(text) if name is not None}


def assert_passes(out: ChatOut, facts: CoachFacts, what: str) -> None:
    result = grounding_check(out, facts, "chat")
    assert result.passed, f"{what} fails the chat check: {result.violations}"


@pytest.mark.parametrize("name", list(SM13))
@pytest.mark.parametrize("refusal", REFUSALS)
def test_every_refusal_passes(name: str, refusal: str) -> None:
    text = getattr(rules().coach.refusals, refusal)
    assert fields(text) == set()
    assert_passes(ChatOut(kind="refusal", text=text, based_on=[RULE_TABLE]), facts_for(name), f"refusals.{refusal}")


@pytest.mark.parametrize("name", list(SM13))
def test_the_medical_notice_passes(name: str) -> None:
    out = ChatOut(kind="refusal", refusal_class="pain", text=rules().coach.medical_notice, based_on=[RULE_TABLE])
    assert_passes(out, facts_for(name), "medical_notice")


@pytest.mark.parametrize("name", [n for n in SM13 if n != "no_fault_with_observation"])
def test_not_measured_with_drill_passes_with_the_main_drill(name: str) -> None:
    facts = facts_for(name)
    main = main_fault(facts)
    assert main is not None and main.drill is not None
    text = rules().coach.refusals.not_measured_with_drill.format(drill_name=main.drill.name)
    assert main.drill.name in text
    assert_passes(ChatOut(kind="refusal", text=text, based_on=[RULE_TABLE]), facts, "refusals.not_measured_with_drill")


@pytest.mark.parametrize("name", [n for n in SM13 if n != "no_fault_with_observation"])
def test_the_verified_fault_answer_passes(name: str) -> None:
    facts = facts_for(name)
    main = main_fault(facts)
    assert main is not None and main.drill is not None and main.band is not None
    eid = evidence_id(facts, main.deciding_measurement)
    text = rules().coach.mock_chat.verified_fault.format(
        fault_label=main.label,
        band=main.band,
        display=main.display,
        evidence_id=f"[{eid}]",
        drill_name=main.drill.name,
        drill_dose=main.drill.dose,
    )
    out = ChatOut(kind="answer", text=text, based_on=[BasedOnEvidence(type="evidence", id=eid)])
    assert_passes(out, facts, "mock_chat.verified_fault")


@pytest.mark.parametrize("name", list(SM13))
def test_every_checked_fault_line_and_the_no_fault_answer_pass(name: str) -> None:
    facts = facts_for(name)
    chat = rules().coach.mock_chat
    lines = [
        chat.checked_fault.format(fault_label=f.label, outcome_word=getattr(chat.outcome_words, f.outcome))
        for f in facts.faults
    ]
    for line in lines:
        assert_passes(ChatOut(kind="answer", text=line, based_on=[RULE_TABLE]), facts, "mock_chat.checked_fault")
    if main_fault(facts) is None:
        text = chat.no_fault.format(checked_faults=" ".join(lines))
        assert_passes(ChatOut(kind="answer", text=text, based_on=[RULE_TABLE]), facts, "mock_chat.no_fault")


@pytest.mark.parametrize("name", list(SM13))
def test_every_applicable_mock_answer_passes(name: str) -> None:
    facts = facts_for(name)
    main = main_fault(facts)
    applied = 0
    for prompt, text in rules().coach.mock_answers.items():
        if fields(text) and main is not None and main.drill is not None:
            eid = evidence_id(facts, main.deciding_measurement)
            filled = text.format(drill_name=main.drill.name, evidence_id=f"[{eid}]")
        elif not fields(text) and main is None:
            filled = text
        else:
            continue
        applied += 1
        assert_passes(ChatOut(kind="answer", text=filled, based_on=[RULE_TABLE]), facts, f"mock_answers[{prompt!r}]")
        # The adapter answers the suggested prompt with exactly that text.
        assert mock_answer(facts, prompt, rules()).text == filled
    assert applied >= 1


def test_the_outcome_words_are_the_check_words() -> None:
    words = rules().coach.mock_chat.outcome_words
    assert (words.verified, words.possible, words.absent) == ("verified", "possible", "not found")
