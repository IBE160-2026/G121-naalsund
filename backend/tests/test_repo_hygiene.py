"""Repo hygiene (Story 5.8): swing clips and `.env` never land in git, and the test DATA_DIR lives
outside the repository. Skipped when `git` is not on PATH or the repo root is not a work tree."""

import shutil
import subprocess
from pathlib import Path

import pytest

from app.core.settings import get_settings

REPO_ROOT = Path(__file__).resolve().parents[2]
CLIP_SUFFIXES = (".mp4", ".mov")


def _git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], check=False, cwd=REPO_ROOT, capture_output=True, text=True, encoding="utf-8")


@pytest.fixture(scope="module")
def work_tree() -> Path:
    if shutil.which("git") is None:
        pytest.skip("git is not on PATH")
    inside = _git("rev-parse", "--is-inside-work-tree")
    top = _git("rev-parse", "--show-toplevel")
    if inside.returncode != 0 or inside.stdout.strip() != "true" or top.returncode != 0:
        pytest.skip("the repository root is not a git work tree")
    if Path(top.stdout.strip()).resolve() != REPO_ROOT:
        pytest.skip("the repository root is not the top of a git work tree")
    return REPO_ROOT


def test_only_samples_hold_committed_clips(work_tree: Path) -> None:
    listed = _git("-c", "core.quotepath=off", "ls-files", "-z")
    assert listed.returncode == 0, listed.stderr
    clips = [p for p in listed.stdout.split("\0") if p.lower().endswith(CLIP_SUFFIXES)]
    assert [p for p in clips if not p.startswith("samples/")] == []


@pytest.mark.parametrize(
    "path", ["data/users/x/clips/y/original.mp4", "data/users/x/analyses/y/keyframes/top.jpg", ".env"]
)
def test_player_data_and_env_are_ignored(work_tree: Path, path: str) -> None:
    assert _git("check-ignore", "-q", path).returncode == 0, path


def test_the_ignore_check_is_not_vacuous(work_tree: Path) -> None:
    # By the patterns alone (`--no-index`: tracked or not), a sample clip, the backend code and
    # `.env.example` are not ignored (check-ignore exits 1).
    for path in ("samples/swing.mp4", "backend/app/main.py", ".env.example"):
        assert _git("check-ignore", "-q", "--no-index", path).returncode == 1, path


def test_the_test_data_dir_is_a_temp_folder_outside_the_repo(
    app_env: None, tmp_path_factory: pytest.TempPathFactory
) -> None:
    data_dir = Path(get_settings().DATA_DIR).resolve()
    assert not data_dir.is_relative_to(REPO_ROOT)
    assert data_dir.is_relative_to(tmp_path_factory.getbasetemp().resolve())
