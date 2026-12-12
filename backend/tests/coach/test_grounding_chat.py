"""The chat grounding rules (Story 6.2, AD-19, FR-20): hand-written good and bad answers on fixed inputs.

Fixed inputs (displays pinned): `ee_high` (early extension verified high [E3] 14%, loss of posture
possible medium [E4] 22°, over the top absent), `no_fault_with_observation` (loss of posture possible
low, the sway observation [E6] -5°) and `medium_with_possible` (loss of posture verified medium
[E4] 44°, early extension possible low). Each bad answer fails with exactly its one code.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping

import pytest
from pydantic import ValidationError

from app.modules.coach.facts import CoachFacts, build_coach_facts
from app.modules.coach.grounding import (
    GROUNDING_RULES,
    BasedOn,
    BasedOnEvidence,
    BasedOnFact,
    ChatOut,
    GroundingResult,
    grounding_check,
)
from tests.coach.fixtures import SM13, rules

DISPLAYS: dict[str, dict[str, str]] = {
    "ee_high": {"hip_toward_ball": "14% of body height", "posture_angle_change": "22°"},
    "no_fault_with_observation": {"trail_hip_sway": "-5°"},
    "medium_with_possible": {"posture_angle_change": "44°"},
}
RULE_TABLE = BasedOnFact(type="fact", key="rule_table")


def facts_for(name: str, displays: Mapping[str, str] | None = None) -> CoachFacts:
    return build_coach_facts(SM13[name](displays if displays is not None else DISPLAYS[name]), rules())


def ev(eid: str) -> BasedOnEvidence:
    return BasedOnEvidence(type="evidence", id=eid)


def answer(text: str, based_on: list[BasedOn] | None = None) -> ChatOut:
    return ChatOut(kind="answer", text=text, based_on=[RULE_TABLE] if based_on is None else based_on)


def check(out: ChatOut, facts: CoachFacts) -> GroundingResult:
    return grounding_check(out, facts, "chat")


def codes(result: GroundingResult) -> set[str]:
    return {v.code for v in result.violations}


def test_the_fixed_inputs_are_as_described() -> None:
    ee = facts_for("ee_high")
    assert [(m.key, m.evidence_id, m.display) for m in ee.measurements[:2]] == [
        ("hip_toward_ball", "E3", "14% of body height"),
        ("posture_angle_change", "E4", "22°"),
    ]
    assert [(f.key, f.outcome, f.band) for f in ee.faults] == [
        ("early_extension", "verified", "high"),
        ("loss_of_posture", "possible", "medium"),
        ("over_the_top", "absent", None),
    ]
    obs = facts_for("no_fault_with_observation").observation
    assert obs is not None and (obs.label, obs.display) == ("Trail-hip line change in the backswing", "-5°")
    mwp = facts_for("medium_with_possible")
    assert [(f.key, f.outcome, f.band) for f in mwp.faults][:2] == [
        ("early_extension", "possible", "low"),
        ("loss_of_posture", "verified", "medium"),
    ]


# --- Good answers ------------------------------------------------------------------------------

GOOD: list[tuple[str, ChatOut]] = [
    (
        "ee_high",
        answer(
            "Verified fault: Early extension, with high confidence. I measured 14% of body height [E3]. "
            "Practise the Wall drill, 3 × 10.",
            [ev("E3"), BasedOnFact(type="fact", key="drill")],
        ),
    ),
    ("ee_high", answer("Loss of posture is possible, at 22° [E4], not verified, so I have no drill for it.")),
    ("ee_high", answer("Over the top: not found. The likely cause of Early extension is Restricted hip rotation.")),
    ("ee_high", answer("Do the 90/90 hip rotation, 2 × 8, after the Wall drill.")),
    (
        "no_fault_with_observation",
        answer(
            "No verified fault found in this swing. Loss of posture: possible. Early extension: not found.",
            [ev("E3"), ev("E4"), RULE_TABLE],
        ),
    ),
    (
        "no_fault_with_observation",
        answer(
            "One unverified observation: Trail-hip line change in the backswing, -5° [E6].",
            [ev("E6"), BasedOnFact(type="fact", key="observation")],
        ),
    ),
    ("medium_with_possible", answer("Loss of posture, I'm fairly sure: medium. I measured 44° [E4].", [ev("E4")])),
    ("medium_with_possible", answer("Early extension is possible, with low confidence.")),
    (
        "ee_high",
        ChatOut(kind="refusal", refusal_class="off_topic", text="I can only talk about this.", based_on=[RULE_TABLE]),
    ),
    ("ee_high", ChatOut(kind="refusal", refusal_class=None, text="I can't answer that.", based_on=[RULE_TABLE])),
]


@pytest.mark.parametrize(("name", "out"), GOOD, ids=[f"{n}-{i}" for i, (n, _) in enumerate(GOOD)])
def test_a_good_answer_passes(name: str, out: ChatOut) -> None:
    result = check(out, facts_for(name))
    assert result.passed, result.violations


# --- Bad answers: one code each ----------------------------------------------------------------

BAD: list[tuple[str, str, ChatOut]] = [
    # Names: a reserve fault, an absent fault's drill, a possible fault's cause.
    ("disallowed_name", "ee_high", answer("You may also have some Sway.")),
    ("disallowed_name", "ee_high", answer("Try the Pump drill next time.")),
    ("disallowed_name", "ee_high", answer("The cause is Weak hip hinge or tight hamstrings.")),
    ("disallowed_name", "no_fault_with_observation", answer("The Wall drill helps.")),
    # Outcome words and "verified".
    ("outcome_word", "ee_high", answer("Loss of posture showed up too.")),
    ("outcome_word", "ee_high", answer("Over the top was clean.")),
    ("outcome_word", "ee_high", answer("Loss of posture is possible and verified.")),
    ("outcome_word", "no_fault_with_observation", answer("The observation is verified.")),
    ("outcome_word", "no_fault_with_observation", answer("Trail-hip line change in the backswing is verified.")),
    ("outcome_word", "medium_with_possible", answer("Early extension was found.")),
    # A drill beside a possible fault or the observation.
    ("drill_for_unverified", "ee_high", answer("Loss of posture is possible, so do a drill for it.")),
    ("drill_for_unverified", "ee_high", answer("Loss of posture is possible; practise the Wall drill.")),
    ("drill_for_unverified", "no_fault_with_observation", answer("For the observation, try an exercise.")),
    ("drill_for_unverified", "medium_with_possible", answer("Early extension is possible: Alignment-stick head drill.")),
    # Numbers not in the analysis (thresholds are not allowed in chat).
    ("unknown_number", "ee_high", answer("My limit is 9% of body height.")),
    ("unknown_number", "ee_high", answer("Make 12 slow swings.")),
    # Measurement numbers need a same-sentence citation of their own evidence item.
    ("uncited_number", "ee_high", answer("I measured 14% of body height.")),
    ("uncited_number", "ee_high", answer("I measured 14% of body height [E4].", [ev("E4")])),
    ("uncited_number", "ee_high", answer("[E3] I measured 14% of body height.", [ev("E3")])),
    ("uncited_number", "ee_high", answer("I measured 14% of body height. See [E3].", [ev("E3")])),
    # Bands.
    ("band_mismatch", "ee_high", answer("Early extension, with medium confidence.")),
    ("band_mismatch", "ee_high", answer("Loss of posture is possible, with high confidence.")),
    # Words, jargon, evidence, based_on.
    ("word_limit", "ee_high", answer(" ".join(["swing"] * 81))),
    ("jargon", "ee_high", answer("Your kinematic sequence is off.")),
    ("unknown_evidence_id", "ee_high", answer("See [E99].")),
    ("unknown_evidence_id", "ee_high", answer("See the result.", [ev("E42")])),
    ("unknown_evidence_id", "ee_high", answer("See the result.", [BasedOnFact(type="fact", key="bogus")])),
    ("missing_based_on", "ee_high", answer("See the result.", [])),
    ("missing_based_on", "ee_high", ChatOut(kind="refusal", refusal_class="pain", text="See a physio.")),
]


@pytest.mark.parametrize(("code", "name", "out"), BAD, ids=[f"{c}-{i}" for i, (c, _, _) in enumerate(BAD)])
def test_a_bad_answer_fails_with_its_code(code: str, name: str, out: ChatOut) -> None:
    result = check(out, facts_for(name))
    assert not result.passed
    assert codes(result) == {code}, result.violations


def test_every_chat_rule_has_a_failing_answer() -> None:
    expected = {
        "disallowed_name",
        "outcome_word",
        "drill_for_unverified",
        "unknown_number",
        "uncited_number",
        "band_mismatch",
        "word_limit",
        "jargon",
        "unknown_evidence_id",
        "missing_based_on",
    }
    assert {code for code, _, _ in BAD} == expected
    assert len(GROUNDING_RULES["chat"]) == len(expected)


def test_the_word_limit_is_the_chat_limit() -> None:
    facts = facts_for("ee_high")
    limit = rules().coach.word_limits.chat
    assert limit == 80 < rules().coach.word_limits.explanation
    assert check(answer(" ".join(["swing"] * limit) + " [E3]"), facts).passed  # citations are no words


def test_a_drill_dose_needs_no_citation_even_when_a_display_holds_its_number() -> None:
    facts = facts_for("ee_high", {"hip_toward_ball": "10% of body height"})
    assert check(answer("Practise the Wall drill, 3 × 10."), facts).passed
    assert codes(check(answer("Your hips moved 10% of body height."), facts)) == {"uncited_number"}
    assert check(answer("Your hips moved 10% of body height [E3].", [ev("E3")]), facts).passed


def test_a_number_cited_twice_in_one_sentence_needs_each_its_own_citation() -> None:
    facts = facts_for("ee_high")
    both = answer("Your hips moved 14% of body height [E3] and your posture 22° [E4].", [ev("E3"), ev("E4")])
    assert check(both, facts).passed
    swapped = answer("Your hips moved 14% of body height [E4] and your posture 22° [E3].", [ev("E3"), ev("E4")])
    assert codes(check(swapped, facts)) == {"uncited_number"}


@pytest.mark.parametrize(
    "text",
    [
        "The observation is unverified.",
        "The observation is not verified.",
        "No verified fault found; Loss of posture is possible.",
        "The observation is not yet verified.",
        "The observation isn't verified.",
        "The observation isn’t verified.",
        "The observation is never verified.",
        "The observation hasn't been verified.",
        "The observation is not  verified.",
        "Loss of posture is possible, but it is NOT verified.",
        "Loss of posture is possible, and this is not a drill.",
        "Loss of posture is possible, so you go without any drill.",
        "The observation comes without a drill I can stand behind.",
    ],
)
def test_verified_or_a_drill_after_a_negation_is_allowed(text: str) -> None:
    assert check(answer(text), facts_for("no_fault_with_observation")).passed


def test_the_word_observation_counts_only_when_the_facts_carry_one() -> None:
    facts = facts_for("ee_high")
    assert facts.observation is None
    text = "Early extension is a verified fault, not just an observation."
    assert check(answer(text), facts).passed
    assert codes(check(answer("The observation is verified."), facts_for("no_fault_with_observation"))) == {
        "outcome_word"
    }


# --- The output model and logging --------------------------------------------------------------


def test_an_answer_has_no_refusal_class() -> None:
    with pytest.raises(ValidationError):
        ChatOut(kind="answer", refusal_class="pain", text="x", based_on=[RULE_TABLE])
    with pytest.raises(ValidationError):
        ChatOut(kind="refusal", refusal_class="medical", text="x", based_on=[RULE_TABLE])  # type: ignore[arg-type]


@pytest.mark.parametrize("text", ["", " ", "\n\t "])
@pytest.mark.parametrize("kind", ["answer", "refusal"])
def test_blank_text_is_rejected(text: str, kind: str) -> None:
    with pytest.raises(ValidationError, match="blank"):
        ChatOut(kind=kind, text=text, based_on=[RULE_TABLE])  # type: ignore[arg-type]


def test_chat_checks_only_a_chat_out() -> None:
    with pytest.raises(TypeError):
        grounding_check(answer("x"), facts_for("ee_high"), "observation")  # needs an ObservationOut


def test_a_failed_chat_check_logs_codes_only(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="app.coach.grounding")
    text = "Loss of posture showed up too, and your kinematic sequence is off."
    grounding_check(answer(text), facts_for("ee_high"), "chat", analysis_id="a-1")
    [record] = [r for r in caplog.records if r.name == "app.coach.grounding"]
    message = record.getMessage()
    assert message == "event=grounding_failed kind=chat analysis_id=a-1 codes=outcome_word,jargon"
    assert "posture" not in message.lower()

