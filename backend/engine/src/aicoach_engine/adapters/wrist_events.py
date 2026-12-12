"""The default event detector: hand height from both wrists (`EVENT_DETECTOR=wrist`).

On the smoothed full-rate window track:
- the downswing is the first fast drop of the hands by `MIN_SWING_RISE` body
  heights within `MAX_DOWNSWING_S`; `low` is its lowest frame;
- top = the highest hand point from the window start to `low` (the backswing
  peak, never the finish, which comes after `low`);
- impact = the first frame at least `IMPACT_DELAY_MS` after the lowest hand
  point within `MAX_DOWNSWING_S` after the top (the window's last frame if the
  window ends sooner): on the tuning split the hands' lowest point comes a
  little before the labelled impact (Story 2.12);
- address = going back from the fastest hand frame before the top, the last
  frame whose hand speed is below `STILL_SPEED` (the window's first frame, with
  clarity 0, if there is none).
Clarity = min(1, prominence / `FULL_PROMINENCE`) x hand visibility at the frame
(for impact: at the lowest hand point).
"""

from __future__ import annotations

import numpy as np
import numpy.typing as npt

from aicoach_engine.events import DetectedEvent, hand_signal
from aicoach_engine.ingest import MAX_DOWNSWING_S, MIN_SWING_RISE
from aicoach_engine.pose import PixelTrack
from aicoach_engine.rules import SwingEvent

__all__ = ["FULL_PROMINENCE", "IMPACT_DELAY_MS", "STILL_SPEED", "WristEventDetector", "impact_row"]

# tuned on the tuning split only
STILL_SPEED = 0.05  # body heights per second: below this the hands are still (address)
# tuned on the tuning split only
FULL_PROMINENCE = 0.5  # body heights of rise/drop that give full clarity
# tuned on the tuning split only (Story 2.12: median impact lag, labelled - lowest hand point, 17.1 ms)
IMPACT_DELAY_MS = 17  # impact = the first frame at least this long after the lowest hand point


def impact_row(t_ms: npt.NDArray[np.float64], lowest: int, delay_ms: float = IMPACT_DELAY_MS) -> int:
    """The first row whose `t_ms` is at least `t_ms[lowest] + delay_ms`, clamped to the last row."""
    row = int(np.searchsorted(t_ms, t_ms[lowest] + delay_ms, side="left"))
    return min(max(row, lowest), len(t_ms) - 1)


def _hand_speed(xy: npt.NDArray[np.float64], track: PixelTrack, body_px: float) -> npt.NDArray[np.float64]:
    """2-D hand speed in body heights per second.

    The derivative uses the presentation timestamps, which equals
    `np.gradient * fps` on a constant-rate clip and stays honest over the
    half-rate head of iPhone 120 fps clips.
    """
    if len(xy) < 2:
        return np.zeros(len(xy))
    t_s = track.t_ms / 1000.0
    if np.all(np.diff(t_s) > 0):
        d = np.gradient(xy, t_s, axis=0)
    else:
        d = np.gradient(xy, axis=0) * track.fps
    return np.hypot(d[:, 0], d[:, 1]) / body_px


class WristEventDetector:
    name = "wrist"

    def detect(self, track: PixelTrack) -> list[DetectedEvent] | None:
        signal = hand_signal(track)
        if signal is None or len(signal.h) < 3:
            return None
        h, vis = signal.h, signal.visibility
        t = track.t_ms
        span_ms = MAX_DOWNSWING_S * 1000.0
        n = len(h)

        low: int | None = None
        for i in range(n):
            j0 = int(np.searchsorted(t, t[i], side="right"))
            j1 = int(np.searchsorted(t, t[i] + span_ms, side="right"))
            if j1 <= j0:
                continue
            k = j0 + int(np.argmin(h[j0:j1]))
            if h[i] - h[k] >= MIN_SWING_RISE:
                low = k
                break
        if low is None:
            return None

        top = int(np.argmax(h[: low + 1]))
        j0 = top + 1
        j1 = int(np.searchsorted(t, t[top] + span_ms, side="right"))
        if j1 <= j0:
            return None
        lowest = j0 + int(np.argmin(h[j0:j1]))
        impact = impact_row(t, lowest)

        address = 0
        still_found = False
        if top > 0:
            speed = _hand_speed(signal.xy, track, signal.body_px)
            fastest = int(np.argmax(speed[:top]))
            for k in range(fastest, -1, -1):
                if speed[k] < STILL_SPEED:
                    address, still_found = k, True
                    break
        if not address < top < impact:
            return None

        rise = h[top] - h[address]
        drop = h[top] - h[lowest]

        def clarity(prominence: float, row: int) -> float:
            value = min(1.0, prominence / FULL_PROMINENCE) * float(vis[row])
            return float(np.clip(value, 0.0, 1.0))

        def event(name: SwingEvent, row: int, value: float) -> DetectedEvent:
            return DetectedEvent(
                event=name, frame_index=int(track.frame_index[row]), t_ms=float(track.t_ms[row]), clarity=value
            )

        return [
            event("address", address, clarity(rise, address) if still_found else 0.0),
            event("top", top, clarity(rise, top)),
            event("impact", impact, clarity(drop, lowest)),
        ]
