"""`analyse()`: the engine's one entry point (AD-5, AD-6).

Pipeline: ingest -> pose -> events -> measurements -> rules -> evidence. The
`pose` step runs ingest (Story 2.4) and, for a readable clip, the pose estimator
on every frame scaled to a 1280 px long side, then `to_px` + `smooth` (Story
2.5); Stories 2.6-2.10 add the rest. A rejected clip never loads a model.

Progress goes through `on_step(step, state, detail, partial_evidence)` (AD-5);
`partial_evidence` is the evidence known so far (empty until Story 2.10):
- a readable clip: `pose` running -> done; later steps are not reported yet
  (they stay pending until their stories add them);
- a rejection: `pose` running -> stopped, then every later step, `explanation`
  included, skipped.
The engine never reports `explanation` running or done and always leaves
`explanation` null; the app's worker fills it (AD-6, AD-9).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from time import perf_counter

from aicoach_engine.adapters.video_cv import VideoReader
from aicoach_engine.config import EngineConfig
from aicoach_engine.formatting import format_display
from aicoach_engine.ingest import ingest
from aicoach_engine.pose import PixelTrack, create_estimator, run_pose, smooth, to_px
from aicoach_engine.result import (
    STEP_IDS,
    AnalysisResult,
    ClipInfo,
    EvidenceItem,
    StepId,
    StepState,
    StepTiming,
)
from aicoach_engine.rules import RuleTable

__all__ = ["POSE_LONG_SIDE", "OnStep", "analyse"]

POSE_LONG_SIDE = 1280  # frames are scaled to this long side before pose (spike, AD-13)

OnStep = Callable[[StepId, StepState, str | None, list[EvidenceItem]], None]


def analyse(
    video_path: str | Path,
    rules: RuleTable,
    out_dir: str | Path,
    on_step: OnStep | None = None,
) -> AnalysisResult:
    """Analyse one clip. Writes only into `out_dir` (created if needed).

    A clip the engine cannot read honestly is a result too (a rejection with
    `main_finding: "cannot_analyse"`); only real errors raise.
    """
    config = EngineConfig.from_env()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    def report(step: StepId, state: StepState, detail: str | None = None) -> None:
        if on_step is not None:
            on_step(step, state, detail, [])

    report("pose", "running")
    started = perf_counter()
    outcome = ingest(video_path, rules)
    probe = outcome.probe

    track: PixelTrack | None = None  # smoothed pixel joints; Story 2.6 reads it
    if not outcome.rejected:
        assert probe is not None
        estimator = create_estimator(config)
        try:
            frames = VideoReader(video_path).frames(long_side=POSE_LONG_SIDE)
            sequence = run_pose(estimator, frames, probe.width, probe.height)
        finally:
            estimator.close()
        track = smooth(to_px(sequence, probe.fps))
    timings = [StepTiming(step="pose", ms=round((perf_counter() - started) * 1000, 1))]

    clip = (
        ClipInfo(
            fps=probe.fps,
            duration_ms=round(probe.duration_ms, 3),
            width=probe.width,
            height=probe.height,
            rotation=probe.rotation,
        )
        if probe is not None
        else None
    )

    if outcome.rejected:
        report("pose", "stopped", outcome.reasons[0].label)
        for step in STEP_IDS[1:]:
            report(step, "skipped")
        main_finding: str | None = "cannot_analyse"
    else:
        assert probe is not None
        report("pose", "done", f"Read {probe.frame_count} frames at {format_display(probe.fps, 'fps')}")
        main_finding = None  # set by Story 2.9 (a fault key or "no_fault")
        del track  # consumed by Story 2.6 (events)

    return AnalysisResult(
        clip=clip,
        clip_checks=outcome.clip_checks,
        fps_warning=outcome.fps_warning,
        events=[],
        measurements=[],
        faults=[],
        observation=None,
        film_better=outcome.film_better,
        reasons=outcome.reasons,
        evidence=[],
        key_frames=[],
        explanation=None,
        main_finding=main_finding,
        step_timings=timings,
        rules_hash=rules.rules_hash,
        pose_backend=config.pose_backend,
    )
