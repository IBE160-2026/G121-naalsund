"""`analyse()`: the engine's one entry point (AD-5, AD-6).

Pipeline: ingest -> pose -> events -> measurements -> rules -> evidence.

- `pose` runs `window_pose` (shared with the `tune` tool, Story 2.12): ingest
  (Story 2.4); an `undecodable` clip stops there and never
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
  unverified observation and the low-band film-better hints (`decide.decide`),
  then (Story 2.10) the verified faults' chain, drill and mobility
  (`evidence.with_practice`).
- Evidence (Story 2.10): the IDs are fixed from the rule table before anything
  is measured (`evidence.evidence_ids`). In `events`, after detection, the three
  key frames are read in one extra decoding pass (`VideoReader.still_frames`)
  and written to `out_dir/keyframes/{address,top,impact}.jpg` (full upright
  frame, long side <= 1280 px, never cropped) before `events` is reported done.
  `evidence` holds every item by ID; inside the timed `rules` step,
  `key_frames` gets the three frames with their overlay geometry
  (`evidence.overlays`, from the window track). Rejections keep both empty.

Progress goes through `on_step(step, state, detail, partial_evidence)` (AD-5);
`partial_evidence` is the evidence known so far, the same items and IDs as the
final `evidence`: `[]` up to and including `events` running, the key-frame
items from `events` done, every item from `measurements` done; rejections
always carry `[]`. Step order:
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
from dataclasses import dataclass, field
from pathlib import Path
from time import perf_counter

from aicoach_engine.adapters.video_cv import Frame, FrameLight, VideoProbe, VideoReader, frame_light, write_jpeg
from aicoach_engine.config import EngineConfig
from aicoach_engine.decide import decide, describe_film_better
from aicoach_engine.events import create_event_detector
from aicoach_engine.evidence import (
    KEY_FRAME_EVENTS,
    evidence_ids,
    key_frame_items,
    measurement_items,
    merge,
    overlays,
    with_practice,
)
from aicoach_engine.formatting import format_display
from aicoach_engine.ingest import (
    IngestOutcome,
    clip_checks,
    coarse_step,
    find_swings,
    ingest,
    swing_check,
    swing_window,
)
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
    KeyFrame,
    MeasurementItem,
    ObservationItem,
    ReasonItem,
    StepId,
    StepState,
    StepTiming,
    SwingEventItem,
)
from aicoach_engine.rules import RuleTable

__all__ = ["KEYFRAME_DIR", "KEY_FRAME_LONG_SIDE", "POSE_LONG_SIDE", "OnStep", "WindowPose", "analyse", "window_pose"]

POSE_LONG_SIDE = 1280  # frames are scaled to this long side before pose (spike, AD-13)
KEY_FRAME_LONG_SIDE = POSE_LONG_SIDE  # key-frame JPEGs: the same size as the pose frames (AD-17)
KEYFRAME_DIR = "keyframes"  # under out_dir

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
    *,
    smoothed: bool = True,
) -> PixelTrack:
    """Pose on frames `start <= i < stop` every `step`-th, with a fresh estimator; pixel track.

    The track is smoothed unless `smoothed` is False. With `lights`, each
    frame's light statistics (as fed to pose) are recorded into it.
    """
    estimator = create_estimator(config)
    try:
        frames: Iterable[Frame] = reader.pose_frames(POSE_LONG_SIDE, start=start, stop=stop, step=step)
        if lights is not None:
            frames = _recording_light(frames, lights)
        sequence = run_pose(estimator, frames, probe.width, probe.height)
    finally:
        estimator.close()
    track = to_px(sequence, probe.fps / step)
    return smooth(track) if smoothed else track


@dataclass(frozen=True)
class WindowPose:
    """What ingest, the coarse pass, the clip checks and the full-rate window pose produced.

    `raw_track` is the *unsmoothed* full-rate window track; it is None when the
    clip was rejected (`reasons` non-empty). `reader` is None for an
    undecodable clip.
    """

    outcome: IngestOutcome
    reasons: list[ReasonItem]
    checks: list[ClipCheck] = field(default_factory=list)
    raw_track: PixelTrack | None = None
    reader: VideoReader | None = None

    @property
    def probe(self) -> VideoProbe | None:
        return self.outcome.probe


def window_pose(video_path: str | Path, rules: RuleTable, config: EngineConfig) -> WindowPose:
    """Ingest -> coarse pose pass -> `find_swings` -> clip checks -> full-rate pose on the swing window.

    The one code path shared by `analyse()` and the `tune` tool (Story 2.12).
    Only an undecodable clip short-circuits; any failing clip check leaves
    `raw_track` None and lists its reasons.
    """
    outcome = ingest(video_path, rules)
    probe = outcome.probe
    if outcome.rejected:  # only undecodable short-circuits
        return WindowPose(outcome=outcome, reasons=list(outcome.reasons))
    assert probe is not None and outcome.fps is not None
    reader = VideoReader(video_path, probe=probe)
    lights: dict[int, FrameLight] = {}
    coarse = _pose_pass(config, reader, probe, 0, None, coarse_step(probe.fps), lights)
    swings = find_swings(coarse)
    results = clip_checks(coarse, swings, lights, probe, outcome.fps, rules)
    del coarse, lights
    checks = [r.check for r in results]
    reasons = [reason for r in results for reason in r.reasons]
    raw: PixelTrack | None = None
    if not reasons:
        start, stop = swing_window(swings[0], probe.fps, probe.frame_count)
        raw = _pose_pass(config, reader, probe, start, stop, 1, smoothed=False)
    return WindowPose(outcome=outcome, reasons=reasons, checks=checks, raw_track=raw, reader=reader)


def _write_key_frames(reader: VideoReader, frames: dict[str, int], out: Path) -> dict[str, tuple[int, int]]:
    """Read the key frames in one pass and write `out/keyframes/<event>.jpg`; event -> JPEG (width, height)."""
    stills = {f.frame_index: f for f in reader.still_frames(frames.values(), KEY_FRAME_LONG_SIDE)}
    sizes: dict[str, tuple[int, int]] = {}
    for event, index in frames.items():
        image = stills[index].image
        write_jpeg(out / KEYFRAME_DIR / f"{event}.jpg", image)
        sizes[event] = (int(image.shape[1]), int(image.shape[0]))
    return sizes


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

    partial: list[EvidenceItem] = []  # the evidence known so far (AD-5)

    def report(step: StepId, state: StepState, detail: str | None = None) -> None:
        if on_step is not None:
            on_step(step, state, detail, list(partial))

    def skip_after(step: StepId) -> None:
        for later in STEP_IDS[STEP_IDS.index(step) + 1 :]:
            report(later, "skipped")

    report("pose", "running")
    started = perf_counter()
    window = window_pose(video_path, rules, config)
    outcome, probe, reader = window.outcome, window.probe, window.reader
    reasons: list[ReasonItem] = list(window.reasons)
    checks: list[ClipCheck] = list(window.checks)
    # the smoothed full-rate window track
    track: PixelTrack | None = smooth(window.raw_track) if window.raw_track is not None else None
    del window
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
    evidence: list[EvidenceItem] = []
    key_frames: list[KeyFrame] = []
    observation: ObservationItem | None = None
    film_better: list[FilmBetter] = list(outcome.film_better)
    main_finding: str | None = None  # a fault key, "no_fault" or "cannot_analyse" by the end
    if track is None:
        report("pose", "stopped", reasons[0].label)
        skip_after("pose")
        main_finding = "cannot_analyse"
    else:
        assert probe is not None and reader is not None
        ids = evidence_ids(rules)  # fixed before anything is measured (AR-12)
        report("pose", "done", f"Read {probe.frame_count} frames at {format_display(probe.fps, 'fps')}")
        report("events", "running")
        started = perf_counter()
        detected = create_event_detector(config).detect(track)
        jpeg_sizes: dict[str, tuple[int, int]] = {}
        if detected is not None:  # the key-frame JPEGs exist before `events` is reported done
            jpeg_sizes = _write_key_frames(reader, {e.event: e.frame_index for e in detected}, out)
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
            frame_evidence = key_frame_items(events, ids)
            partial[:] = frame_evidence
            report("events", "done")
            report("measurements", "running")
            started = perf_counter()
            detailed = measure_detailed(track, detected, rules, probe.fps)
            measurements = [item for item, _ in detailed]
            evidence = merge(frame_evidence, measurement_items(measurements, ids))
            timings.append(StepTiming(step="measurements", ms=round((perf_counter() - started) * 1000, 1)))
            partial[:] = evidence
            report("measurements", "done")
            report("rules", "running")
            started = perf_counter()
            decision = decide(
                measurements, {item.key: parts for item, parts in detailed}, rules, probe.fps, film_better
            )
            faults = with_practice(decision.faults, rules, ids)
            observation, film_better = decision.observation, decision.film_better
            main_finding = decision.main_finding
            geometry = overlays(track, detected, measurements, probe.width, probe.height)
            key_frames = [
                KeyFrame(
                    event=event,
                    image=f"{KEYFRAME_DIR}/{event}.jpg",
                    width=jpeg_sizes[event][0],
                    height=jpeg_sizes[event][1],
                    overlay=geometry[event],
                )
                for event in KEY_FRAME_EVENTS
            ]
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
        film_better=describe_film_better(film_better, rules),
        reasons=reasons,
        evidence=evidence,
        key_frames=key_frames,
        explanation=None,
        main_finding=main_finding,
        step_timings=timings,
        rules_hash=rules.rules_hash,
        pose_backend=config.pose_backend,
    )
