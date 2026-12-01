"""Pose model files (AD-13): read from `MODELS_DIR`, checked against the manifest.

The committed `backend/models/MANIFEST.yaml` is the SHA-256 source of truth. The
engine never downloads a model, never touches the network and keeps no cache:
a missing manifest entry, a missing file or a checksum mismatch raises
`ModelFileError` naming the file and the manifest.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import yaml

__all__ = ["DEFAULT_MANIFEST", "ModelFileError", "load_model_bytes", "manifest_sha256", "model_path"]

# backend/engine/src/aicoach_engine/models.py -> backend/models/MANIFEST.yaml
# (in the image: /app/engine/src/aicoach_engine/models.py -> /app/models/MANIFEST.yaml)
DEFAULT_MANIFEST = Path(__file__).resolve().parents[3] / "models" / "MANIFEST.yaml"


class ModelFileError(RuntimeError):
    """A pose model file is not listed, missing or does not match its SHA-256."""


@dataclass(frozen=True)
class _Entry:
    name: str
    file: str
    sha256: str


def _entry(name: str, manifest: Path) -> _Entry:
    try:
        data = yaml.safe_load(manifest.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ModelFileError(f"cannot read the model manifest {manifest}: {exc}") from exc
    except yaml.YAMLError as exc:
        raise ModelFileError(f"the model manifest {manifest} is not valid YAML: {exc}") from exc
    models = data.get("models") if isinstance(data, dict) else None
    for item in models or []:
        if isinstance(item, dict) and item.get("name") == name:
            file, sha = item.get("file"), item.get("sha256")
            if not isinstance(file, str) or not isinstance(sha, str):
                raise ModelFileError(f"model {name!r} in {manifest} has no file or sha256")
            return _Entry(name=name, file=file, sha256=sha.strip().lower())
    raise ModelFileError(f"model {name!r} is not listed in the model manifest {manifest}")


def _read_verified(name: str, models_dir: str | Path, manifest: str | Path) -> tuple[Path, bytes]:
    manifest = Path(manifest)
    entry = _entry(name, manifest)
    path = Path(models_dir) / entry.file
    if not path.is_file():
        raise ModelFileError(
            f"model file {entry.file} is missing from MODELS_DIR {Path(models_dir)} "
            f"(listed in the model manifest {manifest}; it is fetched when the backend image is built)"
        )
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != entry.sha256:
        raise ModelFileError(
            f"model file {path} does not match its SHA-256 in the model manifest {manifest} "
            f"(expected {entry.sha256}, got {digest})"
        )
    return path, data


def load_model_bytes(name: str, models_dir: str | Path, manifest: str | Path = DEFAULT_MANIFEST) -> bytes:
    """The bytes of manifest entry `name`, read from `models_dir` and SHA-256 checked."""
    return _read_verified(name, models_dir, manifest)[1]


def model_path(name: str, models_dir: str | Path, manifest: str | Path = DEFAULT_MANIFEST) -> Path:
    """The path of manifest entry `name` in `models_dir`, after the same checks."""
    return _read_verified(name, models_dir, manifest)[0]


def manifest_sha256(name: str, manifest: str | Path = DEFAULT_MANIFEST) -> str:
    """The SHA-256 the manifest lists for entry `name` (the file itself is not read)."""
    return _entry(name, Path(manifest)).sha256
