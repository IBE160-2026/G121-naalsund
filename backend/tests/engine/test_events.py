"""Story 2.6: the swing finder and the wrist event detector on synthetic tracks (no video, no model)."""

from __future__ import annotations

import math
import pkgutil
from collections.abc import Callable

import aicoach_engine.adapters
import numpy as np
import pytest
from aicoach_engine.adapters.wrist_events import IMPACT_DELAY_MS, WristEventDetector, impact_row
from aicoach_engine.config import EVENT_DETECTORS, EngineConfig
from aicoach_engine.events import DetectedEvent, body_scale_px, create_event_detector, hand_signal
from aicoach_engine.ingest import (
    MIN_SWING_RISE,
    SwingCandidate,
    coarse_step,
    find_swings,
    swing_window,
)
from aicoach_engine.pose import Joint, JointPoint, PixelTrack, PoseFrame, PoseSequence, missing_joints, smooth, to_px

from .conftest import ADDRESS_Y, golfer_joints, hand_y

FRAME_W, FRAME_H = 720, 1280  # upright portrait, like the iPhone clips
BODY_Y = 0.8  # nose 0.1 -> ankles 0.9: one body height in normalised y

Joints = Callable[[float], dict[Joint, JointPoint]]


def _track(joints: Joints, duration_ms: float, fps: float = 120.0, step: int = 1, first: int = 0) -> PixelTrack:
    """A smoothed track sampled every `step`-th frame of a `fps` clip, frames `first`..."""
    frames = []
    count = math.floor(duration_ms * fps / 1000.0)
    for index in range(first, count, step):
        t = index * 1000.0 / fps
        j = missing_joints()
        j.update(joints(t))
        frames.append(PoseFrame(frame_index=index, t_ms=t, joints=j))
    return smooth(to_px(PoseSequence(FRAME_W, FRAME_H, tuple(frames)), fps / step))


def _golfer(*starts: float, **overrides: JointPoint) -> Joints:
    def joints(t: float) -> dict[Joint, JointPoint]:
        out = golfer_joints(t, tuple(starts))
        out.update({Joint(k): v for k, v in overrides.items()})
        return out

    return joints


def _hands(y_of_t: Callable[[float], float], lead_vis: float = 0.05, trail_vis: float = 0.95) -> Joints:
    def joints(t: float) -> dict[Joint, JointPoint]:
        out = golfer_joints(t, ())
        y = y_of_t(t)
        out[Joint.l_wrist] = JointPoint(0.5, y, lead_vis)
        out[Joint.r_wrist] = JointPoint(0.5, y, trail_vis)
        return out

    return joints


def _coarse(joints: Joints, duration_ms: float, fps: float = 120.0) -> PixelTrack:
    return _track(joints, duration_ms, fps, step=coarse_step(fps))


def _frame(t_ms: float, fps: float = 120.0) -> int:
    return round(t_ms * fps / 1000.0)


def _events(track: PixelTrack) -> dict[str, DetectedEvent]:
    found = WristEventDetector().detect(track)
    assert found is not None
    assert [e.event for e in found] == ["address", "top", "impact"]
    return {e.event: e for e in found}


# --------------------------------------------------------------------------- the hand signal


def test_body_scale_and_hand_height() -> None:
    track = _track(_golfer(), 500)
    assert body_scale_px(track) == pytest.approx(BODY_Y * FRAME_H, rel=1e-6)
    signal = hand_signal(track)
    assert signal is not None
    np.testing.assert_allclose(signal.h, -ADDRESS_Y / BODY_Y, atol=1e-6)
    np.testing.assert_allclose(signal.visibility, 0.95)


def test_hand_point_is_visibility_weighted_not_the_lead_wrist_alone() -> None:
    # the lead wrist is hidden (vis 0.05) and stuck somewhere wrong; the trail wrist leads the mean
    track = _track(_golfer(l_wrist=JointPoint(0.1, 0.95, 0.05)), 300)
    signal = hand_signal(track)
    assert signal is not None
    expected_y = (0.95 * 0.05 + ADDRESS_Y * 0.95) / (0.05 + 0.95)
    np.testing.assert_allclose(signal.h, -expected_y / BODY_Y, atol=1e-6)


def test_no_body_scale() -> None:
    hidden = JointPoint(0.5, 0.9, 0.3)
    joints = _golfer(300.0, l_ankle=hidden, r_ankle=hidden)
    assert body_scale_px(_track(joints, 2500)) is None
    assert hand_signal(_track(joints, 2500)) is None
    assert find_swings(_coarse(joints, 2500)) == []
    assert WristEventDetector().detect(_track(joints, 2500)) is None


# --------------------------------------------------------------------------- the swing finder


def test_one_swing() -> None:
    [swing] = find_swings(_coarse(_golfer(300.0), 2500))
    step = coarse_step(120)
    assert abs(swing.top - _frame(1100)) <= step
    assert abs(swing.impact - _frame(1400)) <= step
    # the last sample within TAKEAWAY_BAND of the address height: shortly after the hands start moving
    assert _frame(300) <= swing.takeaway <= _frame(500)
    assert swing.takeaway < swing.top < swing.impact
    assert all(i % step == 0 for i in (swing.takeaway, swing.top, swing.impact))  # coarse sample frames


def test_no_swing_when_standing_still() -> None:
    assert find_swings(_coarse(_golfer(), 3000)) == []


def test_a_waggle_is_not_a_swing() -> None:
    amplitude = 0.1 * BODY_Y / 2  # 0.1 body heights peak to peak

    def waggle(t: float) -> float:
        return ADDRESS_Y + amplitude * math.sin(2 * math.pi * t / 600.0)

    assert find_swings(_coarse(_hands(waggle), 3000)) == []


def test_two_swings() -> None:
    swings = find_swings(_coarse(_golfer(300.0, 3300.0), 5500))
    assert len(swings) == 2
    assert swings[0].impact < swings[1].takeaway


def test_slow_lowering_after_the_finish_is_not_a_swing() -> None:
    # hands go up slowly, the finish is held, then lowered over 1.5 s: never a fast drop
    top = ADDRESS_Y - 0.6 * BODY_Y

    def finish(t: float) -> float:
        if t < 300:
            return ADDRESS_Y
        if t < 1300:
            return ADDRESS_Y + (top - ADDRESS_Y) * (t - 300) / 1000
        if t < 2000:
            return top
        return top + (ADDRESS_Y - top) * min(1.0, (t - 2000) / 1500)

    assert find_swings(_coarse(_hands(finish), 4000)) == []
    # and after a real swing, the lowered finish adds no second candidate
    def swing_then_lower(t: float) -> float:
        if t < 1900:
            return hand_y(t, (300.0,))
        return hand_y(t, (300.0,)) + (ADDRESS_Y - hand_y(1900, (300.0,))) * min(1.0, (t - 1900) / 1500)

    assert len(find_swings(_coarse(_hands(swing_then_lower), 4000))) == 1


def test_takeaway_before_the_clip_start() -> None:
    joints = _golfer(-200.0)  # the backswing is already moving at frame 0
    [swing] = find_swings(_coarse(joints, 2000))
    assert swing.takeaway <= 2 * coarse_step(120)  # within two coarse samples of the clip start
    start, stop = swing_window(swing, 120, 240)
    assert start == 0
    events = _events(_track(joints, stop * 1000 / 120))
    assert events["address"].frame_index == 0
    assert events["address"].clarity == 0
    assert events["top"].frame_index == pytest.approx(_frame(600), abs=2)


def test_swing_window() -> None:
    swing = SwingCandidate(takeaway=720, top=816, impact=852)
    assert swing_window(swing, 120, 2000) == (720 - 60, 852 + 60 + 1)
    # clamped at both ends of the clip
    assert swing_window(SwingCandidate(takeaway=10, top=80, impact=120), 120, 200) == (0, 181)
    assert swing_window(SwingCandidate(takeaway=10, top=80, impact=120), 120, 144) == (0, 144)  # impact 0.2 s from end


# --------------------------------------------------------------------------- the wrist detector


def test_events_on_one_swing() -> None:
    events = _events(_track(_golfer(300.0), 2500))
    address, top, impact = events["address"], events["top"], events["impact"]
    assert address.frame_index < top.frame_index < impact.frame_index
    assert abs(top.frame_index - _frame(1100)) <= 2
    assert abs(impact.frame_index - _frame(1400 + IMPACT_DELAY_MS)) <= 2
    assert _frame(150) <= address.frame_index <= _frame(320)
    for e in events.values():
        assert 0.0 <= e.clarity <= 1.0
        assert e.t_ms == pytest.approx(e.frame_index * 1000 / 120)
    assert top.clarity > 0.5 and impact.clarity > 0.5 and address.clarity > 0


def test_top_is_the_backswing_peak_not_the_higher_finish() -> None:
    track = _track(_golfer(300.0), 2500)
    signal = hand_signal(track)
    assert signal is not None
    events = _events(track)
    top_row = int(np.flatnonzero(track.frame_index == events["top"].frame_index)[0])
    assert signal.h.max() > signal.h[top_row] + 0.05  # the finish is higher
    assert events["top"].frame_index < _frame(1400)


def test_event_frames_are_full_stream_indices() -> None:
    first = _frame(6000, 240)  # a window that starts 6.0 s into a 240 fps clip
    track = _track(_golfer(6300.0), 8500, fps=240, first=first)
    events = _events(track)
    assert events["top"].frame_index == pytest.approx(_frame(7100, 240), abs=8)
    for e in events.values():
        assert e.frame_index >= first
        assert e.t_ms == pytest.approx(e.frame_index * 1000 / 240, abs=0.01)


def _raw_track(joints: Joints, times_ms: list[float], fps: float) -> PixelTrack:
    """An unsmoothed track with the given presentation timestamps (frame i at times_ms[i])."""
    frames = []
    for index, t in enumerate(times_ms):
        j = missing_joints()
        j.update(joints(t))
        frames.append(PoseFrame(frame_index=index, t_ms=t, joints=j))
    return to_px(PoseSequence(FRAME_W, FRAME_H, tuple(frames)), fps)


def test_address_uses_timestamps_over_a_half_rate_stretch() -> None:
    # from 600 ms the hands drift slowly (0.035 body heights/s, below STILL_SPEED) and keep drifting
    # through the takeaway at 1000 ms, so no frame near the takeaway is still except by that drift
    drift = 0.035 * BODY_Y / 1000.0  # normalised y per ms

    def y(t: float) -> float:
        return hand_y(t, (1000.0,)) + drift * max(0.0, t - 600)

    joints = _hands(y)
    head = 1300.0  # frames up to here arrive at half rate (60 fps), as in iPhone 120 fps clips
    uneven = [i * 1000 / 60 for i in range(round(head * 60 / 1000))]
    uneven += [head + i * 1000 / 120 for i in range(round((2500 - head) * 120 / 1000))]
    even = [i * 1000 / 60 for i in range(round(2500 * 60 / 1000))]  # the same motion at an even 60 fps

    from_even = _events(_raw_track(joints, even, 60.0))
    from_uneven = _events(_raw_track(joints, uneven, 120.0))
    # the head frames carry the same index and time in both tracks, so the still frame must match;
    # index steps x 120 fps read the head as twice as fast, which moves the still frame
    assert from_even["address"].t_ms < head
    assert from_uneven["address"].frame_index == from_even["address"].frame_index
    assert from_uneven["address"].t_ms == pytest.approx(from_even["address"].t_ms)
    assert from_uneven["address"].t_ms > 900


def test_clarity_drops_with_wrist_visibility() -> None:
    clear = _events(_track(_hands(lambda t: hand_y(t, (300.0,)), 0.05, 0.95), 2500))
    murky = _events(_track(_hands(lambda t: hand_y(t, (300.0,)), 0.05, 0.4), 2500))
    for name in ("address", "top", "impact"):
        assert 0.0 <= murky[name].clarity < clear[name].clarity <= 1.0


def test_lead_wrist_hidden_still_works() -> None:
    lead_stuck = JointPoint(0.2, 0.95, 0.05)
    events = _events(_track(_golfer(300.0, l_wrist=lead_stuck), 2500))
    assert abs(events["top"].frame_index - _frame(1100)) <= 2
    assert abs(events["impact"].frame_index - _frame(1400 + IMPACT_DELAY_MS)) <= 2


def test_no_downswing_cannot_be_ordered() -> None:
    assert WristEventDetector().detect(_track(_golfer(), 2000)) is None


def test_top_at_the_window_start_cannot_be_ordered() -> None:
    # the window starts at the top with no still frame before it: address >= top
    track = _track(_golfer(-800.0), 1000)
    assert WristEventDetector().detect(track) is None


# --------------------------------------------------------------------------- the port


def test_factory_returns_the_wrist_detector() -> None:
    assert isinstance(create_event_detector(EngineConfig()), WristEventDetector)
    assert MIN_SWING_RISE == 0.3


def test_no_swingnet_adapter() -> None:
    assert EVENT_DETECTORS == ("wrist",)
    names = [m.name for m in pkgutil.iter_modules(aicoach_engine.adapters.__path__)]
    assert "wrist_events" in names
    assert not [n for n in names if "swingnet" in n.lower()]


# --------------------------------------------------------------------------- impact delay (Story 2.12)


def test_impact_row_is_the_first_frame_past_the_delay() -> None:
    t = np.array([0.0, 8.3, 16.7, 25.0, 33.3, 41.7, 50.0])
    assert impact_row(t, 1, 17.0) == 4  # 8.3 + 17 = 25.3: the first t >= 25.3 is 33.3
    assert impact_row(t, 1, 16.7) == 3  # exactly on a frame: that frame
    assert impact_row(t, 2, 0.0) == 2
    assert impact_row(t, 5, 17.0) == 6  # clamped to the window's last row
    assert impact_row(t, 6, 17.0) == 6


def test_impact_row_on_a_slow_head() -> None:
    t = np.array([0.0, 16.7, 33.3, 41.7, 50.0])  # 60 fps head, then 120 fps
    assert impact_row(t, 0, 17.0) == 2


def test_impact_comes_the_delay_after_the_lowest_hand_point() -> None:
    track = _track(_golfer(300.0), 2500)
    signal = hand_signal(track)
    assert signal is not None
    events = _events(track)
    top_row = int(np.flatnonzero(track.frame_index == events["top"].frame_index)[0])
    lowest = top_row + 1 + int(np.argmin(signal.h[top_row + 1 :]))
    impact = events["impact"]
    assert impact.t_ms >= track.t_ms[lowest] + IMPACT_DELAY_MS
    assert impact.t_ms - track.t_ms[lowest] < IMPACT_DELAY_MS + 1000.0 / 120 + 1e-6
    assert IMPACT_DELAY_MS == 17


def test_impact_delay_is_clamped_to_the_window_end() -> None:
    # the window ends right after the lowest hand point (1400 ms): impact is the last frame
    track = _track(_golfer(300.0), 1405)
    events = _events(track)
    assert events["impact"].frame_index == track.frame_index[-1]
