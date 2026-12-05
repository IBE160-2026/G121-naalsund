"""Stories 2.4-2.10: ingest, the clip checks, the pose, events, measurements, rules and evidence steps and analyse().

FR-8, FR-10, FR-11, AD-5, AD-6, AD-17, NFR-1.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from aicoach_engine import (
    STEP_IDS,
    AnalysisResult,
    RuleTable,
    analyse,
    load_rules,
    pipeline,
    pose,
)
from aicoach_engine.adapters.video_cv import VideoReader
from aicoach_engine.config import EngineConfig, EngineConfigError
from aicoach_engine.ingest import SwingCandidate, coarse_step, swing_window
from aicoach_engine.models import DEFAULT_MANIFEST, ModelFileError
from aicoach_engine.result import EvidenceItem

from .conftest import PINNED_RULES_PATH, FakeEstimator, MakeClip


@pytest.fixture(scope="module")
def rules() -> RuleTable:
    return load_rules(PINNED_RULES_PATH)


@pytest.fixture(autouse=True)
def _clean_engine_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("POSE_BACKEND", "MODELS_DIR", "EVENT_DETECTOR"):
        monkeypatch.delenv(name, raising=False)


Steps = list[tuple[str, str, str | None]]


KEY_FRAME_FILES = ("address.jpg", "top.jpg", "impact.jpg")


LOW_FPS_HINT = {
    "code": "low_fps",
    "guide_step": "frame-rate",
    "label": "Low frame rate",
    "detail": "Film at 120 fps or more so a rating can be 'high'.",
}  # Story 4.7: every film-better hint carries its reason's copy


def _run(clip: Path, rules: RuleTable, out: Path) -> tuple[AnalysisResult, Steps]:
    steps: Steps = []
    evidence: list[list[EvidenceItem]] = []
    jpegs_at_events_done: list[bool] = []

    def on_step(step: str, state: str, detail: str | None, partial_evidence: list[EvidenceItem]) -> None:
        steps.append((step, state, detail))
        evidence.append(partial_evidence)
        if (step, state) == ("events", "done"):
            jpegs_at_events_done.append(all((out / "keyframes" / name).is_file() for name in KEY_FRAME_FILES))

    result = analyse(clip, rules, out, on_step=on_step)
    _assert_partial_evidence(result, steps, evidence)
    if ("events", "done", None) in steps:
        assert jpegs_at_events_done == [True]  # written before `events` is reported done
    # what the engine returns always survives the JSON round trip
    assert AnalysisResult.model_validate_json(result.model_dump_json()) == result
    return result, steps


def _assert_partial_evidence(result: AnalysisResult, steps: Steps, evidence: list[list[EvidenceItem]]) -> None:
    """AD-5: `[]` up to `events` running, key frames from `events` done, all from `measurements` done.

    A rejection carries `[]` on every report. The items are the final `evidence`'s own.
    """
    if result.main_finding == "cannot_analyse":
        assert evidence == [[] for _ in steps]
        return
    frames = [e for e in result.evidence if e.kind == "key_frame"]
    known: list[EvidenceItem] = []
    expected: list[list[EvidenceItem]] = []
    for step, state, _ in steps:
        if (step, state) == ("events", "done"):
            known = frames
        elif (step, state) == ("measurements", "done"):
            known = result.evidence
        expected.append(known)
    assert evidence == expected
    assert [e.id for e in evidence[-1]] == [e.id for e in result.evidence]


SWING_FRAMES = 270  # 2.25 s at 120 fps: room for the FakeEstimator's default swing (impact at 1.4 s)

CHECK_KEYS = ["view", "framing", "fps", "light", "swing"]
# rules.yaml fault order: early_extension, loss_of_posture, over_the_top, sway (reserve)
MEASUREMENT_KEYS = ["hip_toward_ball", "posture_angle_change", "hand_path_over_top", "trail_hip_sway"]
FAULT_KEYS = ["early_extension", "loss_of_posture", "over_the_top"]
CLEAN_CHECKS = [
    ("view", "pass", "Down the line view"),
    ("framing", "pass", "Whole body and hands in frame"),
    ("fps", "pass", "120 fps"),
    ("light", "pass", "Good light, sharp frames"),
    ("swing", "pass", "One swing found"),
]


def _checks(result: AnalysisResult) -> list[tuple[str, str, str]]:
    return [(c.key, c.outcome, c.display) for c in result.clip_checks]


def _check(result: AnalysisResult, key: str) -> tuple[str, str]:
    [found] = [(c.outcome, c.display) for c in result.clip_checks if c.key == key]
    return found


def _assert_empty_later_sections(result: AnalysisResult, events: bool = False) -> None:
    """`events=True`: a success (events, measurements and faults filled); else a rejection (all empty).

    On success the three decided faults are listed in rule order (sway is reserve: never listed),
    only verified faults have a chain, drill and mobility (Story 2.10), `main_finding` is set,
    `evidence` is E1...E7 (E1 address, E2 impact, E3-E6 the measurements, E7 top) and the
    three key frames are listed address, top, impact.
    """
    assert (len(result.events) == 3) is events
    if events:
        assert [m.key for m in result.measurements] == MEASUREMENT_KEYS
        assert all(m.band in ("high", "medium", "low") for m in result.measurements)
        assert [f.key for f in result.faults] == FAULT_KEYS
        for f in result.faults:
            if f.outcome == "verified":
                assert [c.role for c in f.chain] == ["cause", "mechanism", "fault"]
                assert f.drill is not None and f.mobility is not None and f.mobility.notice
            else:
                assert f.chain == [] and f.drill is None and f.mobility is None
            assert (f.band is None) is (f.outcome == "absent")
        assert result.main_finding is not None and result.main_finding != "cannot_analyse"
        assert [e.id for e in result.evidence] == [f"E{n}" for n in range(1, 8)]
        assert [e.event for e in result.evidence if e.kind == "key_frame"] == ["address", "impact", "top"]
        assert [e.measurement_key for e in result.evidence if e.kind == "measurement"] == MEASUREMENT_KEYS
        assert [k.event for k in result.key_frames] == ["address", "top", "impact"]
        assert [k.image for k in result.key_frames] == [f"keyframes/{n}" for n in KEY_FRAME_FILES]
    else:
        assert result.measurements == []
        assert result.faults == []
        assert result.observation is None
        assert result.evidence == []
        assert result.key_frames == []
    assert result.explanation is None


def _assert_clean_no_fault(result: AnalysisResult) -> None:
    """The default golfer measures about 0 everywhere: every fault absent, no observation."""
    assert result.main_finding == "no_fault"
    assert [(f.key, f.outcome, f.band) for f in result.faults] == [(k, "absent", None) for k in FAULT_KEYS]
    assert result.observation is None


def test_120_fps_vfr_clip(
    make_clip: MakeClip, rules: RuleTable, tmp_path: Path, fake_estimator: list[FakeEstimator]
) -> None:
    clip = make_clip("vfr.mp4", fps=120, frames=SWING_FRAMES, slow_head=15)
    probe = VideoReader(clip).probe()
    result, steps = _run(clip, rules, tmp_path / "out")
    # pose ran twice, each with its own estimator, on upright RGB frames, in order, then closed it:
    # a coarse pass on every 4th frame, then full rate on the swing window only
    coarse, window = fake_estimator
    assert coarse.t_ms == list(probe.timestamps_ms[:: coarse_step(120)])
    assert coarse.shapes == [(48, 64, 3)] * len(coarse.t_ms)
    assert window.t_ms[0] == 0  # the takeaway is less than 0.5 s into the clip
    assert window.t_ms == list(probe.timestamps_ms[: len(window.t_ms)])
    assert len(window.t_ms) < SWING_FRAMES
    assert window.shapes == [(48, 64, 3)] * len(window.t_ms)
    assert coarse.closed and window.closed
    assert result.schema_version == 1
    assert result.clip is not None
    assert result.clip.fps == 120
    assert (result.clip.width, result.clip.height, result.clip.rotation) == (64, 48, 0)
    assert _checks(result) == CLEAN_CHECKS  # all five, in check order
    assert result.fps_warning is None
    assert result.film_better == []
    assert result.reasons == []
    _assert_empty_later_sections(result, events=True)
    _assert_clean_no_fault(result)
    assert [e.event for e in result.events] == ["address", "top", "impact"]
    assert result.rules_hash == rules.rules_hash
    assert result.pose_backend == "mediapipe"
    assert [t.step for t in result.step_timings] == ["pose", "events", "measurements", "rules"]
    assert all(t.ms >= 0 for t in result.step_timings)
    # pose, events, measurements and rules are reported on success; explanation stays unreported
    assert steps == [
        ("pose", "running", None),
        ("pose", "done", f"Read {SWING_FRAMES} frames at 120 fps"),
        ("events", "running", None),
        ("events", "done", None),
        ("measurements", "running", None),
        ("measurements", "done", None),
        ("rules", "running", None),
        ("rules", "done", None),
    ]
    # the default golfer stands still apart from the hands, which retrace their path
    values = {m.key: m.value for m in result.measurements}
    assert values["hip_toward_ball"] == pytest.approx(0.0, abs=1e-6)
    assert values["hand_path_over_top"] == pytest.approx(0.0, abs=1e-6)
    assert values["posture_angle_change"] == pytest.approx(0.0, abs=1e-3)
    assert values["trail_hip_sway"] == pytest.approx(0.0, abs=1e-3)
    for m, key in zip(result.measurements, MEASUREMENT_KEYS, strict=True):
        assert m.label == rules.faults[_fault_of(rules, key)].measurement.label


def _fault_of(rules: RuleTable, measurement_key: str) -> str:
    [fault] = [k for k, f in rules.faults.items() if f.measurement.key == measurement_key]
    return fault


def test_hip_shift_is_measured_toward_the_ball(
    make_clip: MakeClip, rules: RuleTable, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(FakeEstimator, "hip_shift", 0.07)
    result, _ = _run(make_clip("hips.mp4", fps=120, frames=SWING_FRAMES), rules, tmp_path / "out")
    _assert_empty_later_sections(result, events=True)
    [hip] = [m for m in result.measurements if m.key == "hip_toward_ball"]
    assert hip.value == pytest.approx(0.07, abs=0.01)
    assert hip.unit == "body_height_ratio"
    assert hip.display.endswith("% of body height")
    # 120 fps (no fps cap), visibility 0.99 and clarity >= 0.71 rate high; the value sits between
    # potential (0.044) and fault (0.087), margin ~0.4, so the band is medium
    assert hip.band == "medium"
    # the whole body slides with the hips: the other measurements stay at about 0
    values = {m.key: m.value for m in result.measurements}
    assert values["posture_angle_change"] == pytest.approx(0.0, abs=0.5)
    assert values["hand_path_over_top"] == pytest.approx(0.0, abs=0.005)
    assert values["trail_hip_sway"] == pytest.approx(0.0, abs=0.5)
    # between potential and fault: early extension is possible (band = the measurement's), not reported
    early, posture, ott = result.faults
    assert (early.key, early.outcome, early.band) == ("early_extension", "possible", hip.band)
    assert early.chain == [] and early.drill is None and early.mobility is None
    assert posture.outcome == ott.outcome == "absent"
    assert result.main_finding == "no_fault"


def test_hip_shift_past_the_fault_is_a_verified_early_extension(
    make_clip: MakeClip, rules: RuleTable, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(FakeEstimator, "hip_shift", 0.12)
    result, _ = _run(make_clip("hips12.mp4", fps=120, frames=SWING_FRAMES), rules, tmp_path / "out")
    _assert_empty_later_sections(result, events=True)
    [hip] = [m for m in result.measurements if m.key == "hip_toward_ball"]
    assert hip.value > rules.faults["early_extension"].thresholds.fault
    early = result.faults[0]
    assert (early.key, early.outcome, early.band) == ("early_extension", "verified", hip.band)
    assert result.main_finding == "early_extension"


def _jpeg_size(path: Path) -> tuple[int, int]:
    import cv2  # tests may read the JPEG; only the engine's video adapter imports cv2
    import numpy as np

    image = cv2.imdecode(np.frombuffer(path.read_bytes(), dtype=np.uint8), cv2.IMREAD_COLOR)
    assert image is not None, path
    return int(image.shape[1]), int(image.shape[0])


def test_sm4_early_extension_full_result(
    make_clip: MakeClip, rules: RuleTable, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """SM-4: a clear early extension gets a band, a three-link chain with E1, E2, E3, drill and mobility."""
    monkeypatch.setattr(FakeEstimator, "hip_shift", 0.12)
    out = tmp_path / "out"
    result, _ = _run(make_clip("sm4.mp4", fps=120, frames=SWING_FRAMES), rules, out)
    _assert_empty_later_sections(result, events=True)
    rule = rules.faults["early_extension"]
    [hip] = [m for m in result.measurements if m.key == "hip_toward_ball"]
    early, posture, ott = result.faults
    assert (early.outcome, early.band) == ("verified", hip.band)
    assert [(c.role, c.label, c.likely, c.evidence_ids) for c in early.chain] == [
        ("cause", rule.cause, True, ["E1", "E2", "E3"]),
        ("mechanism", rule.mechanism, False, ["E1", "E2", "E3"]),
        ("fault", rule.label, False, ["E1", "E2", "E3"]),
    ]
    assert early.drill is not None and early.mobility is not None
    assert (early.drill.name, early.drill.dose, early.drill.instructions, early.drill.notice) == (
        rule.drill.name, rule.drill.dose, rule.drill.instructions, None,
    )  # fmt: skip
    assert (early.mobility.name, early.mobility.dose, early.mobility.instructions, early.mobility.notice) == (
        rule.mobility.name, rule.mobility.dose, rule.mobility.instructions, rules.coach.medical_notice,
    )  # fmt: skip
    for other in (posture, ott):
        assert other.chain == [] and other.drill is None and other.mobility is None
    # evidence: E3 is the hip measurement with its display; the key-frame items match the events
    by_id = {e.id: e for e in result.evidence}
    assert (by_id["E3"].kind, by_id["E3"].measurement_key, by_id["E3"].label, by_id["E3"].display) == (
        "measurement", "hip_toward_ball", hip.label, hip.display,
    )  # fmt: skip
    events = {e.event: e for e in result.events}
    for eid, event, label in (("E1", "address", "Address frame"), ("E2", "impact", "Impact frame"),
                              ("E7", "top", "Top frame")):  # fmt: skip
        item = by_id[eid]
        assert (item.kind, item.event, item.label) == ("key_frame", event, label)
        assert (item.frame_index, item.t_ms) == (events[event].frame_index, events[event].t_ms)
    # key frames: plain JPEGs of the full 64x48 frame (never upscaled), with the overlay
    for kf in result.key_frames:
        assert _jpeg_size(out / kf.image) == (kf.width, kf.height) == (64, 48)
    impact = result.key_frames[2]
    [arrow] = [o for o in impact.overlay if o.kind == "arrow"]
    assert (arrow.role, arrow.style, arrow.label) == ("dimension", "solid", hip.display)
    assert arrow.end.x > arrow.start.x  # the hips moved toward the ball (+x)
    roles = {o.role for o in impact.overlay}
    assert {"pose", "hip", "address_line", "ghost", "dimension"} <= roles
    top_roles = {o.role for o in result.key_frames[1].overlay}
    assert {"backswing_path", "downswing_path"} <= top_roles


def test_key_frames_of_a_portrait_clip_keep_its_aspect(
    make_clip: MakeClip, rules: RuleTable, tmp_path: Path
) -> None:
    out = tmp_path / "out"
    clip = make_clip("portrait-swing.mp4", fps=120, frames=SWING_FRAMES, size=(96, 64), rotation=-90)
    result, _ = _run(clip, rules, out)
    _assert_empty_later_sections(result, events=True)
    assert result.clip is not None and (result.clip.width, result.clip.height) == (64, 96)
    for kf in result.key_frames:
        assert _jpeg_size(out / kf.image) == (kf.width, kf.height) == (64, 96)
        for item in kf.overlay:
            points = (
                [item.at] if item.kind == "point" else item.points if item.kind == "polyline" else [item.start, item.end]
            )
            assert all(0 <= p.x <= 1 and 0 <= p.y <= 1 for p in points)
        assert not any(o.kind == "arrow" for o in kf.overlay) or kf.event == "impact"
    # normalised by the upright clip size (64 x 96): the FakeEstimator's pixel / that size
    address = result.key_frames[0]
    points = {o.joint: o.at for o in address.overlay if o.kind == "point" and o.role == "pose"}
    assert {"l_heel", "r_heel", "l_foot_index", "r_foot_index", "l_ankle", "r_ankle"} <= points.keys()
    width, height = result.clip.width, result.clip.height  # upright, not the coded 96 x 64
    for joint, (x, y) in (("nose", (0.5, 0.1)), ("r_foot_index", (0.58, 0.93))):  # golfer_joints, still at address
        px, py = x * width, y * height  # the track pixel (`to_px` scales by the upright size)
        assert points[joint].x == pytest.approx(px / width, abs=1e-6)
        assert points[joint].y == pytest.approx(py / height, abs=1e-6)

def test_same_clip_twice_gives_the_same_evidence(make_clip: MakeClip, rules: RuleTable, tmp_path: Path) -> None:
    clip = make_clip("twice.mp4", fps=120, frames=SWING_FRAMES)
    first, _ = _run(clip, rules, tmp_path / "a")
    second, _ = _run(clip, rules, tmp_path / "b")
    assert first.evidence == second.evidence
    assert first.key_frames == second.key_frames
    assert [f.chain for f in first.faults] == [f.chain for f in second.faults]


def test_result_snapshots_its_texts(
    make_clip: MakeClip, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AR-11: editing the rule table after a run changes nothing in the stored result."""
    monkeypatch.setattr(FakeEstimator, "hip_shift", 0.12)
    copy = tmp_path / "rules.yaml"
    copy.write_bytes(PINNED_RULES_PATH.read_bytes())
    table = load_rules(copy)
    clip = make_clip("snap.mp4", fps=120, frames=SWING_FRAMES)
    result, _ = _run(clip, table, tmp_path / "out")
    stored = result.model_dump_json()
    early = result.faults[0]
    assert early.outcome == "verified"
    # edit the copy (labels, cause, drill) and load it again; also mutate the loaded table in place
    text = copy.read_text(encoding="utf-8")
    for old, new in (("label: Early extension", "label: Edited extension"),
                     ("cause: Restricted hip rotation", "cause: Edited cause"),
                     ("name: Wall drill", "name: Edited drill"),
                     ("label: Hip movement toward the ball", "label: Edited hip label")):  # fmt: skip
        assert old in text
        text = text.replace(old, new)
    copy.write_text(text, encoding="utf-8")
    edited = load_rules(copy)
    table.faults["early_extension"].drill.instructions.append("Mutated after the run.")  # frozen model, mutable list
    assert result.model_dump_json() == stored
    assert early.drill is not None and early.drill.name == "Wall drill"
    assert "Mutated after the run." not in early.drill.instructions
    # a new run with the edited table uses the new texts; the stored one is unchanged
    again, _ = _run(clip, edited, tmp_path / "again")
    assert again.faults[0].label == "Edited extension"
    assert again.faults[0].chain[0].label == "Edited cause"
    assert again.faults[0].drill is not None and again.faults[0].drill.name == "Edited drill"
    assert AnalysisResult.model_validate_json(stored) == result


def test_measurement_error_propagates(
    make_clip: MakeClip, rules: RuleTable, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from aicoach_engine.measures import MeasurementError

    def boom(*_: object, **__: object) -> None:
        raise MeasurementError("r_knee unusable at impact")

    monkeypatch.setattr(pipeline, "measure_detailed", boom)
    with pytest.raises(MeasurementError, match="r_knee"):
        analyse(make_clip("me.mp4", fps=120, frames=SWING_FRAMES), rules, tmp_path / "out")


def test_rules_step_wires_components_observation_and_film_better(
    make_clip: MakeClip, rules: RuleTable, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from aicoach_engine.confidence import BandComponents
    from aicoach_engine.result import MeasurementItem, MeasurementThresholds, ThresholdValue

    t = ThresholdValue(value=0.0, display="0")
    values = {"hip_toward_ball": (0.2, "low"), "posture_angle_change": (0.0, "high"),
              "hand_path_over_top": (0.0, "medium"), "trail_hip_sway": (-4.5, "low")}  # fmt: skip
    high = BandComponents("high", "high", "high")
    low_parts = BandComponents(visibility="low", margin="high", clarity="low")

    def crafted(*_: object, **__: object) -> list[tuple[MeasurementItem, BandComponents]]:
        return [
            (
                MeasurementItem(key=k, label=k, value=v, unit="deg", display=str(v), band=b,  # type: ignore[arg-type]
                                thresholds=MeasurementThresholds(potential=t, fault=t)),
                low_parts if k == "hip_toward_ball" else high,
            )
            for k, (v, b) in values.items()
        ]  # fmt: skip

    monkeypatch.setattr(pipeline, "measure_detailed", crafted)
    result, steps = _run(make_clip("wired.mp4", fps=120, frames=SWING_FRAMES), rules, tmp_path / "out")
    assert result.main_finding == "early_extension"
    assert (result.faults[0].outcome, result.faults[0].band) == ("verified", "low")
    assert result.observation is not None and result.observation.measurement_key == "trail_hip_sway"
    assert [h.code for h in result.film_better] == ["low_visibility", "unclear_events"]  # 120 fps: no low_fps
    for hint in result.film_better:  # Story 4.7: each hint carries its reason's copy
        assert (hint.label, hint.detail) == (rules.reasons[hint.code].label, rules.reasons[hint.code].detail)
    for fault in result.faults:  # Story 4.7: lead line and feel cue snapshotted from the rule table
        assert (fault.lead, fault.feel_cue) == (rules.faults[fault.key].lead, rules.faults[fault.key].feel_cue)
    assert steps[-2:] == [("rules", "running", None), ("rules", "done", None)]


def test_60_fps_clip_gets_the_warning(make_clip: MakeClip, rules: RuleTable, tmp_path: Path) -> None:
    result, steps = _run(make_clip("c60.mp4", fps=60, frames=20), rules, tmp_path / "out")
    assert result.clip is not None and result.clip.fps == 60
    assert _checks(result) == [
        ("view", "pass", "Down the line view"),
        ("framing", "pass", "Whole body and hands in frame"),
        ("fps", "warn", "60 fps"),
        ("light", "pass", "Good light, sharp frames"),
        ("swing", "fail", "No swing found"),
    ]
    assert result.fps_warning == "Filmed at 60 fps — nothing can be rated 'high'."
    assert result.fps_warning == rules.coach.fps_warning.format(fps="60")
    assert [f.model_dump() for f in result.film_better] == [LOW_FPS_HINT]
    # 20 frames hold no swing: the fps warning stays, and the clip is rejected in pose
    assert [r.code for r in result.reasons] == ["no_swing"]
    assert result.main_finding == "cannot_analyse"
    _assert_empty_later_sections(result)
    assert steps[:2] == [("pose", "running", None), ("pose", "stopped", "No swing found")]


def test_60_fps_clip_with_a_swing_passes_with_the_warning(
    make_clip: MakeClip, rules: RuleTable, tmp_path: Path, fake_estimator: list[FakeEstimator]
) -> None:
    result, _ = _run(make_clip("s60.mp4", fps=60, frames=135), rules, tmp_path / "out")
    assert result.fps_warning is not None
    assert result.reasons == [] and result.main_finding == "no_fault"
    # ingest's low_fps hint survives the rules step on a successful 30-119 fps clip
    assert [h.model_dump() for h in result.film_better] == [LOW_FPS_HINT]
    assert [e.event for e in result.events] == ["address", "top", "impact"]
    _assert_empty_later_sections(result, events=True)
    assert all(m.band != "high" for m in result.measurements)  # under 120 fps nothing is high
    coarse, _window = fake_estimator
    assert len(coarse.t_ms) == len(range(0, 135, coarse_step(60)))


@pytest.mark.parametrize(("fps", "outcome"), [(29, "fail"), (30, "warn"), (119, "warn"), (120, "pass")])
def test_fps_thresholds(make_clip: MakeClip, rules: RuleTable, tmp_path: Path, fps: int, outcome: str) -> None:
    result, _ = _run(make_clip(f"c{fps}.mp4", fps=fps, frames=6), rules, tmp_path / "out")
    assert result.clip is not None and result.clip.fps == fps
    assert _check(result, "fps") == (outcome, f"{fps} fps")
    assert [c.key for c in result.clip_checks] == CHECK_KEYS
    # 6 frames hold no swing: every clip also carries no_swing (fps no longer short-circuits)
    assert [r.code for r in result.reasons] == (["fps_below_30"] if outcome == "fail" else []) + ["no_swing"]


def test_24_fps_clip_with_a_swing_is_rejected_for_fps_only(
    make_clip: MakeClip, rules: RuleTable, tmp_path: Path, fake_estimator: list[FakeEstimator]
) -> None:
    result, steps = _run(make_clip("c24.mp4", fps=24, frames=60), rules, tmp_path / "out")
    # the other checks still ran on the coarse pass (step 1 at 24 fps); no full-rate window pass
    [coarse] = fake_estimator
    assert len(coarse.t_ms) == 60
    assert result.main_finding == "cannot_analyse"
    assert [r.model_dump() for r in result.reasons] == [
        {
            "code": "fps_below_30",
            "guide_step": "frame-rate",
            "label": "Filmed at 24 fps",
            "detail": rules.reasons["fps_below_30"].detail,
        }
    ]
    assert _checks(result) == [*CLEAN_CHECKS[:2], ("fps", "fail", "24 fps"), *CLEAN_CHECKS[3:]]
    assert result.clip is not None and result.clip.fps == 24
    assert result.fps_warning is None
    assert result.film_better == []
    _assert_empty_later_sections(result)
    assert steps == [
        ("pose", "running", None),
        ("pose", "stopped", "Filmed at 24 fps"),
        *[(s, "skipped", None) for s in STEP_IDS[1:]],
    ]


def _assert_undecodable(result: AnalysisResult, rules: RuleTable, steps: Steps) -> None:
    reason = rules.reasons["undecodable"]
    assert [r.model_dump() for r in result.reasons] == [
        {"code": "undecodable", "guide_step": reason.guide_step, "label": reason.label, "detail": reason.detail}
    ]
    assert result.main_finding == "cannot_analyse"
    assert result.clip is None
    assert result.clip_checks == []
    assert result.fps_warning is None
    assert result.film_better == []
    _assert_empty_later_sections(result)
    assert steps[1] == ("pose", "stopped", reason.label)
    assert [s for s, st, _ in steps[2:] if st == "skipped"] == list(STEP_IDS[1:])
    assert len(steps) == 2 + len(STEP_IDS) - 1


def test_random_bytes_are_rejected_as_undecodable(
    rules: RuleTable, tmp_path: Path, fake_estimator: list[FakeEstimator]
) -> None:
    junk = tmp_path / "junk.mov"
    junk.write_bytes(os.urandom(8192))
    result, steps = _run(junk, rules, tmp_path / "out")
    _assert_undecodable(result, rules, steps)
    assert fake_estimator == []


def test_one_frame_clip_is_rejected_as_undecodable(make_clip: MakeClip, rules: RuleTable, tmp_path: Path) -> None:
    result, steps = _run(make_clip("one.mp4", fps=120, frames=1), rules, tmp_path / "out")
    _assert_undecodable(result, rules, steps)


def test_portrait_clip_is_recorded_upright(make_clip: MakeClip, rules: RuleTable, tmp_path: Path) -> None:
    clip = make_clip("portrait.mp4", fps=120, frames=6, rotation=-90, marker=True)  # like iPhone: rotation 90 cw
    result, _ = _run(clip, rules, tmp_path / "out")
    assert result.clip is not None
    assert (result.clip.width, result.clip.height, result.clip.rotation) == (48, 64, 90)


def test_on_step_is_optional(make_clip: MakeClip, rules: RuleTable, tmp_path: Path) -> None:
    ok = analyse(make_clip("a.mp4", fps=120, frames=SWING_FRAMES), rules, tmp_path / "a")
    bad = analyse(make_clip("b.mp4", fps=24, frames=6), rules, tmp_path / "b")
    assert ok.main_finding == "no_fault"
    assert bad.main_finding == "cannot_analyse"


def test_engine_never_reports_explanation_running_or_done(
    make_clip: MakeClip, rules: RuleTable, tmp_path: Path
) -> None:
    for i, (fps, frames) in enumerate(((120, SWING_FRAMES), (120, 6), (60, 6), (24, 6))):
        _, steps = _run(make_clip(f"e{i}.mp4", fps=fps, frames=frames), rules, tmp_path / f"o{i}")
        assert all(st not in ("running", "done") for s, st, _ in steps if s == "explanation")


def _snapshot(root: Path) -> set[str]:
    return {str(p.relative_to(root)) for p in root.rglob("*")}


def test_writes_only_into_out_dir(
    make_clip: MakeClip, rules: RuleTable, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clip = make_clip("w.mp4", fps=120, frames=6)
    clip_dir_before = _snapshot(clip.parent)
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    before = _snapshot(tmp_path)
    out = tmp_path / "nested" / "out"
    analyse(clip, rules, out)
    assert out.is_dir()  # created if needed
    new = _snapshot(tmp_path) - before
    assert all(p == "nested" or p.startswith(str(Path("nested") / "out")) for p in new), new
    assert _snapshot(cwd) == set()
    assert _snapshot(clip.parent) == clip_dir_before


def test_missing_clip_raises(rules: RuleTable, tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        analyse(tmp_path / "missing.mp4", rules, tmp_path / "out")


def test_pose_backend_comes_from_the_engine_config(
    make_clip: MakeClip,
    rules: RuleTable,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fake_estimator: list[FakeEstimator],
) -> None:
    monkeypatch.setenv("POSE_BACKEND", "rtmpose")
    monkeypatch.setenv("MODELS_DIR", str(tmp_path / "models"))
    result = analyse(make_clip("p.mp4", fps=120, frames=6), rules, tmp_path / "out")
    assert result.pose_backend == "rtmpose"
    [estimator] = fake_estimator
    assert estimator.config == EngineConfig("rtmpose", tmp_path / "models", "wrist")


def test_pose_runs_on_frames_scaled_to_the_long_side(
    make_clip: MakeClip,
    rules: RuleTable,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fake_estimator: list[FakeEstimator],
) -> None:
    monkeypatch.setattr(pipeline, "POSE_LONG_SIDE", 32)
    result = analyse(make_clip("s.mp4", fps=120, frames=SWING_FRAMES), rules, tmp_path / "out")
    coarse, window = fake_estimator
    assert coarse.shapes and window.shapes
    assert coarse.shapes == [(24, 32, 3)] * len(coarse.shapes)
    assert window.shapes == [(24, 32, 3)] * len(window.shapes)
    assert result.clip is not None and (result.clip.width, result.clip.height) == (64, 48)  # full size recorded


def test_unknown_backend_fails_before_the_clip_is_read(
    rules: RuleTable, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_estimator: list[FakeEstimator]
) -> None:
    monkeypatch.setenv("POSE_BACKEND", "openpose")
    # the clip does not even exist: the config error comes first
    with pytest.raises(EngineConfigError, match="mediapipe, rtmpose"):
        analyse(tmp_path / "missing.mp4", rules, tmp_path / "out")
    assert fake_estimator == []


def test_missing_model_file_raises_with_the_real_factory(
    make_clip: MakeClip, rules: RuleTable, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(pipeline, "create_estimator", pose.create_estimator)
    empty = tmp_path / "models"
    empty.mkdir()
    monkeypatch.setenv("MODELS_DIR", str(empty))
    with pytest.raises(ModelFileError) as info:
        analyse(make_clip("m.mp4", fps=120, frames=6), rules, tmp_path / "out")
    assert "pose_landmarker_full.task" in str(info.value)
    assert str(DEFAULT_MANIFEST) in str(info.value)


def test_undecodable_loads_no_model_with_the_real_factory(
    rules: RuleTable, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # only undecodable short-circuits before pose: with no model files it still gives a result
    monkeypatch.setattr(pipeline, "create_estimator", pose.create_estimator)
    monkeypatch.setenv("MODELS_DIR", str(tmp_path / "no-models"))
    junk = tmp_path / "junk.mp4"
    junk.write_bytes(os.urandom(4096))
    result = analyse(junk, rules, tmp_path / "out")
    assert result.main_finding == "cannot_analyse"
    assert [r.code for r in result.reasons] == ["undecodable"]


def test_fps_below_30_loads_the_model_with_the_real_factory(
    make_clip: MakeClip, rules: RuleTable, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # fps < 30 no longer short-circuits: the coarse pass needs the model (Story 2.7)
    monkeypatch.setattr(pipeline, "create_estimator", pose.create_estimator)
    monkeypatch.setenv("MODELS_DIR", str(tmp_path / "no-models"))
    with pytest.raises(ModelFileError):
        analyse(make_clip("r.mp4", fps=24, frames=6), rules, tmp_path / "out")


def test_estimator_is_closed_when_pose_fails(
    make_clip: MakeClip,
    rules: RuleTable,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fake_estimator: list[FakeEstimator],
) -> None:
    def boom(*_: object, **__: object) -> None:
        raise RuntimeError("pose failed")

    monkeypatch.setattr(pipeline, "run_pose", boom)
    with pytest.raises(RuntimeError, match="pose failed"):
        analyse(make_clip("f.mp4", fps=120, frames=6), rules, tmp_path / "out")
    assert [e.closed for e in fake_estimator] == [True]


def test_engine_config() -> None:
    assert EngineConfig.from_env({}) == EngineConfig("mediapipe", Path("/app/models"), "wrist")
    cfg = EngineConfig.from_env({"POSE_BACKEND": "rtmpose", "MODELS_DIR": "/m", "EVENT_DETECTOR": "wrist"})
    assert (cfg.pose_backend, cfg.models_dir, cfg.event_detector) == ("rtmpose", Path("/m"), "wrist")
    with pytest.raises(EngineConfigError, match="POSE_BACKEND"):
        EngineConfig.from_env({"POSE_BACKEND": "yolo"})
    with pytest.raises(EngineConfigError, match="EVENT_DETECTOR"):
        EngineConfig.from_env({"EVENT_DETECTOR": "swingnet"})


# --------------------------------------------------------------------------- Story 2.6: swing window and events


def _capture_swings(monkeypatch: pytest.MonkeyPatch) -> list[list[SwingCandidate]]:
    found: list[list[SwingCandidate]] = []
    real = pipeline.find_swings

    def spy(track: pose.PixelTrack) -> list[SwingCandidate]:
        swings = real(track)
        found.append(swings)
        return swings

    monkeypatch.setattr(pipeline, "find_swings", spy)
    return found


def test_full_rate_pose_runs_only_on_the_swing_window(
    make_clip: MakeClip,
    rules: RuleTable,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fake_estimator: list[FakeEstimator],
) -> None:
    monkeypatch.setattr(FakeEstimator, "swing_starts_ms", (4000.0,))
    found = _capture_swings(monkeypatch)
    clip = make_clip("ten.mp4", fps=120, frames=1200)  # 10 s
    probe = VideoReader(clip).probe()
    result, _ = _run(clip, rules, tmp_path / "out")
    assert result.main_finding == "no_fault"
    [[swing]] = found
    start, stop = swing_window(swing, 120, 1200)
    coarse, window = fake_estimator
    step = coarse_step(120)
    assert step == 4
    assert coarse.t_ms == list(probe.timestamps_ms[::step])  # every 4th frame, nothing else
    assert window.t_ms == list(probe.timestamps_ms[start:stop])  # exactly the window, nothing else
    assert 0 < start and stop < 1200
    assert stop - start < 300  # about 2.1 s of a 10 s clip
    assert all(start <= e.frame_index < stop for e in result.events)


def test_swing_late_in_a_240_fps_clip_has_absolute_event_frames(
    make_clip: MakeClip, rules: RuleTable, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(FakeEstimator, "swing_starts_ms", (6000.0,))
    result, _ = _run(make_clip("late.mp4", fps=240, frames=2040), rules, tmp_path / "out")
    assert result.main_finding == "no_fault"
    address, top, impact = result.events
    assert 6000 * 0.24 - 30 <= address.frame_index < top.frame_index < impact.frame_index
    assert top.frame_index == pytest.approx(6800 * 0.24, abs=10)  # takeaway 6.0 s, top 0.8 s later
    assert impact.frame_index == pytest.approx(7100 * 0.24, abs=10)
    for e in result.events:
        assert e.t_ms == pytest.approx(e.frame_index * 1000 / 240, abs=0.01)
        assert 0.0 <= e.clarity <= 1.0


def _assert_rejected_in_pose(result: AnalysisResult, steps: Steps, code: str, rules: RuleTable) -> None:
    reason = rules.reasons[code]
    assert [r.model_dump() for r in result.reasons] == [
        {"code": code, "guide_step": "one-swing-light", "label": reason.label, "detail": reason.detail}
    ]
    assert result.main_finding == "cannot_analyse"
    _assert_empty_later_sections(result)
    assert len(STEP_IDS[1:]) == 4
    assert steps == [
        ("pose", "running", None),
        ("pose", "stopped", reason.label),
        *[(s, "skipped", None) for s in STEP_IDS[1:]],
    ]
    assert [t.step for t in result.step_timings] == ["pose"]


def test_no_swing_is_rejected_in_pose(
    make_clip: MakeClip,
    rules: RuleTable,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fake_estimator: list[FakeEstimator],
) -> None:
    monkeypatch.setattr(FakeEstimator, "swing_starts_ms", ())
    result, steps = _run(make_clip("still.mp4", fps=120, frames=SWING_FRAMES), rules, tmp_path / "out")
    _assert_rejected_in_pose(result, steps, "no_swing", rules)
    assert len(fake_estimator) == 1  # the full-rate pass never ran
    assert _checks(result) == [*CLEAN_CHECKS[:4], ("swing", "fail", "No swing found")]


def test_two_swings_are_rejected_in_pose(
    make_clip: MakeClip,
    rules: RuleTable,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fake_estimator: list[FakeEstimator],
) -> None:
    monkeypatch.setattr(FakeEstimator, "swing_starts_ms", (300.0, 3300.0))
    result, steps = _run(make_clip("two.mp4", fps=120, frames=660), rules, tmp_path / "out")
    _assert_rejected_in_pose(result, steps, "multiple_swings", rules)
    assert len(fake_estimator) == 1
    assert _checks(result) == [*CLEAN_CHECKS[:4], ("swing", "fail", "More than one swing")]


def test_unorderable_events_stop_the_events_step(
    make_clip: MakeClip, rules: RuleTable, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Unorderable:
        def detect(self, track: object) -> None:
            return None

    monkeypatch.setattr(pipeline, "create_event_detector", lambda config: Unorderable())
    result, steps = _run(make_clip("u.mp4", fps=120, frames=SWING_FRAMES), rules, tmp_path / "out")
    label = rules.reasons["no_swing"].label
    assert [r.code for r in result.reasons] == ["no_swing"]
    # the coarse checks passed; the events step's no_swing turns the swing check into a fail
    assert _checks(result) == [*CLEAN_CHECKS[:4], ("swing", "fail", "No swing found")]
    assert result.main_finding == "cannot_analyse"
    _assert_empty_later_sections(result)
    assert steps == [
        ("pose", "running", None),
        ("pose", "done", f"Read {SWING_FRAMES} frames at 120 fps"),
        ("events", "running", None),
        ("events", "stopped", label),
        *[(s, "skipped", None) for s in STEP_IDS[2:]],
    ]
    assert [t.step for t in result.step_timings] == ["pose", "events"]


def test_unknown_event_detector_fails_before_the_clip_is_read(
    rules: RuleTable, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_estimator: list[FakeEstimator]
) -> None:
    monkeypatch.setenv("EVENT_DETECTOR", "swingnet")
    with pytest.raises(EngineConfigError, match="EVENT_DETECTOR"):
        analyse(tmp_path / "missing.mp4", rules, tmp_path / "out")
    assert fake_estimator == []


# --------------------------------------------------------------------------- Story 2.7: clip checks


def _assert_pose_rejection(result: AnalysisResult, steps: Steps, codes: list[str], rules: RuleTable) -> None:
    """Rejected in pose with exactly `codes`, each with its rules.yaml guide step and copy."""
    assert [r.code for r in result.reasons] == codes
    for r in result.reasons:
        reason = rules.reasons[r.code]
        assert (r.guide_step, r.detail) == (reason.guide_step, reason.detail)
    assert result.main_finding == "cannot_analyse"
    _assert_empty_later_sections(result)
    assert steps == [
        ("pose", "running", None),
        ("pose", "stopped", result.reasons[0].label),
        *[(s, "skipped", None) for s in STEP_IDS[1:]],
    ]
    assert [c.key for c in result.clip_checks] == CHECK_KEYS


def test_24_fps_face_on_feet_cut_clip_gets_every_reason_in_check_order(
    make_clip: MakeClip,
    rules: RuleTable,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fake_estimator: list[FakeEstimator],
) -> None:
    monkeypatch.setattr(FakeEstimator, "face_on", True)
    monkeypatch.setattr(FakeEstimator, "feet_cut", True)
    result, steps = _run(make_clip("fo24.mp4", fps=24, frames=60), rules, tmp_path / "out")
    _assert_pose_rejection(result, steps, ["not_dtl", "body_out_of_frame", "fps_below_30"], rules)
    assert [r.guide_step for r in result.reasons] == ["view", "framing", "frame-rate"]
    assert result.reasons[2].label == "Filmed at 24 fps"
    # no body scale without the ankles: the swing count is not checked, so no no_swing
    assert _checks(result) == [
        ("view", "fail", "Face-on view"),
        ("framing", "fail", "Body out of frame"),
        ("fps", "fail", "24 fps"),
        ("light", "pass", "Good light, sharp frames"),
        ("swing", "warn", "Swing not checked"),
    ]
    assert len(fake_estimator) == 1  # coarse pass only


@pytest.mark.parametrize("source", ["dark", "flat"])
def test_dark_or_flat_clip_is_too_dark_or_blurred(
    make_clip: MakeClip,
    rules: RuleTable,
    tmp_path: Path,
    source: str,
    fake_estimator: list[FakeEstimator],
) -> None:
    result, steps = _run(make_clip(f"{source}.mp4", frames=SWING_FRAMES, source=source), rules, tmp_path / "out")
    _assert_pose_rejection(result, steps, ["too_dark_or_blurred"], rules)
    assert result.reasons[0].guide_step == "one-swing-light"
    assert _checks(result) == [*CLEAN_CHECKS[:3], ("light", "fail", "Too dark or blurred"), CLEAN_CHECKS[4]]
    assert len(fake_estimator) == 1  # no window pass on a rejected clip


def test_hands_out_of_frame_is_club_out_of_frame(
    make_clip: MakeClip, rules: RuleTable, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(FakeEstimator, "hands_out", True)
    result, steps = _run(make_clip("hands.mp4", frames=SWING_FRAMES), rules, tmp_path / "out")
    _assert_pose_rejection(result, steps, ["club_out_of_frame"], rules)
    assert result.reasons[0].guide_step == "framing"
    assert _check(result, "framing") == ("fail", "Hands out of frame")
    assert _check(result, "swing") == ("pass", "One swing found")


def test_face_on_clip_is_not_dtl(
    make_clip: MakeClip, rules: RuleTable, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(FakeEstimator, "face_on", True)
    result, steps = _run(make_clip("face.mp4", frames=SWING_FRAMES), rules, tmp_path / "out")
    _assert_pose_rejection(result, steps, ["not_dtl"], rules)
    assert _checks(result) == [("view", "fail", "Face-on view"), *CLEAN_CHECKS[1:]]


def test_no_person_is_body_out_of_frame_only(
    make_clip: MakeClip, rules: RuleTable, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(FakeEstimator, "nobody", True)
    result, steps = _run(make_clip("empty.mp4", frames=SWING_FRAMES), rules, tmp_path / "out")
    _assert_pose_rejection(result, steps, ["body_out_of_frame"], rules)
    assert _checks(result) == [
        ("view", "warn", "View not checked"),
        ("framing", "fail", "Body out of frame"),
        CLEAN_CHECKS[2],
        CLEAN_CHECKS[3],
        ("swing", "warn", "Swing not checked"),
    ]
