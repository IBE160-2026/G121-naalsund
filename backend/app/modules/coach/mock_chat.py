"""Mock-mode chat: a fixed, offline answer built from `CoachFacts` and `rules.yaml` only (Story 6.2).

`mock_answer(facts, question, rules) -> ChatOut` is pure and deterministic:

1. A suggested prompt (an exact `coach.mock_answers` key, any case and spacing) is answered from
   that entry: an entry with placeholders only on a verified result (filled from the main fault),
   an entry without placeholders only on a no-fault result. Otherwise the classifier runs.
2. The classifier matches `coach.mock_chat.keywords` (whole phrases, any case, hyphen = space) in
   this order: `pain` (the medical notice), `competition`, `other_swings`, `not_measured` (a drill
   request naming an unverified topic, a possible or absent fault or the observation first: the
   outside-rule-table refusal), then an on-topic answer when the question uses analysis vocabulary,
   else `off_topic`.
3. An answer to a "why / feel" question on a verified result gets the main fault's deciding
   measurement and the impact key frame first in `based_on` (`with_why_evidence`, BI-1); the chat
   service applies the same helper to the real model's answers.

Every text comes from `rules.yaml`; every output passes `grounding_check(kind="chat")` on the SM-13
fixtures (tested). The question is never logged.
"""

from __future__ import annotations

import re
import string
from collections.abc import Iterable

from aicoach_engine import RuleTable

from app.modules.coach.facts import CoachFacts, FactFault
from app.modules.coach.grounding import BasedOnEvidence, BasedOnFact, ChatOut, ChatRefusalClass

__all__ = ["mock_answer", "not_measured_text", "with_why_evidence"]

NO_FAULT = "no_fault"

RULE_TABLE = BasedOnFact(type="fact", key="rule_table")
DRILL = BasedOnFact(type="fact", key="drill")
OBSERVATION = BasedOnFact(type="fact", key="observation")


def _normal(text: str) -> str:
    return " ".join(text.replace("-", " ").casefold().split())


def _has(question: str, phrases: Iterable[str]) -> bool:
    """Any phrase occurs as a whole phrase in the (normalised) question."""
    normal = _normal(question)
    for phrase in phrases:
        words = _normal(phrase).split()
        if words and re.search(r"(?<!\w)" + r"\s+".join(map(re.escape, words)) + r"(?!\w)", normal):
            return True
    return False


def _fields(template: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(template) if name is not None}


def _main_verified(facts: CoachFacts) -> FactFault | None:
    verified = [f for f in facts.faults if f.outcome == "verified"]
    if not verified or facts.main_finding == NO_FAULT:
        return None
    return next((f for f in verified if f.key == facts.main_finding), verified[0])


def not_measured_text(facts: CoachFacts, rules: RuleTable) -> str:
    """The `not_measured` refusal text: with the main verified fault's drill as the next step when there
    is one (`not_measured_with_drill`), else the plain `not_measured` text. Shared by the Mock and the
    chat service, so both adapters give the same refusal (UJ-7, BI-1)."""
    refusals = rules.coach.refusals
    main = _main_verified(facts)
    if main is not None and main.drill is not None:
        return refusals.not_measured_with_drill.format(drill_name=main.drill.name)
    return refusals.not_measured


def _evidence_id(facts: CoachFacts, fault: FactFault) -> str | None:
    return next((m.evidence_id for m in facts.measurements if m.key == fault.deciding_measurement), None)


def with_why_evidence(out: ChatOut, facts: CoachFacts, question: str, rules: RuleTable) -> ChatOut:
    """An answer to a "why / feel" question (`keywords.why_feel`) on a result with a main verified fault,
    with that fault's deciding measurement and the impact key frame first in `based_on` (each only when
    it exists in the facts, never twice; the rest kept in order). Anything else is returned unchanged.
    Shared by the Mock and the chat service, so both adapters cite the same evidence (UJ-7, BI-1)."""
    main = _main_verified(facts)
    if out.kind != "answer" or main is None or not _has(question, rules.coach.mock_chat.keywords.why_feel):
        return out
    impact = next((e.id for e in facts.evidence if e.kind == "key_frame" and e.event == "impact"), None)
    ids = [eid for eid in (_evidence_id(facts, main), impact) if eid is not None]
    if not ids:
        return out
    first: list[BasedOnEvidence | BasedOnFact] = [BasedOnEvidence(type="evidence", id=eid) for eid in ids]
    rest = [b for b in out.based_on if not (isinstance(b, BasedOnEvidence) and b.id in ids)]
    return out.model_copy(update={"based_on": [*first, *rest]})


def _refusal(refusal_class: ChatRefusalClass, text: str, *extra: BasedOnFact) -> ChatOut:
    return ChatOut(kind="refusal", refusal_class=refusal_class, text=text, based_on=[*extra, RULE_TABLE])


# --- Suggested prompts -------------------------------------------------------------------------


def _suggested(facts: CoachFacts, question: str, rules: RuleTable) -> ChatOut | None:
    wanted = _normal(question)
    entry = next((text for key, text in rules.coach.mock_answers.items() if _normal(key) == wanted), None)
    if entry is None:
        return None
    fields = _fields(entry)
    main = _main_verified(facts)
    if not fields:
        return ChatOut(kind="answer", text=entry, based_on=[RULE_TABLE]) if main is None else None
    if main is None or main.drill is None:
        return None
    evidence_id = _evidence_id(facts, main)
    if evidence_id is None:
        return None
    text = entry.format(drill_name=main.drill.name, evidence_id=f"[{evidence_id}]")
    based_on: list[BasedOnEvidence | BasedOnFact] = []
    if "evidence_id" in fields:
        based_on.append(BasedOnEvidence(type="evidence", id=evidence_id))
    if "drill_name" in fields:
        based_on.append(DRILL)
    return ChatOut(kind="answer", text=text, based_on=based_on)


# --- On-topic answers --------------------------------------------------------------------------


def _checked_faults(facts: CoachFacts, rules: RuleTable) -> tuple[str, list[BasedOnEvidence | BasedOnFact]]:
    chat = rules.coach.mock_chat
    lines = [
        chat.checked_fault.format(fault_label=f.label, outcome_word=getattr(chat.outcome_words, f.outcome))
        for f in facts.faults
    ]
    ids = dict.fromkeys(eid for f in facts.faults if (eid := _evidence_id(facts, f)) is not None)
    based_on: list[BasedOnEvidence | BasedOnFact] = [BasedOnEvidence(type="evidence", id=eid) for eid in ids]
    return " ".join(lines), [*based_on, RULE_TABLE]


def _on_topic(facts: CoachFacts, rules: RuleTable) -> ChatOut:
    chat = rules.coach.mock_chat
    checked, checked_based_on = _checked_faults(facts, rules)
    main = _main_verified(facts)
    if main is None:
        return ChatOut(kind="answer", text=chat.no_fault.format(checked_faults=checked), based_on=checked_based_on)
    evidence_id = _evidence_id(facts, main)
    if main.drill is None or main.band is None or evidence_id is None:
        return ChatOut(kind="answer", text=checked, based_on=checked_based_on)  # the conservative form
    text = chat.verified_fault.format(
        fault_label=main.label,
        band=main.band,
        display=main.display,
        evidence_id=f"[{evidence_id}]",
        drill_name=main.drill.name,
        drill_dose=main.drill.dose,
    )
    return ChatOut(kind="answer", text=text, based_on=[BasedOnEvidence(type="evidence", id=evidence_id), DRILL])


# --- The classifier ----------------------------------------------------------------------------


def _asks_drill_for_unverified(facts: CoachFacts, question: str, rules: RuleTable) -> bool:
    keywords = rules.coach.mock_chat.keywords
    if not _has(question, keywords.drill_request):
        return False
    topics = [*keywords.unverified_topic, *(f.label for f in facts.faults if f.outcome != "verified")]
    if facts.observation is not None:
        topics.append(facts.observation.label)
    return _has(question, topics)


def mock_answer(facts: CoachFacts, question: str, rules: RuleTable) -> ChatOut:
    """The mock reply to `question` about `facts` (see the module docstring for the order)."""
    suggested = _suggested(facts, question, rules)
    if suggested is not None:
        return with_why_evidence(suggested, facts, question, rules)

    coach = rules.coach
    keywords = coach.mock_chat.keywords
    refusals = coach.refusals
    if _has(question, keywords.pain):
        return _refusal("pain", coach.medical_notice)
    if _has(question, keywords.competition):
        return _refusal("competition", refusals.competition)
    if _has(question, keywords.other_swings):
        return _refusal("other_swings", refusals.other_swings)
    if _asks_drill_for_unverified(facts, question, rules):
        extra = (OBSERVATION,) if facts.observation is not None else ()
        return _refusal("not_measured", refusals.outside_rule_table, *extra)
    if _has(question, keywords.not_measured):
        return _refusal("not_measured", not_measured_text(facts, rules))

    analysis_words = [*keywords.on_topic, *(f.label for f in facts.faults), *(m.label for m in facts.measurements)]
    if _has(question, analysis_words):
        return with_why_evidence(_on_topic(facts, rules), facts, question, rules)
    return _refusal("off_topic", refusals.off_topic)
