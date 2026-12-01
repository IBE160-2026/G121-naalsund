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

# Normalised hand height (y, down is positive) of the synthetic golfer. Body: nose
# y 0.1, ankles y 0.9, so 0.08 in y is 0.1 body heights.
ADDRESS_Y = 0.6
TOP_Y = 0.2
IMPACT_Y = 0.64
FINISH_Y = 0.15
BACKSWING_MS = 800.0  # takeaway -> top
DOWNSWING_MS = 300.0  # top -> impact
FOLLOW_MS = 300.0  # impact -> finish
LOWER_START_MS = 1450.0  # after takeaway: the hands start a slow lowering if another swing follows


def _ease(a: float, b: float, u: float) -> float:
    return a + (b - a) * (1 - np.cos(np.pi * min(max(u, 0.0), 1.0))) / 2


def hand_y(t_ms: float, swing_starts_ms: tuple[float, ...]) -> float:
    """The hand height at `t_ms` for swings whose takeaway is at each of `swing_starts_ms`.

    Still at address until the takeaway, backswing 800 ms, downswing 300 ms, finish
    (above the top) 300 ms after impact, held; before a following swing the hands
    are lowered slowly (linear) back to address, ending 100 ms before its takeaway.
    """
    starts = sorted(swing_starts_ms)
    past = [s for s in starts if s <= t_ms]
    if not past:
        return ADDRESS_Y
    s = past[-1]
    u = t_ms - s
    if u < BACKSWING_MS:
        return _ease(ADDRESS_Y, TOP_Y, u / BACKSWING_MS)
    u -= BACKSWING_MS
    if u < DOWNSWING_MS:
        return _ease(TOP_Y, IMPACT_Y, u / DOWNSWING_MS)
    u -= DOWNSWING_MS
    if u < FOLLOW_MS:
        return _ease(IMPACT_Y, FINISH_Y, u / FOLLOW_MS)
    later = [n for n in starts if n > s]
    if not later:
        return FINISH_Y
    lower_from, lower_to = s + LOWER_START_MS, later[0] - 100.0
    if t_ms <= lower_from:
        return FINISH_Y
    return FINISH_Y + (ADDRESS_Y - FINISH_Y) * min(1.0, (t_ms - lower_from) / (lower_to - lower_from))


def golfer_joints(t_ms: float, swing_starts_ms: tuple[float, ...]) -> dict[Joint, JointPoint]:
    """Nose, ankles and both wrists; the lead wrist is nearly hidden, as in the DTL view."""
    y = hand_y(t_ms, swing_starts_ms)
    x = 0.5 + 0.25 * (ADDRESS_Y - y)
    return {
        Joint.nose: JointPoint(0.5, 0.1, 0.99),
        Joint.l_ankle: JointPoint(0.45, 0.9, 0.99),
        Joint.r_ankle: JointPoint(0.55, 0.9, 0.99),
        Joint.l_wrist: JointPoint(x, y, 0.05),
        Joint.r_wrist: JointPoint(x, y, 0.95),
    }


class FakeEstimator:
    """A pose estimator with no model: one golfer driven by `t_ms`, recorded calls.

    `swing_starts_ms` (class attribute, monkeypatch it) lists the takeaway times;
    the default is one swing: still until 300 ms, top at 1100 ms, impact at
    1400 ms, finish above the top from 1700 ms. `()` is a person standing still.
    """

    name = "fake"
    swing_starts_ms: tuple[float, ...] = (300.0,)

    def __init__(self, config: object) -> None:
        self.config = config
        self.shapes: list[tuple[int, ...]] = []
        self.t_ms: list[float] = []
        self.closed = False

    def estimate(self, rgb: np.ndarray, t_ms: float) -> dict[Joint, JointPoint]:
        self.shapes.append(rgb.shape)
        self.t_ms.append(t_ms)
        return golfer_joints(t_ms, self.swing_starts_ms)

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
