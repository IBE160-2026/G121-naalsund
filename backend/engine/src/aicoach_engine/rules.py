"""The rule table: the one loader for `config/rules.yaml` (AR-7, AD-11).

`load_rules(path)` is the only code in `aicoach_engine` that opens or parses the
rule file. Every threshold, fault mapping, guide step, rejection reason and
piece of coaching copy lives in that file; this module only knows its shape.
Any problem (missing file, bad YAML, unknown or misspelt key, failed
cross-check) raises `RulesError` naming the file and the dotted key path, so a
broken file stops the engine instead of producing wrong verdicts.
"""

from __future__ import annotations

import hashlib
import string
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Annotated, Any, Literal

import yaml
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, ValidationError

__all__ = [
    "ALLOWED_PLACEHOLDERS",
    "DEFAULT_RULES_PATH",
    "Outcome",
    "RuleTable",
    "RulesError",
    "load_rules",
    "outcome",
]

# The CLI default after `--rules` and `RULES_PATH`. Relative paths resolve against the current
# working directory, so run the CLI from the repository root or pass `--rules`/`RULES_PATH`.
DEFAULT_RULES_PATH = "config/rules.yaml"

SECTIONS = ("faults", "observations", "confidence", "coach", "guide_steps", "reasons")

# Template path (dotted, `*` matches any key) -> placeholders the template may use.
# Every other string in the table may use none.
ALLOWED_PLACEHOLDERS: dict[str, frozenset[str]] = {
    "coach.fps_warning": frozenset({"fps"}),
    "reasons.fps_below_30.label": frozenset({"fps"}),
    "coach.templates.verified_fault": frozenset(
        {
            "fault_label",
            "cause",
            "mechanism",
            "display",
            "band_phrase",
            "drill_name",
            "mobility_name",
            "evidence_id",
        }
    ),
    "coach.templates.no_fault": frozenset({"checked_faults"}),
    # Mock-mode explanation texts (Story 4.2): same placeholders as the template; `no_fault` takes none.
    "coach.mock_explanations.verified_fault": frozenset(
        {
            "fault_label",
            "cause",
            "mechanism",
            "display",
            "band_phrase",
            "drill_name",
            "mobility_name",
            "evidence_id",
        }
    ),
    "coach.mock_answers.*": frozenset({"drill_name", "evidence_id"}),
    # Mock-mode chat texts (Story 6.2).
    "coach.refusals.not_measured_with_drill": frozenset({"drill_name"}),
    "coach.mock_chat.verified_fault": frozenset(
        {"fault_label", "band", "display", "evidence_id", "drill_name", "drill_dose"}
    ),
    "coach.mock_chat.no_fault": frozenset({"checked_faults"}),
    "coach.mock_chat.checked_fault": frozenset({"fault_label", "outcome_word"}),
}


class RulesError(Exception):
    """The rule file is missing, unreadable or invalid."""

    def __init__(self, path: str | Path, key_path: str, message: str) -> None:
        self.path = str(path)
        self.key_path = key_path
        self.detail = message
        prefix = f"{self.path}: {key_path}: " if key_path else f"{self.path}: "
        super().__init__(prefix + message)


def _not_blank(value: str) -> str:
    if not value.strip():
        raise ValueError("must not be empty")
    return value


Text = Annotated[str, AfterValidator(_not_blank)]
Status = Literal["active", "possible_only", "reserve"]
Direction = Literal["above", "below"]
Unit = Literal["body_height_ratio", "degrees"]
SwingEvent = Literal["address", "top", "impact"]
MeasurementKey = Literal["hip_toward_ball", "posture_angle_change", "hand_path_over_top", "trail_hip_sway"]
Band = Literal["high", "medium", "low"]
Outcome = Literal["verified", "possible", "absent"]
ReasonCode = Literal[
    "not_dtl",
    "body_out_of_frame",
    "club_out_of_frame",
    "fps_below_30",
    "undecodable",
    "no_swing",
    "multiple_swings",
    "too_dark_or_blurred",
    "low_visibility",
    "unclear_events",
    "low_fps",
]
REASON_CODES: tuple[str, ...] = ReasonCode.__args__  # type: ignore[attr-defined]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, allow_inf_nan=False)


class Measurement(_Model):
    key: MeasurementKey
    label: Text
    unit: Unit


class Thresholds(_Model):
    potential: float
    fault: float


class Exercise(_Model):
    name: Text
    dose: Text
    instructions: Annotated[list[Text], Field(min_length=2, max_length=3)]


class Fault(_Model):
    label: Text
    lead: Text  # the coach lead line ("… That's early extension"); the UI adds the band phrase (Story 4.7)
    status: Status
    measurement: Measurement
    thresholds: Thresholds
    direction: Direction
    key_frames: Annotated[list[SwingEvent], Field(min_length=1)]
    cause: Text
    mechanism: Text
    feel_cue: Text
    drill: Exercise
    mobility: Exercise


class Observation(_Model):
    threshold: float
    direction: Direction
    template: Text


class Cutoffs(_Model):
    high: Annotated[float, Field(ge=0, le=1)]
    medium: Annotated[float, Field(ge=0, le=1)]


class BandCutoffs(_Model):
    visibility: Cutoffs
    margin: Cutoffs
    clarity: Cutoffs


class Confidence(_Model):
    reject_below: Annotated[int, Field(gt=0)]
    high_min: Annotated[int, Field(gt=0)]
    caps: dict[str, Band]
    cutoffs: BandCutoffs


class WordLimits(_Model):
    explanation: Annotated[int, Field(gt=0)]
    chat: Annotated[int, Field(gt=0)]


class Refusals(_Model):
    not_measured: Text
    other_swings: Text
    pain: Text
    competition: Text
    off_topic: Text
    outside_rule_table: Text
    not_measured_with_drill: Text  # Story 6.2: `not_measured` with the current drill as the next step
    fallback: Text  # Story 6.3: the fixed refusal after a failed check and one retry


class Templates(_Model):
    verified_fault: Text
    no_fault: Text


class MockExplanations(_Model):
    """The mock adapter's explanation texts (Story 4.2)."""

    verified_fault: Text
    no_fault: Text


NonEmptyTexts = Annotated[list[Text], Field(min_length=1)]


class OutcomeWords(_Model):
    verified: Text
    possible: Text
    absent: Text


class ChatKeywords(_Model):
    """Whole-phrase keyword lists (any case, hyphen = space) for the mock chat classifier (Story 6.2)."""

    pain: NonEmptyTexts
    competition: NonEmptyTexts
    other_swings: NonEmptyTexts
    not_measured: NonEmptyTexts
    drill_request: NonEmptyTexts
    unverified_topic: NonEmptyTexts
    on_topic: NonEmptyTexts
    # BI-1 (UJ-7): a "why / feel" question, answered on a verified result with the deciding
    # measurement and the impact key frame in `based_on` (`mock_chat.with_why_evidence`).
    why_feel: NonEmptyTexts


class MockChat(_Model):
    """The mock adapter's chat answers, outcome words and classifier keywords (Story 6.2)."""

    verified_fault: Text
    no_fault: Text
    checked_fault: Text
    outcome_words: OutcomeWords
    keywords: ChatKeywords


PromptList = Annotated[list[Text], Field(max_length=3)]


class SuggestedPrompts(_Model):
    """The chat's suggested prompts per result type (Story 6.6): at most 3 each, no duplicates, and
    every prompt a `mock_answers` key (cross-checked) so mock mode can always answer it."""

    verified_fault: PromptList
    no_fault: PromptList


class BandPhrases(_Model):
    high: Text
    medium: Text
    low: Text


class UiCopy(_Model):
    no_fault_title: Text
    rejection_title: Text
    unverified_label: Text
    no_drill: Text
    no_observation: Text


class Coach(_Model):
    word_limits: WordLimits
    blocklist: Annotated[list[Text], Field(min_length=1)]
    medical_notice: Text
    refusals: Refusals
    templates: Templates
    mock_explanations: MockExplanations
    suggested_prompts: SuggestedPrompts
    mock_answers: Annotated[dict[Text, Text], Field(min_length=1)]
    mock_chat: MockChat
    ui_copy: UiCopy
    band_phrases: BandPhrases
    fps_warning: Text


class Reason(_Model):
    guide_step: Text
    label: Text
    detail: Text


class RuleTable(_Model):
    """The validated rule table plus the SHA-256 of the file it came from."""

    faults: Annotated[dict[str, Fault], Field(min_length=1)]
    observations: dict[MeasurementKey, Observation]
    confidence: Confidence
    coach: Coach
    guide_steps: Annotated[list[Text], Field(min_length=1)]
    reasons: dict[ReasonCode, Reason]
    rules_hash: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


def outcome(value: float, fault: Fault) -> Outcome:
    """The threshold decision for one fault (FR-9, FR-12): thresholds only, never the band.

    `above`: strictly greater than `fault` -> verified, strictly greater than
    `potential` -> possible, else absent; `below` mirrors it with "strictly less".
    A `possible_only` fault is capped at possible. `reserve` faults are never
    decided or listed; that is the caller's job (`decide.fault_items`).
    """
    t = fault.thresholds
    if fault.direction == "above":
        past_fault, past_potential = value > t.fault, value > t.potential
    else:
        past_fault, past_potential = value < t.fault, value < t.potential
    if past_fault and fault.status != "possible_only":
        return "verified"
    if past_fault or past_potential:
        return "possible"
    return "absent"


def _loc_to_path(loc: tuple[Any, ...]) -> str:
    return ".".join(str(part) for part in loc)


def _normal_prompt(text: str) -> str:
    return " ".join(text.replace("-", " ").casefold().split())


def _cross_check(table: RuleTable) -> list[tuple[str, str]]:
    """Checks that span fields or sections. Returns (key path, message) pairs."""
    problems: list[tuple[str, str]] = []

    measurement_owner: dict[str, str] = {}
    for key, fault in table.faults.items():
        base = f"faults.{key}"
        mkey = fault.measurement.key
        if mkey in measurement_owner:
            problems.append(
                (f"{base}.measurement.key", f"measurement '{mkey}' is already used by fault '{measurement_owner[mkey]}'")
            )
        measurement_owner.setdefault(mkey, key)
        t = fault.thresholds
        if fault.direction == "above" and not t.potential < t.fault:
            problems.append((f"{base}.thresholds", "for direction 'above', potential must be below fault"))
        if fault.direction == "below" and not t.potential > t.fault:
            problems.append((f"{base}.thresholds", "for direction 'below', potential must be above fault"))
        if len(set(fault.key_frames)) != len(fault.key_frames):
            problems.append((f"{base}.key_frames", "key frames must not repeat"))

    for mkey in table.observations:
        owner = measurement_owner.get(mkey)
        if owner is not None and table.faults[owner].status in ("active", "possible_only"):
            problems.append(
                (
                    f"observations.{mkey}",
                    f"measurement belongs to fault '{owner}' with status "
                    f"'{table.faults[owner].status}'; only reserve faults' measurements can be observations",
                )
            )

    for fault_key in table.confidence.caps:
        if fault_key not in table.faults:
            problems.append((f"confidence.caps.{fault_key}", "not a fault key in 'faults'"))
    if table.confidence.high_min < table.confidence.reject_below:
        problems.append(("confidence.high_min", "must not be below reject_below"))
    for name in ("visibility", "margin", "clarity"):
        cut: Cutoffs = getattr(table.confidence.cutoffs, name)
        if not cut.high > cut.medium:
            problems.append((f"confidence.cutoffs.{name}", "high must be greater than medium"))

    # Story 6.6: suggested prompts (compared like the mock classifier: any case, hyphen = space).
    answerable = {_normal_prompt(key) for key in table.coach.mock_answers}
    for kind in ("verified_fault", "no_fault"):
        prompts: list[str] = getattr(table.coach.suggested_prompts, kind)
        seen: set[str] = set()
        for i, prompt in enumerate(prompts):
            base = f"coach.suggested_prompts.{kind}.{i}"
            normal = _normal_prompt(prompt)
            if normal in seen:
                problems.append((base, f"prompt '{prompt}' is listed twice"))
            seen.add(normal)
            if normal not in answerable:
                problems.append((base, f"prompt '{prompt}' has no entry in coach.mock_answers"))

    if len(set(table.guide_steps)) != len(table.guide_steps):
        problems.append(("guide_steps", "guide steps must not repeat"))
    missing = [code for code in REASON_CODES if code not in table.reasons]
    if missing:
        problems.append(("reasons", f"missing reason codes: {', '.join(missing)}"))
    for code, reason in table.reasons.items():
        if reason.guide_step not in table.guide_steps:
            problems.append((f"reasons.{code}.guide_step", f"'{reason.guide_step}' is not in guide_steps"))

    return problems


def _allowed_for(path: str) -> frozenset[str]:
    for pattern, allowed in ALLOWED_PLACEHOLDERS.items():
        if fnmatchcase(path, pattern):
            return allowed
    return frozenset()


def _check_placeholders(node: Any, path: str, problems: list[tuple[str, str]]) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            _check_placeholders(value, f"{path}.{key}" if path else str(key), problems)
    elif isinstance(node, list):
        for i, value in enumerate(node):
            _check_placeholders(value, f"{path}.{i}", problems)
    elif isinstance(node, str):
        allowed = _allowed_for(path)
        try:
            fields = [name for _, name, _, _ in string.Formatter().parse(node) if name is not None]
        except ValueError as exc:
            problems.append((path, f"malformed template: {exc}"))
            return
        for name in fields:
            if name not in allowed:
                shown = ", ".join(sorted(allowed)) or "none"
                problems.append((path, f"placeholder '{{{name}}}' is not allowed here (allowed: {shown})"))


class _DuplicateKeyError(Exception):
    def __init__(self, key_path: str, line: int) -> None:
        super().__init__(key_path)
        self.key_path = key_path
        self.line = line


class _UniqueKeyLoader(yaml.SafeLoader):
    """`yaml.SafeLoader` that refuses a mapping key written twice (instead of keeping the last)."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        seen: set[Any] = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=True)  # type: ignore[no-untyped-call]
            if key in seen:
                raise _DuplicateKeyError(str(key), key_node.start_mark.line + 1)
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


def load_rules(path: str | Path) -> RuleTable:
    """Load, validate and hash the rule table. Raises `RulesError` on any problem."""
    try:
        raw = Path(path).read_bytes()
    except OSError as exc:
        raise RulesError(path, "", f"cannot read rule file: {exc.strerror or exc}") from exc

    try:
        data = yaml.load(raw, Loader=_UniqueKeyLoader)  # noqa: S506 - a SafeLoader subclass
    except _DuplicateKeyError as exc:
        raise RulesError(path, exc.key_path, f"duplicate key (line {exc.line})") from None
    except yaml.YAMLError as exc:
        raise RulesError(path, "", f"invalid YAML: {exc}") from exc

    if not isinstance(data, dict):
        raise RulesError(path, "", "the rule file must be a mapping with the sections " + ", ".join(SECTIONS))
    unknown = [str(k) for k in data if k not in SECTIONS]
    if unknown:
        raise RulesError(path, unknown[0], f"unknown section (allowed: {', '.join(SECTIONS)})")
    absent = [s for s in SECTIONS if s not in data]
    if absent:
        raise RulesError(path, absent[0], "missing section")

    rules_hash = hashlib.sha256(raw).hexdigest()
    try:
        table = RuleTable.model_validate({**data, "rules_hash": rules_hash})
    except ValidationError as exc:
        # Unknown keys first: a misspelt key also shows up as a missing one, and the
        # misspelling is the more useful thing to name.
        errors = sorted(exc.errors(include_url=False), key=lambda e: e["type"] != "extra_forbidden")
        first = errors[0]
        message = first["msg"]
        if len(errors) > 1:
            more = "; ".join(f"{_loc_to_path(e['loc'])}: {e['msg']}" for e in errors[1:])
            message += f" (also: {more})"
        raise RulesError(path, _loc_to_path(first["loc"]), message) from None

    problems = _cross_check(table)
    _check_placeholders({s: data[s] for s in SECTIONS}, "", problems)
    if problems:
        key_path, message = problems[0]
        if len(problems) > 1:
            message += " (also: " + "; ".join(f"{p}: {m}" for p, m in problems[1:]) + ")"
        raise RulesError(path, key_path, message)

    return table
