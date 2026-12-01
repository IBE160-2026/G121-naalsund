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
from aicoach_engine import pipeline, tuning
from aicoach_engine.pose import Joint, JointPoint

REPO_ROOT = Path(__file__).parents[3]
RULES_PATH = REPO_ROOT / "config" / "rules.yaml"
# The patent starting thresholds, pinned for tests that depend on threshold values (Story 2.12):
# config/rules.yaml is tuned, this copy is not.
PINNED_RULES_PATH = Path(__file__).parent / "fixtures" / "rules-pinned.yaml"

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
      instead of `testsrc` (reads as too dark for the light check).
    - `source`: `"testsrc"` (default; mid luma, sharp: passes the light check),
      `"dark"` (flat near-black, luma 16) or `"flat"` (flat grey: no sharpness).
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
        source: str = "testsrc",
    ) -> Path:
        w, h = size
        if marker:
            lavfi = f"color=c=black:s={w}x{h}:r={fps},drawbox=x=0:y=0:w={w // 4}:h={h // 4}:color=white:t=fill"
        elif source == "dark":
            lavfi = f"color=c=0x101010:s={w}x{h}:r={fps}"
        elif source == "flat":
            lavfi = f"color=c=gray:s={w}x{h}:r={fps}"
        elif source == "testsrc":
            lavfi = f"testsrc=s={w}x{h}:r={fps}"
        else:
            raise ValueError(f"unknown clip source {source!r}")
        source = lavfi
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
# y 0.1, ankles y 0.9, so 0.08 in y is 0.1 body heights. The top (y 0.3) is 0.375
# body heights below the top edge: clear of the framing check's edge margin (0.3).
ADDRESS_Y = 0.6
TOP_Y = 0.3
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


HANDS_OUT_SHIFT = 0.35  # `hands_out`: hands this much higher, so the top (0.3) is above the frame


def hip_progress(t_ms: float, swing_starts_ms: tuple[float, ...]) -> float:
    """0 until the top of the latest swing, eased to 1 at impact, then held."""
    past = [s for s in sorted(swing_starts_ms) if s <= t_ms]
    if not past:
        return 0.0
    return _ease(0.0, 1.0, (t_ms - past[-1] - BACKSWING_MS) / DOWNSWING_MS)


BODY_Y = 0.8  # nose (y 0.1) -> mid-ankle (y 0.9), normalised to the frame height


def golfer_joints(
    t_ms: float,
    swing_starts_ms: tuple[float, ...],
    *,
    face_on: bool = False,
    feet_cut: bool = False,
    hands_out: bool = False,
    hip_shift: float = 0.0,
    aspect: float = 1.0,
) -> dict[Joint, JointPoint]:
    """A full down-the-line body and both wrists; the lead wrist is nearly hidden, as in the DTL view.

    The shoulders and hips overlap (DTL); the lead knee is half hidden (0.4, as
    measured on the tuning clips). `face_on`: shoulders and hips side by side
    (shoulder width / torso 0.9 in a 720x1280 portrait frame, 2.1 at 64x48).
    `feet_cut`: ankles, heels and toes below the frame with visibility 0.05.
    `hands_out`: the hands leave the frame at the top. Both feet point toward +x
    (the ball side). `hip_shift`: both hips move this many body heights toward +x
    (the ball), eased over the downswing; the rest of the body (not the hands)
    moves with them, so only `hip_toward_ball` changes; `aspect` is the frame's height / width,
    needed to turn body heights into normalised x.
    """
    y = hand_y(t_ms, swing_starts_ms) - (HANDS_OUT_SHIFT if hands_out else 0.0)
    x = 0.5 + 0.02 * (ADDRESS_Y - y)  # near the centre line: clear of the side edges even in portrait
    spread = (0.2, 0.15) if face_on else (0.01, 0.01)  # half shoulder width, half hip width
    hip_dx = hip_shift * BODY_Y * aspect * hip_progress(t_ms, swing_starts_ms)
    joints = {
        Joint.nose: JointPoint(0.5, 0.1, 0.99),
        Joint.l_shoulder: JointPoint(0.5 - spread[0], 0.25, 0.99),
        Joint.r_shoulder: JointPoint(0.5 + spread[0], 0.25, 0.99),
        Joint.l_hip: JointPoint(0.5 - spread[1], 0.5, 0.99),
        Joint.r_hip: JointPoint(0.5 + spread[1], 0.5, 0.99),
        Joint.l_knee: JointPoint(0.47, 0.7, 0.4),
        Joint.r_knee: JointPoint(0.53, 0.7, 0.95),
        Joint.l_ankle: JointPoint(0.45, 0.9, 0.99),
        Joint.r_ankle: JointPoint(0.55, 0.9, 0.99),
        Joint.l_heel: JointPoint(0.44, 0.92, 0.95),
        Joint.r_heel: JointPoint(0.56, 0.92, 0.95),
        Joint.l_foot_index: JointPoint(0.46, 0.93, 0.95),
        Joint.r_foot_index: JointPoint(0.58, 0.93, 0.95),
        Joint.l_wrist: JointPoint(x, y, 0.05),
        Joint.r_wrist: JointPoint(x, y, 0.95),
    }
    if hip_dx:
        # the whole body slides with the hips (the hands do not), so the posture angles and the
        # hand path stay as at address: only the hip measurement moves
        for joint, p in joints.items():
            if joint not in (Joint.l_wrist, Joint.r_wrist):
                joints[joint] = JointPoint(p.x + hip_dx, p.y, p.visibility)
    if feet_cut:
        for joint in (Joint.l_ankle, Joint.r_ankle, Joint.l_heel, Joint.r_heel, Joint.l_foot_index,
                      Joint.r_foot_index):  # fmt: skip
            joints[joint] = JointPoint(joints[joint].x, 1.05, 0.05)
    return joints


class FakeEstimator:
    """A pose estimator with no model: one golfer driven by `t_ms`, recorded calls.

    `swing_starts_ms` (class attribute, monkeypatch it) lists the takeaway times;
    the default is one swing: still until 300 ms, top at 1100 ms, impact at
    1400 ms, finish above the top from 1700 ms. `()` is a person standing still.
    `face_on`, `feet_cut`, `hands_out` (class attributes) switch the golfer's
    shape (see `golfer_joints`); `nobody` returns no person at all. `hip_shift`
    (body heights) moves both hips toward the ball over the downswing. The
    default is the clean down-the-line golfer, who measures about 0 everywhere.
    """

    name = "fake"
    swing_starts_ms: tuple[float, ...] = (300.0,)
    face_on: bool = False
    feet_cut: bool = False
    hands_out: bool = False
    nobody: bool = False
    hip_shift: float = 0.0

    def __init__(self, config: object) -> None:
        self.config = config
        self.shapes: list[tuple[int, ...]] = []
        self.t_ms: list[float] = []
        self.closed = False

    def estimate(self, rgb: np.ndarray, t_ms: float) -> dict[Joint, JointPoint]:
        self.shapes.append(rgb.shape)
        self.t_ms.append(t_ms)
        if self.nobody:
            return {}
        return golfer_joints(
            t_ms,
            self.swing_starts_ms,
            face_on=self.face_on,
            feet_cut=self.feet_cut,
            hands_out=self.hands_out,
            hip_shift=self.hip_shift,
            aspect=rgb.shape[0] / rgb.shape[1],
        )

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


@pytest.fixture
def git_check_within_tmp(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Bound `tuning.inside_git_tree` to `tmp_path` and below.

    The host's temp folder may itself sit in a Git working tree (e.g. a home
    folder under Git), which the real check rightly refuses; tests then only
    see `.git` folders they made under `tmp_path`.
    """
    root = tmp_path.resolve()

    def bounded(path: str | Path) -> bool:
        resolved = Path(path).resolve()
        return any((p / ".git").exists() for p in (resolved, *resolved.parents) if p == root or root in p.parents)

    monkeypatch.setattr(tuning, "inside_git_tree", bounded)
    return root
