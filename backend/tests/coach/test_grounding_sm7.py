"""SM-7: the fixed-input grounding suite (Story 4.1, AD-19).

Five fixed results (early extension high, a medium fault, two verified faults, no fault with and
without the observation), each with a passing output and at least one failing output per rule, plus
every row of the story's I/O matrix. Sockets are blocked for the whole folder (`conftest.py`).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping

import pytest

from app.modules.coach.facts import CoachFacts, build_coach_facts
from app.modules.coach.grounding import (
    GROUNDING_RULES,
    BasedOnEvidence,
    BasedOnFact,
    ExplainOut,
    FeelCue,
    GroundingResult,
    ObservationOut,
    grounding_check,
)
from tests.coach.fixtures import SM7, build_result, rules

NO_FAULT_LINE = (
    "No verified fault found. None of my three rules fired. That's a real answer, so I won't invent a drill."
)


def facts_for(name: str, displays: Mapping[str, str] | None = None) -> CoachFacts:
    return build_coach_facts(SM7[name](displays), rules())


def cue(key: str) -> FeelCue:
    return FeelCue(fault_key=key, text=rules().faults[key].feel_cue)


def codes(result: GroundingResult) -> set[str]:
    return {v.code for v in result.violations}


def check(output: ExplainOut | ObservationOut, facts: CoachFacts, kind: str = "explanation") -> GroundingResult:
    return grounding_check(output, facts, kind)


# --- Passing outputs per fixture ---------------------------------------------------------------

PASSING: dict[str, ExplainOut] = {
    "ee_high": ExplainOut(
        body=(
            "I found Early extension, and I'm sure of it: confidence high. The likely cause is Restricted hip "
            "rotation. Your hips moved 14% of body height toward the ball [E3], past my limit of 9% [E3]. "
            "Practise the Wall drill, 3 × 10, and do the 90/90 hip rotation, 2 × 8."
        ),
        feel_cues=[cue("early_extension")],
        based_on=[
            BasedOnEvidence(type="evidence", id="E3"),
            BasedOnFact(type="fact", key="drill"),
            BasedOnFact(type="fact", key="mobility"),
        ],
    ),
    "medium_fault": ExplainOut(
        body=(
            "I found Loss of posture, with medium confidence. The likely cause is Weak hip hinge or tight "
            "hamstrings. Your posture changed 44° in the downswing [E4], past my limit of 30°. Practise the "
            "Alignment-stick head drill and the Hip-hinge / hamstring mobility."
        ),
        feel_cues=[cue("loss_of_posture")],
        based_on=[BasedOnEvidence(type="evidence", id="E4"), BasedOnFact(type="fact", key="explanation")],
    ),
    "two_verified": ExplainOut(
        body=(
            "I found Early extension, confidence high. I also found Over the top, confidence medium. "
            "Your hips moved 14% of body height [E3] and your hands 7% of body height above the path [E5]. "
            "Practise the Wall drill and the Pump drill, 3 × 5, then the 90/90 hip rotation and Open books."
        ),
        feel_cues=[cue("early_extension"), cue("over_the_top")],
        based_on=[BasedOnEvidence(type="evidence", id="E3"), BasedOnEvidence(type="evidence", id="E5")],
    ),
    "no_fault_with_observation": ExplainOut(
        body=NO_FAULT_LINE,
        observation_text=rules().observations["trail_hip_sway"].template,
        based_on=[BasedOnFact(type="fact", key="observation"), BasedOnFact(type="fact", key="rule_table")],
    ),
    "no_fault_without_observation": ExplainOut(
        body=NO_FAULT_LINE, based_on=[BasedOnFact(type="fact", key="rule_table")]
    ),
}

OBSERVATION_PASSING = ObservationOut(
    text="Your hips appear to move away from the target in the backswing. Trail-hip line change in the backswing: 5° [E6].",
    based_on=[BasedOnEvidence(type="evidence", id="E6")],
)


# --- Failing outputs: one mutation per rule ----------------------------------------------------


def _append(out: ExplainOut, text: str) -> ExplainOut:
    return out.model_copy(update={"body": out.body + " " + text})


def _fail_names(out: ExplainOut, facts: CoachFacts) -> ExplainOut:
    verified = {f.key for f in facts.faults if f.outcome == "verified"}
    other = next(f for f in facts.rule_table.faults if f.key not in verified)
    return _append(out, f"Try the {other.drill} as well.")


def _fail_numbers(out: ExplainOut, facts: CoachFacts) -> ExplainOut:
    return _append(out, "It was 12% off, a score of 0.93.")


def _fail_band(out: ExplainOut, facts: CoachFacts) -> ExplainOut:
    fault = next(f for f in facts.faults if f.band is not None)
    wrong = next(b for b in ("high", "medium", "low") if b != fault.band)
    return _append(out, f"{fault.label} is rated {wrong}.")


def _fail_words(out: ExplainOut, facts: CoachFacts) -> ExplainOut:
    return _append(out, " ".join(["word"] * facts.rule_table.word_limits.explanation))


def _fail_jargon(out: ExplainOut, facts: CoachFacts) -> ExplainOut:
    return _append(out, "Mind the KINEMATIC sequence.")


def _fail_feel_cues(out: ExplainOut, facts: CoachFacts) -> ExplainOut:
    if out.feel_cues:
        return out.model_copy(update={"feel_cues": [*out.feel_cues, out.feel_cues[0]]})
    return out.model_copy(update={"feel_cues": [FeelCue(fault_key=facts.faults[0].key, text="Stay down.")]})


def _fail_evidence(out: ExplainOut, facts: CoachFacts) -> ExplainOut:
    return _append(out, "See [E9].")


FAILING: dict[str, tuple[str, Callable[[ExplainOut, CoachFacts], ExplainOut]]] = {
    "names": ("disallowed_name", _fail_names),
    "numbers": ("unknown_number", _fail_numbers),
    "band": ("band_mismatch", _fail_band),
    "words": ("word_limit", _fail_words),
    "jargon": ("jargon", _fail_jargon),
    "feel_cues": ("feel_cue_count", _fail_feel_cues),
    "evidence": ("unknown_evidence_id", _fail_evidence),
}

OBSERVATION_FAILING: dict[str, tuple[str, ObservationOut]] = {
    "names": ("disallowed_name", ObservationOut(text="Your hips sway. Try the Alignment stick at the trail hip.")),
    "other_measurement": (
        "disallowed_name",
        ObservationOut(text="Your Hip movement toward the ball also looked off."),
    ),
    "numbers": ("unknown_number", ObservationOut(text="Trail-hip line change in the backswing: 7°.")),
    "words": ("word_limit", ObservationOut(text=" ".join(["hips"] * 151))),
    "jargon": ("jargon", ObservationOut(text="Your pelvic thrust moved away from the target.")),
    "evidence": ("unknown_evidence_id", ObservationOut(text="Your hips moved [E9].")),
}


@pytest.mark.parametrize("name", list(SM7))
def test_every_fixture_has_a_passing_explanation(name: str) -> None:
    result = check(PASSING[name], facts_for(name))
    assert result.passed, result.violations
    assert result.violations == []


@pytest.mark.parametrize("rule", list(FAILING))
@pytest.mark.parametrize("name", list(SM7))
def test_every_fixture_fails_each_explanation_rule(name: str, rule: str) -> None:
    facts = facts_for(name)
    code, mutate = FAILING[rule]
    result = check(mutate(PASSING[name], facts), facts)
    assert not result.passed
    assert code in codes(result), result.violations


def test_failing_rules_cover_every_explanation_rule_and_code() -> None:
    assert len(FAILING) == len(GROUNDING_RULES["explanation"])
    assert {code for code, _ in FAILING.values()} == {
        "disallowed_name", "unknown_number", "band_mismatch", "word_limit", "jargon", "feel_cue_count",
        "unknown_evidence_id",
    }  # fmt: skip


def test_the_observation_fixture_passes_and_fails_each_observation_rule() -> None:
    facts = facts_for("no_fault_with_observation")
    assert check(OBSERVATION_PASSING, facts, "observation").passed
    template = ObservationOut(text=rules().observations["trail_hip_sway"].template)
    assert check(template, facts, "observation").passed
    for rule, (code, out) in OBSERVATION_FAILING.items():
        result = check(out, facts, "observation")
        assert not result.passed and code in codes(result), (rule, result.violations)
    covered = {code for code, _ in OBSERVATION_FAILING.values()}
    assert covered == {"disallowed_name", "unknown_number", "word_limit", "jargon", "unknown_evidence_id"}
    assert len(GROUNDING_RULES["observation"]) == len(covered)


# --- The I/O matrix ----------------------------------------------------------------------------


def test_allowed_names_pass() -> None:
    out = ExplainOut(
        body="Early extension, from Restricted hip rotation. Do the Wall drill and the 90/90 hip rotation.",
        feel_cues=[cue("early_extension")],
    )
    assert check(out, facts_for("ee_high")).passed


@pytest.mark.parametrize(
    "name", ["Loss of posture", "Weak hip hinge or tight hamstrings", "Alignment-stick head drill",
             "Hip-hinge / hamstring mobility", "Over the top", "over THE top"],
)  # fmt: skip
def test_disallowed_names_fail(name: str) -> None:
    out = ExplainOut(body=f"Early extension. Also {name}.", feel_cues=[cue("early_extension")])
    result = check(out, facts_for("ee_high"))
    assert codes(result) == {"disallowed_name"}, result.violations


def test_a_feel_cue_naming_a_disallowed_name_fails() -> None:
    facts = facts_for("ee_high")
    bad_cue = ExplainOut(
        body="Early extension.", feel_cues=[FeelCue(fault_key="early_extension", text="Not Over the top.")]
    )
    assert "disallowed_name" in codes(check(bad_cue, facts))


def test_observation_text_is_checked_separately_with_kind_observation() -> None:
    facts = build_coach_facts(
        build_result({"early_extension": ("verified", "high")}, observation="trail_hip_sway"), rules()
    )
    text = "Your hips move away from the target. Try the Wall drill."
    out = ExplainOut(body="Early extension.", feel_cues=[cue("early_extension")], observation_text=text)
    assert check(out, facts).passed
    assert "disallowed_name" in codes(check(ObservationOut(text=text), facts, "observation"))


def test_observation_kind_without_an_observation_in_the_facts_fails() -> None:
    result = check(ObservationOut(text="Your hips move."), facts_for("ee_high"), "observation")
    assert not result.passed
    assert [(v.code, v.detail) for v in result.violations] == [("disallowed_name", "no observation in the analysis")]


@pytest.mark.parametrize("variant", ["Pump drills", "over-the-top", "Over-the top"])
def test_name_variants_hyphen_and_plural_fail(variant: str) -> None:
    out = ExplainOut(body=f"Early extension. Also {variant}.", feel_cues=[cue("early_extension")])
    result = check(out, facts_for("ee_high"))
    assert codes(result) == {"disallowed_name"}, result.violations


@pytest.mark.parametrize("variant", ["kinematic sequences", "kinematic-sequence", "pelvic thrusts"])
def test_jargon_variants_hyphen_and_plural_fail(variant: str) -> None:
    out = ExplainOut(body=f"Early extension, {variant}.", feel_cues=[cue("early_extension")])
    assert codes(check(out, facts_for("ee_high"))) == {"jargon"}


def test_unknown_number_detail_is_fixed_point() -> None:
    result = check(
        ExplainOut(body="Early extension at 200 ms.", feel_cues=[cue("early_extension")]), facts_for("ee_high")
    )
    assert [v.detail for v in result.violations] == ["200 is not in the analysis"]


@pytest.mark.parametrize("fixture", ["no_fault_with_observation", "no_fault_without_observation"])
def test_no_fault_names_no_rule_table_name_in_any_case(fixture: str) -> None:
    facts = facts_for(fixture)
    assert check(ExplainOut(body="Nothing to fix in this clip."), facts).passed
    for f in rules().faults.values():
        for name in (f.label, f.cause, f.drill.name, f.mobility.name):
            for variant in (name, name.upper(), name.lower()):
                result = check(ExplainOut(body=f"No verified fault found, but {variant}."), facts)
                assert "disallowed_name" in codes(result), variant


def test_numbers_from_displays_and_doses_pass_others_fail() -> None:
    facts = facts_for("ee_high", {"hip_toward_ball": "7% of body height"})
    base = {"feel_cues": [cue("early_extension")]}
    assert check(ExplainOut(body="Early extension: 7% [E3]. Wall drill, 3 × 10.", **base), facts).passed
    for bad in ("12%", "0.93"):
        result = check(ExplainOut(body=f"Early extension: {bad} [E3].", **base), facts)
        assert codes(result) == {"unknown_number"}, (bad, result.violations)


def test_citations_and_t_ms_are_not_numbers() -> None:
    facts = facts_for("ee_high")
    out = ExplainOut(body="Early extension [E3] [E7].", feel_cues=[cue("early_extension")])
    assert check(out, facts).passed
    assert "unknown_number" in codes(check(ExplainOut(body="At 200 ms.", feel_cues=out.feel_cues), facts))


@pytest.mark.parametrize(("word", "ok"), [("medium", True), ("high", False), ("low", False), ("HIGH", False)])
def test_band_word_must_match_the_fault_band(word: str, ok: bool) -> None:
    facts = facts_for("medium_fault")
    out = ExplainOut(body=f"Loss of posture, {word} confidence.", feel_cues=[cue("loss_of_posture")])
    result = check(out, facts)
    assert result.passed is ok
    if not ok:
        assert codes(result) == {"band_mismatch"}


def test_band_word_in_another_sentence_is_not_checked() -> None:
    out = ExplainOut(body="Loss of posture, medium confidence. Keep the club low.", feel_cues=[cue("loss_of_posture")])
    assert check(out, facts_for("medium_fault")).passed


@pytest.mark.parametrize(("n", "ok"), [(150, True), (151, False)])
def test_word_limit(n: int, ok: bool) -> None:
    facts = facts_for("no_fault_without_observation")
    body = " ".join(["word"] * (n - 1)) + " word [E3] × —"
    result = check(ExplainOut(body=body), facts)
    assert result.passed is ok
    if not ok:
        assert codes(result) == {"word_limit"}


def test_word_limit_counts_the_body_only() -> None:
    long_cue = FeelCue(fault_key="early_extension", text=" ".join(["feel"] * 200))
    assert check(ExplainOut(body="Early extension.", feel_cues=[long_cue]), facts_for("ee_high")).passed


def test_jargon_in_body_or_feel_cue_fails() -> None:
    facts = facts_for("ee_high")
    body = ExplainOut(body="Early extension and your KINEMATIC sequence.", feel_cues=[cue("early_extension")])
    assert codes(check(body, facts)) == {"jargon"}
    in_cue = ExplainOut(
        body="Early extension.", feel_cues=[FeelCue(fault_key="early_extension", text="Feel the kinematic SEQUENCE.")]
    )
    assert codes(check(in_cue, facts)) == {"jargon"}


@pytest.mark.parametrize(
    ("keys", "ok"),
    [([], False), (["early_extension"], True), (["early_extension", "early_extension"], False),
     (["early_extension", "loss_of_posture"], False)],
)  # fmt: skip
def test_feel_cues_exactly_one_per_verified_fault(keys: list[str], ok: bool) -> None:
    out = ExplainOut(body="Early extension.", feel_cues=[FeelCue(fault_key=k, text="Feel it.") for k in keys])
    result = check(out, facts_for("ee_high"))
    assert result.passed is ok
    if not ok:
        assert codes(result) == {"feel_cue_count"}


def test_no_fault_needs_no_feel_cue() -> None:
    facts = facts_for("no_fault_without_observation")
    assert check(ExplainOut(body=NO_FAULT_LINE), facts).passed
    with_cue = ExplainOut(body=NO_FAULT_LINE, feel_cues=[FeelCue(fault_key="early_extension", text="Feel it.")])
    assert codes(check(with_cue, facts)) == {"feel_cue_count"}


def test_unknown_evidence() -> None:
    facts = facts_for("ee_high")
    base = {"body": "Early extension.", "feel_cues": [cue("early_extension")]}
    in_text = ExplainOut(**{**base, "body": "Early extension [E9]."})
    in_based_on = ExplainOut(**base, based_on=[BasedOnEvidence(type="evidence", id="E9")])
    bad_fact = ExplainOut(**base, based_on=[BasedOnFact(type="fact", key="foo")])
    for out in (in_text, in_based_on, bad_fact):
        assert codes(check(out, facts)) == {"unknown_evidence_id"}, out
    good = ExplainOut(
        **base,
        based_on=[BasedOnEvidence(type="evidence", id="E7")]
        + [BasedOnFact(type="fact", key=k) for k in ("drill", "mobility", "observation", "rule_table", "explanation")],
    )
    assert check(good, facts).passed


@pytest.mark.parametrize("kind", ["foo", "chats", ""])
def test_unknown_kind_raises(kind: str) -> None:
    with pytest.raises(ValueError, match="kind"):
        grounding_check(PASSING["ee_high"], facts_for("ee_high"), kind)


def test_wrong_output_type_raises() -> None:
    facts = facts_for("no_fault_with_observation")
    with pytest.raises(TypeError):
        grounding_check(OBSERVATION_PASSING, facts, "explanation")
    with pytest.raises(TypeError):
        grounding_check(PASSING["no_fault_with_observation"], facts, "observation")
    with pytest.raises(TypeError):  # Story 6.2: `chat` is a kind now and checks a `ChatOut`
        grounding_check(PASSING["no_fault_with_observation"], facts, "chat")


# --- Logging -----------------------------------------------------------------------------------


def test_a_failed_check_logs_codes_kind_and_analysis_id_never_the_text(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="app.coach.grounding")
    secret = "Unmistakable secret phrase about the Pump drill"
    out = ExplainOut(body=f"{secret}, 12% [E9].")
    result = grounding_check(out, facts_for("ee_high"), "explanation", analysis_id="a1b2c3")
    assert not result.passed
    records = [r for r in caplog.records if r.name == "app.coach.grounding"]
    assert len(records) == 1
    line = records[0].getMessage()
    assert "kind=explanation" in line and "analysis_id=a1b2c3" in line
    for code in codes(result):
        assert code in line
    assert "secret" not in caplog.text and "Pump drill" not in caplog.text and "12%" not in caplog.text


def test_a_passing_check_logs_nothing(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="app.coach.grounding")
    assert grounding_check(PASSING["ee_high"], facts_for("ee_high"), "explanation").passed
    assert [r for r in caplog.records if r.name == "app.coach.grounding"] == []


def test_analysis_id_may_be_none(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="app.coach.grounding")
    grounding_check(ExplainOut(body="[E9]"), facts_for("no_fault_without_observation"), "explanation")
    assert "analysis_id=None" in caplog.text
