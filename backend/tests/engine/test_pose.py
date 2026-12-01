"""Story 2.5: the pose port in body-relative units (synthetic PoseSequences, no models)."""

from __future__ import annotations

import math

import numpy as np
import pytest
from aicoach_engine.pose import (
    JOINTS,
    BodyRatio,
    Joint,
    JointPoint,
    PixelTrack,
    PoseError,
    PoseFrame,
    PoseSequence,
    angle_deg,
    body_height_px,
    distance_px,
    lead_trail,
    missing_joints,
    run_pose,
    smooth,
    to_body_ratio,
    to_px,
)

PARTS = ("shoulder", "elbow", "wrist", "hip", "knee", "ankle", "heel", "foot_index")


def test_joint_enum_is_exact() -> None:
    expected = ["nose"] + [f"{side}_{part}" for side in ("l", "r") for part in PARTS]
    assert [j.value for j in Joint] == expected
    assert list(JOINTS) == list(Joint)
    assert len(JOINTS) == 17


@pytest.mark.parametrize("part", PARTS)
def test_lead_is_left_and_trail_is_right_for_every_part(part: str) -> None:
    assert lead_trail(part) == (Joint(f"l_{part}"), Joint(f"r_{part}"))  # type: ignore[arg-type]


def test_lead_trail_takes_no_clip_or_handedness() -> None:
    import inspect

    assert list(inspect.signature(lead_trail).parameters) == ["part"]


def test_missing_joints_are_zero_with_no_visibility() -> None:
    joints = missing_joints()
    assert list(joints) == list(JOINTS)
    assert all(p == JointPoint(0.0, 0.0, 0.0) for p in joints.values())


def _seq(points: dict[Joint, tuple[float, float]], w: int, h: int, n: int = 1, vis: float = 1.0) -> PoseSequence:
    frames = []
    for i in range(n):
        joints = missing_joints()
        joints.update({j: JointPoint(x, y, vis) for j, (x, y) in points.items()})
        frames.append(PoseFrame(frame_index=i, t_ms=i * 1000 / 120, joints=joints))
    return PoseSequence(frame_w=w, frame_h=h, frames=tuple(frames))


@pytest.mark.parametrize(("w", "h"), [(1080, 1920), (1920, 1080)])
def test_to_px_gives_45_degrees_in_both_aspect_ratios(w: int, h: int) -> None:
    # a segment of (100, 100) px, expressed in normalised coordinates of each frame
    a = (300 / w, 500 / h)
    b = (400 / w, 600 / h)
    track = to_px(_seq({Joint.l_hip: a, Joint.l_knee: b}, w, h), fps=120)
    pa, pb = track.point(Joint.l_hip, 0), track.point(Joint.l_knee, 0)
    assert pb[0] - pa[0] == pytest.approx(100)
    assert pb[1] - pa[1] == pytest.approx(100)
    assert angle_deg(pa, pb) == pytest.approx(45)
    assert distance_px(pa, pb) == pytest.approx(100 * math.sqrt(2))
    # in normalised units the same segment would not be 45 degrees
    assert angle_deg(a, b) != pytest.approx(45)


def _track(values: np.ndarray, vis: np.ndarray, fps: float = 120.0) -> PixelTrack:
    """A track whose every joint follows `values` (n,) on x and y."""
    n = len(values)
    xy = np.repeat(np.repeat(values[:, None, None], len(JOINTS), axis=1), 2, axis=2).astype(np.float64)
    visibility = np.repeat(vis[:, None], len(JOINTS), axis=1).astype(np.float64)
    return PixelTrack(
        xy=xy,
        visibility=visibility,
        frame_index=np.arange(n, dtype=np.int64),
        t_ms=np.arange(n) * 1000 / fps,
        fps=fps,
    )


def _amplitude(signal: np.ndarray, freq: float, fps: float) -> float:
    t = np.arange(len(signal)) / fps
    s = np.sin(2 * np.pi * freq * t)
    c = np.cos(2 * np.pi * freq * t)
    return 2 * math.hypot(float(signal @ s), float(signal @ c)) / len(signal)


def test_filter_removes_20_hz_jitter_and_keeps_2_hz_motion() -> None:
    fps = 120.0
    n = 600  # 5 s: whole periods of 2 Hz and 20 Hz
    t = np.arange(n) / fps
    slow = 50 * np.sin(2 * np.pi * 2 * t)
    jitter = 5 * np.sin(2 * np.pi * 20 * t)
    out = smooth(_track(slow + jitter + 500, np.ones(n)))
    x = out.xy[:, 0, 0] - 500
    interior = slice(60, n - 60)
    sig = x[interior]
    fps_i = fps
    assert _amplitude(sig, 20, fps_i) <= 0.10 * 5
    assert _amplitude(sig, 2, fps_i) >= 0.90 * 50
    # zero phase: the 2 Hz motion is not delayed
    assert np.max(np.abs(sig - slow[interior])) < 0.10 * 50
    # visibilities untouched
    assert np.array_equal(out.visibility, np.ones((n, len(JOINTS))))


def test_short_gap_is_interpolated_before_filtering() -> None:
    n = 120
    values = np.linspace(100.0, 220.0, n)  # straight line: interpolation and filter keep it
    vis = np.ones(n)
    gap = slice(50, 60)  # 10 frames at 120 fps = 83 ms
    raw = values.copy()
    raw[gap] = 0.0  # garbage while hidden
    vis[gap] = 0.1
    out = smooth(_track(raw, vis))
    np.testing.assert_allclose(out.xy[gap, 3, 1], values[gap], atol=0.5)
    np.testing.assert_allclose(out.xy[:, 3, 0], values, atol=0.5)
    assert np.array_equal(out.visibility[:, 0], vis)


def test_long_gap_keeps_raw_values() -> None:
    n = 160
    values = np.linspace(100.0, 260.0, n)
    vis = np.ones(n)
    gap = slice(50, 80)  # 30 frames at 120 fps = 250 ms
    raw = values.copy()
    raw[gap] = 7.0
    vis[gap] = 0.1
    out = smooth(_track(raw, vis))
    assert np.array_equal(out.xy[gap, 5, 0], raw[gap])  # never invented
    # the good stretches around it are not pulled towards the raw garbage
    np.testing.assert_allclose(out.xy[:50, 5, 0], values[:50], atol=0.5)
    np.testing.assert_allclose(out.xy[80:, 5, 0], values[80:], atol=0.5)


def test_gap_at_the_edge_keeps_raw_values() -> None:
    n = 60
    values = np.linspace(100.0, 160.0, n)
    vis = np.ones(n)
    raw = values.copy()
    raw[:3] = 1.0
    vis[:3] = 0.0  # no good frame before it
    out = smooth(_track(raw, vis))
    assert np.array_equal(out.xy[:3, 0, 0], raw[:3])


def test_gap_limit_is_100_ms_at_the_clips_own_fps() -> None:
    # 6 frames at 60 fps = 100 ms -> filled; 7 frames = 117 ms -> raw
    for frames, filled in ((6, True), (7, False)):
        n = 60
        values = np.linspace(0.0, 59.0, n) + 100
        vis = np.ones(n)
        raw = values.copy()
        raw[20 : 20 + frames] = 0.0
        vis[20 : 20 + frames] = 0.0
        out = smooth(_track(raw, vis, fps=60.0))
        got = out.xy[20 : 20 + frames, 0, 0]
        if filled:
            np.testing.assert_allclose(got, values[20 : 20 + frames], atol=0.5)
        else:
            assert np.array_equal(got, raw[20 : 20 + frames])


@pytest.mark.parametrize("n", [0, 1, 2, 3, 5, 9, 10])
def test_short_sequences_do_not_fail(n: int) -> None:
    values = np.arange(n, dtype=np.float64) + 10
    out = smooth(_track(values, np.ones(n)))
    assert out.xy.shape == (n, len(JOINTS), 2)
    if n < 3:
        assert np.array_equal(out.xy[:, 0, 0], values)


def _swing(w: int, h: int, scale: float, n: int = 240) -> PoseSequence:
    """A synthetic swinging figure centred in a w x h frame, `scale` times its size."""
    frames = []
    cx, cy = w / 2, h / 2
    for i in range(n):
        phase = i / n * 2 * math.pi
        body = {
            Joint.nose: (0.0, -400.0),
            Joint.l_ankle: (-60.0, 400.0),
            Joint.r_ankle: (60.0, 400.0),
            Joint.l_hip: (-40.0 + 20 * math.sin(phase), 0.0),
            Joint.r_wrist: (150 * math.cos(phase), -100 * math.sin(phase)),
        }
        joints = missing_joints()
        for j, (dx, dy) in body.items():
            joints[j] = JointPoint((cx + scale * dx) / w, (cy + scale * dy) / h, 0.95)
        frames.append(PoseFrame(frame_index=i, t_ms=i * 1000 / 120, joints=joints))
    return PoseSequence(frame_w=w, frame_h=h, frames=tuple(frames))


def _ratios(seq: PoseSequence) -> list[float]:
    track = smooth(to_px(seq, 120))
    height = body_height_px(track, 0)
    hip0 = track.point(Joint.l_hip, 0)
    return [
        to_body_ratio(distance_px(hip0, track.point(Joint.l_hip, i)), height).value
        + to_body_ratio(distance_px(track.point(Joint.nose, i), track.point(Joint.r_wrist, i)), height).value
        for i in range(len(seq.frames))
    ]


def test_body_ratios_do_not_depend_on_camera_distance() -> None:
    full = _ratios(_swing(1920, 1080, 1.0))
    half = _ratios(_swing(1920, 1080, 0.5))
    np.testing.assert_allclose(half, full, rtol=0, atol=1e-9)


def test_body_height_is_nose_to_mid_ankle() -> None:
    track = to_px(_swing(1000, 1000, 1.0, n=3), 120)
    assert body_height_px(track, 0) == pytest.approx(800.0)
    ratio = to_body_ratio(80.0, 800.0)
    assert ratio == BodyRatio(0.1, "body_height_ratio")
    assert ratio.unit == "body_height_ratio"


@pytest.mark.parametrize("hidden", [Joint.nose, Joint.l_ankle, Joint.r_ankle])
def test_body_height_unreadable_raises(hidden: Joint) -> None:
    seq = _swing(1000, 1000, 1.0, n=3)
    frame = seq.frames[0]
    joints = dict(frame.joints)
    p = joints[hidden]
    joints[hidden] = JointPoint(p.x, p.y, 0.2)
    frames = (PoseFrame(frame.frame_index, frame.t_ms, joints), *seq.frames[1:])
    track = to_px(PoseSequence(seq.frame_w, seq.frame_h, frames), 120)
    with pytest.raises(PoseError, match=hidden.value):
        body_height_px(track, 0)
    assert body_height_px(track, 1) > 0  # other frames are fine


def test_zero_body_height_raises() -> None:
    seq = _seq({Joint.nose: (0.5, 0.5), Joint.l_ankle: (0.5, 0.5), Joint.r_ankle: (0.5, 0.5)}, 100, 100)
    with pytest.raises(PoseError):
        body_height_px(to_px(seq, 120), 0)
    with pytest.raises(PoseError):
        to_body_ratio(10.0, 0.0)


def test_unknown_frame_raises() -> None:
    track = to_px(_swing(100, 100, 0.1, n=2), 120)
    with pytest.raises(PoseError):
        body_height_px(track, 99)


class _Frame:
    def __init__(self, i: int, image: np.ndarray) -> None:
        self.frame_index = i
        self.t_ms = i * 8.3
        self.image = image


class _OneJoint:
    name = "one"

    def __init__(self) -> None:
        self.seen: list[np.ndarray] = []

    def estimate(self, rgb: np.ndarray, t_ms: float) -> dict[Joint, JointPoint]:
        self.seen.append(rgb)
        return {Joint.nose: JointPoint(0.5, 0.25, 0.9)} if t_ms > 0 else {}

    def close(self) -> None:
        pass


def test_run_pose_fills_every_joint_and_passes_rgb() -> None:
    bgr = np.zeros((4, 6, 3), dtype=np.uint8)
    bgr[..., 0] = 255  # blue in BGR
    est = _OneJoint()
    seq = run_pose(est, [_Frame(0, bgr), _Frame(1, bgr)], frame_w=1920, frame_h=1080)  # type: ignore[list-item]
    assert (seq.frame_w, seq.frame_h) == (1920, 1080)
    assert [f.frame_index for f in seq.frames] == [0, 1]
    assert all(list(f.joints) == list(JOINTS) for f in seq.frames)
    assert seq.frames[0].joints == missing_joints()  # no person
    assert seq.frames[1].joints[Joint.nose] == JointPoint(0.5, 0.25, 0.9)
    assert seq.frames[1].joints[Joint.l_wrist] == JointPoint(0.0, 0.0, 0.0)
    assert est.seen[0][0, 0].tolist() == [0, 0, 255]  # RGB: blue last
