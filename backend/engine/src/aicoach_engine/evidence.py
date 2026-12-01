"""The evidence step: evidence IDs, key-frame overlays and the verified faults' practice (FR-10, FR-11, AD-10, AD-17).

Pure: no `cv2` (the key-frame JPEGs are read and written by the video adapter).

- **Evidence IDs** (AR-12) are a pure function of the rule table, fixed before
  anything is measured: `E1` the address key frame, `E2` the impact key frame,
  `E3 ... E(2+n)` one per measurement in `rules.faults` order (reserve faults
  included, so every measured value has an ID), and `E(3+n)` the top key frame.
  The top frame comes last so the UX pin numbering stays 1-2 key frames, 3+
  measurements. `evidence` and `partial_evidence` are ordered by ID number.
- **Chain, drill, mobility** (FR-10, FR-11): only a verified fault gets them.
  The chain is cause (likely) -> mechanism -> fault; every link cites the
  deciding measurement's ID and the IDs of exactly the fault's `key_frames`
  events. The drill and mobility are copies of the rule table's exercises; the
  mobility exercise carries `coach.medical_notice`. Possible and absent faults
  get an empty chain and no exercises.
- **Overlays** (AR-13): geometry from the smoothed window track the measurements
  used, normalised as `px / clip size` (the JPEG is a uniform scale of the
  upright frame, so this equals JPEG pixel / JPEG size). Every key frame gets a
  point per joint with visibility >= `MIN_JOINT_VISIBILITY` and the `SKELETON`
  body lines between included joints. Address and impact add the mid-hip ring
  and the dashed address line (the address mid-hip x, top to bottom); impact
  adds the address pose as dashed ghost lines and a solid arrow from the
  address line to the impact mid-hip, labelled with the `hip_toward_ball`
  display. Top gets the hand path (both wrists, visibility-weighted, usable
  rows only): backswing (address ... top) solid, downswing (top ... impact)
  dashed. No club geometry. An item with any coordinate outside [0, 1] is
  dropped, never clamped; a polyline keeps its in-frame points and is dropped
  under two.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from aicoach_engine.events import DetectedEvent, hand_points
from aicoach_engine.measures import MIN_JOINT_VISIBILITY
from aicoach_engine.pose import JOINTS, Joint, PixelTrack
from aicoach_engine.result import (
    ChainLink,
    EvidenceItem,
    Exercise,
    FaultItem,
    LineStyle,
    MeasurementItem,
    OverlayArrow,
    OverlayItem,
    OverlayPoint,
    OverlayPolyline,
    OverlayRole,
    OverlaySegment,
    Point2,
    SwingEventItem,
)
from aicoach_engine.rules import Exercise as RuleExercise
from aicoach_engine.rules import RuleTable, SwingEvent

__all__ = [
    "KEY_FRAME_EVENTS",
    "KEY_FRAME_LABELS",
    "SKELETON",
    "evidence_ids",
    "id_number",
    "key_frame_items",
    "measurement_items",
    "merge",
    "overlays",
    "with_practice",
]

KEY_FRAME_EVENTS: tuple[SwingEvent, ...] = ("address", "top", "impact")  # the order of `key_frames`
KEY_FRAME_LABELS: dict[SwingEvent, str] = {
    "address": "Address frame",
    "top": "Top frame",
    "impact": "Impact frame",
}

# Body lines between the fixed joints (no club, no face).
SKELETON: tuple[tuple[Joint, Joint], ...] = (
    (Joint.l_shoulder, Joint.r_shoulder),
    (Joint.l_shoulder, Joint.l_elbow),
    (Joint.l_elbow, Joint.l_wrist),
    (Joint.r_shoulder, Joint.r_elbow),
    (Joint.r_elbow, Joint.r_wrist),
    (Joint.l_shoulder, Joint.l_hip),
    (Joint.r_shoulder, Joint.r_hip),
    (Joint.l_hip, Joint.r_hip),
    (Joint.l_hip, Joint.l_knee),
    (Joint.l_knee, Joint.l_ankle),
    (Joint.l_ankle, Joint.l_heel),
    (Joint.l_heel, Joint.l_foot_index),
    (Joint.l_ankle, Joint.l_foot_index),
    (Joint.r_hip, Joint.r_knee),
    (Joint.r_knee, Joint.r_ankle),
    (Joint.r_ankle, Joint.r_heel),
    (Joint.r_heel, Joint.r_foot_index),
    (Joint.r_ankle, Joint.r_foot_index),
)

HIP_MEASUREMENT = "hip_toward_ball"  # its display labels the impact frame's dimension arrow
MID_HIP = "mid_hip"

_INDEX = {j: i for i, j in enumerate(JOINTS)}
_ID = re.compile(r"^E([1-9]\d*)$")


# --------------------------------------------------------------------------- IDs and items


def id_number(evidence_id: str) -> int:
    """The number of an evidence ID: `"E7"` -> 7."""
    match = _ID.match(evidence_id)
    if match is None:
        raise ValueError(f"not an evidence ID: {evidence_id!r}")
    return int(match.group(1))


def evidence_ids(rules: RuleTable) -> dict[str, str]:
    """Event and measurement key -> evidence ID (E1 address, E2 impact, E3... measurements, top last)."""
    ids: dict[str, str] = {"address": "E1", "impact": "E2"}
    for fault in rules.faults.values():
        key = fault.measurement.key
        if key not in ids:
            ids[key] = f"E{len(ids) + 1}"
    ids["top"] = f"E{len(ids) + 1}"
    return ids


def _by_id(items: Sequence[EvidenceItem]) -> list[EvidenceItem]:
    return sorted(items, key=lambda item: id_number(item.id))


def key_frame_items(events: Sequence[SwingEventItem], ids: Mapping[str, str]) -> list[EvidenceItem]:
    """One `key_frame` item per event, ordered by ID (address, impact, top)."""
    return _by_id(
        [
            EvidenceItem(
                id=ids[e.event],
                kind="key_frame",
                event=e.event,
                label=KEY_FRAME_LABELS[e.event],
                frame_index=e.frame_index,
                t_ms=e.t_ms,
            )
            for e in events
        ]
    )


def measurement_items(measurements: Sequence[MeasurementItem], ids: Mapping[str, str]) -> list[EvidenceItem]:
    """One `measurement` item per measurement, ordered by ID."""
    return _by_id(
        [
            EvidenceItem(id=ids[m.key], kind="measurement", measurement_key=m.key, label=m.label, display=m.display)
            for m in measurements
        ]
    )


def merge(*groups: Sequence[EvidenceItem]) -> list[EvidenceItem]:
    """All items of `groups`, ordered by ID number."""
    return _by_id([item for group in groups for item in group])


# --------------------------------------------------------------------------- chain, drill, mobility


def _exercise(source: RuleExercise, notice: str | None = None) -> Exercise:
    return Exercise(name=source.name, dose=source.dose, instructions=list(source.instructions), notice=notice)


def with_practice(faults: Sequence[FaultItem], rules: RuleTable, ids: Mapping[str, str]) -> list[FaultItem]:
    """The faults with chain, drill and mobility filled for the verified ones (others unchanged)."""
    filled: list[FaultItem] = []
    for item in faults:
        if item.outcome != "verified":
            filled.append(item.model_copy(update={"chain": [], "drill": None, "mobility": None}))
            continue
        fault = rules.faults[item.key]
        cited = sorted(
            {ids[item.deciding_measurement], *(ids[e] for e in fault.key_frames)},
            key=id_number,
        )
        chain = [
            ChainLink(role="cause", label=fault.cause, likely=True, evidence_ids=list(cited)),
            ChainLink(role="mechanism", label=fault.mechanism, likely=False, evidence_ids=list(cited)),
            ChainLink(role="fault", label=fault.label, likely=False, evidence_ids=list(cited)),
        ]
        filled.append(
            item.model_copy(
                update={
                    "chain": chain,
                    "drill": _exercise(fault.drill),
                    "mobility": _exercise(fault.mobility, rules.coach.medical_notice),
                }
            )
        )
    return filled


# --------------------------------------------------------------------------- overlays


class _Frame:
    """Normalises one track row's pixels to [0, 1] (None when outside)."""

    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height

    def point(self, x: float, y: float) -> Point2 | None:
        nx, ny = x / self.width, y / self.height
        if not (0.0 <= nx <= 1.0 and 0.0 <= ny <= 1.0):
            return None
        return Point2(x=nx, y=ny)


def _visibility(track: PixelTrack, joint: Joint, row: int) -> float:
    return float(track.visibility[row, _INDEX[joint]])


def _joint_px(track: PixelTrack, joint: Joint, row: int) -> tuple[float, float]:
    x, y = track.xy[row, _INDEX[joint]]
    return float(x), float(y)


def _included(track: PixelTrack, row: int, frame: _Frame) -> dict[Joint, Point2]:
    """Joints usable at `row` and inside the frame, with their normalised position."""
    found: dict[Joint, Point2] = {}
    for joint in JOINTS:
        if _visibility(track, joint, row) < MIN_JOINT_VISIBILITY:
            continue
        at = frame.point(*_joint_px(track, joint, row))
        if at is not None:
            found[joint] = at
    return found


def _body_lines(joints: Mapping[Joint, Point2], role: OverlayRole, style: LineStyle) -> list[OverlayItem]:
    return [
        OverlaySegment(kind="segment", role=role, start=joints[a], end=joints[b], style=style)
        for a, b in SKELETON
        if a in joints and b in joints
    ]


def _pose(track: PixelTrack, row: int, frame: _Frame) -> list[OverlayItem]:
    joints = _included(track, row, frame)
    items = _body_lines(joints, "pose", "solid")
    items += [
        OverlayPoint(
            kind="point",
            role="pose",
            at=at,
            style="solid",
            joint=joint.value,
            visibility=min(1.0, max(0.0, _visibility(track, joint, row))),
        )
        for joint, at in joints.items()
    ]
    return items


def _mid_hip(track: PixelTrack, row: int) -> tuple[float, float, float] | None:
    """(x, y, visibility) px of the mid-hip, or None when either hip is not usable."""
    vl, vr = _visibility(track, Joint.l_hip, row), _visibility(track, Joint.r_hip, row)
    if min(vl, vr) < MIN_JOINT_VISIBILITY:
        return None
    (lx, ly), (rx, ry) = _joint_px(track, Joint.l_hip, row), _joint_px(track, Joint.r_hip, row)
    return (lx + rx) / 2.0, (ly + ry) / 2.0, min(1.0, vl, vr)


def _hip_ring(mid: tuple[float, float, float] | None, frame: _Frame) -> list[OverlayItem]:
    if mid is None:
        return []
    at = frame.point(mid[0], mid[1])
    if at is None:
        return []
    return [OverlayPoint(kind="point", role="hip", at=at, style="solid", joint=MID_HIP, visibility=mid[2], ring=True)]


def _address_line(address_mid: tuple[float, float, float] | None, frame: _Frame) -> list[OverlayItem]:
    if address_mid is None:
        return []
    top, bottom = frame.point(address_mid[0], 0.0), frame.point(address_mid[0], float(frame.height))
    if top is None or bottom is None:
        return []
    return [OverlaySegment(kind="segment", role="address_line", start=top, end=bottom, style="dashed")]


def _hand_path(track: PixelTrack, rows: range, frame: _Frame, role: OverlayRole, style: LineStyle) -> list[OverlayItem]:
    xy, visibility = hand_points(track)
    points = [
        at
        for r in rows
        if visibility[r] >= MIN_JOINT_VISIBILITY
        and (at := frame.point(float(xy[r, 0]), float(xy[r, 1]))) is not None
    ]
    if len(points) < 2:
        return []
    return [OverlayPolyline(kind="polyline", role=role, points=points, style=style)]


def overlays(
    track: PixelTrack,
    events: Sequence[DetectedEvent],
    measurements: Sequence[MeasurementItem],
    clip_width: int,
    clip_height: int,
) -> dict[SwingEvent, list[OverlayItem]]:
    """Overlay geometry per key frame (address, top, impact), normalised to the upright clip size.

    `track` is the smoothed window track in pixels of the upright full frame
    (`clip_width` x `clip_height`); the key-frame JPEG is a uniform scale of it.
    """
    frame = _Frame(clip_width, clip_height)
    rows = {e.event: track.row(e.frame_index) for e in events}
    a, t, i = rows["address"], rows["top"], rows["impact"]
    address_mid, impact_mid = _mid_hip(track, a), _mid_hip(track, i)
    displays = {m.key: m.display for m in measurements}

    address: list[OverlayItem] = [*_address_line(address_mid, frame), *_pose(track, a, frame)]
    address += _hip_ring(address_mid, frame)

    impact: list[OverlayItem] = _body_lines(_included(track, a, frame), "ghost", "dashed")
    impact += _address_line(address_mid, frame)
    impact += _pose(track, i, frame)
    impact += _hip_ring(impact_mid, frame)
    if address_mid is not None and impact_mid is not None:
        start, end = frame.point(address_mid[0], impact_mid[1]), frame.point(impact_mid[0], impact_mid[1])
        if start is not None and end is not None:
            impact.append(
                OverlayArrow(
                    kind="arrow", role="dimension", start=start, end=end, style="solid", label=displays.get(HIP_MEASUREMENT)
                )
            )

    top: list[OverlayItem] = _pose(track, t, frame)
    top += _hand_path(track, range(a, t + 1), frame, "backswing_path", "solid")
    top += _hand_path(track, range(t, i + 1), frame, "downswing_path", "dashed")

    return {"address": address, "top": top, "impact": impact}
