"""The pose port (AD-13): a fixed joint set, body-relative units, one smoothing path.

- `PoseEstimator` is the port; adapters live in `aicoach_engine.adapters` (only
  they import `mediapipe` / `rtmlib`). `create_estimator(config)` picks one.
- A `PoseSequence` holds every frame with all 17 `Joint`s, x/y normalised to the
  upright frame (origin top-left) and visibility in [0, 1]. A joint the model
  lacks, or a frame with no person, is (0, 0) with visibility 0.
- Lead = left, trail = right, for every clip (`lead_trail`).
- Geometry only on pixel tracks (`to_px`), so angles and distances do not
  depend on the aspect ratio. `smooth` fills short low-visibility gaps and runs a
  6 Hz zero-phase Butterworth at the clip's own fps.
- Lengths are reported as a share of body height (`body_height_px`,
  `to_body_ratio`), so they do not depend on camera distance.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Literal, NamedTuple, Protocol

import numpy as np
import numpy.typing as npt
from scipy.signal import butter, filtfilt

if TYPE_CHECKING:
    from aicoach_engine.adapters.video_cv import Frame
    from aicoach_engine.config import EngineConfig

__all__ = [
    "JOINTS",
    "BodyRatio",
    "Joint",
    "JointPoint",
    "PixelTrack",
    "PoseBackendError",
    "PoseError",
    "PoseEstimator",
    "PoseFrame",
    "PoseSequence",
    "angle_deg",
    "body_height_px",
    "create_estimator",
    "distance_px",
    "lead_trail",
    "missing_joints",
    "run_pose",
    "smooth",
    "to_body_ratio",
    "to_px",
]


class Joint(StrEnum):
    nose = "nose"
    l_shoulder = "l_shoulder"
    l_elbow = "l_elbow"
    l_wrist = "l_wrist"
    l_hip = "l_hip"
    l_knee = "l_knee"
    l_ankle = "l_ankle"
    l_heel = "l_heel"
    l_foot_index = "l_foot_index"
    r_shoulder = "r_shoulder"
    r_elbow = "r_elbow"
    r_wrist = "r_wrist"
    r_hip = "r_hip"
    r_knee = "r_knee"
    r_ankle = "r_ankle"
    r_heel = "r_heel"
    r_foot_index = "r_foot_index"


JOINTS: tuple[Joint, ...] = tuple(Joint)
_INDEX = {j: i for i, j in enumerate(JOINTS)}

BodyPart = Literal["shoulder", "elbow", "wrist", "hip", "knee", "ankle", "heel", "foot_index"]


class PoseError(RuntimeError):
    """The pose cannot support a value honestly (e.g. body height unreadable)."""


class PoseBackendError(RuntimeError):
    """The selected pose backend cannot run (e.g. its library is not installed)."""


@dataclass(frozen=True)
class JointPoint:
    x: float  # normalised to the upright frame width, origin left
    y: float  # normalised to the upright frame height, origin top
    visibility: float  # 0..1


_MISSING = JointPoint(0.0, 0.0, 0.0)


def missing_joints() -> dict[Joint, JointPoint]:
    """All 17 joints at (0, 0) with visibility 0: a frame with no person."""
    return dict.fromkeys(JOINTS, _MISSING)


@dataclass(frozen=True)
class PoseFrame:
    frame_index: int
    t_ms: float
    joints: Mapping[Joint, JointPoint]


@dataclass(frozen=True)
class PoseSequence:
    frame_w: int  # upright full-resolution clip width
    frame_h: int  # upright full-resolution clip height
    frames: tuple[PoseFrame, ...] = field(default_factory=tuple)


class PoseEstimator(Protocol):
    name: str

    def estimate(self, rgb: npt.NDArray[np.uint8], t_ms: float) -> dict[Joint, JointPoint]:
        """Joints for one upright RGB frame; may omit joints (they become missing)."""
        ...

    def close(self) -> None: ...


def create_estimator(config: EngineConfig) -> PoseEstimator:
    """The adapter for `config.pose_backend` (validated by `EngineConfig.from_env`)."""
    if config.pose_backend == "mediapipe":
        from aicoach_engine.adapters.mediapipe_pose import MediaPipePoseEstimator

        return MediaPipePoseEstimator(config.models_dir)
    if config.pose_backend == "rtmpose":
        from aicoach_engine.adapters.rtmpose import RTMPoseEstimator

        return RTMPoseEstimator(config.models_dir)
    raise PoseBackendError(f"unknown pose backend {config.pose_backend!r}")


def run_pose(estimator: PoseEstimator, frames: Iterable[Frame], frame_w: int, frame_h: int) -> PoseSequence:
    """Run `estimator` on every upright BGR frame; every frame gets all 17 joints."""
    out: list[PoseFrame] = []
    for frame in frames:
        rgb = np.ascontiguousarray(frame.image[:, :, ::-1])
        found = estimator.estimate(rgb, frame.t_ms)
        joints = missing_joints()
        joints.update({Joint(j): p for j, p in found.items()})
        out.append(PoseFrame(frame_index=frame.frame_index, t_ms=frame.t_ms, joints=joints))
    return PoseSequence(frame_w=frame_w, frame_h=frame_h, frames=tuple(out))


def lead_trail(part: BodyPart) -> tuple[Joint, Joint]:
    """(lead, trail) joints for a body part: lead = left, trail = right, every clip."""
    return Joint(f"l_{part}"), Joint(f"r_{part}")


# --------------------------------------------------------------------------- pixel tracks


@dataclass(frozen=True)
class PixelTrack:
    xy: npt.NDArray[np.float64]  # (n, 17, 2) pixels of the upright full-resolution frame
    visibility: npt.NDArray[np.float64]  # (n, 17)
    frame_index: npt.NDArray[np.int64]  # (n,)
    t_ms: npt.NDArray[np.float64]  # (n,)
    fps: float

    def point(self, joint: Joint, frame_index: int) -> tuple[float, float]:
        row = self.row(frame_index)
        x, y = self.xy[row, _INDEX[joint]]
        return float(x), float(y)

    def vis(self, joint: Joint, frame_index: int) -> float:
        return float(self.visibility[self.row(frame_index), _INDEX[joint]])

    def row(self, frame_index: int) -> int:
        rows = np.flatnonzero(self.frame_index == frame_index)
        if rows.size == 0:
            raise PoseError(f"frame {frame_index} has no pose")
        return int(rows[0])


def to_px(seq: PoseSequence, fps: float) -> PixelTrack:
    """Normalised joints -> pixels (x * frame_w, y * frame_h)."""
    n = len(seq.frames)
    xy = np.zeros((n, len(JOINTS), 2), dtype=np.float64)
    vis = np.zeros((n, len(JOINTS)), dtype=np.float64)
    for i, frame in enumerate(seq.frames):
        for j, joint in enumerate(JOINTS):
            p = frame.joints.get(joint, _MISSING)
            xy[i, j] = (p.x * seq.frame_w, p.y * seq.frame_h)
            vis[i, j] = p.visibility
    return PixelTrack(
        xy=xy,
        visibility=vis,
        frame_index=np.array([f.frame_index for f in seq.frames], dtype=np.int64),
        t_ms=np.array([f.t_ms for f in seq.frames], dtype=np.float64),
        fps=float(fps),
    )


Point = tuple[float, float]


def distance_px(a: Point, b: Point) -> float:
    return math.hypot(b[0] - a[0], b[1] - a[1])


def angle_deg(a: Point, b: Point) -> float:
    """Angle of the segment a -> b against the image x axis, degrees, y pointing down."""
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def _fill_short_gaps(values: npt.NDArray[np.float64], good: npt.NDArray[np.bool_], max_run: int) -> npt.NDArray[np.bool_]:
    """Interpolate (in place) bad runs of <= max_run frames bounded by good frames.

    Returns the mask of usable frames (good or filled).
    """
    usable = good.copy()
    n = len(good)
    i = 0
    while i < n:
        if good[i]:
            i += 1
            continue
        start = i
        while i < n and not good[i]:
            i += 1
        stop = i  # bad run is [start, stop)
        if start > 0 and stop < n and stop - start <= max_run:
            left, right = start - 1, stop
            w = (np.arange(start, stop) - left) / (right - left)
            values[start:stop] = values[left] + (values[right] - values[left])[None, :] * w[:, None]
            usable[start:stop] = True
    return usable


def _runs(mask: npt.NDArray[np.bool_]) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    i, n = 0, len(mask)
    while i < n:
        if not mask[i]:
            i += 1
            continue
        start = i
        while i < n and mask[i]:
            i += 1
        out.append((start, i))
    return out


def smooth(
    track: PixelTrack,
    cutoff_hz: float = 6.0,
    max_gap_ms: float = 100.0,
    min_visibility: float = 0.5,
) -> PixelTrack:
    """Fill short low-visibility gaps, then a 2nd-order Butterworth forward-backward.

    Runs of frames with visibility < `min_visibility` that have a good frame on
    both sides and last <= `max_gap_ms` are linearly interpolated. Frames in
    longer runs (or without a good neighbour) keep their raw values: the filter
    runs only over each stretch of usable frames, so it never invents them.
    Visibilities are never changed.
    """
    xy = track.xy.copy()
    n = xy.shape[0]
    if n == 0:
        return track
    fps = track.fps
    max_run = math.floor(max_gap_ms * fps / 1000.0 + 1e-9)
    nyquist = fps / 2.0
    b = a = None
    if cutoff_hz < nyquist:
        b, a = butter(2, cutoff_hz / nyquist, btype="low")
    for j in range(xy.shape[1]):
        good = track.visibility[:, j] >= min_visibility
        values = xy[:, j, :]
        usable = _fill_short_gaps(values, good, max_run)
        if b is None or a is None:
            continue
        for start, stop in _runs(usable):
            length = stop - start
            if length < 3:
                continue
            padlen = 3 * max(len(a), len(b))
            if length <= padlen:
                padlen = length - 1
            values[start:stop] = filtfilt(b, a, values[start:stop], axis=0, padlen=padlen)
    return PixelTrack(
        xy=xy,
        visibility=track.visibility.copy(),
        frame_index=track.frame_index.copy(),
        t_ms=track.t_ms.copy(),
        fps=track.fps,
    )


# --------------------------------------------------------------------------- body unit


class BodyRatio(NamedTuple):
    value: float
    unit: Literal["body_height_ratio"] = "body_height_ratio"


def body_height_px(track: PixelTrack, frame_index: int, min_visibility: float = 0.5) -> float:
    """Pixel distance nose -> midpoint of the ankles at `frame_index` (normally address).

    Raises `PoseError` when the nose or an ankle is not visible enough, or the
    height is not positive: the body unit is never guessed.
    """
    for joint in (Joint.nose, Joint.l_ankle, Joint.r_ankle):
        vis = track.vis(joint, frame_index)
        if vis < min_visibility:
            raise PoseError(
                f"body height unreadable at frame {frame_index}: {joint.value} visibility {vis:.2f} < {min_visibility}"
            )
    nose = track.point(Joint.nose, frame_index)
    la = track.point(Joint.l_ankle, frame_index)
    ra = track.point(Joint.r_ankle, frame_index)
    height = distance_px(nose, ((la[0] + ra[0]) / 2.0, (la[1] + ra[1]) / 2.0))
    if not height > 0:
        raise PoseError(f"body height unreadable at frame {frame_index}: height {height:.2f} px")
    return height


def to_body_ratio(px: float, height_px: float) -> BodyRatio:
    """A pixel length as a share of body height (unit `body_height_ratio`)."""
    if not height_px > 0:
        raise PoseError(f"body height must be positive, got {height_px}")
    return BodyRatio(px / height_px)
