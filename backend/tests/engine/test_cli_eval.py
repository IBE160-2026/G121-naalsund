"""Story 2.11: `aicoach-engine eval` and `aicoach-engine bench` (synthetic clips, fake pose estimator)."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest
from aicoach_engine import cli, evaluation
from aicoach_engine.evaluation import BENCH_NOTE

from .conftest import PINNED_RULES_PATH, REPO_ROOT, MakeClip

REAL_LABELS = REPO_ROOT / "eval" / "labels.yaml"


@pytest.fixture(autouse=True)
def _isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """No engine variables or EVAL_DATA_DIR from the outer shell; temp folders land under tmp_path."""
    for name in ("RULES_PATH", "POSE_BACKEND", "MODELS_DIR", "EVENT_DETECTOR", "EVAL_DATA_DIR"):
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
  - clip_file: tuning/clean/b.mp4
    split: tuning
    faults: []
    events: {address: 30, top: 130, impact: 166}
  - clip_file: evaluering/clean/c.mp4
    split: evaluation
    faults: []
    events: {address: 30, top: 130, impact: 166}
"""


@pytest.fixture
def eval_setup(make_clip: MakeClip, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    """EVAL_DATA_DIR with two tuning clips and one evaluation clip, plus a labels file. Returns (data, labels)."""
    data = tmp_path / "data"
    clip = make_clip("swing.mp4", fps=120, frames=270, slow_head=15)
    for rel in ("tuning/clean/a.mp4", "tuning/clean/b.mp4", "evaluering/clean/c.mp4"):
        target = data / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(clip.read_bytes())
    labels = tmp_path / "labels.yaml"
    labels.write_text(LABELS_YAML, encoding="utf-8")
    monkeypatch.setenv("EVAL_DATA_DIR", str(data))
    return data, labels


def _record_analyse(monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    seen: list[Path] = []
    real = evaluation.analyse

    def recording(path, rules, out):  # type: ignore[no-untyped-def]
        seen.append(Path(path))
        return real(path, rules, out)

    monkeypatch.setattr(evaluation, "analyse", recording)
    return seen


# --------------------------------------------------------------------------- eval


@pytest.mark.parametrize("value", [None, "", "   "])
def test_eval_without_eval_data_dir_exits_2(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, value: str | None
) -> None:
    if value is not None:
        monkeypatch.setenv("EVAL_DATA_DIR", value)
    code, out, err = _main(capsys, "eval", "--split", "tuning", "--rules", str(PINNED_RULES_PATH))
    assert code == 2
    assert out == ""
    assert "EVAL_DATA_DIR" in err


def test_eval_runs_only_the_chosen_split(
    eval_setup: tuple[Path, Path], capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path, _isolated: Path,
) -> None:  # fmt: skip
    data, labels = eval_setup
    seen = _record_analyse(monkeypatch)
    rules_before, labels_before = PINNED_RULES_PATH.read_bytes(), labels.read_bytes()
    report_path = tmp_path / "r.json"

    code, out, err = _main(capsys, "eval", "--split", "tuning", "--labels", str(labels), "--rules", str(PINNED_RULES_PATH),
                           "--json", str(report_path))  # fmt: skip

    assert code == 0, err
    assert sorted(p.relative_to(data).as_posix() for p in seen) == ["tuning/clean/a.mp4", "tuning/clean/b.mp4"]
    assert "evaluering" not in out
    assert "Clips: 2" in out and "SM-2 clean clips with main_finding no_fault: 2 of 2" in out
    for section in ("Events (FR-6)", "SM-1", "SM-3", "SM-4", "SM-5", "SM-6"):
        assert section in out
    written = json.loads(report_path.read_text(encoding="utf-8"))
    assert written["header"]["split"] == "tuning" and written["header"]["clip_count"] == 2
    assert written["sm2"]["result"] == {"hits": 2, "n": 2}
    evaluation.Report.model_validate(written)
    assert PINNED_RULES_PATH.read_bytes() == rules_before and labels.read_bytes() == labels_before
    assert list(_isolated.iterdir()) == []  # every per-clip temp out-dir removed


def test_eval_missing_clip_exits_1(
    eval_setup: tuple[Path, Path], capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    data, labels = eval_setup
    (data / "tuning/clean/b.mp4").unlink()
    seen = _record_analyse(monkeypatch)
    code, out, _ = _main(capsys, "eval", "--split", "tuning", "--labels", str(labels), "--rules", str(PINNED_RULES_PATH))
    assert code == 1
    assert [p.name for p in seen] == ["a.mp4"]
    assert "Missing\n- tuning/clean/b.mp4" in out


def test_eval_engine_error_exits_1(
    eval_setup: tuple[Path, Path], capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, labels = eval_setup

    def boom(*_: object, **__: object) -> None:
        raise RuntimeError("engine broke")

    monkeypatch.setattr(evaluation, "analyse", boom)
    code, out, _ = _main(capsys, "eval", "--split", "tuning", "--labels", str(labels), "--rules", str(PINNED_RULES_PATH))
    assert code == 1
    assert "- tuning/clean/a.mp4: engine broke" in out


@pytest.mark.parametrize("target", ["labels", "rules"])
def test_eval_json_onto_labels_or_rules_is_refused(
    eval_setup: tuple[Path, Path], capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path, target: str,
) -> None:  # fmt: skip
    _, labels = eval_setup
    rules_copy = tmp_path / "rules.yaml"
    rules_copy.write_bytes(PINNED_RULES_PATH.read_bytes())
    path = labels if target == "labels" else rules_copy
    before = path.read_bytes()
    seen = _record_analyse(monkeypatch)
    code, out, err = _main(capsys, "eval", "--split", "tuning", "--labels", str(labels), "--rules", str(rules_copy),
                           "--json", str(path))  # fmt: skip
    assert code == 2
    assert out == "" and "refusing" in err
    assert path.read_bytes() == before
    assert seen == []


def test_eval_json_onto_rules_from_rules_path_is_refused(
    eval_setup: tuple[Path, Path], capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:  # fmt: skip
    _, labels = eval_setup
    rules_copy = tmp_path / "rules.yaml"
    rules_copy.write_bytes(PINNED_RULES_PATH.read_bytes())
    monkeypatch.setenv("RULES_PATH", str(rules_copy))
    code, _, err = _main(capsys, "eval", "--split", "tuning", "--labels", str(labels), "--json", str(rules_copy))
    assert code == 2
    assert "refusing" in err
    assert rules_copy.read_bytes() == PINNED_RULES_PATH.read_bytes()


def test_eval_bad_rules_or_labels_exit_2(
    eval_setup: tuple[Path, Path], capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    _, labels = eval_setup
    code, _, err = _main(capsys, "eval", "--split", "tuning", "--labels", str(labels), "--rules", str(REAL_LABELS))
    assert code == 2 and "invalid rule table" in err
    bad = tmp_path / "bad.yaml"
    bad.write_text("clips:\n  - {clip_file: a.mov, split: tuning, faults: []}\n", encoding="utf-8")
    code, _, err = _main(capsys, "eval", "--split", "tuning", "--labels", str(bad), "--rules", str(PINNED_RULES_PATH))
    assert code == 2 and "invalid labels" in err
    code, _, err = _main(capsys, "eval", "--split", "tuning", "--labels", str(tmp_path / "none.yaml"), "--rules",
                         str(PINNED_RULES_PATH))  # fmt: skip
    assert code == 2 and "none.yaml" in err


def test_eval_bad_engine_env_exits_2(
    eval_setup: tuple[Path, Path], capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, labels = eval_setup
    monkeypatch.setenv("POSE_BACKEND", "bogus")
    code, out, err = _main(capsys, "eval", "--split", "tuning", "--labels", str(labels), "--rules", str(PINNED_RULES_PATH))
    assert code == 2
    assert out == ""
    assert "invalid engine configuration" in err


def test_eval_json_write_failure_exits_1(
    eval_setup: tuple[Path, Path], capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    _, labels = eval_setup
    folder = tmp_path / "a-folder"
    folder.mkdir()
    code, out, err = _main(capsys, "eval", "--split", "tuning", "--labels", str(labels), "--rules", str(PINNED_RULES_PATH),
                           "--json", str(folder))  # fmt: skip
    assert code == 1
    assert "SM-6" in out
    assert "cannot write" in err


def test_eval_default_labels_path_is_relative_to_cwd(
    eval_setup: tuple[Path, Path], capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:  # fmt: skip
    _, labels = eval_setup
    work = tmp_path / "work"
    (work / "eval").mkdir(parents=True)
    (work / "eval" / "labels.yaml").write_bytes(labels.read_bytes())
    monkeypatch.chdir(work)
    seen = _record_analyse(monkeypatch)
    code, out, _ = _main(capsys, "eval", "--split", "tuning", "--rules", str(PINNED_RULES_PATH))
    assert code == 0
    assert len(seen) == 2 and "Clips: 2" in out


def test_eval_split_is_required(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as info:
        cli.main(["eval"])
    assert info.value.code == 2
    with pytest.raises(SystemExit) as info:
        cli.main(["eval", "--split", "other"])
    assert info.value.code == 2


# --------------------------------------------------------------------------- bench


@pytest.mark.parametrize("runs", ["0", "-1", "x"])
def test_bench_refuses_bad_runs(capsys: pytest.CaptureFixture[str], runs: str) -> None:
    with pytest.raises(SystemExit) as info:
        cli.main(["bench", "clip.mp4", "--runs", runs])
    assert info.value.code == 2


def test_bench_three_runs(
    make_clip: MakeClip, capsys: pytest.CaptureFixture[str], _isolated: Path
) -> None:
    clip = make_clip("swing.mp4", fps=120, frames=270, slow_head=15)
    code, out, err = _main(capsys, "bench", str(clip), "--runs", "3", "--rules", str(PINNED_RULES_PATH))
    assert code == 0, err
    assert [line.split(":")[0] for line in out.splitlines() if line.startswith("Run ")] == ["Run 1", "Run 2", "Run 3"]
    assert "pose " in out and "measurements " in out
    assert "Median:" in out and "over 3 runs" in out
    assert "NFR-1 verdict: pass (median" in out and "limit 120 s" in out
    assert BENCH_NOTE in out
    assert list(_isolated.iterdir()) == []  # temp out-dirs removed


def test_bench_rejected_clip_has_no_verdict(make_clip: MakeClip, capsys: pytest.CaptureFixture[str]) -> None:
    clip = make_clip("c24.mp4", fps=24, frames=6)
    code, out, _ = _main(capsys, "bench", str(clip), "--runs", "1", "--rules", str(PINNED_RULES_PATH))
    assert code == 0
    assert "NFR-1 verdict: no verdict (rejected)" in out


def test_bench_errors(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    code, _, err = _main(capsys, "bench", str(tmp_path / "x.mp4"), "--runs", "1", "--rules", str(REAL_LABELS))
    assert code == 2 and "invalid rule table" in err
    code, out, err = _main(capsys, "bench", str(tmp_path / "x.mp4"), "--runs", "1", "--rules", str(PINNED_RULES_PATH))
    assert code == 1 and out == "" and "x.mp4" in err
