"""Story 2.10: evidence IDs, chain / drill / mobility and key-frame overlays (FR-10, FR-11, AD-10, AD-17).

No video: a synthetic `PixelTrack` of the conftest golfer, measured by the real `measures`.
"""

from __future__ import annotations

import random
from dataclasses import replace

import numpy as np
import pytest
from aicoach_engine import RuleTable, load_rules
from aicoach_engine.events import DetectedEvent, hand_points
from aicoach_engine.evidence import (
    SKELETON,
    evidence_ids,
    id_number,
    key_frame_items,
    measurement_items,
    merge,
    overlays,
    with_practice,
)
from aicoach_engine.measures import MIN_JOINT_VISIBILITY, measure
from aicoach_engine.pose import JOINTS, Joint, PixelTrack
from aicoach_engine.result import (
    FaultItem,
    MeasurementItem,
    OverlayItem,
    Point2,
    SwingEventItem,
)

from .conftest import PINNED_RULES_PATH, golfer_joints

FPS = 120
SWING = (300.0,)  # takeaway at 300 ms: top 1100 ms, impact 1400 ms
EVENT_FRAMES = {"address": 30, "top": 132, "impact": 168}
_INDEX = {j: i for i, j in enumerate(JOINTS)}


@pytest.fixture(scope="module")
def rules() -> RuleTable:
    return load_rules(PINNED_RULES_PATH)


def _track(width: int = 1920, height: int = 1080, hip_shift: float = 0.0, frames: int = 200) -> PixelTrack:
    xy = np.zeros((frames, len(JOINTS), 2))
    vis = np.zeros((frames, len(JOINTS)))
    t = np.array([i * 1000.0 / FPS for i in range(frames)])
    for i, t_ms in enumerate(t):
        for joint, p in golfer_joints(t_ms, SWING, hip_shift=hip_shift, aspect=height / width).items():
            xy[i, _INDEX[joint]] = (p.x * width, p.y * height)
            vis[i, _INDEX[joint]] = p.visibility
    return PixelTrack(xy=xy, visibility=vis, frame_index=np.arange(frames, dtype=np.int64), t_ms=t, fps=FPS)


def _events(track: PixelTrack) -> list[DetectedEvent]:
    return [
        DetectedEvent(event=e, frame_index=f, t_ms=float(track.t_ms[f]), clarity=0.9)  # type: ignore[arg-type]
        for e, f in EVENT_FRAMES.items()
    ]


def _event_items(events: list[DetectedEvent]) -> list[SwingEventItem]:
    return [SwingEventItem(event=e.event, frame_index=e.frame_index, t_ms=e.t_ms, clarity=e.clarity) for e in events]


def _coords(item: OverlayItem) -> list[Point2]:
    if item.kind == "point":
        return [item.at]
    if item.kind == "polyline":
        return list(item.points)
    return [item.start, item.end]


# --------------------------------------------------------------------------- IDs


def test_evidence_ids_follow_the_rule_table(rules: RuleTable) -> None:
    ids = evidence_ids(rules)
    assert ids == {
        "address": "E1",
        "impact": "E2",
        "hip_toward_ball": "E3",
        "posture_angle_change": "E4",
        "hand_path_over_top": "E5",
        "trail_hip_sway": "E6",  # reserve fault: still measured, still has an ID
        "top": "E7",
    }
    assert evidence_ids(rules) == ids  # a pure function: same table, same IDs
    assert [id_number(i) for i in ("E1", "E7", "E12")] == [1, 7, 12]
    with pytest.raises(ValueError):
        id_number("E0")


def test_items_get_their_ids_whatever_the_input_order(rules: RuleTable) -> None:
    track = _track()
    events = _events(track)
    measured = measure(track, events, rules, FPS)
    ids = evidence_ids(rules)
    frames = key_frame_items(_event_items(events), ids)
    values = measurement_items(measured, ids)
    shuffled_events, shuffled_measured = _event_items(events)[::-1], list(measured)
    random.Random(4).shuffle(shuffled_measured)
    assert key_frame_items(shuffled_events, ids) == frames
    assert measurement_items(shuffled_measured, ids) == values
    assert measurement_items(sorted(measured, key=lambda m: m.label), ids) == values
    assert [(e.id, e.event, e.label) for e in frames] == [
        ("E1", "address", "Address frame"),
        ("E2", "impact", "Impact frame"),
        ("E7", "top", "Top frame"),
    ]
    for item in frames:
        source = next(e for e in events if e.event == item.event)
        assert (item.kind, item.frame_index, item.t_ms) == ("key_frame", source.frame_index, source.t_ms)
    for item, m in zip(values, measured, strict=True):
        assert (item.kind, item.measurement_key, item.label, item.display) == ("measurement", m.key, m.label, m.display)
    assert [e.id for e in merge(values, frames)] == [f"E{n}" for n in range(1, 8)]


# --------------------------------------------------------------------------- chain, drill, mobility


def _fault(key: str, measurement: str, outcome: str) -> FaultItem:
    return FaultItem(
        key=key,
        label=key,
        outcome=outcome,  # type: ignore[arg-type]
        band=None if outcome == "absent" else "medium",
        deciding_measurement=measurement,  # type: ignore[arg-type]
        chain=[],
        drill=None,
        mobility=None,
    )


EXPECTED_CITES = {
    "early_extension": ["E1", "E2", "E3"],  # key frames address, impact
    "loss_of_posture": ["E1", "E2", "E4"],  # key frames address, impact
    "over_the_top": ["E2", "E5", "E7"],  # key frames top, impact
}


def test_verified_faults_get_a_chain_drill_and_mobility(rules: RuleTable) -> None:
    ids = evidence_ids(rules)
    faults = [_fault(k, rules.faults[k].measurement.key, "verified") for k in EXPECTED_CITES]
    filled = with_practice(faults, rules, ids)
    assert [f.key for f in filled] == list(EXPECTED_CITES)
    for item in filled:
        rule = rules.faults[item.key]
        assert [(c.role, c.label, c.likely) for c in item.chain] == [
            ("cause", rule.cause, True),
            ("mechanism", rule.mechanism, False),
            ("fault", rule.label, False),
        ]
        cited = EXPECTED_CITES[item.key]
        assert all(c.evidence_ids == cited for c in item.chain)
        # exactly the deciding measurement plus the fault's own key frames
        assert set(cited) == {ids[rule.measurement.key], *(ids[e] for e in rule.key_frames)}
        assert item.drill is not None and item.mobility is not None
        assert (item.drill.name, item.drill.dose, item.drill.instructions) == (
            rule.drill.name, rule.drill.dose, rule.drill.instructions,
        )  # fmt: skip
        assert item.drill.notice is None
        assert (item.mobility.name, item.mobility.dose, item.mobility.instructions) == (
            rule.mobility.name, rule.mobility.dose, rule.mobility.instructions,
        )  # fmt: skip
        assert item.mobility.notice == rules.coach.medical_notice
        assert item.mobility.instructions is not rule.mobility.instructions  # a copy (AR-11)
    assert faults[0].chain == []  # the input is not changed


@pytest.mark.parametrize("outcome", ["possible", "absent"])
def test_possible_and_absent_faults_get_no_practice(rules: RuleTable, outcome: str) -> None:
    faults = [_fault(k, rules.faults[k].measurement.key, outcome) for k in EXPECTED_CITES]
    for item in with_practice(faults, rules, evidence_ids(rules)):
        assert item.chain == [] and item.drill is None and item.mobility is None
        assert item.outcome == outcome


# --------------------------------------------------------------------------- overlays


def _geometry(
    rules: RuleTable, width: int = 1920, height: int = 1080, hip_shift: float = 0.12, track: PixelTrack | None = None
) -> tuple[dict[str, list[OverlayItem]], list[MeasurementItem], PixelTrack]:
    track = track if track is not None else _track(width, height, hip_shift)
    events = _events(track)
    measured = measure(track, events, rules, FPS)
    return overlays(track, events, measured, width, height), measured, track


def test_overlay_roles_per_key_frame(rules: RuleTable) -> None:
    geometry, measured, _ = _geometry(rules)
    assert list(geometry) == ["address", "top", "impact"]
    roles = {event: {(o.kind, o.role, o.style) for o in items} for event, items in geometry.items()}
    assert roles["address"] == {
        ("point", "pose", "solid"), ("segment", "pose", "solid"),
        ("point", "hip", "solid"), ("segment", "address_line", "dashed"),
    }  # fmt: skip
    assert roles["impact"] == {
        ("point", "pose", "solid"), ("segment", "pose", "solid"), ("point", "hip", "solid"),
        ("segment", "address_line", "dashed"), ("segment", "ghost", "dashed"), ("arrow", "dimension", "solid"),
    }  # fmt: skip
    assert roles["top"] == {
        ("point", "pose", "solid"), ("segment", "pose", "solid"),
        ("polyline", "backswing_path", "solid"), ("polyline", "downswing_path", "dashed"),
    }  # fmt: skip
    for event in ("address", "impact"):
        [ring] = [o for o in geometry[event] if o.kind == "point" and o.role == "hip"]
        assert (ring.joint, ring.ring) == ("mid_hip", True)
        [line] = [o for o in geometry[event] if o.role == "address_line"]
        assert line.kind == "segment" and (line.start.y, line.end.y) == (0.0, 1.0)
        assert line.start.x == line.end.x
    # the arrow: from the address line at the impact mid-hip height to the impact mid-hip, labelled verbatim
    [hip] = [m for m in measured if m.key == "hip_toward_ball"]
    [arrow] = [o for o in geometry["impact"] if o.kind == "arrow"]
    [line] = [o for o in geometry["impact"] if o.role == "address_line"]
    [ring] = [o for o in geometry["impact"] if o.kind == "point" and o.role == "hip"]
    assert arrow.label == hip.display
    assert arrow.start.x == line.start.x and arrow.start.y == ring.at.y
    assert (arrow.end.x, arrow.end.y) == (ring.at.x, ring.at.y)
    # pose points carry joint and visibility; only usable joints
    for event, items in geometry.items():
        points = [o for o in items if o.kind == "point" and o.role == "pose"]
        # the golfer has no elbows (visibility 0) and a hidden lead wrist (0.05)
        hidden = {"l_elbow", "r_elbow", "l_wrist"}
        assert {p.joint for p in points} == {j.value for j in JOINTS} - hidden
        assert all(p.visibility >= MIN_JOINT_VISIBILITY and not p.ring for p in points)
        segments = [o for o in items if o.kind == "segment" and o.role == "pose"]
        assert len(segments) == len(SKELETON) - 4, event  # the four arm lines need an elbow


def test_no_club_geometry(rules: RuleTable) -> None:
    geometry, _, _ = _geometry(rules)
    for items in geometry.values():
        for o in items:
            assert o.role in ("pose", "hip", "address_line", "ghost", "dimension", "backswing_path", "downswing_path")
            if o.kind == "point":
                assert o.joint in {j.value for j in JOINTS} | {"mid_hip"}


@pytest.mark.parametrize(("width", "height"), [(1920, 1080), (720, 1280), (64, 48)])
def test_coordinates_are_pixels_over_the_clip_size(rules: RuleTable, width: int, height: int) -> None:
    geometry, _, track = _geometry(rules, width, height)
    for items in geometry.values():
        for o in items:
            assert all(0.0 <= p.x <= 1.0 and 0.0 <= p.y <= 1.0 for p in _coords(o))
    # a pose point equals its track pixel over the clip size (= JPEG pixel / JPEG size)
    for event, frame in EVENT_FRAMES.items():
        row = track.row(frame)
        for o in geometry[event]:
            if o.kind == "point" and o.role == "pose":
                px, py = track.xy[row, _INDEX[Joint(o.joint)]]
                assert o.at.x == pytest.approx(px / width, abs=1e-6)
                assert o.at.y == pytest.approx(py / height, abs=1e-6)
    # the hand path is the visibility-weighted wrists, usable rows only
    xy, vis = hand_points(track)
    a, t = EVENT_FRAMES["address"], EVENT_FRAMES["top"]
    [back] = [o for o in geometry["top"] if o.role == "backswing_path"]
    usable = [r for r in range(a, t + 1) if vis[r] >= MIN_JOINT_VISIBILITY]
    assert len(back.points) == len(usable)
    assert back.points[0].x == pytest.approx(xy[a, 0] / width, abs=1e-6)
    assert back.points[-1].y == pytest.approx(xy[t, 1] / height, abs=1e-6)


def test_large_clip_matches_the_scaled_jpeg(rules: RuleTable) -> None:
    """A 1920x1080 clip gives a 1280x720 JPEG: px / 1920 equals the JPEG pixel / 1280 within one pixel."""
    from aicoach_engine.adapters.video_cv import scaled_size

    jpeg_w, jpeg_h = scaled_size(1920, 1080, 1280)
    assert (jpeg_w, jpeg_h) == (1280, 720)
    assert scaled_size(64, 48, 1280) == (64, 48)  # never upscaled
    geometry, _, track = _geometry(rules, 1920, 1080)
    row = track.row(EVENT_FRAMES["address"])
    [nose] = [o for o in geometry["address"] if o.kind == "point" and o.joint == "nose"]
    px, py = track.xy[row, _INDEX[Joint.nose]]
    assert nose.at.x * jpeg_w == pytest.approx(px * jpeg_w / 1920, abs=1)
    assert nose.at.y * jpeg_h == pytest.approx(py * jpeg_h / 1080, abs=1)


def test_off_frame_joint_is_dropped_never_clamped(rules: RuleTable) -> None:
    track = _track()
    xy = track.xy.copy()
    row = EVENT_FRAMES["address"]
    xy[row, _INDEX[Joint.r_knee]] = (-5.0, xy[row, _INDEX[Joint.r_knee], 1])
    moved = replace(track, xy=xy)
    geometry, _, _ = _geometry(rules, track=moved)
    clean, _, _ = _geometry(rules, track=track)
    points = {o.joint for o in geometry["address"] if o.kind == "point"}
    assert "r_knee" not in points
    assert points | {"r_knee"} == {o.joint for o in clean["address"] if o.kind == "point"}
    pose_segments = [o for o in geometry["address"] if o.kind == "segment" and o.role == "pose"]
    clean_segments = [o for o in clean["address"] if o.kind == "segment" and o.role == "pose"]
    assert len(pose_segments) == len(clean_segments) - 2  # r_hip-r_knee and r_knee-r_ankle
    # the ghost on impact is the address pose: it loses the same two lines
    ghost = [o for o in geometry["impact"] if o.role == "ghost"]
    assert len(ghost) == len([o for o in clean["impact"] if o.role == "ghost"]) - 2
    for items in geometry.values():
        assert all(0.0 <= p.x <= 1.0 for o in items for p in _coords(o))


def test_polyline_keeps_only_in_frame_points(rules: RuleTable) -> None:
    track = _track()
    xy = track.xy.copy()
    a, t = EVENT_FRAMES["address"], EVENT_FRAMES["top"]
    for joint in (Joint.l_wrist, Joint.r_wrist):
        xy[a + 1 : a + 6, _INDEX[joint], 1] = -10.0  # five backswing rows above the frame
    geometry, _, _ = _geometry(rules, track=replace(track, xy=xy))
    [back] = [o for o in geometry["top"] if o.role == "backswing_path"]
    assert len(back.points) == (t - a + 1) - 5
    # a path with fewer than two in-frame points is dropped
    xy[a : t + 1, _INDEX[Joint.l_wrist], 1] = -10.0
    xy[a : t + 1, _INDEX[Joint.r_wrist], 1] = -10.0
    xy[t, :, :] = track.xy[t]  # the top row stays in frame: one point only
    geometry, _, _ = _geometry(rules, track=replace(track, xy=xy))
    assert not any(o.role == "backswing_path" for o in geometry["top"])


def test_hidden_hips_drop_ring_line_and_arrow(rules: RuleTable) -> None:
    track = _track()
    vis = track.visibility.copy()
    vis[EVENT_FRAMES["impact"], _INDEX[Joint.l_hip]] = 0.1
    measured_track = track  # measure on the clean track (the hips must be usable there)
    events = _events(measured_track)
    measured = measure(measured_track, events, rules, FPS)
    geometry = overlays(replace(track, visibility=vis), events, measured, 1920, 1080)
    assert not any(o.kind == "arrow" for o in geometry["impact"])
    assert not any(o.role == "hip" for o in geometry["impact"])
    assert any(o.role == "address_line" for o in geometry["impact"])  # the address hips are fine
