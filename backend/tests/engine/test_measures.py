"""Story 2.8: the four measurements on synthetic pixel tracks (no video, no model)."""

from __future__ import annotations

import math
from collections.abc import Callable

import numpy as np
import pytest
from aicoach_engine.confidence import FaultRule, components, lowest
from aicoach_engine.events import DetectedEvent
from aicoach_engine.measures import (
    MIN_JOINT_VISIBILITY,
    MeasurementError,
    Swing,
    ball_direction,
    hand_path_over_top,
    hip_toward_ball,
    MEASURES,
    measure,
    measure_detailed,
    posture_angle_change,
    ruler_for,
    swing_for,
    trail_hip_sway,
)
from aicoach_engine.pose import JOINTS, Joint, PixelTrack
from aicoach_engine.rules import RuleTable, load_rules

from .conftest import PINNED_RULES_PATH


@pytest.fixture(scope="module")
def rules() -> RuleTable:
    return load_rules(PINNED_RULES_PATH)


# A down-the-line golfer in a 1000 x 1000 px frame, toes toward +x (the ball side).
BASE: dict[Joint, tuple[float, float]] = {
    Joint.nose: (600, 150),
    Joint.l_shoulder: (590, 300),
    Joint.r_shoulder: (610, 300),
    Joint.l_elbow: (620, 450),
    Joint.r_elbow: (640, 450),
    Joint.l_hip: (390, 500),
    Joint.r_hip: (400, 500),
    Joint.l_knee: (460, 700),
    Joint.r_knee: (470, 700),
    Joint.l_ankle: (440, 900),
    Joint.r_ankle: (460, 900),
    Joint.l_heel: (420, 920),
    Joint.r_heel: (440, 920),
    Joint.l_foot_index: (470, 930),
    Joint.r_foot_index: (490, 930),
}
BODY_PX = math.hypot(600 - 450, 150 - 900)  # nose -> mid-ankle at address

N, ADDRESS, TOP, IMPACT = 60, 10, 30, 50  # rows; frame_index = row + OFFSET
OFFSET = 100
HAND_ADDRESS, HAND_TOP = (650.0, 650.0), (450.0, 150.0)

Pose = dict[Joint, tuple[float, float, float]]
Edit = Callable[[int, Pose], None]


def _back_x(y: float) -> float:
    """The backswing hand path: x as a function of hand y (straight, address -> top)."""
    return HAND_TOP[0] + (y - HAND_TOP[1]) * (HAND_ADDRESS[0] - HAND_TOP[0]) / (HAND_ADDRESS[1] - HAND_TOP[1])


def _progress(row: int, start: int, stop: int) -> float:
    return min(max((row - start) / (stop - start), 0.0), 1.0)


def _hand(row: int, over: float = 0.0) -> tuple[float, float]:
    """Hands: still until address, straight to the top, back down; `over` body heights toward +x in the downswing."""
    if row <= TOP:
        u = _progress(row, ADDRESS, TOP)
        y = HAND_ADDRESS[1] + (HAND_TOP[1] - HAND_ADDRESS[1]) * u
        return _back_x(y), y
    u = _progress(row, TOP, IMPACT)
    y = HAND_TOP[1] + (HAND_ADDRESS[1] - HAND_TOP[1]) * u
    return _back_x(y) + over * BODY_PX * min(1.0, u / 0.1), y


def make_track(*edits: Edit, fps: float = 240.0, over: float = 0.0, mirror: bool = False) -> PixelTrack:
    xy = np.zeros((N, len(JOINTS), 2))
    vis = np.zeros((N, len(JOINTS)))
    for row in range(N):
        pose: Pose = {j: (x, y, 0.99) for j, (x, y) in BASE.items()}
        hx, hy = _hand(row, over)
        pose[Joint.l_wrist] = (hx, hy, 0.99)
        pose[Joint.r_wrist] = (hx, hy, 0.99)
        for edit in edits:
            edit(row, pose)
        for j, joint in enumerate(JOINTS):
            x, y, v = pose[joint]
            xy[row, j] = (1000.0 - x if mirror else x, y)
            vis[row, j] = v
    frames = np.arange(N, dtype=np.int64) + OFFSET
    return PixelTrack(xy=xy, visibility=vis, frame_index=frames, t_ms=frames * 1000.0 / fps, fps=fps)


def events(clarity: float = 1.0) -> list[DetectedEvent]:
    return [
        DetectedEvent(name, row + OFFSET, (row + OFFSET) * 1000 / 240, clarity)
        for name, row in (("address", ADDRESS), ("top", TOP), ("impact", IMPACT))
    ]


def _swing(track: PixelTrack) -> Swing:
    return swing_for(track, events())


# --------------------------------------------------------------------------- edits


def hips_move(body_heights: float, start: int = TOP, stop: int = IMPACT) -> Edit:
    def edit(row: int, pose: Pose) -> None:
        dx = body_heights * BODY_PX * _progress(row, start, stop)
        for j in (Joint.l_hip, Joint.r_hip):
            x, y, v = pose[j]
            pose[j] = (x + dx, y, v)

    return edit


def _rotate(p: tuple[float, float], c: tuple[float, float], deg: float) -> tuple[float, float]:
    a = math.radians(deg)
    dx, dy = p[0] - c[0], p[1] - c[1]
    return c[0] + dx * math.cos(a) - dy * math.sin(a), c[1] + dx * math.sin(a) + dy * math.cos(a)


def _interior(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
    v1, v2 = np.subtract(a, b), np.subtract(c, b)
    return math.degrees(math.acos(np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2))))


def posture_lift(deg: float) -> Edit:
    """The nose rotates about the trail hip so the hip angle opens by `deg` at impact; the knee is unchanged."""
    hip, knee = BASE[Joint.r_hip], BASE[Joint.r_knee]
    base = _interior(BASE[Joint.nose], hip, knee)
    sign = 1.0 if _interior(_rotate(BASE[Joint.nose], hip, 1.0), hip, knee) > base else -1.0

    def edit(row: int, pose: Pose) -> None:
        x, y = _rotate(BASE[Joint.nose], hip, sign * deg * _progress(row, TOP, IMPACT))
        pose[Joint.nose] = (x, y, pose[Joint.nose][2])

    return edit


def trail_hip_tilt(deg: float) -> Edit:
    """The trail hip moves so the ankle -> hip line turns `deg` toward the ball (+x) at the top."""
    ax, ay = BASE[Joint.r_ankle]
    hx, hy = BASE[Joint.r_hip]
    phi0 = math.degrees(math.atan2(hx - ax, ay - hy))

    def edit(row: int, pose: Pose) -> None:
        phi = math.radians(phi0 + deg * _progress(row, ADDRESS, TOP))
        pose[Joint.r_hip] = (ax + math.tan(phi) * (ay - hy), hy, pose[Joint.r_hip][2])

    return edit


def set_vis(joint: Joint, value: float, rows: range | None = None) -> Edit:
    def edit(row: int, pose: Pose) -> None:
        if rows is None or row in rows:
            x, y, _ = pose[joint]
            pose[joint] = (x, y, value)

    return edit


def lead_wrist_hidden(row: int, pose: Pose) -> None:
    x, y, _ = pose[Joint.l_wrist]
    pose[Joint.l_wrist] = (x + 40.0, y + 25.0, 0.04)  # a wild guess where the hidden wrist is
    x, y, _ = pose[Joint.r_wrist]
    pose[Joint.r_wrist] = (x, y, 0.95)


# --------------------------------------------------------------------------- ball direction


def test_ball_direction() -> None:
    assert ball_direction(make_track(), ADDRESS + OFFSET) == 1
    assert ball_direction(make_track(mirror=True), ADDRESS + OFFSET) == -1
    # one foot hidden: the other still decides
    assert ball_direction(make_track(set_vis(Joint.l_heel, 0.1)), ADDRESS + OFFSET) == 1


def test_no_usable_foot_raises() -> None:
    track = make_track(set_vis(Joint.l_heel, 0.1), set_vis(Joint.r_foot_index, 0.2))
    with pytest.raises(MeasurementError, match="no usable foot"):
        ball_direction(track, ADDRESS + OFFSET)


def test_feet_pointing_at_the_camera_raise() -> None:
    def straight(row: int, pose: Pose) -> None:
        for heel, toe in ((Joint.l_heel, Joint.l_foot_index), (Joint.r_heel, Joint.r_foot_index)):
            pose[toe] = (pose[heel][0] + 0.5, pose[toe][1], pose[toe][2])

    with pytest.raises(MeasurementError, match="sideways"):
        ball_direction(make_track(straight), ADDRESS + OFFSET)


# --------------------------------------------------------------------------- the I/O matrix


def test_hip_shift_toward_the_ball() -> None:
    m = hip_toward_ball(_swing(make_track(hips_move(0.07))), ["address", "impact"])
    assert m.value == pytest.approx(0.07)


def test_hip_shift_mirrored_clip() -> None:
    m = hip_toward_ball(_swing(make_track(hips_move(0.07), mirror=True)), ["address", "impact"])
    assert m.value == pytest.approx(0.07)


def test_hips_move_away() -> None:
    m = hip_toward_ball(_swing(make_track(hips_move(-0.03))), ["address", "impact"])
    assert m.value == pytest.approx(-0.03)


def test_posture_lift() -> None:
    m = posture_angle_change(_swing(make_track(posture_lift(12.0))), ["address", "impact"])
    assert m.value == pytest.approx(12.0)


def test_posture_unchanged_is_zero() -> None:
    assert posture_angle_change(_swing(make_track()), ["address", "impact"]).value == pytest.approx(0.0)


@pytest.mark.parametrize("mirror", [False, True])
def test_over_the_top(mirror: bool) -> None:
    m = hand_path_over_top(_swing(make_track(over=0.05, mirror=mirror)), ["top", "impact"])
    assert m.value == pytest.approx(0.05)


def test_on_plane_is_zero() -> None:
    m = hand_path_over_top(_swing(make_track()), ["top", "impact"])
    assert m.value == pytest.approx(0.0, abs=1e-9)


def test_under_the_plane_is_zero() -> None:
    # hands drop inside (away from the ball): the value never goes below the top sample's 0
    assert hand_path_over_top(_swing(make_track(over=-0.05)), ["top", "impact"]).value == 0.0


def test_hand_path_window_ends_at_trail_shoulder_height() -> None:
    # the hands only go over the top late (below shoulder height): outside the window
    def late(row: int, pose: Pose) -> None:
        if row >= TOP + 8:  # hand y 350 > shoulder y 300
            for j in (Joint.l_wrist, Joint.r_wrist):
                x, y, v = pose[j]
                pose[j] = (x + 0.1 * BODY_PX, y, v)

    assert hand_path_over_top(_swing(make_track(late)), ["top", "impact"]).value == pytest.approx(0.0, abs=1e-9)


def test_sway() -> None:
    m = trail_hip_sway(_swing(make_track(trail_hip_tilt(-4.0))), ["address", "top"])
    assert m.value == pytest.approx(-4.0)


def test_sway_mirrored() -> None:
    m = trail_hip_sway(_swing(make_track(trail_hip_tilt(-4.0), mirror=True)), ["address", "top"])
    assert m.value == pytest.approx(-4.0)


def test_lead_wrist_hidden_uses_both_wrists() -> None:
    plain = hand_path_over_top(_swing(make_track(over=0.05)), ["top", "impact"])
    hidden = hand_path_over_top(_swing(make_track(lead_wrist_hidden, over=0.05)), ["top", "impact"])
    assert hidden.value == pytest.approx(plain.value, abs=1e-9)
    # the hand visibility is the larger wrist visibility (0.95), never the lead wrist's 0.04
    assert hidden.visibility == pytest.approx((0.95 + 0.99) / 2)
    assert hidden.visibility >= 0.95


@pytest.mark.parametrize(
    ("edit", "match"),
    [
        (set_vis(Joint.r_knee, 0.1, range(IMPACT, IMPACT + 1)), r"r_knee unusable at impact \(frame 150\)"),
        (set_vis(Joint.nose, 0.1, range(ADDRESS, ADDRESS + 1)), "nose"),
    ],
)
def test_unusable_joint_raises(rules: RuleTable, edit: Edit, match: str) -> None:
    with pytest.raises(MeasurementError, match=match):
        measure(make_track(edit), events(), rules, 240)


def test_unusable_feet_raise(rules: RuleTable) -> None:
    track = make_track(set_vis(Joint.l_heel, 0.0), set_vis(Joint.r_heel, 0.0))
    with pytest.raises(MeasurementError, match="no usable foot"):
        measure(track, events(), rules, 240)


def test_unusable_interior_posture_frame_is_skipped() -> None:
    track = make_track(posture_lift(12.0), set_vis(Joint.r_knee, 0.1, range(TOP + 1, IMPACT)))
    assert posture_angle_change(_swing(track), ["address", "impact"]).value == pytest.approx(12.0)


def test_hands_hidden_at_top_raise() -> None:
    track = make_track(set_vis(Joint.l_wrist, 0.1, range(TOP, TOP + 1)), set_vis(Joint.r_wrist, 0.2, range(TOP, TOP + 1)))
    with pytest.raises(MeasurementError, match="hands"):
        hand_path_over_top(_swing(track), ["top", "impact"])


def test_min_joint_visibility(rules: RuleTable) -> None:
    assert MIN_JOINT_VISIBILITY == 0.3
    impact = range(IMPACT, IMPACT + 1)
    measure(make_track(set_vis(Joint.r_knee, 0.3, impact)), events(), rules, 240)  # exactly 0.3 is usable
    with pytest.raises(MeasurementError, match="r_knee unusable at impact"):
        measure(make_track(set_vis(Joint.r_knee, 0.2999, impact)), events(), rules, 240)


def knee_bend(deg: float) -> Edit:
    """The trail ankle rotates about the trail knee so the knee angle closes by `deg` at impact; the hip angle stays."""
    knee, hip = BASE[Joint.r_knee], BASE[Joint.r_hip]
    base = _interior(hip, knee, BASE[Joint.r_ankle])
    sign = 1.0 if _interior(hip, knee, _rotate(BASE[Joint.r_ankle], knee, 1.0)) < base else -1.0

    def edit(row: int, pose: Pose) -> None:
        x, y = _rotate(BASE[Joint.r_ankle], knee, sign * deg * _progress(row, TOP, IMPACT))
        pose[Joint.r_ankle] = (x, y, pose[Joint.r_ankle][2])

    return edit


def test_posture_knee_angle_change() -> None:
    m = posture_angle_change(_swing(make_track(knee_bend(9.0))), ["address", "impact"])
    assert m.value == pytest.approx(9.0)


def _wrists(row: int, pose: Pose, x: float, y: float, vis: float | None = None) -> None:
    for j in (Joint.l_wrist, Joint.r_wrist):
        pose[j] = (x, y, pose[j][2] if vis is None else vis)


def test_unusable_hand_row_does_not_end_the_downswing_window() -> None:
    def junk(row: int, pose: Pose) -> None:
        if row == TOP + 1:  # a hidden-hand sample far below shoulder height, before the over-the-top samples
            _wrists(row, pose, 0.0, 900.0, vis=0.1)

    m = hand_path_over_top(_swing(make_track(junk, over=0.05)), ["top", "impact"])
    assert m.value == pytest.approx(0.05)


def test_no_usable_backswing_hand_path_raises() -> None:
    hidden = make_track(set_vis(Joint.l_wrist, 0.1, range(ADDRESS, TOP)), set_vis(Joint.r_wrist, 0.1, range(ADDRESS, TOP)))
    with pytest.raises(MeasurementError, match="no usable backswing hand path"):
        hand_path_over_top(_swing(hidden), ["top", "impact"])


def _polyline(row: int, points: list[tuple[int, float, float]]) -> tuple[float, float]:
    """Hand (x, y) at `row` on a path through (row, x, y) points, linear between them."""
    for (r0, x0, y0), (r1, x1, y1) in zip(points[:-1], points[1:], strict=True):
        if r0 <= row <= r1:
            u = (row - r0) / (r1 - r0)
            return x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
    raise AssertionError(row)


def test_downswing_is_compared_with_the_latest_backswing_crossing() -> None:
    # the backswing passes hand height 230 three times: rising (x 510), dipping (x 490), rising again (x ~471.8)
    back = [(0, 650.0, 650.0), (ADDRESS, 650.0, 650.0), (22, 500.0, 200.0), (26, 480.0, 260.0), (TOP, 450.0, 150.0)]

    def path(row: int, pose: Pose) -> None:
        if row <= TOP:
            _wrists(row, pose, *_polyline(row, back))
        elif row == TOP + 1:
            _wrists(row, pose, 520.0, 230.0)
        else:
            _wrists(row, pose, 450.0, 900.0)  # back below shoulder height: the window ends

    m = hand_path_over_top(_swing(make_track(path)), ["top", "impact"])
    latest = 480.0 + (450.0 - 480.0) * (260.0 - 230.0) / (260.0 - 150.0)
    assert m.value == pytest.approx((520.0 - latest) / BODY_PX)


def test_flat_backswing_segment_uses_its_later_point() -> None:
    # the last backswing segment is flat at the top height (x 470 -> 450)
    back = [(0, 650.0, 650.0), (ADDRESS, 650.0, 650.0), (TOP - 1, 470.0, 150.0), (TOP, 450.0, 150.0)]

    def path(row: int, pose: Pose) -> None:
        if row <= TOP:
            _wrists(row, pose, *_polyline(row, back))
        elif row == TOP + 1:
            _wrists(row, pose, 470.0, 150.0)
        else:
            _wrists(row, pose, 450.0, 900.0)

    m = hand_path_over_top(_swing(make_track(path)), ["top", "impact"])
    assert m.value == pytest.approx(20.0 / BODY_PX)


# --------------------------------------------------------------------------- measure()


def test_measure_items(rules: RuleTable) -> None:
    items = measure(make_track(posture_lift(12.0)), events(), rules, 240)
    assert [m.key for m in items] == [f.measurement.key for f in rules.faults.values()]
    assert [m.key for m in items] == ["hip_toward_ball", "posture_angle_change", "hand_path_over_top", "trail_hip_sway"]
    by_key = {m.key: m for m in items}
    for fault in rules.faults.values():
        item = by_key[fault.measurement.key]
        assert item.label == fault.measurement.label
        assert item.thresholds.potential.value == fault.thresholds.potential
        assert item.thresholds.fault.value == fault.thresholds.fault
        assert type(item.value) is float and math.isfinite(item.value)
        assert item.band in ("high", "medium", "low")

    hip = by_key["hip_toward_ball"]
    assert (hip.value, hip.unit, hip.display) == (0.0, "body_height_ratio", "0% of body height")
    assert (hip.thresholds.potential.display, hip.thresholds.fault.display) == ("4% of body height", "9% of body height")
    posture = by_key["posture_angle_change"]
    assert (posture.unit, posture.display) == ("deg", "12°")
    assert (posture.thresholds.potential.display, posture.thresholds.fault.display) == ("5°", "10°")
    sway = by_key["trail_hip_sway"]
    assert sway.unit == "deg"
    assert (sway.thresholds.potential.display, sway.thresholds.fault.display) == ("0°", "-3°")
    assert sway.band == "low"  # reserve
    assert by_key["hand_path_over_top"].band in ("medium", "low")  # capped

    [hip] = [m for m in measure(make_track(hips_move(0.07)), events(), rules, 240) if m.key == "hip_toward_ball"]
    assert hip.value == pytest.approx(0.07)
    assert hip.display == "7% of body height"


def test_measure_bands_follow_the_inputs(rules: RuleTable) -> None:
    track = make_track(hips_move(0.2), over=0.2)
    bands = {m.key: m.band for m in measure(track, events(), rules, 240)}
    assert (bands["hip_toward_ball"], bands["hand_path_over_top"], bands["trail_hip_sway"]) == ("high", "medium", "low")
    bands = {m.key: m.band for m in measure(make_track(posture_lift(30.0)), events(), rules, 240)}
    assert bands["posture_angle_change"] == "high"
    bands = {m.key: m.band for m in measure(make_track(trail_hip_tilt(-10.0)), events(), rules, 240)}
    assert bands["trail_hip_sway"] == "low"  # reserve, whatever the inputs
    bands = {m.key: m.band for m in measure(track, events(), rules, 119.9)}
    assert bands["hip_toward_ball"] == "medium"
    bands = {m.key: m.band for m in measure(track, events(clarity=0.1), rules, 240)}
    assert set(bands.values()) == {"low"}


def test_visibility_of_each_measurement(rules: RuleTable) -> None:
    swing = _swing(make_track(set_vis(Joint.r_knee, 0.6), set_vis(Joint.l_heel, 0.5)))
    # hip: l_hip, r_hip, feet (larger of the feet: right 0.99)
    assert hip_toward_ball(swing, ["address", "impact"]).visibility == pytest.approx(0.99)
    # posture: nose, r_hip, r_knee, r_ankle
    assert posture_angle_change(swing, ["address", "impact"]).visibility == pytest.approx((0.99 * 3 + 0.6) / 4)
    # sway: r_ankle, r_hip
    assert trail_hip_sway(swing, ["address", "top"]).visibility == pytest.approx(0.99)


@pytest.mark.parametrize("fps", [240, 60])
@pytest.mark.parametrize("clarity", [1.0, 0.5, 0.1])
def test_measure_detailed_components_agree_with_confidence(rules: RuleTable, fps: float, clarity: float) -> None:
    track = make_track(hips_move(0.07), set_vis(Joint.r_knee, 0.6), over=0.03)
    evs = events(clarity=clarity)
    detailed = measure_detailed(track, evs, rules, fps)
    assert [item for item, _ in detailed] == measure(track, evs, rules, fps)
    swing = swing_for(track, evs)
    for (item, parts), (fault_key, fault) in zip(detailed, rules.faults.items(), strict=True):
        measured = MEASURES[fault.measurement.key](swing, fault.key_frames)
        rule = FaultRule.from_table(rules, fault_key)
        assert parts == components(measured, rule, evs, measured.visibility, fps)
        if fault_key == "early_extension" and fps >= rules.confidence.high_min:  # uncapped
            assert item.band == lowest(parts.visibility, parts.margin, parts.clarity)


# --------------------------------------------------------------------------- body unit (Story 2.12)


def _ankle_vis(value: float, row: int = ADDRESS) -> Edit:
    def edit(r: int, pose: Pose) -> None:
        if r == row:
            x, y, _ = pose[Joint.l_ankle]
            pose[Joint.l_ankle] = (x, y, value)

    return edit


@pytest.mark.parametrize("vis", [0.45, MIN_JOINT_VISIBILITY])
def test_body_unit_reads_an_ankle_at_the_joint_threshold(vis: float) -> None:
    """The body unit uses the same visibility threshold as every other joint (0.3), not 0.5."""
    swing = swing_for(make_track(_ankle_vis(vis)), events())
    assert swing.body_px == pytest.approx(BODY_PX)


def test_body_unit_below_the_joint_threshold_is_a_measurement_error() -> None:
    with pytest.raises(MeasurementError, match=r"body unit: .*l_ankle visibility 0\.20 < 0\.3"):
        swing_for(make_track(_ankle_vis(0.2)), events())


# --------------------------------------------------------------------------- Story 4.5: the threshold ruler


@pytest.mark.parametrize(
    ("value", "potential", "fault", "unit", "direction", "expected"),
    [
        # early extension: "0%" -> "10%", "rule 9%", value "7%"
        (0.07, 0.047, 0.094, "body_height_ratio", "above", ("7%", "0%", "10%", "5%", "9%")),
        # below: start is the non-fault end (0), end the fault-side end
        (-6.0, 0.0, -3.0, "deg", "below", ("-6°", "0°", "-10°", "0°", "-3°")),
        # value on the good side of a below rule
        (4.0, 0.0, -3.0, "deg", "below", ("4°", "5°", "-5°", "0°", "-3°")),
        # all zero: widened by one step on the fault side
        (0.0, 0.0, 0.0, "deg", "below", ("0°", "0°", "-5°", "0°", "0°")),
        (0.0, 0.0, 0.0, "body_height_ratio", "above", ("0%", "0%", "5%", "0%", "0%")),
        # range already on a step stays put
        (0.1, 0.047, 0.094, "body_height_ratio", "above", ("10%", "0%", "10%", "5%", "9%")),
        (12.0, 14.8, 29.5, "deg", "above", ("12°", "0°", "30°", "15°", "30°")),
        (700.0, 0.0, 1200.0, "ms", "above", ("0.70 s", "0.00 s", "1.50 s", "0.00 s", "1.20 s")),
        (3.0, 0.0, 6.0, "frames", "above", ("3 frames", "0 frames", "10 frames", "0 frames", "6 frames")),
    ],
)
def test_ruler_for(
    value: float, potential: float, fault: float, unit: str, direction: str, expected: tuple[str, ...]
) -> None:
    r = ruler_for(value, potential, fault, unit, direction)  # type: ignore[arg-type]
    assert (r.value_display, r.start.display, r.end.display, r.potential.display, r.fault.display) == expected
    assert (r.potential.value, r.fault.value) == (potential, fault)
    lo, hi = sorted((r.start.value, r.end.value))
    assert lo <= min(0.0, value, potential, fault) and hi >= max(0.0, value, potential, fault)
    assert lo < hi
    assert r.unit_line == ("of body height" if unit == "body_height_ratio" else None)


def test_ruler_end_values() -> None:
    r = ruler_for(0.07, 0.047, 0.094, "body_height_ratio", "above")
    assert (r.start.value, r.end.value) == (0.0, 0.1)
    r = ruler_for(-6.0, 0.0, -3.0, "deg", "below")
    assert (r.start.value, r.end.value) == (0.0, -10.0)


def test_measure_items_carry_a_ruler(rules: RuleTable) -> None:
    for item in measure(make_track(hips_move(0.07)), events(), rules, 240):
        assert item.ruler is not None
        fault = next(f for f in rules.faults.values() if f.measurement.key == item.key)
        assert item.ruler.fault.value == fault.thresholds.fault
        assert item.ruler.potential.value == fault.thresholds.potential
        line = item.ruler.unit_line
        assert item.display == (f"{item.ruler.value_display} {line}" if line else item.ruler.value_display)
        expected_start, expected_end = sorted((item.ruler.start.value, item.ruler.end.value))
        if fault.direction == "above":
            assert (item.ruler.start.value, item.ruler.end.value) == (expected_start, expected_end)
        else:
            assert (item.ruler.start.value, item.ruler.end.value) == (expected_end, expected_start)
