"""Ingest: read the clip, find the swing and run the clip checks (FR-8, AD-15).

Story 2.4 runs decodability and fps. `undecodable` is the only short-circuit:
every other clip gets the coarse pose pass and all five clip checks (Story
2.7), in this order, which is also the order of `clip_checks` and `reasons`:

- `view`: median shoulder width / torso length over the address samples;
  above `NOT_DTL_RATIO` is face-on (`not_dtl`); no usable sample -> `warn`.
- `framing`: a body joint hidden (visibility < `FRAME_MIN_VISIBILITY`) or
  outside the frame in more than `BODY_OUT_SHARE` of the span samples ->
  `body_out_of_frame`; the hand point outside the frame, or within
  `CLUB_EDGE_MARGIN` body heights of the top/left/right edge at the top ->
  `club_out_of_frame` (no club tracking: the hands stand in for the club).
- `fps`: below `confidence.reject_below` -> `fps_below_30`; below `high_min` -> warn.
- `light`: median luma < `MIN_LUMA` or median Laplacian variance <
  `MIN_SHARPNESS` over the span (frames as fed to pose) -> `too_dark_or_blurred`.
- `swing`: one candidate passes, none is `no_swing`, more `multiple_swings`;
  with no body scale and `body_out_of_frame` already found the count is not
  checked (`warn`, no reason).

The span is the coarse samples inside `swing_window` when there is exactly one
swing candidate (address samples: those up to the takeaway), else the whole
clip. The engine never re-checks the extension or the duration: the upload
route did.

Story 2.6 adds the swing finder. `find_swings` reads a coarse pose pass (about
`COARSE_RATE_HZ` samples per second, every `coarse_step(fps)`-th frame): a swing
is a hand-height peak (the top of the backswing) followed within
`MAX_DOWNSWING_S` by a drop of at least `MIN_SWING_RISE` body heights (the
downswing). No candidate is `no_swing`, more than one `multiple_swings`; for
exactly one, `swing_window` gives the frames the full-rate pose pass runs on, so
pose never runs at full rate on the whole clip (NFR-1).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import numpy.typing as npt
from scipy.signal import find_peaks

from aicoach_engine.adapters.video_cv import FrameLight, UndecodableError, VideoProbe, VideoReader
from aicoach_engine.events import body_scale_px, hand_points, hand_signal
from aicoach_engine.formatting import format_check, format_display, fps_number
from aicoach_engine.pose import JOINTS, Joint, PixelTrack
from aicoach_engine.result import CheckKey, CheckOutcome, ClipCheck, FilmBetter, ReasonItem
from aicoach_engine.rules import ReasonCode, RuleTable

__all__ = [
    "BODY_JOINTS",
    "BODY_OUT_SHARE",
    "CLUB_EDGE_MARGIN",
    "COARSE_RATE_HZ",
    "FRAME_MIN_VISIBILITY",
    "MAX_DOWNSWING_S",
    "MIN_LUMA",
    "MIN_SHARPNESS",
    "MIN_SWING_RISE",
    "NOT_DTL_RATIO",
    "TAKEAWAY_BAND",
    "TAKEAWAY_LOOKBACK_S",
    "VIEW_MIN_VISIBILITY",
    "WINDOW_MARGIN_S",
    "CheckResult",
    "CheckSpans",
    "IngestOutcome",
    "SwingCandidate",
    "check_spans",
    "clip_checks",
    "coarse_step",
    "find_swings",
    "framing_check",
    "ingest",
    "light_check",
    "reason_item",
    "swing_check",
    "swing_window",
    "view_check",
]

# tuned on the tuning split only
COARSE_RATE_HZ = 30  # samples per second of the coarse pose pass that finds the swing
# tuned on the tuning split only
MIN_SWING_RISE = 0.3  # body heights: the top's peak prominence and the downswing's least drop
# tuned on the tuning split only
MAX_DOWNSWING_S = 0.6  # seconds after the top within which the downswing drop must happen
# tuned on the tuning split only
TAKEAWAY_BAND = 0.05  # body heights above the lowest pre-top hand height that still count as address
# tuned on the tuning split only
TAKEAWAY_LOOKBACK_S = 2.0  # seconds before the top in which the takeaway is searched
# tuned on the tuning split only
WINDOW_MARGIN_S = 0.5  # seconds of full-rate pose before the takeaway and after impact

# Story 2.7 clip checks: [ASSUMPTION] cut-offs, adjusted only on the tuning split (Story 2.12)
# tuned on the tuning split only
VIEW_MIN_VISIBILITY = 0.5  # shoulders and hips at least this visible for a view sample
# tuned on the tuning split only
NOT_DTL_RATIO = 0.5  # median shoulder width / torso length above this is face-on (DTL medians <= 0.21)
# tuned on the tuning split only
FRAME_MIN_VISIBILITY = 0.15  # a body joint below this visibility counts as cut (DTL lead knee >= 0.30)
# tuned on the tuning split only
BODY_OUT_SHARE = 0.2  # share of body-cut span samples above which the body is out of frame
# tuned on the tuning split only
CLUB_EDGE_MARGIN = 0.3  # body heights: hands at the top closer than this to the top/left/right edge
# tuned on the tuning split only
MIN_LUMA = 40.0  # median mean luma (0..255) below this is too dark (tuning medians 130-134)
# tuned on the tuning split only
MIN_SHARPNESS = 40.0  # median Laplacian variance below this is too blurred (tuning medians 484-514)

BODY_JOINTS: tuple[Joint, ...] = (
    Joint.nose,
    Joint.l_shoulder,
    Joint.r_shoulder,
    Joint.l_hip,
    Joint.r_hip,
    Joint.l_knee,
    Joint.r_knee,
    Joint.l_ankle,
    Joint.r_ankle,
    Joint.l_heel,
    Joint.r_heel,
    Joint.l_foot_index,
    Joint.r_foot_index,
)
_INDEX = {j: i for i, j in enumerate(JOINTS)}


@dataclass(frozen=True)
class CheckResult:
    """One clip check and the rejection reasons it found (in check order)."""

    check: ClipCheck
    reasons: tuple[ReasonItem, ...] = ()


@dataclass(frozen=True)
class IngestOutcome:
    """The probe and the fps check; `reasons` holds only `undecodable` (then `probe` and `fps` are None)."""

    probe: VideoProbe | None
    fps: CheckResult | None = None
    fps_warning: str | None = None
    film_better: list[FilmBetter] = field(default_factory=list)
    reasons: list[ReasonItem] = field(default_factory=list)

    @property
    def rejected(self) -> bool:
        """Undecodable: no other check can run."""
        return bool(self.reasons)


def reason_item(rules: RuleTable, code: ReasonCode, **values: str) -> ReasonItem:
    """A rejection reason with its label and detail copied from the rule table."""
    reason = rules.reasons[code]
    return ReasonItem(
        code=code,
        guide_step=reason.guide_step,
        label=reason.label.format(**values),
        detail=reason.detail.format(**values),
    )


def ingest(video_path: str | Path, rules: RuleTable) -> IngestOutcome:
    try:
        probe = VideoReader(video_path).probe()
    except UndecodableError:
        return IngestOutcome(probe=None, reasons=[reason_item(rules, "undecodable")])

    fps = probe.fps
    shown = fps_number(fps)
    display = format_display(fps, "fps")
    if fps < rules.confidence.reject_below:
        # not a short-circuit: the other clip checks still run (Story 2.7)
        return IngestOutcome(
            probe=probe,
            fps=CheckResult(
                ClipCheck(key="fps", outcome="fail", display=display),
                (reason_item(rules, "fps_below_30", fps=shown),),
            ),
        )
    if fps < rules.confidence.high_min:
        low = rules.reasons["low_fps"]
        return IngestOutcome(
            probe=probe,
            fps=CheckResult(ClipCheck(key="fps", outcome="warn", display=display)),
            fps_warning=rules.coach.fps_warning.format(fps=shown),
            film_better=[FilmBetter(code="low_fps", guide_step=low.guide_step)],
        )
    return IngestOutcome(probe=probe, fps=CheckResult(ClipCheck(key="fps", outcome="pass", display=display)))


# --------------------------------------------------------------------------- swing finder


@dataclass(frozen=True)
class SwingCandidate:
    """One swing found by the coarse pass; full-stream frame indices."""

    takeaway: int
    top: int
    impact: int


def coarse_step(fps: float) -> int:
    """Every how many frames the coarse pass samples: about `COARSE_RATE_HZ` per second."""
    return max(1, round(fps / COARSE_RATE_HZ))


def find_swings(coarse_track: PixelTrack) -> list[SwingCandidate]:
    """Swing candidates on a smoothed coarse track (empty when the body scale is unreadable).

    A candidate is a hand-height peak with prominence >= `MIN_SWING_RISE` after
    which the hands drop by >= `MIN_SWING_RISE` within `MAX_DOWNSWING_S`: the
    backswing top and the fast downswing. A slow lowering after the finish is
    not a swing.
    """
    signal = hand_signal(coarse_track)
    if signal is None or len(signal.h) < 3:
        return []
    h = signal.h
    t = coarse_track.t_ms
    peaks, _ = find_peaks(h, prominence=MIN_SWING_RISE)
    out: list[SwingCandidate] = []
    for p in peaks:
        after = np.flatnonzero((t > t[p]) & (t <= t[p] + MAX_DOWNSWING_S * 1000.0))
        if after.size == 0:
            continue
        low = int(after[np.argmin(h[after])])
        if h[p] - h[low] < MIN_SWING_RISE:
            continue
        before = np.flatnonzero((t >= t[p] - TAKEAWAY_LOOKBACK_S * 1000.0) & (t < t[p]))
        takeaway = 0
        if before.size:
            lowest = h[before].min()
            near = before[h[before] <= lowest + TAKEAWAY_BAND]
            takeaway = int(near[-1])
        frames = coarse_track.frame_index
        out.append(SwingCandidate(takeaway=int(frames[takeaway]), top=int(frames[p]), impact=int(frames[low])))
    return out


def swing_window(swing: SwingCandidate, fps: float, frame_count: int) -> tuple[int, int]:
    """[start, stop) of the full-rate pose pass: takeaway - margin ... impact + margin, clamped to the clip."""
    margin = round(WINDOW_MARGIN_S * fps)
    start = max(0, swing.takeaway - margin)
    stop = min(frame_count, swing.impact + margin + 1)
    return start, stop


# --------------------------------------------------------------------------- clip checks (Story 2.7)

BoolArray = npt.NDArray[np.bool_]


@dataclass(frozen=True)
class CheckSpans:
    """Row masks over the coarse track: the check span and its address samples."""

    span: BoolArray
    address: BoolArray


def check_spans(coarse: PixelTrack, swings: Sequence[SwingCandidate], fps: float, frame_count: int) -> CheckSpans:
    """One candidate: the samples in its `swing_window`, address = those up to the takeaway; else every sample."""
    n = len(coarse.frame_index)
    if len(swings) != 1:
        return CheckSpans(span=np.ones(n, dtype=bool), address=np.ones(n, dtype=bool))
    start, stop = swing_window(swings[0], fps, frame_count)
    frames = coarse.frame_index
    span = (frames >= start) & (frames < stop)
    return CheckSpans(span=span, address=span & (frames <= swings[0].takeaway))


def _check(key: CheckKey, outcome: CheckOutcome, variant: str, *reasons: ReasonItem) -> CheckResult:
    return CheckResult(ClipCheck(key=key, outcome=outcome, display=format_check(key, variant)), reasons)


def view_check(coarse: PixelTrack, address: BoolArray, rules: RuleTable) -> CheckResult:
    """Down the line or face-on, from the median shoulder width / torso length at address."""
    ls, rs, lh, rh = (_INDEX[j] for j in (Joint.l_shoulder, Joint.r_shoulder, Joint.l_hip, Joint.r_hip))
    vis = coarse.visibility[address]
    xy = coarse.xy[address]
    seen = (vis[:, [ls, rs, lh, rh]] >= VIEW_MIN_VISIBILITY).all(axis=1)
    width = np.hypot(*(xy[:, ls] - xy[:, rs]).T)
    torso = np.hypot(*((xy[:, ls] + xy[:, rs]) / 2.0 - (xy[:, lh] + xy[:, rh]) / 2.0).T)
    usable = seen & (torso > 0)
    if not usable.any():
        return _check("view", "warn", "warn")
    ratio = float(np.median(width[usable] / torso[usable]))
    if ratio > NOT_DTL_RATIO:
        return _check("view", "fail", "fail", reason_item(rules, "not_dtl"))
    return _check("view", "pass", "pass")


def _outside(xy: npt.NDArray[np.float64], frame_w: int, frame_h: int) -> BoolArray:
    """Per point (..., 2): outside the upright frame."""
    x, y = xy[..., 0], xy[..., 1]
    return (x < 0) | (x > frame_w) | (y < 0) | (y > frame_h)


def framing_check(
    coarse: PixelTrack,
    span: BoolArray,
    swings: Sequence[SwingCandidate],
    frame_w: int,
    frame_h: int,
    rules: RuleTable,
) -> CheckResult:
    """Body joints and hands in frame over the span (`body_out_of_frame`, then `club_out_of_frame`)."""
    body = [_INDEX[j] for j in BODY_JOINTS]
    vis = coarse.visibility[span]
    xy = coarse.xy[span]
    cut = (vis[:, body] < FRAME_MIN_VISIBILITY).any(axis=1) | _outside(xy[:, body], frame_w, frame_h).any(axis=1)
    body_out = cut.size > 0 and float(cut.mean()) > BODY_OUT_SHARE

    hands_xy, _ = hand_points(coarse)
    person = vis.max(axis=1, initial=0.0) > 0
    hands_out = bool(_outside(hands_xy[span][person], frame_w, frame_h).any())
    if not hands_out and len(swings) == 1:
        scale = body_scale_px(coarse)
        rows = np.flatnonzero(coarse.frame_index == swings[0].top)
        if scale is not None and rows.size:
            x, y = hands_xy[rows[0]]
            margin = CLUB_EDGE_MARGIN * scale
            hands_out = bool(y < margin or x < margin or frame_w - x < margin)

    reasons: list[ReasonItem] = []
    if body_out:
        reasons.append(reason_item(rules, "body_out_of_frame"))
    if hands_out:
        reasons.append(reason_item(rules, "club_out_of_frame"))
    if not reasons:
        return _check("framing", "pass", "pass")
    variant = "body_and_hands" if body_out and hands_out else "body" if body_out else "hands"
    return _check("framing", "fail", variant, *reasons)


def light_check(lights: Mapping[int, FrameLight], frames: Sequence[int], rules: RuleTable) -> CheckResult:
    """Median luma and sharpness of the span's coarse frames (`too_dark_or_blurred`)."""
    seen = [lights[f] for f in frames if f in lights]
    if not seen:
        return _check("light", "warn", "warn")
    luma = float(np.median([s.luma for s in seen]))
    sharpness = float(np.median([s.sharpness for s in seen]))
    if luma < MIN_LUMA or sharpness < MIN_SHARPNESS:
        return _check("light", "fail", "fail", reason_item(rules, "too_dark_or_blurred"))
    return _check("light", "pass", "pass")


def swing_check(
    swings: Sequence[SwingCandidate], has_body_scale: bool, body_out: bool, rules: RuleTable
) -> CheckResult:
    """One swing passes; none is `no_swing`, unless there is no body scale and the body is out of frame."""
    if len(swings) == 1:
        return _check("swing", "pass", "pass")
    if len(swings) > 1:
        return _check("swing", "fail", "many", reason_item(rules, "multiple_swings"))
    if not has_body_scale and body_out:
        return _check("swing", "warn", "warn")  # the frame problem is the honest reason
    return _check("swing", "fail", "none", reason_item(rules, "no_swing"))


def clip_checks(
    coarse: PixelTrack,
    swings: Sequence[SwingCandidate],
    lights: Mapping[int, FrameLight],
    probe: VideoProbe,
    fps: CheckResult,
    rules: RuleTable,
) -> list[CheckResult]:
    """The five clip checks in order: view, framing, fps, light, swing."""
    spans = check_spans(coarse, swings, probe.fps, probe.frame_count)
    framing = framing_check(coarse, spans.span, swings, probe.width, probe.height, rules)
    body_out = any(r.code == "body_out_of_frame" for r in framing.reasons)
    span_frames = [int(f) for f in coarse.frame_index[spans.span]]
    return [
        view_check(coarse, spans.address, rules),
        framing,
        fps,
        light_check(lights, span_frames, rules),
        swing_check(swings, body_scale_px(coarse) is not None, body_out, rules),
    ]
