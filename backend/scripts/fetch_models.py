"""Fetch the pose model files listed in models/MANIFEST.yaml (AD-13). Build time only.

    python scripts/fetch_models.py [--manifest models/MANIFEST.yaml] [--dest models]

Downloads every manifest entry into `--dest`, checks its SHA-256 and exits 1 on
any mismatch or download error (the image build then fails). A file already in
`--dest` with the right SHA-256 is kept. The engine itself never downloads.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
DEFAULT_MANIFEST = HERE.parent / "models" / "MANIFEST.yaml"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(manifest: Path, dest: Path) -> list[str]:
    entries = (yaml.safe_load(manifest.read_text(encoding="utf-8")) or {}).get("models") or []
    dest.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    for entry in entries:
        name, file, url, sha = entry["name"], entry["file"], entry["url"], str(entry["sha256"]).lower()
        target = dest / file
        if target.is_file() and _sha256(target) == sha:
            print(f"{name}: {file} already present, SHA-256 ok")
            continue
        part = target.with_name(target.name + ".part")
        try:
            with urllib.request.urlopen(url, timeout=120) as response, part.open("wb") as out:
                while chunk := response.read(1 << 20):
                    out.write(chunk)
        except OSError as exc:
            part.unlink(missing_ok=True)
            errors.append(f"{name}: download of {url} failed: {exc}")
            continue
        got = _sha256(part)
        if got != sha:
            part.unlink(missing_ok=True)
            errors.append(f"{name}: SHA-256 mismatch for {file} (manifest {manifest}: {sha}, downloaded {got})")
            continue
        part.replace(target)
        print(f"{name}: fetched {file}, SHA-256 ok")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--dest", type=Path, default=DEFAULT_MANIFEST.parent)
    args = parser.parse_args(argv)
    errors = fetch(args.manifest, args.dest)
    for error in errors:
        print(f"fetch_models: {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
