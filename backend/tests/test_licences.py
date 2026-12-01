"""Licence guard (Story 2.5, AD-13): no AGPL YOLO / ultralytics, no non-commercial models."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest
import yaml

BACKEND_DIR = Path(__file__).parents[1]
LOCK = BACKEND_DIR / "uv.lock"
MANIFEST = BACKEND_DIR / "models" / "MANIFEST.yaml"

BANNED_PACKAGE = re.compile(r"^(ultralytics|yolo)", re.IGNORECASE)
BANNED_LICENCE = re.compile(r"agpl|non-?commercial|(?<![a-z0-9])nc(?![a-z0-9])", re.IGNORECASE)


def banned_packages(lock_text: str) -> list[str]:
    packages = tomllib.loads(lock_text).get("package", [])
    return [p["name"] for p in packages if BANNED_PACKAGE.match(p["name"])]


def banned_licences(manifest_text: str) -> list[str]:
    models = (yaml.safe_load(manifest_text) or {}).get("models") or []
    return [f"{m['name']}: {m.get('licence')}" for m in models if BANNED_LICENCE.search(str(m.get("licence", "")))]


def test_lock_has_no_ultralytics_or_yolo() -> None:
    assert banned_packages(LOCK.read_text(encoding="utf-8")) == []


def test_manifest_has_no_agpl_or_non_commercial_model() -> None:
    text = MANIFEST.read_text(encoding="utf-8")
    assert yaml.safe_load(text)["models"], "the manifest lists no models"
    assert all(m.get("licence") for m in yaml.safe_load(text)["models"]), "every model names its licence"
    assert banned_licences(text) == []


@pytest.mark.parametrize("name", ["ultralytics", "Ultralytics-thop", "yolov5", "yolo-pose", "YOLOX"])
def test_guard_catches_banned_packages(name: str) -> None:
    lock = f'version = 1\n\n[[package]]\nname = "numpy"\nversion = "2.0"\n\n[[package]]\nname = "{name}"\nversion = "1.0"\n'
    assert banned_packages(lock) == [name]


@pytest.mark.parametrize(
    "licence", ["AGPL-3.0", "agpl-3.0-only", "CC-BY-NC-4.0", "CC BY-NC-SA 4.0", "Non-commercial research", "noncommercial", "NC"]
)
def test_guard_catches_banned_licences(licence: str) -> None:
    manifest = f"models:\n  - name: bad\n    file: bad.onnx\n    licence: {licence}\n"
    assert banned_licences(manifest) == [f"bad: {licence}"]


@pytest.mark.parametrize("licence", ["Apache-2.0", "MIT", "BSD-3-Clause", "CC-BY-4.0"])
def test_guard_allows_commercial_licences(licence: str) -> None:
    manifest = f"models:\n  - name: ok\n    file: ok.task\n    licence: {licence}\n"
    assert banned_licences(manifest) == []
