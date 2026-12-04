"""FileStore path rules, the startup orphan sweep and the account-delete file purge (Story 3.2, AR-15, AR-19)."""

import logging
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select

from app.core import db, security
from app.core.files import FileStore, get_file_store
from app.core.settings import get_settings
from app.modules.swings import service as swings_service
from app.modules.swings import startup
from app.modules.swings.models import Analysis, Clip
from tests.conftest import CSRF, PlayerClient


def _user_id(client: AsyncClient) -> UUID:
    return UUID(security.decode_session_token(client.cookies[security.SESSION_COOKIE])["sub"])


# --- FileStore path rules ------------------------------------------------------------------------


def test_paths_are_built_from_ids_only(tmp_path: Path) -> None:
    store = FileStore(tmp_path)
    user_id, clip_id = uuid4(), uuid4()
    assert store.clip_original(user_id, clip_id, "mp4") == (
        tmp_path / "users" / str(user_id) / "clips" / str(clip_id) / "original.mp4"
    )
    assert store.clip_original(user_id, clip_id, "mov").name == "original.mov"
    assert store.user_dir(user_id) == tmp_path / "users" / str(user_id)
    temp = store.new_upload_temp()
    assert temp.parent == tmp_path / "tmp" / "uploads" and temp.suffix == ".part" and not temp.exists()
    UUID(temp.stem)


@pytest.mark.parametrize("ext", ["MP4", "avi", "", "mp4/../x"])
def test_only_lowercase_mp4_or_mov(tmp_path: Path, ext: str) -> None:
    with pytest.raises(ValueError):
        FileStore(tmp_path).clip_original(uuid4(), uuid4(), ext)


def test_ids_must_be_uuids(tmp_path: Path) -> None:
    store = FileStore(tmp_path)
    with pytest.raises(TypeError):
        store.user_dir("../system")  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        store.clip_original(uuid4(), "x", "mp4")  # type: ignore[arg-type]


def test_never_touches_system_or_the_roots(tmp_path: Path) -> None:
    store = FileStore(tmp_path)
    secret = tmp_path / "system" / "jwt_secret"
    secret.parent.mkdir(parents=True)
    secret.write_text("s", encoding="utf-8")
    for path in (secret, secret.parent, tmp_path, store.users_root, store.tmp_root, store.users_root / ".." / "system"):
        with pytest.raises(ValueError):
            store.delete_tree(path)
        with pytest.raises(ValueError):
            store.delete_file(path)
    temp = store.new_upload_temp()
    temp.write_bytes(b"x")
    with pytest.raises(ValueError):
        store.move_in(temp, tmp_path / "system" / "x")
    with pytest.raises(ValueError):
        store.move_in(temp, store.tmp_root / "elsewhere")
    assert secret.read_text(encoding="utf-8") == "s"


def test_move_in_and_delete(tmp_path: Path) -> None:
    store = FileStore(tmp_path)
    temp = store.new_upload_temp()
    temp.write_bytes(b"clip")
    dest = store.clip_original(uuid4(), uuid4(), "mp4")
    store.move_in(temp, dest)
    assert dest.read_bytes() == b"clip" and not temp.exists()
    store.delete_file(dest)
    store.delete_file(dest)  # missing is fine
    store.delete_tree(dest.parent)
    store.delete_tree(dest.parent)  # missing is fine
    assert not dest.parent.exists()


# --- Startup sweep ---------------------------------------------------------------------------------


async def _first_ids() -> tuple[UUID, UUID]:
    async with db.get_sessionmaker()() as session:
        clip = (await session.scalars(select(Clip))).one()
        analysis = (await session.scalars(select(Analysis))).one()
    return clip.id, analysis.id


async def test_startup_sweep_removes_orphans_only(
    player_client: PlayerClient, clip_files: dict[str, Path], caplog: pytest.LogCaptureFixture
) -> None:
    player = await player_client()
    user_id = _user_id(player)
    response = await player.post(
        "/api/clips", files={"file": ("s.mp4", clip_files["mp4_4s"].read_bytes(), "video/mp4")}, headers=CSRF
    )
    assert response.status_code == 201
    clip_id, analysis_id = await _first_ids()

    root = Path(get_settings().DATA_DIR)
    user_dir = root / "users" / str(user_id)
    kept = [
        user_dir / "clips" / str(clip_id) / "original.mp4",
        user_dir / "analyses" / str(analysis_id) / "keyframes" / "top.jpg",
        root / "tmp" / str(analysis_id) / "scratch.bin",
        root / "system" / "jwt_secret",
        root / "system" / "other" / "file",
    ]
    orphans = [
        root / "users" / str(uuid4()) / "clips" / "x" / "original.mp4",
        root / "users" / "not-a-uuid" / "f",
        root / "users" / "stray-file",
        user_dir / "clips" / str(uuid4()) / "original.mp4",
        user_dir / "analyses" / str(uuid4()) / "keyframes" / "top.jpg",
        root / "tmp" / "uploads" / "x.part",
        root / "tmp" / str(uuid4()) / "scratch.bin",
        root / "tmp" / "unknown" / "f",
    ]
    for path in kept + orphans:
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_bytes(b"x")
    caplog.set_level(logging.INFO)

    await startup.run_startup_sweep()

    for path in kept:
        assert path.exists(), path
    for path in orphans:
        assert not path.exists(), path
    assert not (root / "users" / "not-a-uuid").exists()
    assert not (root / "tmp" / "unknown").exists()
    assert (root / "tmp" / "uploads").is_dir()  # the folder stays, its leftovers go
    assert "event=startup_sweep outcome=done removed=8" in caplog.text


async def test_a_failed_sweep_delete_is_logged_and_skipped(
    api_app: object, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    root = Path(get_settings().DATA_DIR)
    first = root / "users" / str(uuid4()) / "f"
    second = root / "tmp" / "uploads" / "y.part"
    for path in (first, second):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")
    real = FileStore.delete_tree

    def flaky(store: FileStore, path: Path) -> None:
        if path == first.parent:
            raise PermissionError("locked")
        real(store, path)

    monkeypatch.setattr(FileStore, "delete_tree", flaky)
    caplog.set_level(logging.INFO)

    await startup.run_startup_sweep()

    assert first.exists() and not second.exists()
    assert "event=startup_sweep outcome=delete_failed exc=PermissionError" in caplog.text
    assert "removed=1" in caplog.text


async def test_the_app_start_runs_the_sweep(app_env: None, database_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.conftest import _app_for

    leftover = Path(get_settings().DATA_DIR) / "tmp" / "uploads" / "old.part"
    leftover.parent.mkdir(parents=True)
    leftover.write_bytes(b"x")
    async for _ in _app_for(database_url, monkeypatch):
        assert not leftover.exists()


# --- Account delete purges the files ----------------------------------------------------------------


async def _upload_one(player: AsyncClient, clip_files: dict[str, Path]) -> Path:
    response = await player.post(
        "/api/clips", files={"file": ("s.mp4", clip_files["mp4_4s"].read_bytes(), "video/mp4")}, headers=CSRF
    )
    assert response.status_code == 201
    return get_file_store().user_dir(_user_id(player))


async def _row_counts(user_id: UUID) -> tuple[int, int]:
    async with db.get_sessionmaker()() as session:
        clips = await session.scalar(select(func.count()).select_from(Clip).where(Clip.user_id == user_id))
        analyses = await session.scalar(select(func.count()).select_from(Analysis).where(Analysis.user_id == user_id))
    return clips or 0, analyses or 0


async def test_delete_account_purges_the_player_folder(
    player_client: PlayerClient, clip_files: dict[str, Path], caplog: pytest.LogCaptureFixture
) -> None:
    player = await player_client()
    other = await player_client()
    user_id = _user_id(player)
    folder = await _upload_one(player, clip_files)
    other_folder = await _upload_one(other, clip_files)
    assert folder.is_dir()
    assert (await player.get("/api/me")).json()["clips_count"] == 1
    caplog.set_level(logging.INFO)

    assert (await player.delete("/api/me", headers=CSRF)).status_code == 204

    assert not folder.exists()
    assert other_folder.is_dir()
    assert await _row_counts(user_id) == (0, 0)  # SQLite cascade (PRAGMA foreign_keys=ON)
    assert f"event=purge_user_files outcome=purged user_id={user_id}" in caplog.text


async def test_a_failed_purge_still_deletes_the_account_and_the_next_start_sweeps_it(
    player_client: PlayerClient,
    clip_files: dict[str, Path],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    player = await player_client(email="locked@example.com")
    user_id = _user_id(player)
    folder = await _upload_one(player, clip_files)

    def locked(_: FileStore, __: Path) -> None:
        raise PermissionError("[WinError 32] The process cannot access the file: " + str(folder))

    monkeypatch.setattr(FileStore, "delete_tree", locked)
    caplog.set_level(logging.INFO)

    assert (await player.delete("/api/me", headers=CSRF)).status_code == 204

    assert folder.is_dir()
    assert await _row_counts(user_id) == (0, 0)
    lines = [r.getMessage() for r in caplog.records if r.name == "app.swings"]
    assert lines == [f"event=purge_user_files outcome=failed user_id={user_id} exc=PermissionError"]
    assert "locked@example.com" not in caplog.text and "WinError" not in caplog.text

    monkeypatch.undo()
    await startup.run_startup_sweep()
    assert not folder.exists()


def test_purge_of_a_player_without_files_is_quiet(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    get_settings.cache_clear()
    try:
        swings_service.purge_user_files(uuid4())
    finally:
        get_settings.cache_clear()
