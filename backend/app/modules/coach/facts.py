"""`CoachFacts`: the only view of an analysis the language model and the grounding check get (AD-19, NFR-9).

`build_coach_facts(result, rules)` projects a stored `AnalysisResult` and the loaded `RuleTable`
into plain coaching facts: faults with their bands, chain and practice, measurements with their
`display` strings, the observation, the evidence index and the rule table's names and coach limits.
Every model forbids extra fields, and nothing personal or file-like is ever copied: no user, clip or
analysis ID, no path, file name, URL or image (key frames are left out entirely).

For chat (Story 6.2) each measurement also carries the ID of its measurement evidence item and the
facts carry the stored explanation text (`None` while the explanation is being written). `ChatInput`
is the whole chat request: the facts, the prior turns (role + text only) and the question.

`rule_table` is rule-table copy, not personal data: the grounding check needs every rule-table name
(FR-14 bans unverified faults' causes and drills, which the result does not carry) and the coach
word limits and blocklist.
"""

from __future__ import annotations

from typing import Literal

from aicoach_engine import AnalysisResult, RuleTable
from aicoach_engine.result import Exercise, MeasurementItem
from aicoach_engine.rules import Band, MeasurementKey, Outcome, SwingEvent
from pydantic import BaseModel, ConfigDict

__all__ = [
    "ChatInput",
    "ChatTurn",
    "CoachFacts",
    "FactChainLink",
    "FactEvidence",
    "FactExercise",
    "FactFault",
    "FactMeasurement",
    "FactObservation",
    "FactRuleTable",
    "FactThresholds",
    "FactWordLimits",
    "RuleTableFault",
    "build_coach_facts",
]

CANNOT_ANALYSE = "cannot_analyse"


class _Facts(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class FactExercise(_Facts):
    name: str
    dose: str
    instructions: list[str]


class FactChainLink(_Facts):
    role: Literal["cause", "mechanism", "fault"]
    label: str
    likely: bool
    evidence_ids: list[str]


class FactFault(_Facts):
    key: str
    label: str
    outcome: Outcome
    band: Band | None
    deciding_measurement: MeasurementKey
    display: str
    chain: list[FactChainLink]
    drill: FactExercise | None
    mobility: FactExercise | None


class FactThresholds(_Facts):
    potential: str
    fault: str


class FactMeasurement(_Facts):
    key: MeasurementKey
    label: str
    display: str
    band: Band
    thresholds: FactThresholds
    evidence_id: str | None


class FactObservation(_Facts):
    measurement_key: MeasurementKey
    label: str
    display: str
    template_text: str
    band: Literal["low"]


class FactEvidence(_Facts):
    id: str
    kind: Literal["key_frame", "measurement"]
    label: str
    measurement_key: MeasurementKey | None
    event: SwingEvent | None
    t_ms: float | None


class RuleTableFault(_Facts):
    key: str
    label: str
    cause: str
    drill: str
    mobility: str


class FactWordLimits(_Facts):
    explanation: int
    chat: int


class FactRuleTable(_Facts):
    faults: list[RuleTableFault]
    word_limits: FactWordLimits
    blocklist: list[str]


class CoachFacts(_Facts):
    main_finding: str
    faults: list[FactFault]
    measurements: list[FactMeasurement]
    observation: FactObservation | None
    evidence: list[FactEvidence]
    rule_table: FactRuleTable
    explanation: str | None


class ChatTurn(_Facts):
    """One prior chat turn: who spoke and what was said, nothing else."""

    role: Literal["player", "coach"]
    text: str


class ChatInput(_Facts):
    """Everything a chat answer may be built from: the facts, the prior turns and the question (NFR-9)."""

    facts: CoachFacts
    history: list[ChatTurn]
    question: str


def _exercise(exercise: Exercise | None) -> FactExercise | None:
    if exercise is None:
        return None
    return FactExercise(name=exercise.name, dose=exercise.dose, instructions=list(exercise.instructions))


def _measurement(by_key: dict[str, MeasurementItem], key: str, owner: str) -> MeasurementItem:
    try:
        return by_key[key]
    except KeyError:
        raise ValueError(f"{owner}: measurement {key} is not in the result's measurements") from None


def build_coach_facts(result: AnalysisResult, rules: RuleTable) -> CoachFacts:
    """Project `result` and `rules` into `CoachFacts`.

    Raises `ValueError` when the result is not a finished analysis (`main_finding` None or
    `cannot_analyse`), or when a fault's deciding measurement or the observation's measurement is
    missing from `result.measurements`.
    """
    main_finding = result.main_finding
    if main_finding is None or main_finding == CANNOT_ANALYSE:
        raise ValueError(f"not an analysis result: main_finding is {main_finding!r}")
    by_key = {m.key: m for m in result.measurements}
    evidence_ids: dict[str, str] = {}
    for e in result.evidence:
        if e.kind == "measurement" and e.measurement_key is not None:
            evidence_ids.setdefault(e.measurement_key, e.id)

    faults = [
        FactFault(
            key=f.key,
            label=f.label,
            outcome=f.outcome,
            band=f.band,
            deciding_measurement=f.deciding_measurement,
            display=_measurement(by_key, f.deciding_measurement, f"fault {f.key}").display,
            chain=[
                FactChainLink(role=c.role, label=c.label, likely=c.likely, evidence_ids=list(c.evidence_ids))
                for c in f.chain
            ],
            drill=_exercise(f.drill),
            mobility=_exercise(f.mobility),
        )
        for f in result.faults
    ]
    measurements = [
        FactMeasurement(
            key=m.key,
            label=m.label,
            display=m.display,
            band=m.band,
            thresholds=FactThresholds(potential=m.thresholds.potential.display, fault=m.thresholds.fault.display),
            evidence_id=evidence_ids.get(m.key),
        )
        for m in result.measurements
    ]
    observation = None
    if result.observation is not None:
        obs = result.observation
        measured = _measurement(by_key, obs.measurement_key, "observation")
        observation = FactObservation(
            measurement_key=obs.measurement_key,
            label=measured.label,
            display=measured.display,
            template_text=obs.template_text,
            band=obs.band,
        )
    evidence = [
        FactEvidence(id=e.id, kind=e.kind, label=e.label, measurement_key=e.measurement_key, event=e.event, t_ms=e.t_ms)
        for e in result.evidence
    ]
    rule_table = FactRuleTable(
        faults=[
            RuleTableFault(key=key, label=f.label, cause=f.cause, drill=f.drill.name, mobility=f.mobility.name)
            for key, f in rules.faults.items()
        ],
        word_limits=FactWordLimits(explanation=rules.coach.word_limits.explanation, chat=rules.coach.word_limits.chat),
        blocklist=list(rules.coach.blocklist),
    )
    return CoachFacts(
        main_finding=main_finding,
        faults=faults,
        measurements=measurements,
        observation=observation,
        evidence=evidence,
        rule_table=rule_table,
        explanation=result.explanation.text if result.explanation is not None else None,
    )
