"""Stub engines for the analysis worker tests (Story 3.3).

Module-level functions with the engine's signature `(video_path, rules, out_dir, on_step)`, so the
worker can pickle them into its spawned pool child. They call `on_step` in the engine's order, write
tiny JPEGs where the engine writes its key frames and return a valid `AnalysisResult` built from the
loaded rule table. Imports only the engine and the standard library (it runs in the child).

`slow_fault` waits after its key frames exist: it creates the file named by `STUB_WAITING_FILE`, then
waits (at most 60 s) until the file named by `STUB_GO_FILE` exists. The test sets both variables
before the worker creates its pool, so the spawned child inherits them.
"""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

from aicoach_engine import STEP_IDS, AnalysisResult, RuleTable, format_display
from aicoach_engine.result import (
    ChainLink,
    ClipCheck,
    ClipInfo,
    EvidenceItem,
    Exercise,
    FaultItem,
    KeyFrame,
    MeasurementItem,
    MeasurementThresholds,
    ObservationItem,
    ReasonItem,
    StepTiming,
    SwingEventItem,
    ThresholdValue,
)

# The smallest well-formed JPEG markers: the worker only moves the bytes.
TINY_JPEG = bytes.fromhex("ffd8ffe000104a46494600010100000100010000ffd9")
EVENTS = ("address", "top", "impact")
UNITS = {"body_height_ratio": "body_height_ratio", "degrees": "deg"}
FAULT_KEY = "early_extension"


class StubEngineError(RuntimeError):
    pass


def _clip(fps: int = 120) -> ClipInfo:
    return ClipInfo(fps=fps, duration_ms=1000.0, width=64, height=48, rotation=0)


def _evidence(rules: RuleTable) -> tuple[list[EvidenceItem], list[EvidenceItem]]:
    """(key-frame items, all items): E1 address, E2 impact, E3... measurements in rule order, then top."""
    frames = [
        EvidenceItem(id="E1", kind="key_frame", event="address", label="Address", frame_index=1, t_ms=10.0),
        EvidenceItem(id="E2", kind="key_frame", event="impact", label="Impact", frame_index=20, t_ms=200.0),
    ]
    measurements = [
        EvidenceItem(
            id=f"E{3 + i}",
            kind="measurement",
            measurement_key=fault.measurement.key,
            label=fault.measurement.label,
            display=_measurement(fault.measurement.key, fault, verified=False).display,
        )
        for i, fault in enumerate(_active(rules))
    ]
    top = EvidenceItem(
        id=f"E{3 + len(measurements)}", kind="key_frame", event="top", label="Top", frame_index=12, t_ms=120.0
    )
    frames.append(top)
    return frames, [*frames[:2], *measurements, top]


def _active(rules: RuleTable) -> list[Any]:
    return [fault for fault in rules.faults.values() if fault.status != "reserve"]


def _measurement(key: str, fault: Any, *, verified: bool) -> MeasurementItem:
    unit = UNITS[fault.measurement.unit]
    t = fault.thresholds
    value = t.fault * 1.5 if verified else t.potential / 2
    return MeasurementItem(
        key=key,
        label=fault.measurement.label,
        value=value,
        unit=unit,
        display=format_display(value, unit),
        band="high",
        thresholds=MeasurementThresholds(
            potential=ThresholdValue(value=t.potential, display=format_display(t.potential, unit)),
            fault=ThresholdValue(value=t.fault, display=format_display(t.fault, unit)),
        ),
    )


def _exercise(exercise: Any) -> Exercise:
    return Exercise(name=exercise.name, dose=exercise.dose, instructions=list(exercise.instructions))


def _success(rules: RuleTable, *, fault_key: str | None) -> AnalysisResult:
    measurements: list[MeasurementItem] = []
    faults: list[FaultItem] = []
    _, evidence = _evidence(rules)
    ids = {e.measurement_key: e.id for e in evidence if e.kind == "measurement"}
    for key, fault in rules.faults.items():
        if fault.status == "reserve":
            continue
        verified = key == fault_key
        measurements.append(_measurement(fault.measurement.key, fault, verified=verified))
        faults.append(
            FaultItem(
                key=key,
                label=fault.label,
                outcome="verified" if verified else "absent",
                band="high" if verified else None,
                deciding_measurement=fault.measurement.key,
                chain=(
                    [
                        ChainLink(role="cause", label=fault.cause, likely=True, evidence_ids=[]),
                        ChainLink(
                            role="mechanism", label=fault.mechanism, likely=False,
                            evidence_ids=[ids[fault.measurement.key]],
                        ),  # fmt: skip
                        ChainLink(role="fault", label=fault.label, likely=False, evidence_ids=["E1", "E2"]),
                    ]
                    if verified
                    else []
                ),
                drill=_exercise(fault.drill) if verified else None,
                mobility=_exercise(fault.mobility) if verified else None,
            )
        )
    return AnalysisResult(
        clip=_clip(),
        clip_checks=[ClipCheck(key="fps", outcome="pass", display=format_display(120, "fps"))],
        fps_warning=None,
        events=[
            SwingEventItem(event="address", frame_index=1, t_ms=10.0, clarity=0.9),
            SwingEventItem(event="top", frame_index=12, t_ms=120.0, clarity=0.9),
            SwingEventItem(event="impact", frame_index=20, t_ms=200.0, clarity=0.9),
        ],
        measurements=measurements,
        faults=faults,
        observation=None,
        film_better=[],
        reasons=[],
        evidence=evidence,
        key_frames=[
            KeyFrame(event=event, image=f"keyframes/{event}.jpg", width=64, height=48, overlay=[])
            for event in ("address", "top", "impact")
        ],
        explanation=None,
        main_finding=fault_key or "no_fault",
        step_timings=[StepTiming(step=s, ms=1.0) for s in STEP_IDS[:4]],
        rules_hash=rules.rules_hash,
        pose_backend="mediapipe",
    )


def fault_result(rules: RuleTable) -> AnalysisResult:
    return _success(rules, fault_key=FAULT_KEY)


def fault_with_observation_result(rules: RuleTable) -> AnalysisResult:
    """The fault result plus the sway observation and its measurement (as the engine reports it)."""
    key = "trail_hip_sway"
    template = rules.observations[key].template
    observation = ObservationItem(measurement_key=key, template_text=template, text=template, band="low")
    result = fault_result(rules)
    sway = next(f for f in rules.faults.values() if f.measurement.key == key)
    measurement = _measurement(key, sway, verified=False).model_copy(update={"band": "low"})
    evidence = EvidenceItem(
        id=f"E{len(result.evidence) + 1}",
        kind="measurement",
        measurement_key=key,
        label=measurement.label,
        display=measurement.display,
    )
    return result.model_copy(
        update={
            "observation": observation,
            "measurements": [*result.measurements, measurement],
            "evidence": [*result.evidence, evidence],
        }
    )


def no_fault_result(rules: RuleTable) -> AnalysisResult:
    return _success(rules, fault_key=None)


def rejection_result(rules: RuleTable) -> AnalysisResult:
    reason = rules.reasons["fps_below_30"]
    return AnalysisResult(
        clip=_clip(fps=10),
        clip_checks=[ClipCheck(key="fps", outcome="fail", display=format_display(10, "fps"))],
        fps_warning=None,
        events=[],
        measurements=[],
        faults=[],
        observation=None,
        film_better=[],
        reasons=[
            ReasonItem(
                code="fps_below_30",
                guide_step=reason.guide_step,
                label=reason.label.format(fps="10"),
                detail=reason.detail.format(fps="10"),
            )
        ],
        evidence=[],
        key_frames=[],
        explanation=None,
        main_finding="cannot_analyse",
        step_timings=[StepTiming(step="pose", ms=1.0)],
        rules_hash=rules.rules_hash,
        pose_backend="mediapipe",
    )


def _write_key_frames(out_dir: str) -> None:
    folder = Path(out_dir) / "keyframes"
    folder.mkdir(parents=True, exist_ok=True)
    for event in EVENTS:
        (folder / f"{event}.jpg").write_bytes(TINY_JPEG)


def _run_success(rules: RuleTable, out_dir: str, on_step: Any, result: AnalysisResult, *, wait: bool) -> AnalysisResult:
    frames, evidence = _evidence(rules)
    on_step("pose", "running", None, [])
    on_step("pose", "done", "Read 20 frames at 120 fps", [])
    on_step("events", "running", None, [])
    _write_key_frames(out_dir)
    on_step("events", "done", None, frames)
    if wait:
        _wait_for_go()
    on_step("measurements", "running", None, frames)
    on_step("measurements", "done", None, evidence)
    on_step("rules", "running", None, evidence)
    on_step("rules", "done", None, evidence)
    return result


def _wait_for_go() -> None:
    waiting, go = os.environ.get("STUB_WAITING_FILE"), os.environ.get("STUB_GO_FILE")
    if waiting:
        Path(waiting).write_text("waiting", encoding="utf-8")
    deadline = time.monotonic() + 60
    while go and not Path(go).exists() and time.monotonic() < deadline:
        time.sleep(0.05)


# --- The engines ---------------------------------------------------------------------------------


def fault(video_path: str, rules: RuleTable, out_dir: str, on_step: Any) -> AnalysisResult:
    return _run_success(rules, out_dir, on_step, fault_result(rules), wait=False)


def fault_with_observation(video_path: str, rules: RuleTable, out_dir: str, on_step: Any) -> AnalysisResult:
    return _run_success(rules, out_dir, on_step, fault_with_observation_result(rules), wait=False)


def no_fault(video_path: str, rules: RuleTable, out_dir: str, on_step: Any) -> AnalysisResult:
    return _run_success(rules, out_dir, on_step, no_fault_result(rules), wait=False)


def slow_fault(video_path: str, rules: RuleTable, out_dir: str, on_step: Any) -> AnalysisResult:
    return _run_success(rules, out_dir, on_step, fault_result(rules), wait=True)


def rejection(video_path: str, rules: RuleTable, out_dir: str, on_step: Any) -> AnalysisResult:
    result = rejection_result(rules)
    on_step("pose", "running", None, [])
    on_step("pose", "stopped", result.reasons[0].label, [])
    for later in STEP_IDS[1:]:
        on_step(later, "skipped", None, [])
    return result


def raising(video_path: str, rules: RuleTable, out_dir: str, on_step: Any) -> AnalysisResult:
    on_step("pose", "running", None, [])
    on_step("pose", "done", "Read 20 frames at 120 fps", [])
    on_step("events", "running", None, [])
    raise StubEngineError("secret engine message with Private Name.mp4")


def crashing(video_path: str, rules: RuleTable, out_dir: str, on_step: Any) -> AnalysisResult:
    """The child process dies mid-run (the pool breaks)."""
    on_step("pose", "running", None, [])
    time.sleep(1)  # let the queue's feeder thread deliver the step before the process dies
    os._exit(3)


def hanging(video_path: str, rules: RuleTable, out_dir: str, on_step: Any) -> AnalysisResult:
    """The engine hangs in `pose` (Story 3.4's timeout): only the worker's deadline ends it."""
    on_step("pose", "running", None, [])
    _write_key_frames(out_dir)  # scratch exists, so the test sees it removed
    time.sleep(60)
    raise AssertionError("not reached: the worker kills the child first")


def timing_out(video_path: str, rules: RuleTable, out_dir: str, on_step: Any) -> AnalysisResult:
    """The engine raises its own `TimeoutError`: an ordinary engine error, not the worker's deadline."""
    on_step("pose", "running", None, [])
    raise TimeoutError


def warm() -> None:
    """Submitted to a fresh pool so the child has imported this module before a timed job starts."""
