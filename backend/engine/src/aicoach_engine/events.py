"""The events port: address, top and impact from a smoothed pixel track.

- `EventDetector` is the port; `create_event_detector(config)` picks the adapter
  for `EVENT_DETECTOR` (only `wrist`, the default wrist-height heuristic in
  `aicoach_engine.adapters.wrist_events`).
- A detector returns the three events in order, each with a `clarity` in
  [0, 1], or `None` when it cannot order them (the clip is then `no_swing`).
- `frame_index` is the full-stream index (never a row of the track) and `t_ms`
  that frame's presentation timestamp.
- The hand signal shared by the swing finder and the wrist detector is the
  visibility-weighted mean of both wrists, never the lead wrist alone: the lead
  wrist is hidden in the down-the-line view (Story 2.1 spike).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, NamedTuple, Protocol

import numpy as np
import numpy.typing as npt

from aicoach_engine.pose import JOINTS, Joint, PixelTrack, lead_trail
from aicoach_engine.rules import SwingEvent

if TYPE_CHECKING:
    from aicoach_engine.config import EngineConfig

__all__ = [
    "BODY_MIN_VISIBILITY",
    "DetectedEvent",
    "EventDetector",
    "HandSignal",
    "body_scale_px",
    "create_event_detector",
    "hand_points",
    "hand_signal",
]

BODY_MIN_VISIBILITY = 0.5  # nose and both ankles must be at least this visible for the body scale
_WEIGHT_FLOOR = 1e-3  # a wrist with visibility 0 still counts a little, so the mean is always defined

_INDEX = {j: i for i, j in enumerate(JOINTS)}


@dataclass(frozen=True)
class DetectedEvent:
    event: SwingEvent
    frame_index: int  # 0-based into the full decoded stream
    t_ms: float  # the frame's presentation timestamp
    clarity: float  # 0..1


class EventDetector(Protocol):
    def detect(self, track: PixelTrack) -> list[DetectedEvent] | None:
        """[address, top, impact] for a smoothed window track, or None if they cannot be ordered."""
        ...


def create_event_detector(config: EngineConfig) -> EventDetector:
    """The adapter for `config.event_detector` (validated by `EngineConfig.from_env`)."""
    if config.event_detector == "wrist":
        from aicoach_engine.adapters.wrist_events import WristEventDetector

        return WristEventDetector()
    raise ValueError(f"unknown event detector {config.event_detector!r}")


def body_scale_px(track: PixelTrack) -> float | None:
    """Median nose -> mid-ankle pixel distance over frames where nose and both ankles are visible.

    None when no frame shows all three with visibility >= `BODY_MIN_VISIBILITY`.
    """
    nose, la, ra = _INDEX[Joint.nose], _INDEX[Joint.l_ankle], _INDEX[Joint.r_ankle]
    vis = track.visibility
    good = (vis[:, nose] >= BODY_MIN_VISIBILITY) & (vis[:, la] >= BODY_MIN_VISIBILITY) & (
        vis[:, ra] >= BODY_MIN_VISIBILITY
    )
    if not good.any():
        return None
    xy = track.xy[good]
    mid_ankle = (xy[:, la] + xy[:, ra]) / 2.0
    heights = np.hypot(*(xy[:, nose] - mid_ankle).T)
    scale = float(np.median(heights))
    return scale if scale > 0 else None


def hand_points(track: PixelTrack) -> tuple[npt.NDArray[np.float64], npt.NDArray[np.float64]]:
    """Per frame: the visibility-weighted mean of both wrists (n, 2) px, and the hand visibility (n,).

    Hand visibility is the larger of the two wrist visibilities.
    """
    lead, trail = (_INDEX[j] for j in lead_trail("wrist"))
    vl = track.visibility[:, lead]
    vt = track.visibility[:, trail]
    wl = np.maximum(vl, _WEIGHT_FLOOR)[:, None]
    wt = np.maximum(vt, _WEIGHT_FLOOR)[:, None]
    xy = (track.xy[:, lead] * wl + track.xy[:, trail] * wt) / (wl + wt)
    return xy, np.maximum(vl, vt)


class HandSignal(NamedTuple):
    h: npt.NDArray[np.float64]  # hand height in body heights, up is positive: -y / body_px
    visibility: npt.NDArray[np.float64]  # hand visibility per frame
    body_px: float  # the body scale used
    xy: npt.NDArray[np.float64]  # the hand point per frame, px


def hand_signal(track: PixelTrack) -> HandSignal | None:
    """The hand height signal of a track, or None when the body scale is unreadable."""
    body = body_scale_px(track)
    if body is None:
        return None
    xy, visibility = hand_points(track)
    return HandSignal(h=-xy[:, 1] / body, visibility=visibility, body_px=body, xy=xy)
