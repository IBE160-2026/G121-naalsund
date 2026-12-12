"""Story 2.4: `aicoach-engine analyse` (FR-6 CLI)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from aicoach_engine import AnalysisResult, cli, load_rules

from .conftest import REPO_ROOT, RULES_PATH, MakeClip

LABELS_PATH = REPO_ROOT / "eval" / "labels.yaml"  # valid YAML, invalid rule table


@pytest.fixture(autouse=True)
def _isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """No RULES_PATH from the outer shell; temp folders land under tmp_path."""
    monkeypatch.delenv("RULES_PATH", raising=False)
    for name in ("POSE_BACKEND", "MODELS_DIR", "EVENT_DETECTOR"):
        monkeypatch.delenv(name, raising=False)
    temp_root = tmp_path / "tmp"
    temp_root.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(temp_root))
    return temp_root


def _main(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    code = cli.main(list(args))
    out, err = capsys.readouterr()
    return code, out, err


def test_analyse_prints_the_result(make_clip: MakeClip, capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    clip = make_clip("vfr.mp4", fps=120, frames=270, slow_head=15)  # long enough for the fake swing
    code, out, err = _main(capsys, "analyse", str(clip), "--rules", str(RULES_PATH), "--out", str(tmp_path / "o"))
    assert code == 0
    result = AnalysisResult.model_validate_json(out)
    assert result.main_finding == "no_fault"
    assert result.reasons == []
    printed = json.loads(out)
    assert printed["main_finding"] == "no_fault"
    assert [e["event"] for e in printed["events"]] == ["address", "top", "impact"]
    assert result.clip is not None and result.clip.fps == 120
    assert [(c.key, c.outcome) for c in result.clip_checks] == [
        (key, "pass") for key in ("view", "framing", "fps", "light", "swing")
    ]
    assert result.explanation is None
    assert json.loads(out)["schema_version"] == 1
    assert "output folder" not in err  # --out given: no temp folder
    assert (tmp_path / "o").is_dir()


def test_without_out_a_temp_folder_is_made_and_named_on_stderr(
    make_clip: MakeClip, capsys: pytest.CaptureFixture[str], _isolated: Path
) -> None:
    code, out, err = _main(capsys, "analyse", str(make_clip("a.mp4", fps=60, frames=6)), "--rules", str(RULES_PATH))
    assert code == 0
    made = [p for p in _isolated.iterdir() if p.name.startswith("aicoach-")]
    assert len(made) == 1 and made[0].is_dir()
    assert str(made[0]) in err
    assert str(made[0]) not in out
    AnalysisResult.model_validate_json(out)


def test_rejection_exits_zero(make_clip: MakeClip, capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    clip = make_clip("c24.mp4", fps=24, frames=6)
    code, out, _ = _main(capsys, "analyse", str(clip), "--rules", str(RULES_PATH), "--out", str(tmp_path / "o"))
    assert code == 0
    result = AnalysisResult.model_validate_json(out)
    assert result.main_finding == "cannot_analyse"
    # 6 frames hold no swing either: every applicable reason, in check order (Story 2.7)
    assert [r.code for r in result.reasons] == ["fps_below_30", "no_swing"]
    assert [c.key for c in result.clip_checks] == ["view", "framing", "fps", "light", "swing"]


def test_undecodable_exits_zero(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    junk = tmp_path / "junk.mp4"
    junk.write_bytes(os.urandom(2048))
    code, out, _ = _main(capsys, "analyse", str(junk), "--rules", str(RULES_PATH), "--out", str(tmp_path / "o"))
    assert code == 0
    assert [r.code for r in AnalysisResult.model_validate_json(out).reasons] == ["undecodable"]


def test_bad_rules_exit_2(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    code, out, err = _main(capsys, "analyse", str(tmp_path / "x.mp4"), "--rules", str(LABELS_PATH))
    assert code == 2
    assert out == ""
    assert str(LABELS_PATH) in err
    assert "unknown section" in err


def test_missing_clip_exits_1(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    code, out, err = _main(capsys, "analyse", str(tmp_path / "x.mp4"), "--rules", str(RULES_PATH), "--out",
                           str(tmp_path / "o"))  # fmt: skip
    assert code == 1
    assert out == ""
    assert "x.mp4" in err


def test_unexpected_error_exits_1(
    make_clip: MakeClip, capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(*_: object, **__: object) -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr(cli, "analyse", boom)
    code, out, err = _main(capsys, "analyse", str(make_clip("a.mp4", fps=120, frames=4)), "--rules",
                           str(RULES_PATH), "--out", str(tmp_path / "o"))  # fmt: skip
    assert code == 1
    assert out == ""
    assert "boom" in err


def test_rules_path_precedence(
    make_clip: MakeClip, capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clip = str(make_clip("a.mp4", fps=120, frames=4))
    out_dir = str(tmp_path / "o")
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.chdir(empty)  # no config/rules.yaml here

    # nothing set, no default file in cwd -> RulesError
    assert _main(capsys, "analyse", clip, "--out", out_dir)[0] == 2
    # RULES_PATH beats the default
    monkeypatch.setenv("RULES_PATH", str(RULES_PATH))
    assert _main(capsys, "analyse", clip, "--out", out_dir)[0] == 0
    # the flag beats RULES_PATH
    monkeypatch.setenv("RULES_PATH", str(LABELS_PATH))
    assert _main(capsys, "analyse", clip, "--out", out_dir)[0] == 2
    assert _main(capsys, "analyse", clip, "--out", out_dir, "--rules", str(RULES_PATH))[0] == 0
    # the default is config/rules.yaml relative to the working directory
    monkeypatch.delenv("RULES_PATH")
    monkeypatch.chdir(REPO_ROOT)
    assert _main(capsys, "analyse", clip, "--out", out_dir)[0] == 0


def test_usage_error_without_subcommand(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as info:
        cli.main([])
    assert info.value.code == 2


ENGINE_ENV = ("RULES_PATH", "POSE_BACKEND", "MODELS_DIR", "EVENT_DETECTOR")


def _script() -> str:
    found = shutil.which("aicoach-engine", path=str(Path(sys.executable).parent))
    if found is None:
        pytest.fail("the aicoach-engine script is not installed; run `uv sync`")
    return found


def test_installed_script_prints_utf8_json(tmp_path: Path) -> None:
    # an undecodable clip loads no pose model (the only short-circuit), so the subprocess needs no MODELS_DIR
    clip = tmp_path / "junk.mp4"
    clip.write_bytes(os.urandom(4096))
    # a temp copy of the rule table whose rejection label has an em dash
    original = "label: Video could not be read"
    source = RULES_PATH.read_text(encoding="utf-8")
    assert source.count(original) == 1
    rules_dir = tmp_path / "rules"
    rules_dir.mkdir()
    rules_copy = rules_dir / "rules.yaml"
    rules_copy.write_text(source.replace(original, 'label: "Video could not be read — sorry"'), encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k not in ENGINE_ENV}
    env.update(TMP=str(tmp_path), TEMP=str(tmp_path), TMPDIR=str(tmp_path))
    run = subprocess.run([_script(), "analyse", str(clip), "--rules", str(rules_copy)],
                         capture_output=True, env=env, cwd=tmp_path, check=False)  # fmt: skip
    assert run.returncode == 0, run.stderr
    text = run.stdout.decode("utf-8")  # stdout is UTF-8 whatever the console code page
    result = AnalysisResult.model_validate_json(text)
    assert result.main_finding == "cannot_analyse"
    assert [(r.code, r.label) for r in result.reasons] == [("undecodable", "Video could not be read — sorry")]
    assert "—" in json.loads(text)["reasons"][0]["label"]
    assert json.loads(text)["reasons"][0]["detail"] == load_rules(rules_copy).reasons["undecodable"].detail
    made = [p for p in tmp_path.iterdir() if p.name.startswith("aicoach-")]
    assert len(made) == 1
    assert str(made[0]) in run.stderr.decode("utf-8", errors="replace")


def test_installed_script_bad_rules_exit_2(tmp_path: Path) -> None:
    env = {k: v for k, v in os.environ.items() if k not in ENGINE_ENV}
    run = subprocess.run([_script(), "analyse", "x.mp4", "--rules", str(LABELS_PATH)],
                         capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
                         cwd=tmp_path, check=False)  # fmt: skip
    assert run.returncode == 2
    assert run.stdout == ""
    assert "unknown section" in run.stderr
