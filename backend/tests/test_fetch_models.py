"""Story 2.5: build-time model fetch (scripts/fetch_models.py); file:// URLs, no network."""

from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).parents[1] / "scripts" / "fetch_models.py"


@pytest.fixture(scope="module")
def fetch_models() -> ModuleType:
    spec = importlib.util.spec_from_file_location("fetch_models", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _setup(tmp_path: Path, sha: str) -> tuple[Path, Path, Path]:
    source = tmp_path / "src" / "model.task"
    source.parent.mkdir()
    source.write_bytes(b"model bytes")
    manifest = tmp_path / "MANIFEST.yaml"
    manifest.write_text(
        f"models:\n  - name: m\n    file: model.task\n    url: {source.as_uri()}\n    sha256: {sha}\n"
        "    licence: Apache-2.0\n",
        encoding="utf-8",
    )
    return source, manifest, tmp_path / "dest"


def test_sha_mismatch_fails_and_leaves_nothing(fetch_models: ModuleType, tmp_path: Path) -> None:
    _, manifest, dest = _setup(tmp_path, "ab" * 32)
    assert fetch_models.main(["--manifest", str(manifest), "--dest", str(dest)]) == 1
    assert list(dest.iterdir()) == []  # no target, no .part


def test_matching_sha_writes_the_file(fetch_models: ModuleType, tmp_path: Path) -> None:
    _, manifest, dest = _setup(tmp_path, hashlib.sha256(b"model bytes").hexdigest())
    assert fetch_models.main(["--manifest", str(manifest), "--dest", str(dest)]) == 0
    assert (dest / "model.task").read_bytes() == b"model bytes"
    assert [p.name for p in dest.iterdir()] == ["model.task"]


def test_existing_correct_file_is_kept(fetch_models: ModuleType, tmp_path: Path) -> None:
    source, manifest, dest = _setup(tmp_path, hashlib.sha256(b"model bytes").hexdigest())
    dest.mkdir()
    (dest / "model.task").write_bytes(b"model bytes")
    source.unlink()  # a re-download would fail
    assert fetch_models.main(["--manifest", str(manifest), "--dest", str(dest)]) == 0
    assert (dest / "model.task").read_bytes() == b"model bytes"
