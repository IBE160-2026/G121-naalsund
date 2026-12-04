"""Startup orphan sweep (AR-15): runs once in the app lifespan, after the migrations.

It walks only `DATA_DIR/users/` and `DATA_DIR/tmp/`, never `DATA_DIR/system/`:

- `users/<name>`: removed unless `<name>` is the UUID of an existing user;
- `users/<uid>/clips/<name>` and `users/<uid>/analyses/<name>`: removed unless `<name>` is the UUID
  of an existing clip / analysis;
- `tmp/uploads/*`: every leftover temp upload is removed (no upload runs at startup);
- `tmp/<name>`: removed unless `<name>` is the UUID of an existing analysis (engine scratch).

A failed delete is logged and skipped; the next start tries again.

Then `fail_running_analyses` (Story 3.4) turns the `running` rows a stopped process left behind into
`failed` / `restart`, before the worker starts.
"""

import logging
from pathlib import Path
from uuid import UUID

from app.core.db import get_sessionmaker, utcnow
from app.core.files import FileStore, get_file_store
from app.modules.swings import repo_system
from app.modules.swings.models import AnalysisError

log = logging.getLogger("app.swings")


def _as_uuid(name: str) -> UUID | None:
    try:
        value = UUID(name)
    except ValueError:
        return None
    # Only the canonical form: a folder FileStore wrote is always `str(uuid)`.
    return value if str(value) == name else None


def _known(path: Path, ids: set[UUID]) -> bool:
    value = _as_uuid(path.name)
    return value is not None and value in ids and path.is_dir() and not path.is_symlink()


def _entries(folder: Path) -> list[Path]:
    try:
        return sorted(folder.iterdir()) if folder.is_dir() and not folder.is_symlink() else []
    except OSError as exc:
        log.warning("event=startup_sweep outcome=list_failed exc=%s", type(exc).__name__)
        return []


def _remove(store: FileStore, path: Path) -> int:
    try:
        store.delete_tree(path)
    except OSError as exc:
        log.warning("event=startup_sweep outcome=delete_failed exc=%s", type(exc).__name__)
        return 0
    return 1


def sweep(store: FileStore, user_ids: set[UUID], clip_ids: set[UUID], analysis_ids: set[UUID]) -> int:
    """Remove every orphan under `users/` and `tmp/`; returns how many entries were removed."""
    removed = 0
    for user_path in _entries(store.users_root):
        if not _known(user_path, user_ids):
            removed += _remove(store, user_path)
            continue
        for sub, ids in (("clips", clip_ids), ("analyses", analysis_ids)):
            for path in _entries(user_path / sub):
                if not _known(path, ids):
                    removed += _remove(store, path)
    for path in _entries(store.tmp_root):
        if path.name == "uploads" and path.is_dir() and not path.is_symlink():
            for leftover in _entries(path):
                removed += _remove(store, leftover)
        elif not _known(path, analysis_ids):
            removed += _remove(store, path)
    return removed


async def run_startup_sweep() -> None:
    """Read the existing IDs in an own session, then sweep the file tree."""
    async with get_sessionmaker()() as session:
        user_ids, clip_ids, analysis_ids = await repo_system.list_ids_for_sweep(session)
    removed = sweep(get_file_store(), user_ids, clip_ids, analysis_ids)
    log.info("event=startup_sweep outcome=done removed=%d", removed)


async def fail_running_analyses() -> int:
    """Turn every analysis left `running` by the last process into `failed` / `restart` (AR-16).

    Runs after the orphan sweep and before the worker starts, so no job of this process is running.
    Each failed row's engine scratch `tmp/{analysis_id}/` is deleted. A failed delete is only logged:
    the leftover folder is removed when the analysis is retried (the worker deletes stale scratch at
    run start) or when the analysis is deleted. Returns how many rows were failed.
    """
    async with get_sessionmaker()() as session:
        failed = await repo_system.fail_running_on_startup(session, utcnow())
        await session.commit()
    store = get_file_store()
    for analysis_id, step in failed:
        log.warning(
            "event=analysis_failed analysis_id=%s error=%s step=%s exc=none",
            analysis_id,
            AnalysisError.RESTART.value,
            step or "none",
        )
        try:
            store.delete_tree(store.scratch_dir(analysis_id))
        except OSError as exc:
            log.warning("event=analysis_cleanup outcome=failed analysis_id=%s exc=%s", analysis_id, type(exc).__name__)
    return len(failed)
