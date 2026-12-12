"""Story 2.12: the tune tool's pure parts: grid, selection rule, cache folder and pose cache (no clips, no model)."""

from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np
import pytest
from aicoach_engine import tuning
from aicoach_engine.config import EngineConfig
from aicoach_engine.evaluation import LabelClip, Labels
from aicoach_engine.pose import PixelTrack
from aicoach_engine.rules import load_rules
from aicoach_engine.tuning import (
    CACHE_DIRNAME,
    REFUSAL,
    Candidate,
    ClipPose,
    EvaluationSplitError,
    PoseCache,
    TuneError,
    candidates,
    check_cache_dir,
    choose,
    grid,
    inside_git_tree,
    resolve_cache_dir,
    run_tune,
)

from .conftest import PINNED_RULES_PATH

EVENTS = {"address": 10, "top": 100, "impact": 140}


def _label(faults: list[str], name: str = "c.mov", split: str = "tuning") -> LabelClip:
    return LabelClip.model_validate({"clip_file": f"tuning/{name}", "split": split, "faults": faults,
                                     "events": EVENTS})  # fmt: skip


def _by_value(rows: list[Candidate]) -> dict[float, Candidate]:
    return {r.value: r for r in rows}


# --------------------------------------------------------------------------- candidates and grid


def test_candidates_are_current_midpoints_and_one_past_each_extreme() -> None:
    got = candidates([0.05, 0.01, 0.03, 0.03], 0.044, "body_height_ratio")
    # range 0.04 -> a tenth is 0.004: 0.006 and 0.054 past the extremes
    assert got == [0.006, 0.02, 0.04, 0.044, 0.054]


def test_candidates_round_degrees_to_a_tenth() -> None:
    got = candidates([11.43, 15.52, 18.31], 10, "degrees")
    # midpoints 13.475 and 16.915; range 6.88 -> a tenth 0.688: 10.742 and 18.998 past the extremes
    assert got == [10.0, pytest.approx(10.7), pytest.approx(13.5, abs=0.11), pytest.approx(16.9), pytest.approx(19.0)]
    assert all(round(v, 1) == v for v in got)


def test_candidates_with_one_value() -> None:
    assert candidates([2.0], 10, "degrees") == [1.8, 2.2, 10.0]
    assert candidates([], 10, "degrees") == [10.0]


def test_grid_counts_score_and_choice() -> None:
    values = [
        (_label(["early_extension"], "a.mov"), 0.10),
        (_label(["early_extension"], "b.mov"), 0.06),
        (_label([], "clean.mov"), 0.05),
        (_label(["over_the_top"], "ott.mov"), 0.02),
    ]
    rows = _by_value(grid("early_extension", values, 0.087, "body_height_ratio", "above"))
    # midpoints 0.035, 0.055, 0.08; range 0.08 -> 0.008 past the extremes: 0.012 and 0.108
    assert set(rows) == {0.087, 0.035, 0.055, 0.08, 0.012, 0.108}
    assert (rows[0.087].detected, rows[0.087].fp_clean, rows[0.087].fp_outside, rows[0.087].score) == (1, 0, 0, 1)
    assert (rows[0.035].detected, rows[0.035].fp_clean, rows[0.035].fp_outside, rows[0.035].score) == (2, 1, 0, 1)
    assert (rows[0.055].detected, rows[0.055].fp_clean, rows[0.055].score) == (2, 0, 2)
    assert (rows[0.012].detected, rows[0.012].fp_clean, rows[0.012].fp_outside, rows[0.012].score) == (2, 1, 1, 0)
    assert rows[0.012].verdicts == 4
    assert rows[0.108].score == 0 and rows[0.108].verdicts == 0
    assert rows[0.087].current and not rows[0.055].current
    assert [r.value for r in rows.values() if r.chosen] == [0.055]  # the one best score


def test_grid_tie_goes_to_the_current_value() -> None:
    values = [(_label(["early_extension"], "a.mov"), 0.10), (_label([], "clean.mov"), 0.05)]
    rows = _by_value(grid("early_extension", values, 0.087, "body_height_ratio", "above"))
    # 0.075 (midpoint) and 0.087 (current) both score 1
    assert rows[0.075].score == rows[0.087].score == 1
    assert rows[0.087].chosen and not rows[0.075].chosen


def test_grid_tie_without_current_goes_to_the_fewest_verdicts() -> None:
    values = [
        (_label(["early_extension"], "a.mov"), 0.10),
        (_label(["early_extension"], "b.mov"), 0.06),
        (_label([], "clean.mov"), 0.08),
    ]
    rows = _by_value(grid("early_extension", values, 0.2, "body_height_ratio", "above"))
    # 0.056 (past the lowest) detects both and flags the clean clip; 0.09 detects one: both score 1,
    # the current 0.2 scores 0; 0.09 gives fewer verified verdicts (1 against 3)
    assert (rows[0.056].score, rows[0.056].verdicts) == (1, 3)
    assert (rows[0.09].score, rows[0.09].verdicts) == (1, 1)
    assert rows[0.2].score == 0
    assert rows[0.09].chosen and not rows[0.056].chosen


def test_choose_tie_prefers_fewest_verdicts_then_the_strictest_value() -> None:
    rows = [
        Candidate(value=0.05, detected=1, fp_clean=0, fp_outside=0, verdicts=3),
        Candidate(value=0.07, detected=1, fp_clean=0, fp_outside=0, verdicts=2),
        Candidate(value=0.09, detected=1, fp_clean=0, fp_outside=0, verdicts=2),
        Candidate(value=0.01, detected=1, fp_clean=1, fp_outside=0, verdicts=5, current=True),
    ]
    assert choose(rows, "above").value == 0.09
    assert choose(rows, "below").value == 0.07
    rows.append(Candidate(value=0.03, detected=1, fp_clean=0, fp_outside=0, verdicts=4, current=True))
    assert choose(rows, "above").value == 0.03  # tied with the current value: the current value stays


def test_grid_below_direction() -> None:
    values = [
        (_label(["sway"], "s1.mov"), -6.0),
        (_label(["sway"], "s2.mov"), -4.0),
        (_label([], "clean.mov"), -1.0),
        (_label(["early_extension"], "ee.mov"), -2.0),
    ]
    rows = _by_value(grid("sway", values, -3, "degrees", "below"))
    # below: strictly smaller is past; -3 detects both sway clips and no other
    assert rows[-3.0].detected == 2 and rows[-3.0].score == 2 and rows[-3.0].chosen
    assert rows[-1.5].detected == 2 and rows[-1.5].fp_outside == 1 and rows[-1.5].score == 1
    assert rows[-6.5].verdicts == 0  # one past the lowest value: nothing is past it


def test_grid_not_separable_lands_past_the_largest_value() -> None:
    """The loss-of-posture case: clean and other-fault clips measure above the labelled ones."""
    values = [
        (_label(["loss_of_posture"], "l1.mov"), 11.4),
        (_label(["loss_of_posture"], "l2.mov"), 15.5),
        (_label([], "clean.mov"), 18.3),
        (_label(["sway"], "s1.mov"), 20.5),
        (_label(["sway"], "s2.mov"), 28.3),
    ]
    rows = grid("loss_of_posture", values, 10, "degrees", "above")
    chosen = next(r for r in rows if r.chosen)
    assert chosen.value == pytest.approx(30.0)  # 28.3 + (28.3 - 11.4) / 10 = 29.99
    assert (chosen.detected, chosen.fp_clean, chosen.fp_outside, chosen.verdicts) == (0, 0, 0, 0)
    current = next(r for r in rows if r.current)
    assert current.value == 10 and current.score == 2 - 3


# --------------------------------------------------------------------------- cache folder


def test_resolve_cache_dir_order(tmp_path: Path) -> None:
    flag, env_dir = tmp_path / "flag", tmp_path / "env"
    assert resolve_cache_dir(str(flag), {"POSE_CACHE_DIR": str(env_dir)}) == flag.resolve()
    assert resolve_cache_dir(None, {"POSE_CACHE_DIR": str(env_dir)}) == env_dir.resolve()
    assert resolve_cache_dir(None, {"POSE_CACHE_DIR": "  "}) == (Path(tempfile.gettempdir()) / CACHE_DIRNAME).resolve()
    assert resolve_cache_dir("", {}) == (Path(tempfile.gettempdir()) / CACHE_DIRNAME).resolve()


def test_inside_git_tree_finds_any_ancestor(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    assert inside_git_tree(repo / "a" / "cache")  # need not exist
    assert inside_git_tree(repo)
    (tmp_path / "worktree").mkdir()
    (tmp_path / "worktree" / ".git").write_text("gitdir: elsewhere", encoding="utf-8")  # a worktree's .git file
    assert inside_git_tree(tmp_path / "worktree" / "cache")


def test_cache_dir_inside_a_git_tree_is_refused(tmp_path: Path, git_check_within_tmp: Path) -> None:
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    inner = repo / "a" / "cache"
    with pytest.raises(TuneError, match="Git working tree"):
        check_cache_dir(inner)
    assert not inner.exists()
    outside = tmp_path / "cache"
    assert check_cache_dir(outside) == outside.resolve() and outside.is_dir()


def test_the_repository_itself_is_a_git_tree() -> None:
    from .conftest import REPO_ROOT

    if not (REPO_ROOT / ".git").exists():
        pytest.skip("not a Git checkout")
    assert inside_git_tree(REPO_ROOT / "eval" / "pose-cache")


# --------------------------------------------------------------------------- pose cache


def _track(n: int = 5) -> PixelTrack:
    rng = np.random.default_rng(1)
    return PixelTrack(
        xy=rng.random((n, 17, 2)) * 100,
        visibility=rng.random((n, 17)),
        frame_index=np.arange(10, 10 + n, dtype=np.int64),
        t_ms=np.arange(n, dtype=np.float64) * 8.3,
        fps=120.0,
    )


class _Counter:
    def __init__(self, pose: ClipPose) -> None:
        self.pose = pose
        self.calls = 0

    def __call__(self, clip: object, rules: object, config: object) -> ClipPose:
        self.calls += 1
        return self.pose


def _cache(tmp_path: Path, pose: ClipPose) -> tuple[PoseCache, _Counter, Path]:
    cache = PoseCache(tmp_path / "cache", EngineConfig())
    (tmp_path / "cache").mkdir(exist_ok=True)
    counter = _Counter(pose)
    cache.compute = counter
    clip = tmp_path / "clip.mov"
    if not clip.exists():
        clip.write_bytes(b"not really a video")
    return cache, counter, clip


def test_cache_round_trip_and_hit(tmp_path: Path) -> None:
    pose = ClipPose(fps=120.0, width=2160, height=3840, reasons=(), raw_track=_track())
    cache, counter, clip = _cache(tmp_path, pose)
    rules = load_rules(PINNED_RULES_PATH)
    first, hit1 = cache.get(clip, rules)
    second, hit2 = cache.get(clip, rules)
    assert (hit1, hit2, counter.calls) == (False, True, 1)
    assert first is pose
    assert (second.fps, second.width, second.height, second.reasons) == (120.0, 2160, 3840, ())
    assert second.raw_track is not None and pose.raw_track is not None
    for name in ("xy", "visibility", "frame_index", "t_ms"):
        assert np.array_equal(getattr(second.raw_track, name), getattr(pose.raw_track, name))
    assert second.raw_track.fps == 120.0
    [entry] = list((tmp_path / "cache").iterdir())
    assert entry.suffix == ".npz"
    with np.load(entry, allow_pickle=False) as z:  # readable without pickle
        assert str(z["key"]) == entry.stem


def test_cache_keeps_a_rejection(tmp_path: Path) -> None:
    pose = ClipPose(fps=60.0, width=64, height=48, reasons=("not_dtl", "no_swing"), raw_track=None)
    cache, counter, clip = _cache(tmp_path, pose)
    rules = load_rules(PINNED_RULES_PATH)
    cache.get(clip, rules)
    again, hit = cache.get(clip, rules)
    assert hit and counter.calls == 1
    assert again.reasons == ("not_dtl", "no_swing") and again.raw_track is None


@pytest.mark.parametrize("garbage", [b"", b"garbage", b"PK\x03\x04broken zip"])
def test_corrupt_cache_entry_is_recomputed_and_overwritten(tmp_path: Path, garbage: bytes) -> None:
    pose = ClipPose(fps=120.0, width=10, height=20, reasons=(), raw_track=_track())
    cache, counter, clip = _cache(tmp_path, pose)
    rules = load_rules(PINNED_RULES_PATH)
    cache.get(clip, rules)
    [entry] = list((tmp_path / "cache").iterdir())
    entry.write_bytes(garbage)
    _, hit = cache.get(clip, rules)
    assert not hit and counter.calls == 2
    _, hit = cache.get(clip, rules)
    assert hit and counter.calls == 2  # the overwritten entry is valid again


def test_cache_key_changes_with_the_clip_bytes_and_the_backend(tmp_path: Path) -> None:
    cache = PoseCache(tmp_path, EngineConfig())
    a = cache.key("a" * 64)
    assert a != cache.key("b" * 64)
    assert a == PoseCache(tmp_path, EngineConfig()).key("a" * 64)
    assert len(a) == 64
    original = tuning.CACHE_VERSION
    try:
        tuning.CACHE_VERSION = original + 1
        assert cache.key("a" * 64) != a
    finally:
        tuning.CACHE_VERSION = original


def test_backend_models_match_the_adapters() -> None:
    from aicoach_engine.adapters import rtmpose

    assert tuning.BACKEND_MODELS["rtmpose"] == (rtmpose.POSE_MODEL, rtmpose.DETECTOR_MODEL)
    mediapipe_pose = pytest.importorskip("aicoach_engine.adapters.mediapipe_pose")
    assert tuning.BACKEND_MODELS["mediapipe"] == (mediapipe_pose.MODEL_NAME,)


# --------------------------------------------------------------------------- run_tune guards


def _labels() -> Labels:
    return Labels.model_validate({"clips": [
        {"clip_file": "tuning/a.mov", "split": "tuning", "faults": [], "events": EVENTS},
        {"clip_file": "evaluering/b.mov", "split": "evaluation", "faults": [], "events": EVENTS},
    ]})  # fmt: skip


def test_run_tune_refuses_the_evaluation_split(tmp_path: Path) -> None:
    cache = PoseCache(tmp_path, EngineConfig())
    rules = load_rules(PINNED_RULES_PATH)
    with pytest.raises(EvaluationSplitError, match=r"^Tuning tools never read the evaluation split \(AD-24\)$"):
        run_tune("evaluation", _labels(), rules, tmp_path, cache)
    assert str(EvaluationSplitError()) == REFUSAL


def test_run_tune_refuses_a_leaked_evaluation_entry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cache = PoseCache(tmp_path, EngineConfig())
    opened: list[object] = []
    cache.compute = lambda clip, rules, config: opened.append(clip)  # type: ignore[assignment,return-value]
    monkeypatch.setattr(tuning, "select_clips", lambda labels, split: list(labels.clips))
    (tmp_path / "tuning").mkdir()
    (tmp_path / "tuning" / "a.mov").write_bytes(b"x")
    with pytest.raises(EvaluationSplitError):
        run_tune("tuning", _labels(), load_rules(PINNED_RULES_PATH), tmp_path, cache)
    assert opened == []


def test_run_tune_unknown_fault(tmp_path: Path) -> None:
    with pytest.raises(TuneError, match="unknown fault"):
        run_tune("tuning", _labels(), load_rules(PINNED_RULES_PATH), tmp_path, PoseCache(tmp_path, EngineConfig()),
                 fault="nope")  # fmt: skip


def test_tuning_writes_nothing_but_cache_entries() -> None:
    """The tool never writes the rule table or the labels: its only write is the cache entry's temp file."""
    source = Path(tuning.__file__).read_text(encoding="utf-8")
    assert "write_text" not in source and "open(" not in source.replace('open(path, "rb")', "")
    assert source.count("write_bytes") == 1


def test_cache_key_includes_the_fps_limits_but_not_the_thresholds(tmp_path: Path) -> None:
    cache = PoseCache(tmp_path, EngineConfig())
    rules = load_rules(PINNED_RULES_PATH)
    base = cache.key("a" * 64, rules)
    assert base != cache.key("a" * 64)
    for field_name, value in (("reject_below", 25), ("high_min", 240)):
        confidence = rules.confidence.model_copy(update={field_name: value})
        assert cache.key("a" * 64, rules.model_copy(update={"confidence": confidence})) != base
    faults = dict(rules.faults)
    ee = faults["early_extension"]
    faults["early_extension"] = ee.model_copy(
        update={"thresholds": ee.thresholds.model_copy(update={"fault": 0.5, "potential": 0.25})}
    )
    assert cache.key("a" * 64, rules.model_copy(update={"faults": faults})) == base


# --------------------------------------------------------------------------- impact lag


def _golfer_pose(duration_ms: float = 2500.0, fps: float = 120.0) -> ClipPose:
    from aicoach_engine.pose import PoseFrame, PoseSequence, missing_joints, to_px

    from .conftest import golfer_joints

    frames = []
    for index in range(int(duration_ms * fps / 1000.0)):
        t = index * 1000.0 / fps
        joints = missing_joints()
        joints.update(golfer_joints(t, (300.0,), aspect=1280 / 720))
        frames.append(PoseFrame(frame_index=index, t_ms=t, joints=joints))
    raw = to_px(PoseSequence(frame_w=720, frame_h=1280, frames=tuple(frames)), fps)
    return ClipPose(fps=fps, width=720, height=1280, reasons=(), raw_track=raw)


def _label_events(impact: int) -> LabelClip:
    return LabelClip.model_validate({"clip_file": "tuning/c.mov", "split": "tuning", "faults": [],
                                     "events": {"address": 10, "top": 100, "impact": impact}})  # fmt: skip


def test_measure_clip_impact_lag_sign_and_size() -> None:
    from aicoach_engine.tuning import measure_clip

    rules, pose = load_rules(PINNED_RULES_PATH), _golfer_pose()
    probe = measure_clip(_label_events(0), pose, rules, EngineConfig())
    assert probe.status == "ok"
    detected = probe.detected["impact"]
    later = measure_clip(_label_events(detected + 3), pose, rules, EngineConfig())
    assert later.impact_lag_ms == pytest.approx(25.0)  # labelled 3 frames after detected: positive
    earlier = measure_clip(_label_events(detected - 2), pose, rules, EngineConfig())
    assert earlier.impact_lag_ms == pytest.approx(-2 * 1000 / 120)  # labelled before detected: negative
    # a labelled frame outside the window track: from the fps (`_t_at` fallback)
    assert pose.raw_track is not None
    outside = int(pose.raw_track.frame_index[-1]) + 10
    far = measure_clip(_label_events(outside), pose, rules, EngineConfig())
    assert far.impact_lag_ms == pytest.approx((outside - detected) * 1000 / 120)


def test_median_impact_lag_in_ms_and_frames() -> None:
    from aicoach_engine.tuning import ClipRun, median_impact_lag

    def run(lag_frames: int, status: str = "ok") -> ClipRun:
        label = _label_events(140)
        return ClipRun(label=label, status=status, detected={"impact": 140 - lag_frames},  # type: ignore[arg-type]
                       impact_lag_ms=lag_frames * 1000 / 120 if status == "ok" else None)  # fmt: skip

    assert median_impact_lag([run(2), run(-1), run(4), run(3, "missing")]) == pytest.approx(
        (2 * 1000 / 120, 2.0, 3)
    )
    assert median_impact_lag([run(-3), run(-1)]) == pytest.approx((-2 * 1000 / 120, -2.0, 2))
    assert median_impact_lag([run(1, "missing")]) is None
