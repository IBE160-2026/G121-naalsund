"""The four fault measurements (FR-6, FR-9, AR-11), each with one confidence band.

Inputs: the smoothed full-rate window `PixelTrack` (pixels of the upright full
frame, y pointing down) and the detector's `DetectedEvent`s (address, top,
impact; `frame_index` into the full stream). Lead = left, trail = right.

- Body unit: `pose.body_height_px` at the address frame (nose -> mid-ankle),
  each of the three joints usable from `MIN_JOINT_VISIBILITY` like every other
  joint here (Story 2.12).
- A joint is usable at a frame when its visibility is >= `MIN_JOINT_VISIBILITY`.
- Hands: always the visibility-weighted mean of both wrists
  (`events.hand_points`), with the larger wrist visibility as the hand
  visibility. The lead wrist is hidden in the down-the-line view (Story 2.1
  spike), so no signal here uses the lead wrist alone.
- Ball direction `s` (+1 / -1): the sign of x of the visibility-weighted mean of
  both feet's heel -> foot_index vectors at address (the toes point at the ball).

Measurements (rule-table keys):

- `hip_toward_ball` (body_height_ratio): `s * (midhip_x(impact) - midhip_x(address)) / body_px`.
- `posture_angle_change` (deg): the largest change, over the frames top ... impact,
  of the trail hip angle (nose - r_hip - r_knee) or the trail knee angle
  (r_hip - r_knee - r_ankle) from their address values.
- `hand_path_over_top` (body_height_ratio): the largest distance toward the ball
  of a downswing hand point (top ... hands back at trail-shoulder height, or
  impact) from the backswing hand path (address ... top) at the same hand
  height, on the latest backswing segment at that height; >= 0.
- `trail_hip_sway` (deg): the change, address -> top, of the trail ankle -> trail
  hip line's angle from vertical, positive toward the ball. In a 2-D
  down-the-line frame "away from the target" cannot be seen directly; a hip
  moving toward the camera drifts away from the ball side by perspective, so a
  negative value is the 2-D proxy for sway (reserve row, checked in Story 2.12).

A value that cannot be computed honestly raises `MeasurementError`; it is never
guessed. `confidence.band` gives each measurement its band.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from typing import NamedTuple

import numpy as np
import numpy.typing as npt

from aicoach_engine.confidence import BandComponents, FaultRule, band, components
from aicoach_engine.events import DetectedEvent, hand_points
from aicoach_engine.formatting import format_display, format_short, unit_line
from aicoach_engine.pose import JOINTS, Joint, PixelTrack, PoseError, body_height_px, lead_trail
from aicoach_engine.result import (
    MeasurementItem,
    MeasurementRuler,
    MeasurementThresholds,
    MeasurementUnit,
    RulerMark,
    ThresholdValue,
)
from aicoach_engine.rules import Direction, RuleTable, SwingEvent

__all__ = [
    "MIN_JOINT_VISIBILITY",
    "Measured",
    "MeasurementError",
    "Swing",
    "ball_direction",
    "hand_path_over_top",
    "hip_toward_ball",
    "measure",
    "measure_detailed",
    "posture_angle_change",
    "ruler_for",
    "trail_hip_sway",
]

MIN_JOINT_VISIBILITY = 0.3  # a joint counts at a frame from this visibility; tuned on the tuning split only

_INDEX = {j: i for i, j in enumerate(JOINTS)}
_UNITS: dict[str, MeasurementUnit] = {"body_height_ratio": "body_height_ratio", "degrees": "deg"}


class MeasurementError(RuntimeError):
    """A measurement cannot be computed honestly (a joint or frame is unusable)."""


class Measured(NamedTuple):
    key: str
    value: float
    visibility: float  # mean visibility of the measurement's joints over its key frames


@dataclass(frozen=True)
class Swing:
    """One swing on a window track: event frames, body unit and ball direction."""

    track: PixelTrack
    frames: Mapping[SwingEvent, int]  # event -> full-stream frame index
    body_px: float
    ball: int  # +1 or -1: the image x direction toward the ball

    def row(self, event: SwingEvent) -> int:
        return _row(self.track, self.frames[event], event)


# --------------------------------------------------------------------------- helpers


def _row(track: PixelTrack, frame_index: int, what: str) -> int:
    try:
        return track.row(frame_index)
    except PoseError as exc:
        raise MeasurementError(f"{what} frame {frame_index} has no pose") from exc


def _vis(track: PixelTrack, joint: Joint, row: int) -> float:
    return float(track.visibility[row, _INDEX[joint]])


def _xy(track: PixelTrack, joint: Joint, row: int) -> tuple[float, float]:
    x, y = track.xy[row, _INDEX[joint]]
    return float(x), float(y)


def _usable(track: PixelTrack, joint: Joint, row: int) -> bool:
    return _vis(track, joint, row) >= MIN_JOINT_VISIBILITY


def _need(swing: Swing, joints: Sequence[Joint], event: SwingEvent, key: str) -> int:
    """The event's row; raises when any of `joints` is not usable there."""
    row = swing.row(event)
    for joint in joints:
        vis = _vis(swing.track, joint, row)
        if vis < MIN_JOINT_VISIBILITY:
            raise MeasurementError(
                f"{key}: {joint.value} unusable at {event} (frame {swing.frames[event]}): "
                f"visibility {vis:.2f} < {MIN_JOINT_VISIBILITY}"
            )
    return row


def _hands(track: PixelTrack) -> tuple[npt.NDArray[np.float64], npt.NDArray[np.float64]]:
    return hand_points(track)


def _feet_vis(track: PixelTrack, row: int) -> float:
    """The larger of the two feet's mean(heel, foot_index) visibility."""
    return max(
        (_vis(track, heel, row) + _vis(track, toe, row)) / 2.0
        for heel, toe in zip(lead_trail("heel"), lead_trail("foot_index"), strict=True)
    )


VisSource = Joint | str  # a joint, or "hands" / "feet"


def _source_vis(track: PixelTrack, source: VisSource, row: int) -> float:
    if source == "hands":
        _, vis = _hands(track)
        return float(vis[row])
    if source == "feet":
        return _feet_vis(track, row)
    return _vis(track, Joint(source), row)


def _visibility(swing: Swing, sources: Sequence[VisSource], key_frames: Sequence[SwingEvent]) -> float:
    """Mean over `key_frames` of the visibilities of `sources`."""
    values = [_source_vis(swing.track, s, swing.row(e)) for e in key_frames for s in sources]
    return float(sum(values) / len(values))


def _interior_angle(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
    """Angle a-b-c at b, degrees in [0, 180]."""
    v1 = (a[0] - b[0], a[1] - b[1])
    v2 = (c[0] - b[0], c[1] - b[1])
    n1, n2 = math.hypot(*v1), math.hypot(*v2)
    if n1 == 0 or n2 == 0:
        raise MeasurementError("angle undefined: two joints coincide")
    cos = (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)
    return math.degrees(math.acos(max(-1.0, min(1.0, cos))))


# --------------------------------------------------------------------------- ball direction


def ball_direction(track: PixelTrack, address_frame: int) -> int:
    """+1 / -1: the sign of x of the visibility-weighted mean heel -> foot_index vector at address."""
    row = _row(track, address_frame, "address")
    dx_sum = w_sum = 0.0
    for heel, toe in zip(lead_trail("heel"), lead_trail("foot_index"), strict=True):
        if not (_usable(track, heel, row) and _usable(track, toe, row)):
            continue
        w = (_vis(track, heel, row) + _vis(track, toe, row)) / 2.0
        dx_sum += w * (_xy(track, toe, row)[0] - _xy(track, heel, row)[0])
        w_sum += w
    if w_sum == 0:
        raise MeasurementError(f"ball direction: no usable foot (heel and foot_index) at address (frame {address_frame})")
    dx = dx_sum / w_sum
    if abs(dx) < 1.0:
        raise MeasurementError(f"ball direction: the feet do not point sideways at address ({dx:.2f} px)")
    return 1 if dx > 0 else -1


# --------------------------------------------------------------------------- the four measurements

HIP_SOURCES: tuple[VisSource, ...] = (Joint.l_hip, Joint.r_hip, "feet")
POSTURE_SOURCES: tuple[VisSource, ...] = (Joint.nose, Joint.r_hip, Joint.r_knee, Joint.r_ankle)
HAND_SOURCES: tuple[VisSource, ...] = ("hands", Joint.r_shoulder)
SWAY_SOURCES: tuple[VisSource, ...] = (Joint.r_ankle, Joint.r_hip)


def hip_toward_ball(swing: Swing, key_frames: Sequence[SwingEvent]) -> Measured:
    key = "hip_toward_ball"
    hips = (Joint.l_hip, Joint.r_hip)
    a = _need(swing, hips, "address", key)
    i = _need(swing, hips, "impact", key)

    def mid_x(row: int) -> float:
        return (_xy(swing.track, Joint.l_hip, row)[0] + _xy(swing.track, Joint.r_hip, row)[0]) / 2.0

    value = swing.ball * (mid_x(i) - mid_x(a)) / swing.body_px
    return Measured(key, value, _visibility(swing, HIP_SOURCES, key_frames))


def posture_angle_change(swing: Swing, key_frames: Sequence[SwingEvent]) -> Measured:
    key = "posture_angle_change"
    joints = (Joint.nose, Joint.r_hip, Joint.r_knee, Joint.r_ankle)
    a = _need(swing, joints, "address", key)
    t = _need(swing, joints, "top", key)
    i = _need(swing, joints, "impact", key)
    track = swing.track

    def angles(row: int) -> tuple[float, float]:
        nose, hip, knee, ankle = (_xy(track, j, row) for j in joints)
        return _interior_angle(nose, hip, knee), _interior_angle(hip, knee, ankle)

    hip0, knee0 = angles(a)
    change = 0.0
    for row in range(t, i + 1):
        if not all(_usable(track, j, row) for j in joints):
            continue  # interior frame with an unusable joint
        hip, knee = angles(row)
        change = max(change, abs(hip - hip0), abs(knee - knee0))
    return Measured(key, change, _visibility(swing, POSTURE_SOURCES, key_frames))


def _backswing_x(path: Sequence[tuple[float, float]], y: float) -> float | None:
    """x of the latest backswing segment whose y-range contains `y` (linear), or None."""
    for (x0, y0), (x1, y1) in reversed(list(zip(path[:-1], path[1:], strict=True))):
        if min(y0, y1) <= y <= max(y0, y1):
            if y1 == y0:
                return x1
            return x0 + (x1 - x0) * (y - y0) / (y1 - y0)
    return None


def hand_path_over_top(swing: Swing, key_frames: Sequence[SwingEvent]) -> Measured:
    key = "hand_path_over_top"
    track = swing.track
    a, t, i = swing.row("address"), swing.row("top"), swing.row("impact")
    xy, vis = _hands(track)
    if vis[t] < MIN_JOINT_VISIBILITY:
        raise MeasurementError(
            f"{key}: hands (both wrists) unusable at top (frame {swing.frames['top']}): "
            f"visibility {vis[t]:.2f} < {MIN_JOINT_VISIBILITY}"
        )
    usable = vis >= MIN_JOINT_VISIBILITY
    back = [(float(xy[r, 0]), float(xy[r, 1])) for r in range(a, t + 1) if usable[r]]
    if len(back) < 2:
        raise MeasurementError(
            f"{key}: no usable backswing hand path between address (frame {swing.frames['address']}) "
            f"and top (frame {swing.frames['top']})"
        )

    end = i  # hands back at or below trail-shoulder height, or impact
    for r in range(t + 1, i + 1):
        if usable[r] and _usable(track, Joint.r_shoulder, r) and xy[r, 1] >= _xy(track, Joint.r_shoulder, r)[1]:
            end = r
            break

    offsets = [0.0]  # the top sample lies on the backswing path
    for r in range(t, end + 1):
        if not usable[r]:
            continue
        x_back = _backswing_x(back, float(xy[r, 1]))
        if x_back is None:
            continue  # no backswing point at this height
        offsets.append(swing.ball * (float(xy[r, 0]) - x_back))
    value = max(offsets) / swing.body_px
    return Measured(key, value, _visibility(swing, HAND_SOURCES, key_frames))


def trail_hip_sway(swing: Swing, key_frames: Sequence[SwingEvent]) -> Measured:
    key = "trail_hip_sway"
    joints = (Joint.r_ankle, Joint.r_hip)
    a = _need(swing, joints, "address", key)
    t = _need(swing, joints, "top", key)

    def phi(row: int) -> float:
        ax, ay = _xy(swing.track, Joint.r_ankle, row)
        hx, hy = _xy(swing.track, Joint.r_hip, row)
        return math.degrees(math.atan2(swing.ball * (hx - ax), ay - hy))

    return Measured(key, phi(t) - phi(a), _visibility(swing, SWAY_SOURCES, key_frames))


MEASURES: dict[str, Callable[[Swing, Sequence[SwingEvent]], Measured]] = {
    "hip_toward_ball": hip_toward_ball,
    "posture_angle_change": posture_angle_change,
    "hand_path_over_top": hand_path_over_top,
    "trail_hip_sway": trail_hip_sway,
}


# --------------------------------------------------------------------------- the threshold ruler (Story 4.5)

# The ruler's range is rounded outwards to this step, so its end labels are round numbers.
RULER_STEPS: dict[MeasurementUnit, str] = {"body_height_ratio": "0.05", "deg": "5", "ms": "500", "frames": "5"}


def _outward(value: float, step: Decimal, rounding: str) -> Decimal:
    return (Decimal(str(value)) / step).quantize(Decimal(1), rounding=rounding) * step


def ruler_for(value: float, potential: float, fault: float, unit: MeasurementUnit, direction: Direction) -> MeasurementRuler:
    """The ruler's range and short labels for one measurement (the frontend only positions them).

    Range: from min(0, value, potential, fault) to max(...), rounded outwards to the unit's step.
    `start` is the non-fault end and `end` the fault-side end (`above`: start = lo, end = hi;
    `below`: start = hi, end = lo). An all-zero range is widened by one step on the fault side.
    """
    step = Decimal(RULER_STEPS[unit])
    numbers = (0.0, value, potential, fault)
    lo = _outward(min(numbers), step, ROUND_FLOOR)
    hi = _outward(max(numbers), step, ROUND_CEILING)
    if lo == hi:
        if direction == "above":
            hi += step
        else:
            lo -= step
    start, end = (lo, hi) if direction == "above" else (hi, lo)

    def mark(v: float) -> RulerMark:
        return RulerMark(value=v, display=format_short(v, unit))

    return MeasurementRuler(
        value_display=format_short(value, unit),
        unit_line=unit_line(unit),
        start=mark(float(start)),
        end=mark(float(end)),
        potential=mark(float(potential)),
        fault=mark(float(fault)),
    )


# --------------------------------------------------------------------------- the step


def swing_for(track: PixelTrack, events: Sequence[DetectedEvent]) -> Swing:
    """Event frames, body unit and ball direction of a window track."""
    frames: dict[SwingEvent, int] = {e.event: e.frame_index for e in events}
    missing = [e for e in ("address", "top", "impact") if e not in frames]
    if missing:
        raise MeasurementError(f"events missing: {', '.join(missing)}")
    try:
        body_px = body_height_px(track, frames["address"], min_visibility=MIN_JOINT_VISIBILITY)
    except PoseError as exc:
        raise MeasurementError(f"body unit: {exc}") from exc
    return Swing(track=track, frames=frames, body_px=body_px, ball=ball_direction(track, frames["address"]))


def measure_detailed(
    track: PixelTrack, events: Sequence[DetectedEvent], rules: RuleTable, fps: float
) -> list[tuple[MeasurementItem, BandComponents]]:
    """Like `measure`, but each item comes with its band components (`confidence.components`)."""
    swing = swing_for(track, events)
    items: list[tuple[MeasurementItem, BandComponents]] = []
    for fault_key, fault in rules.faults.items():
        m = fault.measurement
        measured = MEASURES[m.key](swing, fault.key_frames)
        value = float(measured.value)
        if not math.isfinite(value):
            raise MeasurementError(f"{m.key}: value is not finite ({value})")
        unit = _UNITS[m.unit]
        t = fault.thresholds
        rule = FaultRule.from_table(rules, fault_key)
        item = MeasurementItem(
            key=m.key,
            label=m.label,
            value=value,
            unit=unit,
            display=format_display(value, unit),
            band=band(measured, rule, events, measured.visibility, fps),
            thresholds=MeasurementThresholds(
                potential=ThresholdValue(value=float(t.potential), display=format_display(t.potential, unit)),
                fault=ThresholdValue(value=float(t.fault), display=format_display(t.fault, unit)),
            ),
            ruler=ruler_for(value, float(t.potential), float(t.fault), unit, fault.direction),
        )
        items.append((item, components(measured, rule, events, measured.visibility, fps)))
    return items


def measure(track: PixelTrack, events: Sequence[DetectedEvent], rules: RuleTable, fps: float) -> list[MeasurementItem]:
    """Every fault's measurement, in `rules.faults` order (reserve included), each with its band."""
    return [item for item, _ in measure_detailed(track, events, rules, fps)]
