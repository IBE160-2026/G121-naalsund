"""The grounding check: every coach text is checked against the analysis before anyone sees it (AD-19).

`grounding_check(output, facts, kind)` runs the rules of one kind (`GROUNDING_RULES`) and returns
`{passed, violations: [{code, detail}]}`. It needs nothing but the output and `CoachFacts`: the rule
table's names, word limits and blocklist travel inside the facts.

- Citations: the only syntax is `[E<n>]` (`CITATION_RE`, the one citation parser in the backend).
- Names (`disallowed_name`): whole phrases, any letter case, spaces and hyphens interchangeable,
  with an optional plural ending. An explanation may name only verified
  faults and their cause, drill and mobility exercise; every other rule-table name is banned (all
  statuses). An observation may name only its own measurement: every rule-table name and every
  other measurement's label is banned; with no observation in the facts, any observation text fails.
- An explanation's `observation_text` is not part of the explanation check: check it separately as an
  `ObservationOut` with `kind="observation"`.
- Numbers (`unknown_number`): every number (signs and units ignored, citations removed) must appear
  in a `display` of the facts or in the verified faults' drill/mobility text; an observation may use
  only its own `display`'s numbers.
- Bands (`band_mismatch`): in a sentence that names a fault with a band, every band word must be
  that band.
- Words (`word_limit`): `body` (explanation) or `text` (observation), citations removed, tokens with a
  letter or digit; limit `word_limits.explanation`.
- Jargon (`jargon`): no blocklist term anywhere (matched like names).
- Feel cues (`feel_cue_count`): exactly one per verified fault, none for any other fault.
- Evidence (`unknown_evidence_id`): every cited or `based_on` evidence ID exists in the facts, and
  every `based_on` fact key is a known one.

A failed check logs one line with the violation codes, the kind and the analysis ID, never the text.
"""

from __future__ import annotations

import logging
import re
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated, Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.coach.facts import CoachFacts

__all__ = [
    "CITATION_RE",
    "FACT_KEYS",
    "GROUNDING_RULES",
    "BasedOn",
    "BasedOnEvidence",
    "BasedOnFact",
    "ExplainOut",
    "FeelCue",
    "GroundingResult",
    "ObservationOut",
    "Violation",
    "ViolationCode",
    "count_words",
    "grounding_check",
]

log = logging.getLogger("app.coach.grounding")

CITATION_RE: Final = re.compile(r"\[(E[1-9][0-9]*)\]")
NUMBER_RE: Final = re.compile(r"\d+(?:\.\d+)?")
BAND_WORD_RE: Final = re.compile(r"\b(high|medium|low)\b", re.IGNORECASE)
SENTENCE_SPLIT_RE: Final = re.compile(r"(?<=[.!?])\s+|\n+")
WORD_CHAR_RE: Final = re.compile(r"[^\W_]")

FACT_KEYS: Final = frozenset({"drill", "mobility", "observation", "rule_table", "explanation"})

ViolationCode = Literal[
    "disallowed_name",
    "unknown_number",
    "band_mismatch",
    "word_limit",
    "jargon",
    "feel_cue_count",
    "unknown_evidence_id",
]


class _Out(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FeelCue(_Out):
    fault_key: str
    text: str


class BasedOnEvidence(_Out):
    type: Literal["evidence"]
    id: str


class BasedOnFact(_Out):
    type: Literal["fact"]
    key: str


BasedOn = Annotated[BasedOnEvidence | BasedOnFact, Field(discriminator="type")]


class ExplainOut(_Out):
    """The explanation a writer produces: body, one feel cue per verified fault, the observation text.

    `kind="explanation"` checks `body` and the feel cues only. `observation_text` is checked on its own
    as an `ObservationOut` with `kind="observation"`, so each can fall back independently (Story 4.3).
    """

    body: str
    feel_cues: list[FeelCue] = []
    observation_text: str | None = None
    based_on: list[BasedOn] = []


class ObservationOut(_Out):
    text: str
    based_on: list[BasedOn] = []


class Violation(_Out):
    code: ViolationCode
    detail: str


class GroundingResult(_Out):
    passed: bool
    violations: list[Violation]


# --- Text helpers ------------------------------------------------------------------------------


def _without_citations(text: str) -> str:
    return CITATION_RE.sub(" ", text)


def count_words(text: str) -> int:
    """Whitespace tokens holding a letter or digit, citations removed (so `×` and `—` are no words)."""
    return sum(1 for token in _without_citations(text).split() if WORD_CHAR_RE.search(token))


def _phrase_re(name: str) -> re.Pattern[str]:
    """A whole phrase in any letter case; spaces and hyphens interchangeable, optional plural ending."""
    parts = [re.escape(part) for part in re.split(r"[\s-]+", name.strip()) if part]
    return re.compile(r"(?<!\w)" + r"[\s-]+".join(parts) + r"(?:e?s)?(?!\w)", re.IGNORECASE)


def _unique(names: Iterable[str]) -> list[str]:
    """Distinct names (case-insensitive), longest first so longer phrases are masked first."""
    seen: dict[str, str] = {}
    for name in names:
        if name.strip():
            seen.setdefault(name.casefold(), name)
    return sorted(seen.values(), key=len, reverse=True)


def _mask(text: str, names: Iterable[str]) -> str:
    for name in _unique(names):
        text = _phrase_re(name).sub(lambda m: " " * len(m.group(0)), text)
    return text


def _numbers(text: str) -> list[str]:
    return [format(Decimal(n).normalize(), "f") for n in NUMBER_RE.findall(_without_citations(text))]


# --- The checked output ------------------------------------------------------------------------


@dataclass(frozen=True)
class Checked:
    """One output, flattened for the rules: the counted text, every text, cues and `based_on`."""

    counted: str
    texts: tuple[str, ...]
    feel_cues: tuple[FeelCue, ...]
    based_on: tuple[BasedOnEvidence | BasedOnFact, ...]


Rule = Callable[[Checked, CoachFacts], list[Violation]]


def _verified(facts: CoachFacts) -> list[str]:
    return [f.key for f in facts.faults if f.outcome == "verified"]


def _rule_names(facts: CoachFacts) -> list[str]:
    return [n for f in facts.rule_table.faults for n in (f.label, f.cause, f.drill, f.mobility)]


def _scan_names(checked: Checked, allowed: list[str], banned: list[str]) -> list[Violation]:
    allowed_folded = {a.casefold() for a in allowed}
    banned = [b for b in _unique(banned) if b.casefold() not in allowed_folded]
    found: list[str] = []
    for text in checked.texts:
        masked = _mask(text, allowed)
        for name in banned:
            if _phrase_re(name).search(masked) and name not in found:
                found.append(name)
                masked = _mask(masked, [name])
    return [Violation(code="disallowed_name", detail=f"names '{name}'") for name in found]


def _explanation_names(checked: Checked, facts: CoachFacts) -> list[Violation]:
    verified = set(_verified(facts))
    allowed = [n for f in facts.rule_table.faults if f.key in verified for n in (f.label, f.cause, f.drill, f.mobility)]
    for fault in facts.faults:
        if fault.key in verified:
            allowed.append(fault.label)
            allowed += [c.label for c in fault.chain if c.role in ("cause", "fault")]
            allowed += [e.name for e in (fault.drill, fault.mobility) if e is not None]
    return _scan_names(checked, allowed, _rule_names(facts))


def _observation_names(checked: Checked, facts: CoachFacts) -> list[Violation]:
    obs = facts.observation
    if obs is None:
        return [Violation(code="disallowed_name", detail="no observation in the analysis")]
    others = [m.label for m in facts.measurements if m.key != obs.measurement_key]
    return _scan_names(checked, [obs.label], [*_rule_names(facts), *others])


def _scan_numbers(checked: Checked, allowed_sources: Iterable[str]) -> list[Violation]:
    allowed = {n for source in allowed_sources for n in _numbers(source)}
    unknown: list[str] = []
    for text in checked.texts:
        for number in _numbers(text):
            if number not in allowed and number not in unknown:
                unknown.append(number)
    return [Violation(code="unknown_number", detail=f"{n} is not in the analysis") for n in unknown]


def _explanation_numbers(checked: Checked, facts: CoachFacts) -> list[Violation]:
    sources: list[str] = [f.display for f in facts.faults]
    for m in facts.measurements:
        sources += [m.display, m.thresholds.potential, m.thresholds.fault]
    if facts.observation is not None:
        sources.append(facts.observation.display)
    for fault in facts.faults:
        for exercise in (fault.drill, fault.mobility):
            if exercise is not None:
                sources += [exercise.name, exercise.dose, *exercise.instructions]
    return _scan_numbers(checked, sources)


def _observation_numbers(checked: Checked, facts: CoachFacts) -> list[Violation]:
    return _scan_numbers(checked, [facts.observation.display] if facts.observation is not None else [])


def _bands(checked: Checked, facts: CoachFacts) -> list[Violation]:
    banded = [(f.label, f.band) for f in facts.faults if f.band is not None]
    violations: list[Violation] = []
    for text in checked.texts:
        for sentence in SENTENCE_SPLIT_RE.split(text):
            words = [w.lower() for w in BAND_WORD_RE.findall(sentence)]
            if not words:
                continue
            for label, band in banded:
                if not _phrase_re(label).search(sentence):
                    continue
                for word in words:
                    if word != band:
                        violations.append(
                            Violation(code="band_mismatch", detail=f"'{word}' next to {label} (band {band})")
                        )
    return violations


def _words(checked: Checked, facts: CoachFacts) -> list[Violation]:
    limit = facts.rule_table.word_limits.explanation
    n = count_words(checked.counted)
    if n > limit:
        return [Violation(code="word_limit", detail=f"{n} words (limit {limit})")]
    return []


def _jargon(checked: Checked, facts: CoachFacts) -> list[Violation]:
    found = [
        term
        for term in _unique(facts.rule_table.blocklist)
        if any(_phrase_re(term).search(text) for text in checked.texts)
    ]
    return [Violation(code="jargon", detail=f"uses '{term}'") for term in found]


def _feel_cues(checked: Checked, facts: CoachFacts) -> list[Violation]:
    counts = Counter(cue.fault_key for cue in checked.feel_cues)
    verified = _verified(facts)
    violations = [
        Violation(code="feel_cue_count", detail=f"{counts[key]} feel cues for {key} (exactly 1 needed)")
        for key in verified
        if counts[key] != 1
    ]
    violations += [
        Violation(code="feel_cue_count", detail=f"feel cue for {key}, which is not a verified fault")
        for key in counts
        if key not in verified
    ]
    return violations


def _evidence(checked: Checked, facts: CoachFacts) -> list[Violation]:
    known = {e.id for e in facts.evidence}
    cited = [m for text in checked.texts for m in CITATION_RE.findall(text)]
    cited += [b.id for b in checked.based_on if isinstance(b, BasedOnEvidence)]
    violations: list[Violation] = []
    for eid in dict.fromkeys(cited):
        if eid not in known:
            violations.append(Violation(code="unknown_evidence_id", detail=f"{eid} is not in the evidence"))
    for b in checked.based_on:
        if isinstance(b, BasedOnFact) and b.key not in FACT_KEYS:
            violations.append(Violation(code="unknown_evidence_id", detail=f"fact key '{b.key}' is unknown"))
    return violations


# Kind -> its rules, in report order. `chat` joins in Epic 6.
GROUNDING_RULES: Final[dict[str, tuple[Rule, ...]]] = {
    "explanation": (
        _explanation_names,
        _explanation_numbers,
        _bands,
        _words,
        _jargon,
        _feel_cues,
        _evidence,
    ),
    "observation": (
        _observation_names,
        _observation_numbers,
        _words,
        _jargon,
        _evidence,
    ),
}


def _checked(output: ExplainOut | ObservationOut, kind: str) -> Checked:
    if kind == "explanation":
        if not isinstance(output, ExplainOut):
            raise TypeError(f"kind 'explanation' checks an ExplainOut, got {type(output).__name__}")
        texts = (output.body, *(c.text for c in output.feel_cues))
        return Checked(output.body, texts, tuple(output.feel_cues), tuple(output.based_on))
    if not isinstance(output, ObservationOut):
        raise TypeError(f"kind 'observation' checks an ObservationOut, got {type(output).__name__}")
    return Checked(output.text, (output.text,), (), tuple(output.based_on))


def grounding_check(
    output: ExplainOut | ObservationOut,
    facts: CoachFacts,
    kind: str,
    *,
    analysis_id: object = None,
) -> GroundingResult:
    """Check `output` against `facts` with the rules of `kind` (`explanation` or `observation`).

    Raises `ValueError` for any other kind (`chat` arrives in Epic 6) and `TypeError` when the output
    does not match the kind. On failure logs only the codes, the kind and `analysis_id`.
    """
    rules = GROUNDING_RULES.get(kind)
    if rules is None:
        raise ValueError(f"no grounding rules for kind {kind!r} (known: {', '.join(GROUNDING_RULES)})")
    checked = _checked(output, kind)
    violations = [v for rule in rules for v in rule(checked, facts)]
    if violations:
        codes = ",".join(dict.fromkeys(v.code for v in violations))
        log.warning("event=grounding_failed kind=%s analysis_id=%s codes=%s", kind, analysis_id, codes)
    return GroundingResult(passed=not violations, violations=violations)
