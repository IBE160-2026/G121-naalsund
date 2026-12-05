"""`AnalysisResult`: the one result document (AD-9).

Typed and versioned. It uses only typed lists, nested models and `Literal`
enums (no `dict`/`Any`), so the app can reference it in its OpenAPI schema
(AD-21). Labels and coaching text are copies from the rule table; every `display`
string comes from `formatting` (`format_display` for numbers, `format_check` for
clip checks).

Story 2.4 fills `clip`, `clip_checks` (Story 2.7: all five, in check order view,
framing, fps, light, swing), `fps_warning`, `film_better`,
`reasons`, `main_finding` (rejections only), `step_timings`, `rules_hash` and
`pose_backend`. Story 2.6 fills `events`; Story 2.8 fills `measurements` (all
four faults in rule order, each with a band). Story 2.9 fills `faults`
(outcome and band; chain/drill/mobility stay empty), `observation`,
`main_finding` (a fault key or "no_fault" on success) and the low-band
`film_better` hints. Story 2.10 fills `evidence` (stable IDs: E1 address, E2
impact, E3... one per measurement in rule order, then the top frame), the three
`key_frames` with their overlay geometry (normalised to the JPEG, every item
with a `role`) and the verified faults' chain, drill and mobility (the mobility
exercise carries the medical notice). `explanation` is always `null` in engine
output; the app fills it.
"""

from __future__ import annotations

from typing import Annotated, Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from aicoach_engine.rules import Band, MeasurementKey, Outcome, ReasonCode, SwingEvent

__all__ = [
    "SCHEMA_VERSION",
    "STEP_IDS",
    "AnalysisResult",
    "ChainLink",
    "CheckKey",
    "CheckOutcome",
    "ClipCheck",
    "ClipInfo",
    "EvidenceItem",
    "Exercise",
    "Explanation",
    "FaultItem",
    "FilmBetter",
    "KeyFrame",
    "MeasurementItem",
    "MeasurementRuler",
    "MeasurementThresholds",
    "MeasurementUnit",
    "ObservationItem",
    "Outcome",
    "OverlayArrow",
    "OverlayItem",
    "OverlayPoint",
    "OverlayPolyline",
    "OverlayRole",
    "OverlaySegment",
    "Point2",
    "PoseBackend",
    "ReasonItem",
    "RulerMark",
    "StepId",
    "StepState",
    "StepTiming",
    "SwingEventItem",
    "ThresholdValue",
]

SCHEMA_VERSION: Final = 1

StepId = Literal["pose", "events", "measurements", "rules", "explanation"]
STEP_IDS: tuple[StepId, ...] = ("pose", "events", "measurements", "rules", "explanation")
StepState = Literal["pending", "running", "done", "skipped", "stopped"]
CheckOutcome = Literal["pass", "warn", "fail"]
CheckKey = Literal["view", "framing", "fps", "light", "swing"]
MeasurementUnit = Literal["body_height_ratio", "deg", "ms", "frames"]
ExplanationSource = Literal["llm", "template", "mock"]
PoseBackend = Literal["mediapipe", "rtmpose"]
Rotation = Literal[0, 90, 180, 270]
LineStyle = Literal["solid", "dashed"]
OverlayRole = Literal["pose", "hip", "address_line", "ghost", "dimension", "backswing_path", "downswing_path"]

Text = Annotated[str, Field(min_length=1)]
EvidenceId = Annotated[str, Field(pattern=r"^E[1-9]\d*$")]
Unit01 = Annotated[float, Field(ge=0, le=1)]
NonNegInt = Annotated[int, Field(ge=0)]
NonNegFloat = Annotated[float, Field(ge=0)]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class ClipInfo(_Model):
    """What the VideoReader read: nominal fps, upright size, rotation applied at decode."""

    fps: Annotated[int, Field(gt=0)]
    duration_ms: NonNegFloat
    width: Annotated[int, Field(gt=0)]
    height: Annotated[int, Field(gt=0)]
    rotation: Rotation  # clockwise degrees applied at decode


class ClipCheck(_Model):
    key: CheckKey
    outcome: CheckOutcome
    display: Text


class SwingEventItem(_Model):
    event: SwingEvent
    frame_index: NonNegInt  # 0-based into the full decoded stream
    t_ms: NonNegFloat  # from the frame's presentation timestamp
    clarity: Unit01


class ThresholdValue(_Model):
    value: float
    display: Text


class MeasurementThresholds(_Model):
    potential: ThresholdValue
    fault: ThresholdValue


class RulerMark(_Model):
    value: float
    display: Text  # short display (`format_short`): "0%", "9%", "-5°"


class MeasurementRuler(_Model):
    """Short display strings for the threshold ruler (Story 4.5); the frontend only positions them.

    `start` is the non-fault end, `end` the fault-side end of the ruler's range.
    """

    value_display: Text  # `format_short(value, unit)`, e.g. "7%"
    unit_line: Text | None  # "of body height" for `body_height_ratio`, else None
    start: RulerMark
    end: RulerMark
    potential: RulerMark
    fault: RulerMark


class MeasurementItem(_Model):
    key: MeasurementKey
    label: Text
    value: float
    unit: MeasurementUnit
    display: Text
    band: Band
    thresholds: MeasurementThresholds
    ruler: MeasurementRuler | None = None  # optional: results stored before Story 4.5 have none


class Exercise(_Model):
    name: Text
    dose: Text
    instructions: list[Text]
    notice: Text | None = None  # the mobility exercise's medical notice (`coach.medical_notice`)


class ChainLink(_Model):
    role: Literal["cause", "mechanism", "fault"]
    label: Text
    likely: bool
    evidence_ids: list[EvidenceId]


class FaultItem(_Model):
    key: Text  # a fault key from the rule table (open set)
    label: Text
    outcome: Outcome
    band: Band | None  # null only for absent faults
    deciding_measurement: MeasurementKey
    chain: list[ChainLink]
    drill: Exercise | None
    mobility: Exercise | None
    # coaching copy snapshotted from the rule table (Story 4.7); optional so older stored results stay readable
    lead: Text | None = None
    feel_cue: Text | None = None


class ObservationItem(_Model):
    measurement_key: MeasurementKey
    template_text: Text
    text: Text
    band: Literal["low"]


class FilmBetter(_Model):
    code: ReasonCode
    guide_step: Text
    # the reason's copy from `rules.reasons` (Story 4.7); optional so older stored results stay readable
    label: Text | None = None
    detail: Text | None = None


class ReasonItem(_Model):
    code: ReasonCode
    guide_step: Text
    label: Text
    detail: Text


class EvidenceItem(_Model):
    id: EvidenceId
    kind: Literal["key_frame", "measurement"]
    event: SwingEvent | None = None
    measurement_key: MeasurementKey | None = None
    label: Text
    frame_index: NonNegInt | None = None
    t_ms: NonNegFloat | None = None
    display: Text | None = None


class Point2(_Model):
    """A point normalised to the key-frame JPEG: (0, 0) top left, (1, 1) bottom right."""

    x: Unit01
    y: Unit01


class OverlayPoint(_Model):
    kind: Literal["point"]
    role: OverlayRole
    at: Point2
    style: LineStyle
    joint: Text  # a `Joint` value or "mid_hip"
    visibility: Unit01
    ring: bool = False


class OverlaySegment(_Model):
    kind: Literal["segment"]
    role: OverlayRole
    start: Point2
    end: Point2
    style: LineStyle


class OverlayArrow(_Model):
    kind: Literal["arrow"]
    role: OverlayRole
    start: Point2
    end: Point2
    style: LineStyle
    label: Text | None = None


class OverlayPolyline(_Model):
    kind: Literal["polyline"]
    role: OverlayRole
    points: Annotated[list[Point2], Field(min_length=2)]
    style: LineStyle


OverlayItem = Annotated[
    OverlayPoint | OverlaySegment | OverlayArrow | OverlayPolyline,
    Field(discriminator="kind"),
]


class KeyFrame(_Model):
    event: SwingEvent
    image: Text  # path relative to the analysis output folder, e.g. "keyframes/top.jpg"
    width: Annotated[int, Field(gt=0)]
    height: Annotated[int, Field(gt=0)]
    overlay: list[OverlayItem]


class Explanation(_Model):
    text: Text
    source: ExplanationSource


class StepTiming(_Model):
    step: StepId
    ms: NonNegFloat


class AnalysisResult(_Model):
    """The one result document (AD-9)."""

    schema_version: Annotated[int, Field(ge=1)] = SCHEMA_VERSION
    clip: ClipInfo | None
    clip_checks: list[ClipCheck]
    fps_warning: str | None
    events: list[SwingEventItem]
    measurements: list[MeasurementItem]
    faults: list[FaultItem]
    observation: ObservationItem | None
    film_better: list[FilmBetter]
    reasons: list[ReasonItem]
    evidence: list[EvidenceItem]
    key_frames: list[KeyFrame]
    explanation: Explanation | None = None
    main_finding: str | None  # a fault key, "no_fault" or "cannot_analyse"
    step_timings: list[StepTiming]
    rules_hash: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    pose_backend: PoseBackend
