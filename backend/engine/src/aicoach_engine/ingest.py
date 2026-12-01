"""Ingest: read the clip and run the checks that need only the video stream, then find the swing.

Story 2.4 runs decodability and fps (FR-8, AD-15). `undecodable` is the only
short-circuit; Story 2.7 adds the view, framing, light and swing checks. The
engine never re-checks the extension or the duration: the upload route did.

Story 2.6 adds the swing finder. `find_swings` reads a coarse pose pass (about
`COARSE_RATE_HZ` samples per second, every `coarse_step(fps)`-th frame): a swing
is a hand-height peak (the top of the backswing) followed within
`MAX_DOWNSWING_S` by a drop of at least `MIN_SWING_RISE` body heights (the
downswing). No candidate is `no_swing`, more than one `multiple_swings`; for
exactly one, `swing_window` gives the frames the full-rate pose pass runs on, so
pose never runs at full rate on the whole clip (NFR-1).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.signal import find_peaks

from aicoach_engine.adapters.video_cv import UndecodableError, VideoProbe, VideoReader
from aicoach_engine.events import hand_signal
from aicoach_engine.formatting import format_display, fps_number
from aicoach_engine.pose import PixelTrack
from aicoach_engine.result import ClipCheck, FilmBetter, ReasonItem
from aicoach_engine.rules import ReasonCode, RuleTable

__all__ = [
    "COARSE_RATE_HZ",
    "MAX_DOWNSWING_S",
    "MIN_SWING_RISE",
    "TAKEAWAY_BAND",
    "TAKEAWAY_LOOKBACK_S",
    "WINDOW_MARGIN_S",
    "IngestOutcome",
    "SwingCandidate",
    "coarse_step",
    "find_swings",
    "ingest",
    "reason_item",
    "swing_window",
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


@dataclass(frozen=True)
class IngestOutcome:
    probe: VideoProbe | None
    clip_checks: list[ClipCheck] = field(default_factory=list)
    fps_warning: str | None = None
    film_better: list[FilmBetter] = field(default_factory=list)
    reasons: list[ReasonItem] = field(default_factory=list)

    @property
    def rejected(self) -> bool:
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
        return IngestOutcome(
            probe=probe,
            clip_checks=[ClipCheck(key="fps", outcome="fail", display=display)],
            reasons=[reason_item(rules, "fps_below_30", fps=shown)],
        )
    if fps < rules.confidence.high_min:
        low = rules.reasons["low_fps"]
        return IngestOutcome(
            probe=probe,
            clip_checks=[ClipCheck(key="fps", outcome="warn", display=display)],
            fps_warning=rules.coach.fps_warning.format(fps=shown),
            film_better=[FilmBetter(code="low_fps", guide_step=low.guide_step)],
        )
    return IngestOutcome(probe=probe, clip_checks=[ClipCheck(key="fps", outcome="pass", display=display)])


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
