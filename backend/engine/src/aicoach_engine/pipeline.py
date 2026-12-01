"""`analyse()`: the engine's one entry point (AD-5, AD-6).

Pipeline: ingest -> pose -> events -> measurements -> rules -> evidence.

- `pose` runs ingest (Story 2.4); an `undecodable` clip stops there and never
  loads a model. Every other clip (fps < 30 included) gets a coarse pose pass
  at about `COARSE_RATE_HZ` samples per second (Story 2.6), which also records
  each frame's light statistics as it streams into pose (no second decode),
  then the swing finder (`find_swings`) and the five clip checks in order:
  view, framing, fps, light, swing (Story 2.7). Every failing check adds its
  reasons. Only with no reason does full-rate pose run, on the swing window
  only (takeaway - 0.5 s ... impact + 0.5 s). Each pass has its own estimator
  instance (MediaPipe VIDEO mode needs increasing timestamps); frames are
  scaled to a 1280 px long side inside the decoder (`VideoReader.pose_frames`),
  then `to_px` + `smooth` (Story 2.5).
- `events` runs the event detector (`EVENT_DETECTOR`, default wrist height) on
  the window track; a detector that cannot order the events gives `no_swing`
  (appended last, the swing check becomes `fail`) and `events` is stopped
  (AD-6: the step that rejects is stopped).
- `measurements` (Story 2.8) measures the four faults in rule-table order on
  the same window track (`measures.measure_detailed`), each with its confidence band
  (`confidence.band`); a measurement that cannot be computed raises
  `MeasurementError` (never a guessed value).
- `rules` (Story 2.9) decides each active / possible_only fault's outcome from
  the thresholds only, the main finding (a fault key or "no_fault"), at most one
  unverified observation and the low-band film-better hints (`decide.decide`).
Story 2.10 adds the chain, evidence and key frames.

Progress goes through `on_step(step, state, detail, partial_evidence)` (AD-5);
`partial_evidence` is the evidence known so far (empty until Story 2.10):
- a readable clip with one swing: `pose` running -> done, `events` running ->
  done, `measurements` running -> done, `rules` running -> done;
- a rejection in `pose` (undecodable or any clip check): `pose` running -> stopped, then
  every later step, `explanation` included, skipped;
- a rejection in `events`: `pose` done, `events` running -> stopped, later steps
  skipped.
The engine never reports `explanation` running or done and always leaves
`explanation` null; the app's worker fills it (AD-6, AD-9).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from time import perf_counter

from aicoach_engine.adapters.video_cv import Frame, FrameLight, VideoProbe, VideoReader, frame_light
from aicoach_engine.config import EngineConfig
from aicoach_engine.decide import decide
from aicoach_engine.events import create_event_detector
from aicoach_engine.formatting import format_display
from aicoach_engine.ingest import clip_checks, coarse_step, find_swings, ingest, swing_check, swing_window
from aicoach_engine.measures import measure_detailed
from aicoach_engine.pose import PixelTrack, create_estimator, run_pose, smooth, to_px
from aicoach_engine.result import (
    STEP_IDS,
    AnalysisResult,
    ClipCheck,
    ClipInfo,
    EvidenceItem,
    FaultItem,
    FilmBetter,
    MeasurementItem,
    ObservationItem,
    ReasonItem,
    StepId,
    StepState,
    StepTiming,
    SwingEventItem,
)
from aicoach_engine.rules import RuleTable

__all__ = ["POSE_LONG_SIDE", "OnStep", "analyse"]

POSE_LONG_SIDE = 1280  # frames are scaled to this long side before pose (spike, AD-13)

OnStep = Callable[[StepId, StepState, str | None, list[EvidenceItem]], None]


def _recording_light(frames: Iterable[Frame], lights: dict[int, FrameLight]) -> Iterator[Frame]:
    """Pass frames through, keeping only each frame's two light numbers (keyed by `frame_index`)."""
    for frame in frames:
        lights[frame.frame_index] = frame_light(frame.image)
        yield frame


def _pose_pass(
    config: EngineConfig,
    reader: VideoReader,
    probe: VideoProbe,
    start: int,
    stop: int | None,
    step: int,
    lights: dict[int, FrameLight] | None = None,
) -> PixelTrack:
    """Pose on frames `start <= i < stop` every `step`-th, with a fresh estimator; smoothed pixel track.

    With `lights`, each frame's light statistics (as fed to pose) are recorded into it.
    """
    estimator = create_estimator(config)
    try:
        frames: Iterable[Frame] = reader.pose_frames(POSE_LONG_SIDE, start=start, stop=stop, step=step)
        if lights is not None:
            frames = _recording_light(frames, lights)
        sequence = run_pose(estimator, frames, probe.width, probe.height)
    finally:
        estimator.close()
    return smooth(to_px(sequence, probe.fps / step))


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

    def skip_after(step: StepId) -> None:
        for later in STEP_IDS[STEP_IDS.index(step) + 1 :]:
            report(later, "skipped")

    report("pose", "running")
    started = perf_counter()
    outcome = ingest(video_path, rules)
    probe = outcome.probe
    reasons: list[ReasonItem] = list(outcome.reasons)
    checks: list[ClipCheck] = []

    track: PixelTrack | None = None  # smoothed full-rate window track
    if not outcome.rejected:  # only undecodable short-circuits
        assert probe is not None and outcome.fps is not None
        reader = VideoReader(video_path, probe=probe)
        lights: dict[int, FrameLight] = {}
        coarse = _pose_pass(config, reader, probe, 0, None, coarse_step(probe.fps), lights)
        swings = find_swings(coarse)
        results = clip_checks(coarse, swings, lights, probe, outcome.fps, rules)
        del coarse, lights
        checks = [r.check for r in results]
        reasons = [reason for r in results for reason in r.reasons]
        if not reasons:
            start, stop = swing_window(swings[0], probe.fps, probe.frame_count)
            track = _pose_pass(config, reader, probe, start, stop, 1)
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

    events: list[SwingEventItem] = []
    measurements: list[MeasurementItem] = []
    faults: list[FaultItem] = []
    observation: ObservationItem | None = None
    film_better: list[FilmBetter] = list(outcome.film_better)
    main_finding: str | None = None  # a fault key, "no_fault" or "cannot_analyse" by the end
    if track is None:
        report("pose", "stopped", reasons[0].label)
        skip_after("pose")
        main_finding = "cannot_analyse"
    else:
        assert probe is not None
        report("pose", "done", f"Read {probe.frame_count} frames at {format_display(probe.fps, 'fps')}")
        report("events", "running")
        started = perf_counter()
        detected = create_event_detector(config).detect(track)
        timings.append(StepTiming(step="events", ms=round((perf_counter() - started) * 1000, 1)))
        if detected is None:
            no_swing = swing_check([], True, False, rules)  # fail "No swing found" + no_swing
            reasons.extend(no_swing.reasons)
            checks = [no_swing.check if c.key == "swing" else c for c in checks]
            report("events", "stopped", reasons[0].label)
            skip_after("events")
            main_finding = "cannot_analyse"
        else:
            events = [
                SwingEventItem(event=e.event, frame_index=e.frame_index, t_ms=e.t_ms, clarity=e.clarity)
                for e in detected
            ]
            report("events", "done")
            report("measurements", "running")
            started = perf_counter()
            detailed = measure_detailed(track, detected, rules, probe.fps)
            measurements = [item for item, _ in detailed]
            timings.append(StepTiming(step="measurements", ms=round((perf_counter() - started) * 1000, 1)))
            report("measurements", "done")
            report("rules", "running")
            started = perf_counter()
            decision = decide(
                measurements, {item.key: parts for item, parts in detailed}, rules, probe.fps, film_better
            )
            faults, observation, film_better = decision.faults, decision.observation, decision.film_better
            main_finding = decision.main_finding
            timings.append(StepTiming(step="rules", ms=round((perf_counter() - started) * 1000, 1)))
            report("rules", "done")
        del track

    return AnalysisResult(
        clip=clip,
        clip_checks=checks,
        fps_warning=outcome.fps_warning,
        events=events,
        measurements=measurements,
        faults=faults,
        observation=observation,
        film_better=film_better,
        reasons=reasons,
        evidence=[],
        key_frames=[],
        explanation=None,
        main_finding=main_finding,
        step_timings=timings,
        rules_hash=rules.rules_hash,
        pose_backend=config.pose_backend,
    )
