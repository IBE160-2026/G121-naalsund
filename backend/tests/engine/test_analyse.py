"""Stories 2.4/2.5: ingest, the pose step and analyse() (FR-8 decodability and fps, AD-6 steps)."""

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
from aicoach_engine.config import EngineConfig, EngineConfigError
from aicoach_engine.models import DEFAULT_MANIFEST, ModelFileError

from .conftest import RULES_PATH, FakeEstimator, MakeClip


@pytest.fixture(scope="module")
def rules() -> RuleTable:
    return load_rules(RULES_PATH)


@pytest.fixture(autouse=True)
def _clean_engine_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("POSE_BACKEND", "MODELS_DIR", "EVENT_DETECTOR"):
        monkeypatch.delenv(name, raising=False)


Steps = list[tuple[str, str, str | None]]


def _run(clip: Path, rules: RuleTable, out: Path) -> tuple[AnalysisResult, Steps]:
    steps: Steps = []
    evidence: list[object] = []

    def on_step(step: str, state: str, detail: str | None, partial_evidence: list[object]) -> None:
        steps.append((step, state, detail))
        evidence.append(partial_evidence)

    result = analyse(clip, rules, out, on_step=on_step)
    # Story 2.4 has no evidence yet: every report carries an empty partial_evidence list
    assert evidence == [[] for _ in steps]
    # what the engine returns always survives the JSON round trip
    assert AnalysisResult.model_validate_json(result.model_dump_json()) == result
    return result, steps


def _assert_empty_later_sections(result: AnalysisResult) -> None:
    assert result.events == []
    assert result.measurements == []
    assert result.faults == []
    assert result.evidence == []
    assert result.key_frames == []
    assert result.observation is None
    assert result.explanation is None


def test_120_fps_vfr_clip(
    make_clip: MakeClip, rules: RuleTable, tmp_path: Path, fake_estimator: list[FakeEstimator]
) -> None:
    clip = make_clip("vfr.mp4", fps=120, frames=60, slow_head=15)
    result, steps = _run(clip, rules, tmp_path / "out")
    # the pose step ran the estimator once per frame, in order, on upright RGB frames, then closed it
    [estimator] = fake_estimator
    assert estimator.shapes == [(48, 64, 3)] * 60
    assert estimator.t_ms == sorted(estimator.t_ms) and estimator.t_ms[0] == 0
    assert estimator.closed
    assert result.schema_version == 1
    assert result.clip is not None
    assert result.clip.fps == 120
    assert (result.clip.width, result.clip.height, result.clip.rotation) == (64, 48, 0)
    assert [c.model_dump() for c in result.clip_checks] == [{"key": "fps", "outcome": "pass", "display": "120 fps"}]
    assert result.fps_warning is None
    assert result.main_finding is None
    assert result.film_better == []
    assert result.reasons == []
    _assert_empty_later_sections(result)
    assert result.rules_hash == rules.rules_hash
    assert result.pose_backend == "mediapipe"
    assert [t.step for t in result.step_timings] == ["pose"]
    assert result.step_timings[0].ms >= 0
    # only the pose step is reported on success; the rest stay pending until their stories
    assert steps == [("pose", "running", None), ("pose", "done", "Read 60 frames at 120 fps")]


def test_60_fps_clip_gets_the_warning(make_clip: MakeClip, rules: RuleTable, tmp_path: Path) -> None:
    result, steps = _run(make_clip("c60.mp4", fps=60, frames=20), rules, tmp_path / "out")
    assert result.clip is not None and result.clip.fps == 60
    assert [(c.key, c.outcome, c.display) for c in result.clip_checks] == [("fps", "warn", "60 fps")]
    assert result.fps_warning == "Filmed at 60 fps — nothing can be rated 'high'."
    assert result.fps_warning == rules.coach.fps_warning.format(fps="60")
    assert [f.model_dump() for f in result.film_better] == [{"code": "low_fps", "guide_step": "frame-rate"}]
    assert result.reasons == []
    assert result.main_finding is None
    _assert_empty_later_sections(result)
    assert steps[-1] == ("pose", "done", "Read 20 frames at 60 fps")


@pytest.mark.parametrize(("fps", "outcome"), [(29, "fail"), (30, "warn"), (119, "warn"), (120, "pass")])
def test_fps_thresholds(make_clip: MakeClip, rules: RuleTable, tmp_path: Path, fps: int, outcome: str) -> None:
    result, _ = _run(make_clip(f"c{fps}.mp4", fps=fps, frames=6), rules, tmp_path / "out")
    assert result.clip is not None and result.clip.fps == fps
    assert result.clip_checks[0].outcome == outcome
    assert (result.main_finding == "cannot_analyse") is (outcome == "fail")


def test_24_fps_clip_is_rejected(
    make_clip: MakeClip, rules: RuleTable, tmp_path: Path, fake_estimator: list[FakeEstimator]
) -> None:
    result, steps = _run(make_clip("c24.mp4", fps=24, frames=12), rules, tmp_path / "out")
    assert fake_estimator == []  # a rejected clip never loads a model
    assert result.main_finding == "cannot_analyse"
    assert [r.model_dump() for r in result.reasons] == [
        {
            "code": "fps_below_30",
            "guide_step": "frame-rate",
            "label": "Filmed at 24 fps",
            "detail": rules.reasons["fps_below_30"].detail,
        }
    ]
    assert [(c.key, c.outcome, c.display) for c in result.clip_checks] == [("fps", "fail", "24 fps")]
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
    ok = analyse(make_clip("a.mp4", fps=120, frames=6), rules, tmp_path / "a")
    bad = analyse(make_clip("b.mp4", fps=24, frames=6), rules, tmp_path / "b")
    assert ok.main_finding is None
    assert bad.main_finding == "cannot_analyse"


def test_engine_never_reports_explanation_running_or_done(
    make_clip: MakeClip, rules: RuleTable, tmp_path: Path
) -> None:
    for i, fps in enumerate((120, 60, 24)):
        _, steps = _run(make_clip(f"e{fps}.mp4", fps=fps, frames=6), rules, tmp_path / f"o{i}")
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
    result = analyse(make_clip("s.mp4", fps=120, frames=4), rules, tmp_path / "out")
    [estimator] = fake_estimator
    assert estimator.shapes == [(24, 32, 3)] * 4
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


def test_rejection_loads_no_model_with_the_real_factory(
    make_clip: MakeClip, rules: RuleTable, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(pipeline, "create_estimator", pose.create_estimator)
    monkeypatch.setenv("MODELS_DIR", str(tmp_path / "no-models"))
    result = analyse(make_clip("r.mp4", fps=24, frames=6), rules, tmp_path / "out")
    assert result.main_finding == "cannot_analyse"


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
