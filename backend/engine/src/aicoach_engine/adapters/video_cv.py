"""OpenCV VideoReader (AD-15). The only module in the engine that imports `cv2`.

- fps is the nominal rate: 1000 / the median interval between presentation
  timestamps, rounded to a whole number (not `avg_frame_rate`: iPhone 4K120
  clips start with 60 fps frames).
- `t_ms` comes from each frame's presentation timestamp, relative to the first
  frame, never from `frame_index / fps`.
- Rotation is applied exactly once: OpenCV's own auto-rotation is switched off
  and the reader rotates each frame clockwise by `CAP_PROP_ORIENTATION_META`.
- `frame_index` is 0-based into the full decoded stream.
- `pose_frames()` reads small frames for pose through an `ffmpeg` pipe that
  scales inside the decoder (far cheaper than OpenCV's full-size colour
  conversion of 4K 10-bit clips); without `ffmpeg` on PATH it falls back to
  `frames()`. Timing and rotation still come from the OpenCV probe.
- `still_frames()` reads a few chosen frames (the key frames, Story 2.10) in
  one pass, scaled like `pose_frames()`; `write_jpeg()` saves one as a JPEG.
- `frame_light()` gives the light statistics of one frame (Story 2.7): mean
  luma of the grayscale image and the variance of its Laplacian (sharpness).
"""

from __future__ import annotations

import shutil
import subprocess
import threading
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from statistics import median
from typing import cast

import cv2
import numpy as np
import numpy.typing as npt

from aicoach_engine.result import Rotation

__all__ = [
    "Frame",
    "FrameLight",
    "UndecodableError",
    "VideoProbe",
    "VideoReader",
    "frame_light",
    "scaled_size",
    "write_jpeg",
]

JPEG_QUALITY = 90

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


@dataclass(frozen=True)
class FrameLight:
    luma: float  # mean grayscale value, 0..255
    sharpness: float  # variance of the Laplacian of the grayscale image


def frame_light(image: npt.NDArray[np.uint8]) -> FrameLight:
    """Mean luma and Laplacian variance of an upright BGR frame (as fed to pose)."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    return FrameLight(luma=float(gray.mean()), sharpness=float(cv2.Laplacian(gray, cv2.CV_64F).var()))


def _normalise_rotation(meta: float) -> Rotation:
    if not np.isfinite(meta):
        return 0
    return cast(Rotation, (round(meta / 90.0) * 90) % 360)


def scaled_size(w: int, h: int, long_side: int) -> tuple[int, int]:
    """(w, h) scaled so the long side is `long_side` px; unchanged if already <= it."""
    longest = max(h, w)
    if longest <= long_side:
        return w, h
    scale = long_side / longest
    return max(1, round(w * scale)), max(1, round(h * scale))


def _scale_down(image: npt.NDArray[np.uint8], long_side: int) -> npt.NDArray[np.uint8]:
    h, w = image.shape[:2]
    size = scaled_size(w, h, long_side)
    if size == (w, h):
        return image
    return cast(npt.NDArray[np.uint8], cv2.resize(image, size, interpolation=cv2.INTER_AREA))


def write_jpeg(path: str | Path, image: npt.NDArray[np.uint8]) -> None:
    """Save an upright BGR frame as a plain JPEG (parent folders created).

    Encoded in memory and written with `Path.write_bytes`, so paths with
    non-ASCII characters work on Windows too.
    """
    ok, data = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
    if not ok:
        raise ValueError(f"cannot encode a JPEG for {path}")
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data.tobytes())


class VideoReader:
    def __init__(self, path: str | Path, probe: VideoProbe | None = None) -> None:
        """`probe`: this clip's probe if already made (ingest's), so the clip is probed once."""
        self.path = Path(path)
        if not self.path.is_file():
            raise FileNotFoundError(f"clip not found: {self.path}")
        self._probe: VideoProbe | None = probe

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

    def pose_frames(
        self, long_side: int, start: int = 0, stop: int | None = None, step: int = 1
    ) -> Iterator[Frame]:
        """Yield upright BGR frames `start <= frame_index < stop` with `(frame_index - start) % step == 0`.

        Frames are scaled inside `ffmpeg` so the upright long side is at most
        `long_side` px (the same size as `frames(long_side=...)`), then rotated
        like `frames()`. `t_ms` comes from the probe's presentation timestamps.
        The `ffmpeg` process is stopped after the last wanted frame. Without
        `ffmpeg` on PATH this falls back to `frames()`.
        """
        if start < 0:
            raise ValueError("start must be >= 0")
        if step < 1:
            raise ValueError("step must be >= 1")
        probe = self._probe if self._probe is not None else self.probe()  # never re-probed
        end = probe.frame_count if stop is None else min(stop, probe.frame_count)
        wanted = range(start, end, step)
        if len(wanted) == 0:
            return
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg is None:
            for frame in self.frames(start=start, stop=end, long_side=long_side):
                if (frame.frame_index - start) % step == 0:
                    yield frame
            return
        first, last = wanted.start, wanted[-1]
        select = f"select='between(n,{first},{last})*not(mod(n-{first},{step}))'"
        yield from self._ffmpeg_frames(ffmpeg, probe, long_side, wanted, select)

    def still_frames(self, indices: Iterable[int], long_side: int) -> list[Frame]:
        """The upright frames at `indices` (sorted, duplicates once), scaled like `pose_frames`.

        One decoding pass: `ffmpeg` selects exactly those frames
        (`eq(n,a)+eq(n,b)+...`) and stops after the last; without `ffmpeg`,
        `frames()` runs once up to the last index. Raises `ValueError` for an
        index outside the stream and `UndecodableError` if a frame cannot be read.
        """
        wanted = sorted(set(indices))
        if not wanted:
            return []
        probe = self._probe if self._probe is not None else self.probe()
        if wanted[0] < 0 or wanted[-1] >= probe.frame_count:
            raise ValueError(f"frame indices {wanted} outside the stream (0..{probe.frame_count - 1})")
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg is None:
            keep = set(wanted)
            found = [
                f for f in self.frames(start=wanted[0], stop=wanted[-1] + 1, long_side=long_side) if f.frame_index in keep
            ]
        else:
            select = "select='" + "+".join(f"eq(n,{i})" for i in wanted) + "'"
            found = list(self._ffmpeg_frames(ffmpeg, probe, long_side, wanted, select))
        if [f.frame_index for f in found] != wanted:
            missing = sorted(set(wanted) - {f.frame_index for f in found})
            raise UndecodableError(f"{self.path.name}: frames {missing} could not be read")
        return found

    def _ffmpeg_frames(
        self, ffmpeg: str, probe: VideoProbe, long_side: int, wanted: Sequence[int], select: str
    ) -> Iterator[Frame]:
        """Frames `wanted` (ascending), which `select` (an ffmpeg select filter) picks out of the stream."""
        upright_w, upright_h = scaled_size(probe.width, probe.height, long_side)
        # ffmpeg scales the coded (unrotated) frame; the rotation is applied afterwards
        w, h = (upright_h, upright_w) if probe.rotation in (90, 270) else (upright_w, upright_h)
        code = _ROTATE_CODES.get(probe.rotation)
        cmd = [
            ffmpeg, "-nostdin", "-v", "error", "-noautorotate", "-i", str(self.path),
            "-map", "0:v:0", "-vf", f"{select},scale={w}:{h}:flags=area",
            "-fps_mode", "passthrough", "-pix_fmt", "bgr24", "-f", "rawvideo", "pipe:1",
        ]  # fmt: skip
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        stdout, stderr = proc.stdout, proc.stderr
        assert stdout is not None and stderr is not None
        errors: list[bytes] = []
        drain = threading.Thread(target=lambda: errors.append(stderr.read()), daemon=True)
        drain.start()
        size = w * h * 3
        read = 0
        try:
            for index in wanted:
                data = stdout.read(size)
                if len(data) < size:
                    break
                image = np.frombuffer(data, dtype=np.uint8).reshape(h, w, 3)
                image = cv2.rotate(image, code) if code is not None else image.copy()
                read += 1
                yield Frame(frame_index=index, t_ms=probe.timestamps_ms[index], image=image)
        finally:
            if proc.poll() is None:
                proc.terminate()
            stdout.close()
            exit_code = proc.wait()
            drain.join(timeout=5)
            stderr.close()
        if read == 0 and exit_code != 0:
            tail = b"".join(errors).decode("utf-8", "replace").strip()[-500:]
            raise UndecodableError(f"{self.path.name}: ffmpeg could not decode the clip (exit {exit_code}): {tail}")
