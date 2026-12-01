"""OpenCV VideoReader (AD-15). The only module in the engine that imports `cv2`.

- fps is the nominal rate: 1000 / the median interval between presentation
  timestamps, rounded to a whole number (not `avg_frame_rate`: iPhone 4K120
  clips start with 60 fps frames).
- `t_ms` comes from each frame's presentation timestamp, relative to the first
  frame, never from `frame_index / fps`.
- Rotation is applied exactly once: OpenCV's own auto-rotation is switched off
  and the reader rotates each frame clockwise by `CAP_PROP_ORIENTATION_META`.
- `frame_index` is 0-based into the full decoded stream.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from statistics import median
from typing import cast

import cv2
import numpy as np
import numpy.typing as npt

from aicoach_engine.result import Rotation

__all__ = ["Frame", "UndecodableError", "VideoProbe", "VideoReader"]

_ROTATE_CODES = {
    90: cv2.ROTATE_90_CLOCKWISE,
    180: cv2.ROTATE_180,
    270: cv2.ROTATE_90_COUNTERCLOCKWISE,
}


class UndecodableError(Exception):
    """The file cannot be opened as a video, or fewer than two frames decode."""


@dataclass(frozen=True)
class VideoProbe:
    fps: int
    duration_ms: float
    width: int  # upright
    height: int  # upright
    rotation: Rotation  # clockwise degrees applied at decode
    timestamps_ms: tuple[float, ...]  # per frame, relative to the first frame
    frame_count: int


@dataclass(frozen=True)
class Frame:
    frame_index: int
    t_ms: float
    image: npt.NDArray[np.uint8]  # upright BGR


def _normalise_rotation(meta: float) -> Rotation:
    if not np.isfinite(meta):
        return 0
    return cast(Rotation, (round(meta / 90.0) * 90) % 360)


def _scale_down(image: npt.NDArray[np.uint8], long_side: int) -> npt.NDArray[np.uint8]:
    h, w = image.shape[:2]
    longest = max(h, w)
    if longest <= long_side:
        return image
    scale = long_side / longest
    size = (max(1, round(w * scale)), max(1, round(h * scale)))
    return cast(npt.NDArray[np.uint8], cv2.resize(image, size, interpolation=cv2.INTER_AREA))


class VideoReader:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        if not self.path.is_file():
            raise FileNotFoundError(f"clip not found: {self.path}")
        self._probe: VideoProbe | None = None

    def _open(self) -> tuple[cv2.VideoCapture, int]:
        try:
            cap = cv2.VideoCapture(str(self.path), cv2.CAP_FFMPEG)
        except cv2.error as exc:
            raise UndecodableError(f"cannot open {self.path.name}: {exc}") from exc
        if not cap.isOpened():
            cap.release()
            raise UndecodableError(f"cannot open {self.path.name} as a video")
        cap.set(cv2.CAP_PROP_ORIENTATION_AUTO, 0)
        rotation = _normalise_rotation(cap.get(cv2.CAP_PROP_ORIENTATION_META))
        return cap, rotation

    def probe(self) -> VideoProbe:
        """Grab every frame once (no colour conversion) and read the stream's timing."""
        if self._probe is not None:
            return self._probe
        cap, rotation = self._open()
        stamps: list[float] = []
        try:
            while True:
                try:
                    if not cap.grab():
                        break
                except cv2.error:
                    break
                stamps.append(float(cap.get(cv2.CAP_PROP_POS_MSEC)))
            coded_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            coded_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        finally:
            cap.release()

        if len(stamps) < 2:
            raise UndecodableError(f"{self.path.name}: fewer than two frames could be decoded")
        if coded_w <= 0 or coded_h <= 0:
            raise UndecodableError(f"{self.path.name}: no frame size")
        first = stamps[0]
        rel = tuple(t - first for t in stamps)
        intervals = [b - a for a, b in pairwise(rel)]
        step = median(intervals)
        if not step > 0:
            raise UndecodableError(f"{self.path.name}: frames have no usable presentation timestamps")
        fps = int(np.floor(1000.0 / step + 0.5))
        if fps <= 0:
            raise UndecodableError(f"{self.path.name}: frames have no usable presentation timestamps")
        width, height = (coded_h, coded_w) if rotation in (90, 270) else (coded_w, coded_h)
        self._probe = VideoProbe(
            fps=fps,
            duration_ms=rel[-1] + step,
            width=width,
            height=height,
            rotation=rotation,
            timestamps_ms=rel,
            frame_count=len(rel),
        )
        return self._probe

    def frames(self, start: int = 0, stop: int | None = None, long_side: int | None = None) -> Iterator[Frame]:
        """Yield upright frames `start <= frame_index < stop` (all to the end if `stop` is None).

        With `long_side`, frames whose long side is larger are scaled down (after
        rotation, aspect kept, `INTER_AREA`) so the long side is `long_side` px.

        Frames before `start` are grabbed (decoded) but not converted, so
        `frame_index` and `t_ms` always count from the first frame of the stream.
        """
        if start < 0:
            raise ValueError("start must be >= 0")
        cap, rotation = self._open()
        code = _ROTATE_CODES.get(rotation)
        try:
            index = 0
            first: float | None = None
            while stop is None or index < stop:
                try:
                    if not cap.grab():
                        return
                except cv2.error:
                    return
                pos = float(cap.get(cv2.CAP_PROP_POS_MSEC))
                if first is None:
                    first = pos
                if index >= start:
                    ok, image = cap.retrieve()
                    if not ok or image is None:
                        return
                    if code is not None:
                        image = cv2.rotate(image, code)
                    if long_side is not None:
                        image = _scale_down(image, long_side)
                    yield Frame(frame_index=index, t_ms=pos - first, image=image)
                index += 1
        finally:
            cap.release()
