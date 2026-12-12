"""Every `rules.yaml` explanation and observation template passes the grounding check (Story 4.1, AD-19).

The template writer's text is the production text: each active fault verified alone, two verified
faults and no fault (with and without the observation), wrapped in `ExplainOut` with the rule-table
feel cue per verified fault. Every `observations` template passes `kind="observation"` on a result
carrying that observation. The mock explanation texts (`coach.mock_explanations`, rendered by
`MockCoachLLM`, Story 4.2) pass on every case too, explanation and observation.
"""

from __future__ import annotations

import re

import pytest
from aicoach_engine import AnalysisResult

from app.modules.coach.facts import build_coach_facts
from app.modules.coach.grounding import ExplainOut, FeelCue, ObservationOut, grounding_check
from app.modules.coach.llm import MockCoachLLM
from app.modules.swings.analysis.explanation import TemplateExplanationWriter
from tests.coach.fixtures import SM7, build_result, rules


def _active() -> list[str]:
    return [key for key, f in rules().faults.items() if f.status == "active"]


def _cases() -> dict[str, AnalysisResult]:
    cases: dict[str, AnalysisResult] = {}
    for key in _active():
        for band in ("high", "medium", "low"):
            cases[f"verified_fault[{key},{band}]"] = build_result({key: ("verified", band)})
    cases["verified_fault[two_verified]"] = SM7["two_verified"]()
    cases["verified_fault[ee_high]"] = SM7["ee_high"]()
    cases["verified_fault[medium_fault]"] = SM7["medium_fault"]()
    cases["no_fault[with_observation]"] = SM7["no_fault_with_observation"]()
    cases["no_fault[without_observation]"] = SM7["no_fault_without_observation"]()
    return cases


CASES = _cases()


@pytest.mark.parametrize("case", list(CASES))
def test_every_explanation_template_passes(case: str) -> None:
    result = CASES[case]
    table = rules()
    rendered = TemplateExplanationWriter(table).render(result)
    verified = [f.key for f in result.faults if f.outcome == "verified"]
    out = ExplainOut(
        body=rendered.explanation_text,
        feel_cues=[FeelCue(fault_key=k, text=table.faults[k].feel_cue) for k in verified],
        observation_text=rendered.observation_text,
    )
    template_key = "coach.templates.no_fault" if result.main_finding == "no_fault" else "coach.templates.verified_fault"
    checked = grounding_check(out, build_coach_facts(result, table), "explanation")
    assert checked.passed, f"{template_key} ({case}) fails grounding: {checked.violations}"


def test_the_no_fault_template_names_no_fault_and_has_no_placeholder() -> None:
    text = rules().coach.templates.no_fault
    assert "{" not in text
    assert (
        text
        == "No verified fault found. None of my three rules fired. That's a real answer, so I won't invent a drill."
    )


@pytest.mark.parametrize("mkey", list(rules().observations))
def test_every_observation_template_passes(mkey: str) -> None:
    result = build_result({}, observation=mkey)
    assert result.observation is not None
    out = ObservationOut(text=result.observation.template_text)
    checked = grounding_check(out, build_coach_facts(result, rules()), "observation")
    assert checked.passed, f"observations.{mkey}.template fails grounding: {checked.violations}"


def test_a_no_fault_template_saying_three_rules_matches_the_rule_table() -> None:
    """FR-9: a status swap must not leave the no-fault copy counting the wrong number of rules."""
    if re.search(r"\bthree\b", rules().coach.templates.no_fault, re.IGNORECASE):
        assert sum(f.status != "reserve" for f in rules().faults.values()) == 3


@pytest.mark.parametrize("case", list(CASES))
def test_every_mock_explanation_passes(case: str) -> None:
    result = CASES[case]
    facts = build_coach_facts(result, rules())
    out = MockCoachLLM(rules()).render(facts)
    mock_key = (
        "coach.mock_explanations.no_fault"
        if result.main_finding == "no_fault"
        else "coach.mock_explanations.verified_fault"
    )
    checked = grounding_check(out, facts, "explanation")
    assert checked.passed, f"{mock_key} ({case}) fails grounding: {checked.violations}"
    if out.observation_text is not None:
        observed = grounding_check(ObservationOut(text=out.observation_text), facts, "observation")
        assert observed.passed, f"mock observation ({case}) fails grounding: {observed.violations}"


def test_a_mock_no_fault_text_saying_three_rules_matches_the_rule_table() -> None:
    if re.search(r"\bthree\b", rules().coach.mock_explanations.no_fault, re.IGNORECASE):
        assert sum(f.status != "reserve" for f in rules().faults.values()) == 3
