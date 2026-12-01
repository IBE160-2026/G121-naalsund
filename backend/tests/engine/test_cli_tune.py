"""Story 2.12: `aicoach-engine tune` (synthetic clips, fake pose estimator, cache under tmp_path)."""

from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np
import pytest
from aicoach_engine import cli, evaluation, tuning

from .conftest import PINNED_RULES_PATH, REPO_ROOT, FakeEstimator, MakeClip

REFUSAL = "Tuning tools never read the evaluation split (AD-24)"
REAL_INSIDE_GIT_TREE = tuning.inside_git_tree  # before any fixture bounds it


@pytest.fixture(autouse=True)
def _isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, git_check_within_tmp: Path) -> Path:
    """No engine variables, EVAL_DATA_DIR or POSE_CACHE_DIR from the outer shell; temp folders under tmp_path."""
    for name in ("RULES_PATH", "POSE_BACKEND", "MODELS_DIR", "EVENT_DETECTOR", "EVAL_DATA_DIR", "POSE_CACHE_DIR"):
        monkeypatch.delenv(name, raising=False)
    temp_root = tmp_path / "tmp"
    temp_root.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(temp_root))
    return temp_root


def _main(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    code = cli.main(list(args))
    out, err = capsys.readouterr()
    return code, out, err


LABELS_YAML = """\
clips:
  - clip_file: tuning/clean/a.mp4
    split: tuning
    faults: []
    events: {address: 30, top: 130, impact: 166}
  - clip_file: tuning/early-extension/b.mp4
    split: tuning
    faults: [early_extension]
    events: {address: 30, top: 130, impact: 166}
  - clip_file: evaluering/clean/c.mp4
    split: evaluation
    faults: []
    events: {address: 30, top: 130, impact: 166}
"""


class Setup:
    def __init__(self, data: Path, labels: Path, rules: Path, cache: Path) -> None:
        self.data, self.labels, self.rules, self.cache = data, labels, rules, cache

    def args(self, *extra: str) -> list[str]:
        return ["tune", "--split", "tuning", "--labels", str(self.labels), "--rules", str(self.rules),
                "--cache", str(self.cache), *extra]  # fmt: skip


@pytest.fixture
def setup(make_clip: MakeClip, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Setup:
    """EVAL_DATA_DIR with two tuning clips and one evaluation clip, a labels file, a rules copy and a cache dir."""
    data = tmp_path / "data"
    clip = make_clip("swing.mp4", fps=120, frames=270, slow_head=15)
    for rel in ("tuning/clean/a.mp4", "tuning/early-extension/b.mp4", "evaluering/clean/c.mp4"):
        target = data / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(clip.read_bytes())
    # make the two tuning clips different files (the cache is keyed by the clip bytes)
    with open(data / "tuning/early-extension/b.mp4", "ab") as f:
        f.write(b"\0")
    labels = tmp_path / "labels.yaml"
    labels.write_text(LABELS_YAML, encoding="utf-8")
    rules = tmp_path / "rules.yaml"
    rules.write_bytes(PINNED_RULES_PATH.read_bytes())
    monkeypatch.setenv("EVAL_DATA_DIR", str(data))
    return Setup(data, labels, rules, tmp_path / "cache")


def _spy(monkeypatch: pytest.MonkeyPatch) -> dict[str, int]:
    """Count label reads and window-pose runs (the only way a clip is opened for pose)."""
    calls = {"labels": 0, "window_pose": 0}
    real_labels, real_window = evaluation.load_labels, tuning.window_pose

    def load_labels(path):  # type: ignore[no-untyped-def]
        calls["labels"] += 1
        return real_labels(path)

    def window_pose(*args, **kwargs):  # type: ignore[no-untyped-def]
        calls["window_pose"] += 1
        return real_window(*args, **kwargs)

    monkeypatch.setattr(evaluation, "load_labels", load_labels)
    monkeypatch.setattr(tuning, "window_pose", window_pose)
    return calls


def _body(report: str) -> list[str]:
    return [line for line in report.splitlines() if not line.startswith("Date: ")]


# --------------------------------------------------------------------------- refusals


def test_evaluation_split_is_refused_before_anything_is_read(
    setup: Setup, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
    fake_estimator: list[FakeEstimator],
) -> None:  # fmt: skip
    calls = _spy(monkeypatch)
    code, out, err = _main(capsys, "tune", "--split", "evaluation", "--labels", str(setup.labels),
                           "--rules", str(setup.rules), "--cache", str(setup.cache))  # fmt: skip
    assert code == 2
    assert out == ""
    assert err == REFUSAL + "\n"
    assert calls == {"labels": 0, "window_pose": 0} and fake_estimator == []
    assert not setup.cache.exists()


def test_evaluation_split_is_refused_even_without_eval_data_dir(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = _spy(monkeypatch)
    code, _, err = _main(capsys, "tune", "--split", "evaluation")
    assert (code, err, calls["labels"]) == (2, REFUSAL + "\n", 0)


def test_a_leaked_evaluation_entry_is_refused_before_any_clip_is_opened(
    setup: Setup, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
    fake_estimator: list[FakeEstimator],
) -> None:  # fmt: skip
    calls = _spy(monkeypatch)
    monkeypatch.setattr(tuning, "select_clips", lambda labels, split: list(labels.clips))  # a broken selection
    code, out, err = _main(capsys, *setup.args())
    assert code == 2
    assert out == ""
    assert err == REFUSAL + "\n"
    assert calls["window_pose"] == 0 and fake_estimator == []


@pytest.mark.parametrize("value", [None, "", "   "])
def test_without_eval_data_dir_exits_2(
    setup: Setup, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, value: str | None
) -> None:
    if value is None:
        monkeypatch.delenv("EVAL_DATA_DIR")
    else:
        monkeypatch.setenv("EVAL_DATA_DIR", value)
    code, out, err = _main(capsys, *setup.args())
    assert code == 2 and out == ""
    assert "EVAL_DATA_DIR" in err


def test_unknown_fault_exits_2(setup: Setup, capsys: pytest.CaptureFixture[str],
                               fake_estimator: list[FakeEstimator]) -> None:  # fmt: skip
    code, out, err = _main(capsys, *setup.args("--fault", "nope"))
    assert code == 2 and out == ""
    assert "unknown fault 'nope'" in err
    assert fake_estimator == []


def test_cache_inside_a_git_tree_exits_2(
    setup: Setup, capsys: pytest.CaptureFixture[str], tmp_path: Path, fake_estimator: list[FakeEstimator]
) -> None:
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    cache = repo / "sub" / "pose-cache"
    setup.cache = cache
    code, out, err = _main(capsys, *setup.args())
    assert code == 2 and out == ""
    assert "Git working tree" in err
    assert not cache.exists() and fake_estimator == []


def test_cache_inside_this_repository_exits_2(
    setup: Setup, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    if not (REPO_ROOT / ".git").exists():
        pytest.skip("not a Git checkout")
    monkeypatch.setattr(tuning, "inside_git_tree", REAL_INSIDE_GIT_TREE)  # the unbounded check
    setup.cache = REPO_ROOT / "eval" / "pose-cache-test"
    code, _, err = _main(capsys, *setup.args())
    assert code == 2 and "Git working tree" in err
    assert not setup.cache.exists()


@pytest.mark.parametrize("target", ["rules", "labels"])
def test_report_onto_the_rules_or_labels_file_exits_2(
    setup: Setup, capsys: pytest.CaptureFixture[str], target: str
) -> None:
    path = setup.rules if target == "rules" else setup.labels
    before = path.read_bytes()
    code, out, err = _main(capsys, *setup.args("--report", str(path)))
    assert code == 2 and out == ""
    assert "refusing to write the report" in err
    assert path.read_bytes() == before


def test_invalid_rules_exit_2(setup: Setup, capsys: pytest.CaptureFixture[str]) -> None:
    setup.rules.write_text("faults: {}\n", encoding="utf-8")
    code, _, err = _main(capsys, *setup.args())
    assert code == 2 and "invalid rule table" in err


def test_invalid_labels_exit_2(setup: Setup, capsys: pytest.CaptureFixture[str]) -> None:
    setup.labels.write_text("clips: [{}]\n", encoding="utf-8")
    code, _, err = _main(capsys, *setup.args())
    assert code == 2 and "invalid labels" in err


def test_invalid_engine_env_exits_2(setup: Setup, capsys: pytest.CaptureFixture[str],
                                    monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    monkeypatch.setenv("POSE_BACKEND", "nope")
    code, _, err = _main(capsys, *setup.args())
    assert code == 2 and "POSE_BACKEND" in err


# --------------------------------------------------------------------------- runs


def test_tune_reports_and_second_run_is_served_from_the_cache(
    setup: Setup, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
    fake_estimator: list[FakeEstimator], tmp_path: Path,
) -> None:  # fmt: skip
    calls = _spy(monkeypatch)
    rules_before, labels_before = setup.rules.read_bytes(), setup.labels.read_bytes()
    report_path = tmp_path / "out" / "tune.txt"
    report_path.parent.mkdir()
    code, out, err = _main(capsys, *setup.args("--report", str(report_path)))
    assert code == 0, err
    assert calls["window_pose"] == 2
    made = len(fake_estimator)
    assert made > 0
    assert "evaluering" not in out and "evaluering" not in err
    for text in ("AIcoach tune report: split tuning", "Rules hash: ", "Pose backend: mediapipe",
                 "EVENT_DETECTOR: wrist", f"Pose cache: {setup.cache.resolve()}", "Clips: 2",
                 "median impact lag (labelled - detected)", "Fault early_extension", "Fault sway",
                 "reserve: never reported, reference only", "Selection rule:",
                 "At the current thresholds: detected 0 of 1, possible 0 of 1, FP clean 0 of 1, FP outside 0 of 0",
                 "current", "chosen"):  # fmt: skip
        assert text in out, text
    assert "pose computed" in err
    assert report_path.read_text(encoding="utf-8") == out
    assert sorted(p.suffix for p in setup.cache.iterdir()) == [".npz", ".npz"]

    code, out2, err2 = _main(capsys, *setup.args())
    assert code == 0
    assert len(fake_estimator) == made  # pose never ran again
    assert calls["window_pose"] == 2
    assert "cache hit" in err2 and "pose computed" not in err2
    assert _body(out2) == _body(out)
    assert setup.rules.read_bytes() == rules_before and setup.labels.read_bytes() == labels_before


def test_corrupt_cache_entry_is_recomputed(
    setup: Setup, capsys: pytest.CaptureFixture[str], fake_estimator: list[FakeEstimator]
) -> None:
    code, out, _ = _main(capsys, *setup.args())
    assert code == 0
    made = len(fake_estimator)
    entries = sorted(setup.cache.iterdir())
    entries[0].write_bytes(b"garbage")
    code, out2, err2 = _main(capsys, *setup.args())
    assert code == 0
    assert len(fake_estimator) > made
    assert "pose computed" in err2 and "cache hit" in err2
    assert _body(out2) == _body(out)
    with np.load(entries[0], allow_pickle=False) as z:  # overwritten with a valid entry
        assert str(z["key"]) == entries[0].stem


def test_fault_option_limits_the_sections(setup: Setup, capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = _main(capsys, *setup.args("--fault", "over_the_top"))
    assert code == 0
    assert "Fault over_the_top" in out
    assert "Fault early_extension" not in out and "Fault sway" not in out


def test_rejected_clips_are_listed_and_left_out_of_the_grids(
    setup: Setup, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(FakeEstimator, "swing_starts_ms", ())  # a person standing still: no swing
    code, out, _ = _main(capsys, *setup.args("--fault", "early_extension"))
    assert code == 0
    assert "- tuning/clean/a.mp4 (clean): rejected: no_swing" in out
    assert "Rejected (not in the grids)\n- tuning/clean/a.mp4: no_swing\n- tuning/early-extension/b.mp4: no_swing" in out
    assert "  - no measured clips" in out


def test_missing_clip_is_listed_and_exits_1(setup: Setup, capsys: pytest.CaptureFixture[str]) -> None:
    (setup.data / "tuning/clean/a.mp4").unlink()
    code, out, _ = _main(capsys, *setup.args())
    assert code == 1
    assert "Missing\n- tuning/clean/a.mp4\n" in out
    assert "- tuning/early-extension/b.mp4 (early_extension): measured" in out


def test_engine_error_is_listed_and_exits_1(
    setup: Setup, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(*args, **kwargs):  # type: ignore[no-untyped-def]
        raise RuntimeError("pose exploded")

    monkeypatch.setattr(tuning, "window_pose", boom)
    code, out, _ = _main(capsys, *setup.args())
    assert code == 1
    assert "Errors\n- tuning/clean/a.mp4: pose exploded\n- tuning/early-extension/b.mp4: pose exploded" in out


def test_default_cache_dir_is_under_the_temp_folder(
    setup: Setup, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, _isolated: Path
) -> None:
    args = [a for a in setup.args() if a not in ("--cache", str(setup.cache))]
    code, out, _ = _main(capsys, *args)
    assert code == 0
    expected = (_isolated / tuning.CACHE_DIRNAME).resolve()
    assert f"Pose cache: {expected}" in out and expected.is_dir()
    monkeypatch.setenv("POSE_CACHE_DIR", str(setup.cache))
    code, out, _ = _main(capsys, *args)
    assert f"Pose cache: {setup.cache.resolve()}" in out
