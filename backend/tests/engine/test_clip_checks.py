"""Story 2.7: the clip checks on synthetic pixel tracks (no video, no model)."""

from __future__ import annotations

import dataclasses
import math
from collections.abc import Callable

import numpy as np
import pytest
from aicoach_engine import RuleTable, load_rules
from aicoach_engine.adapters.video_cv import FrameLight, VideoProbe, frame_light
from aicoach_engine.events import body_scale_px
from aicoach_engine.formatting import format_check
from aicoach_engine.ingest import (
    BODY_OUT_SHARE,
    CheckResult,
    SwingCandidate,
    check_spans,
    clip_checks,
    coarse_step,
    find_swings,
    framing_check,
    light_check,
    swing_check,
    view_check,
)
from aicoach_engine.pose import (
    JOINTS,
    Joint,
    JointPoint,
    PixelTrack,
    PoseFrame,
    PoseSequence,
    missing_joints,
    smooth,
    to_px,
)
from aicoach_engine.result import ClipCheck

from .conftest import PINNED_RULES_PATH, golfer_joints

FRAME_W, FRAME_H = 720, 1280  # upright portrait, like the iPhone clips
FPS = 120
DURATION_MS = 2500.0
INDEX = {j: i for i, j in enumerate(JOINTS)}

Joints = Callable[[float], dict[Joint, JointPoint]]


@pytest.fixture(scope="module")
def rules() -> RuleTable:
    return load_rules(PINNED_RULES_PATH)


def _coarse(joints: Joints, duration_ms: float = DURATION_MS) -> PixelTrack:
    """A smoothed coarse track (every `coarse_step`-th frame of a 120 fps clip), as `find_swings` reads it."""
    step = coarse_step(FPS)
    frames = []
    for index in range(0, math.floor(duration_ms * FPS / 1000.0), step):
        t = index * 1000.0 / FPS
        j = missing_joints()
        j.update(joints(t))
        frames.append(PoseFrame(frame_index=index, t_ms=t, joints=j))
    return smooth(to_px(PoseSequence(FRAME_W, FRAME_H, tuple(frames)), FPS / step))


def _golfer(**shape: bool) -> Joints:
    return lambda t: golfer_joints(t, (300.0,), **shape)


def _probe(track: PixelTrack) -> VideoProbe:
    count = int(track.frame_index[-1]) + 1
    return VideoProbe(
        fps=FPS,
        duration_ms=count * 1000 / FPS,
        width=FRAME_W,
        height=FRAME_H,
        rotation=0,
        timestamps_ms=tuple(i * 1000 / FPS for i in range(count)),
        frame_count=count,
    )


GOOD_LIGHT = FrameLight(luma=130.0, sharpness=480.0)


def _lights(track: PixelTrack, light: FrameLight = GOOD_LIGHT) -> dict[int, FrameLight]:
    return {int(i): light for i in track.frame_index}


FPS_PASS = CheckResult(ClipCheck(key="fps", outcome="pass", display="120 fps"))


def _all(track: PixelTrack, rules: RuleTable, light: FrameLight = GOOD_LIGHT) -> list[CheckResult]:
    return clip_checks(track, find_swings(track), _lights(track, light), _probe(track), FPS_PASS, rules)


def _codes(results: list[CheckResult] | CheckResult) -> list[str]:
    items = results if isinstance(results, list) else [results]
    return [r.code for c in items for r in c.reasons]


def _with(track: PixelTrack, xy: np.ndarray | None = None, vis: np.ndarray | None = None) -> PixelTrack:
    return dataclasses.replace(
        track, xy=track.xy if xy is None else xy, visibility=track.visibility if vis is None else vis
    )


def _all_rows(track: PixelTrack) -> np.ndarray:
    return np.ones(len(track.frame_index), dtype=bool)


# --------------------------------------------------------------------------- all five


def test_clean_dtl_passes_every_check_in_order(rules: RuleTable) -> None:
    track = _coarse(_golfer())
    results = _all(track, rules)
    assert [(c.check.key, c.check.outcome, c.check.display) for c in results] == [
        ("view", "pass", "Down the line view"),
        ("framing", "pass", "Whole body and hands in frame"),
        ("fps", "pass", "120 fps"),
        ("light", "pass", "Good light, sharp frames"),
        ("swing", "pass", "One swing found"),
    ]
    assert _codes(results) == []


def test_spans_with_one_swing_and_without() -> None:
    track = _coarse(_golfer())
    [swing] = find_swings(track)
    spans = check_spans(track, [swing], FPS, 300)
    frames = track.frame_index
    assert spans.span.any() and not spans.span.all()
    assert frames[spans.span].min() >= max(0, swing.takeaway - FPS // 2)
    assert frames[spans.address].max() <= swing.takeaway
    assert not (spans.address & ~spans.span).any()
    whole = check_spans(track, [], FPS, 300)
    assert whole.span.all() and whole.address.all()


# --------------------------------------------------------------------------- view


def test_face_on_is_not_dtl(rules: RuleTable) -> None:
    results = _all(_coarse(_golfer(face_on=True)), rules)
    assert _codes(results) == ["not_dtl"]
    assert (results[0].check.outcome, results[0].check.display) == ("fail", "Face-on view")


TURN_MS = 700.0  # after the detected takeaway (<= 500 ms), before the top (1100 ms)


@pytest.mark.parametrize(
    ("face_on_after_takeaway", "codes", "outcome"),
    [(True, [], "pass"), (False, ["not_dtl"], "fail")],
)
def test_view_reads_only_the_address_samples(
    rules: RuleTable, face_on_after_takeaway: bool, codes: list[str], outcome: str
) -> None:
    def joints(t: float) -> dict[Joint, JointPoint]:
        face_on = (t > TURN_MS) == face_on_after_takeaway
        return golfer_joints(t, (300.0,), face_on=face_on)

    track = _coarse(joints)
    [swing] = find_swings(track)
    assert swing.takeaway * 1000 / FPS < TURN_MS
    results = _all(track, rules)
    assert _codes(results) == codes
    assert results[0].check.outcome == outcome


def test_view_without_a_usable_sample_is_not_checked(rules: RuleTable) -> None:
    track = _coarse(_golfer())
    vis = track.visibility.copy()
    vis[:, INDEX[Joint.l_hip]] = 0.3  # below VIEW_MIN_VISIBILITY everywhere
    result = view_check(_with(track, vis=vis), _all_rows(track), rules)
    assert (result.check.outcome, result.check.display, result.reasons) == ("warn", "View not checked", ())


# --------------------------------------------------------------------------- framing


def _framing(track: PixelTrack, rules: RuleTable) -> CheckResult:
    return framing_check(track, _all_rows(track), find_swings(track), FRAME_W, FRAME_H, rules)


def test_feet_cut_is_body_out_of_frame(rules: RuleTable) -> None:
    track = _coarse(_golfer(feet_cut=True))
    result = _framing(track, rules)
    assert _codes(result) == ["body_out_of_frame"]
    assert (result.check.outcome, result.check.display) == ("fail", "Body out of frame")


def test_feet_outside_the_frame_even_when_visible_is_body_out_of_frame(rules: RuleTable) -> None:
    track = _coarse(_golfer())
    xy = track.xy.copy()
    for joint in (Joint.l_foot_index, Joint.r_foot_index):
        xy[:, INDEX[joint], 1] = FRAME_H + 10  # below the frame, visibility unchanged (0.95)
    assert _codes(_framing(_with(track, xy=xy), rules)) == ["body_out_of_frame"]


@pytest.mark.parametrize(("share", "codes"), [(0.4, ["body_out_of_frame"]), (BODY_OUT_SHARE, [])])
def test_low_visibility_share(rules: RuleTable, share: float, codes: list[str]) -> None:
    track = _coarse(_golfer())
    vis = track.visibility.copy()
    n = len(vis)
    vis[: math.floor(share * n), INDEX[Joint.r_heel]] = 0.1  # below FRAME_MIN_VISIBILITY
    assert _codes(_framing(_with(track, vis=vis), rules)) == codes


def test_half_hidden_lead_knee_passes(rules: RuleTable) -> None:
    track = _coarse(_golfer())
    vis = track.visibility.copy()
    vis[:, INDEX[Joint.l_knee]] = 0.3  # as low as on the tuning clips
    result = _framing(_with(track, vis=vis), rules)
    assert (result.check.outcome, result.reasons) == ("pass", ())


def test_hands_outside_the_frame_are_club_out_of_frame(rules: RuleTable) -> None:
    result = _framing(_coarse(_golfer(hands_out=True)), rules)
    assert _codes(result) == ["club_out_of_frame"]
    assert (result.check.outcome, result.check.display) == ("fail", "Hands out of frame")


def _hands_at_top(track: PixelTrack, x: float, y: float) -> tuple[PixelTrack, SwingCandidate]:
    [swing] = find_swings(track)
    row = track.row(swing.top)
    xy = track.xy.copy()
    for joint in (Joint.l_wrist, Joint.r_wrist):
        xy[row, INDEX[joint]] = (x, y)
    return _with(track, xy=xy), swing


def test_hands_near_the_top_edge_at_the_top_are_club_out_of_frame(rules: RuleTable) -> None:
    track = _coarse(_golfer())
    body = body_scale_px(track)
    assert body is not None
    near, swing = _hands_at_top(track, FRAME_W / 2, 0.1 * body)  # 0.1 body heights below the top edge
    result = framing_check(near, _all_rows(near), [swing], FRAME_W, FRAME_H, rules)
    assert _codes(result) == ["club_out_of_frame"]
    side, swing = _hands_at_top(track, FRAME_W - 0.2 * body, FRAME_H / 2)  # 0.2 body heights from the right edge
    assert _codes(framing_check(side, _all_rows(side), [swing], FRAME_W, FRAME_H, rules)) == ["club_out_of_frame"]
    left, swing = _hands_at_top(track, 0.2 * body, FRAME_H / 2)  # 0.2 body heights from the left edge
    assert _codes(framing_check(left, _all_rows(left), [swing], FRAME_W, FRAME_H, rules)) == ["club_out_of_frame"]
    clear, swing = _hands_at_top(track, FRAME_W / 2, 0.5 * body)
    assert _codes(framing_check(clear, _all_rows(clear), [swing], FRAME_W, FRAME_H, rules)) == []


def test_body_and_hands_out_give_both_reasons_in_order(rules: RuleTable) -> None:
    result = _framing(_coarse(_golfer(feet_cut=True, hands_out=True)), rules)
    assert _codes(result) == ["body_out_of_frame", "club_out_of_frame"]
    assert result.check.display == "Body and hands out of frame"


def test_no_person_is_body_out_of_frame_and_not_checked_elsewhere(rules: RuleTable) -> None:
    track = _coarse(lambda t: {})
    results = _all(track, rules)
    assert _codes(results) == ["body_out_of_frame"]
    outcomes = {c.check.key: c.check.outcome for c in results}
    assert outcomes == {"view": "warn", "framing": "fail", "fps": "pass", "light": "pass", "swing": "warn"}


# --------------------------------------------------------------------------- light


def test_frame_light_of_dark_blurred_and_textured_frames(rules: RuleTable) -> None:
    rng = np.random.default_rng(7)
    dark = np.full((48, 64, 3), 12, dtype=np.uint8)
    flat = np.full((48, 64, 3), 128, dtype=np.uint8)
    textured = rng.integers(70, 190, size=(48, 64, 3), dtype=np.uint8)
    for image, codes in ((dark, ["too_dark_or_blurred"]), (flat, ["too_dark_or_blurred"]), (textured, [])):
        light = frame_light(image)
        result = light_check({i: light for i in range(5)}, list(range(5)), rules)
        assert _codes(result) == codes
        assert result.check.display == ("Too dark or blurred" if codes else "Good light, sharp frames")


def test_light_uses_the_median_over_the_span_only(rules: RuleTable) -> None:
    dark = FrameLight(luma=10.0, sharpness=500.0)
    lights = {0: dark, 1: dark, 2: GOOD_LIGHT, 3: GOOD_LIGHT, 4: GOOD_LIGHT}
    assert _codes(light_check(lights, [0, 1, 2, 3, 4], rules)) == []
    assert _codes(light_check(lights, [0, 1, 2], rules)) == ["too_dark_or_blurred"]
    assert light_check(lights, [], rules).check.outcome == "warn"


def test_dark_clip_through_all_checks(rules: RuleTable) -> None:
    track = _coarse(_golfer())
    assert _codes(_all(track, rules, FrameLight(luma=20.0, sharpness=480.0))) == ["too_dark_or_blurred"]
    assert _codes(_all(track, rules, FrameLight(luma=130.0, sharpness=10.0))) == ["too_dark_or_blurred"]


# --------------------------------------------------------------------------- swing


def test_swing_check(rules: RuleTable) -> None:
    one = [SwingCandidate(1, 2, 3)]
    assert swing_check(one, True, False, rules).check.outcome == "pass"
    many = swing_check(one * 2, True, False, rules)
    assert (many.check.outcome, many.check.display) == ("fail", "More than one swing")
    assert _codes(many) == ["multiple_swings"]
    none = swing_check([], True, True, rules)
    assert (none.check.outcome, none.check.display, _codes(none)) == ("fail", "No swing found", ["no_swing"])
    assert _codes(swing_check([], False, False, rules)) == ["no_swing"]  # no body scale alone is not enough
    # no body scale and the body already out of frame: the frame problem is the honest reason
    warn = swing_check([], False, True, rules)
    assert (warn.check.outcome, warn.check.display, warn.reasons) == ("warn", "Swing not checked", ())


# --------------------------------------------------------------------------- reasons and displays


def test_every_reason_has_its_rule_table_guide_step_and_copy(rules: RuleTable) -> None:
    results = [
        *_all(_coarse(_golfer(face_on=True, feet_cut=True)), rules, FrameLight(10.0, 10.0)),
        _framing(_coarse(_golfer(hands_out=True)), rules),
        swing_check([], True, False, rules),
        swing_check([SwingCandidate(1, 2, 3)] * 2, True, False, rules),
    ]
    reasons = [r for c in results for r in c.reasons]
    assert {r.code for r in reasons} == {
        "not_dtl",
        "body_out_of_frame",
        "club_out_of_frame",
        "too_dark_or_blurred",
        "no_swing",
        "multiple_swings",
    }
    for r in reasons:
        spec = rules.reasons[r.code]
        assert (r.guide_step, r.label, r.detail) == (spec.guide_step, spec.label, spec.detail)


def test_displays_come_from_the_formatter(rules: RuleTable) -> None:
    results = _all(_coarse(_golfer(face_on=True, feet_cut=True)), rules, FrameLight(10.0, 10.0))
    assert [c.check.display for c in results] == [
        format_check("view", "fail"),
        format_check("framing", "body"),
        "120 fps",
        format_check("light", "fail"),
        format_check("swing", "warn"),
    ]
