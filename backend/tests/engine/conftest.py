"""Engine test fixtures: synthetic clips built with the `ffmpeg` command line.

No real clips or models are needed. Tests that use `make_clip` skip when
`ffmpeg` is not on PATH. `analyse()` gets a fake pose estimator (autouse).
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest
from aicoach_engine import pipeline
from aicoach_engine.pose import Joint, JointPoint

REPO_ROOT = Path(__file__).parents[3]
RULES_PATH = REPO_ROOT / "config" / "rules.yaml"

MakeClip = Callable[..., Path]


def _ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *args], check=True, capture_output=True)


@pytest.fixture
def make_clip(tmp_path_factory: pytest.TempPathFactory) -> MakeClip:
    """Return `make(name, *, fps=120, frames=24, slow_head=0, rotation=None, marker=False, size=(64, 48))`.

    - `fps`: the nominal frame rate of the stream.
    - `slow_head`: the first `slow_head` frames run at half the rate (VFR start, as
      in iPhone 4K120 clips); the rest at `fps`.
    - `rotation`: `-display_rotation` in degrees (ffmpeg's anticlockwise convention).
    - `marker`: a black frame with a white box in the coded top-left corner,
      instead of `testsrc`.
    """
    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg is not on PATH")
    folder = tmp_path_factory.mktemp("clips")

    def make(
        name: str,
        *,
        fps: int = 120,
        frames: int = 24,
        slow_head: int = 0,
        rotation: int | None = None,
        marker: bool = False,
        size: tuple[int, int] = (64, 48),
    ) -> Path:
        w, h = size
        if marker:
            source = f"color=c=black:s={w}x{h}:r={fps},drawbox=x=0:y=0:w={w // 4}:h={h // 4}:color=white:t=fill"
        else:
            source = f"testsrc=s={w}x{h}:r={fps}"
        args = ["-f", "lavfi", "-i", source, "-frames:v", str(frames)]
        if slow_head:
            # PTS in units of 1/fps: the head advances 2 per frame (half rate), the rest 1.
            n = slow_head
            args += ["-vf", f"setpts='if(lt(N\\,{n})\\,N*2\\,N+{n})/({fps}*TB)'", "-fps_mode", "passthrough"]
        args += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-video_track_timescale", str(fps * 1000)]
        out = folder / name
        if rotation is None:
            _ffmpeg(*args, str(out))
            return out
        plain = folder / f"plain-{name}"
        _ffmpeg(*args, str(plain))
        _ffmpeg("-display_rotation", str(rotation), "-i", str(plain), "-c", "copy", str(out))
        plain.unlink()
        return out

    return make


# --------------------------------------------------------------------------- pose


class FakeEstimator:
    """A pose estimator with no model: one standing person, recorded calls."""

    name = "fake"

    def __init__(self, config: object) -> None:
        self.config = config
        self.shapes: list[tuple[int, ...]] = []
        self.t_ms: list[float] = []
        self.closed = False

    def estimate(self, rgb: np.ndarray, t_ms: float) -> dict[Joint, JointPoint]:
        self.shapes.append(rgb.shape)
        self.t_ms.append(t_ms)
        return {
            Joint.nose: JointPoint(0.5, 0.1, 0.99),
            Joint.l_ankle: JointPoint(0.45, 0.9, 0.99),
            Joint.r_ankle: JointPoint(0.55, 0.9, 0.99),
        }

    def close(self) -> None:
        self.closed = True


@pytest.fixture(autouse=True)
def fake_estimator(monkeypatch: pytest.MonkeyPatch) -> list[FakeEstimator]:
    """Every engine test gets `FakeEstimator`s instead of real pose models.

    The list holds each estimator `analyse()` created. A test that needs the real
    factory sets `aicoach_engine.pipeline.create_estimator` back to
    `aicoach_engine.pose.create_estimator` with `monkeypatch`.
    """
    made: list[FakeEstimator] = []

    def create(config: object) -> FakeEstimator:
        estimator = FakeEstimator(config)
        made.append(estimator)
        return estimator

    monkeypatch.setattr(pipeline, "create_estimator", create)
    return made
