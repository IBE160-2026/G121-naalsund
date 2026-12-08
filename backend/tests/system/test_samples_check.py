"""Demo startup check for the bundled sample clips (Story 8.1, AR-3): a log line only, no rows."""

import logging
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.settings import Settings
from app.modules.system import samples

SAMPLES_LOGGER = "app"


def _lines(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [
        r
        for r in caplog.records
        if r.name == SAMPLES_LOGGER and r.getMessage().startswith(("event=samples_found", "event=samples_missing"))
    ]


def _settings(app_env: str) -> Settings:
    return Settings(APP_ENV=app_env)  # type: ignore[arg-type]


def test_demo_lists_clips_sorted_case_insensitive(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    for name in ("a.mp4", "B.MOV", "README.md", ".gitkeep"):
        (tmp_path / name).write_bytes(b"x")
    (tmp_path / "folder.mp4").mkdir()  # a folder named like a clip is not a clip
    caplog.set_level(logging.INFO)

    samples.log_bundled_samples(_settings("demo"), tmp_path)

    [line] = _lines(caplog)
    assert line.levelno == logging.INFO
    assert line.getMessage() == "event=samples_found count=2 files=B.MOV,a.mp4"


@pytest.mark.parametrize("state", ["empty", "gitkeep_only", "missing"])
def test_demo_without_clips_warns(tmp_path: Path, caplog: pytest.LogCaptureFixture, state: str) -> None:
    samples_dir = tmp_path / "samples"
    if state != "missing":
        samples_dir.mkdir()
    if state == "gitkeep_only":
        (samples_dir / ".gitkeep").write_bytes(b"")
    caplog.set_level(logging.INFO)

    samples.log_bundled_samples(_settings("demo"), samples_dir)

    [line] = _lines(caplog)
    assert line.levelno == logging.WARNING
    assert line.getMessage() == f"event=samples_missing dir={samples_dir.as_posix()}"


def test_demo_unreadable_dir_warns_and_never_raises(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(self: Path) -> object:
        raise PermissionError("denied")

    monkeypatch.setattr(Path, "iterdir", refuse)
    caplog.set_level(logging.INFO)

    samples.log_bundled_samples(_settings("demo"), tmp_path)

    [line] = _lines(caplog)
    assert line.levelno == logging.WARNING
    assert line.getMessage().startswith("event=samples_missing ")


def test_samples_file_is_a_file_not_a_dir(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    not_a_dir = tmp_path / "samples"
    not_a_dir.write_bytes(b"x")
    caplog.set_level(logging.INFO)

    samples.log_bundled_samples(_settings("demo"), not_a_dir)

    [line] = _lines(caplog)
    assert line.levelno == logging.WARNING


def test_local_logs_nothing(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    (tmp_path / "a.mp4").write_bytes(b"x")
    caplog.set_level(logging.DEBUG)

    samples.log_bundled_samples(_settings("local"), tmp_path)

    assert _lines(caplog) == []


def test_default_dir_is_the_compose_mount() -> None:
    assert samples.SAMPLES_DIR == Path("/app/samples")


def test_the_check_reads_no_models() -> None:
    source = Path(samples.__file__).read_text(encoding="utf-8")
    for forbidden in ("app.modules.swings", "app.modules.identity", "app.core.db", "sqlalchemy"):
        assert forbidden not in source, forbidden


async def _row_counts(database_url: str) -> dict[str, int]:
    engine = create_async_engine(database_url)
    try:
        async with engine.connect() as conn:
            return {
                table: (await conn.execute(text(f"SELECT COUNT(*) FROM {table}"))).scalar_one()
                for table in ("users", "clips", "analyses")
            }
    finally:
        await engine.dispose()


@pytest.mark.parametrize("env_value", ["demo", "local"])
async def test_app_start_logs_samples_only_in_demo_and_writes_no_rows(
    app_env: None,
    database_url: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    env_value: str,
) -> None:
    from app.core.settings import get_settings
    from app.main import create_app

    samples_dir = tmp_path / "samples"
    samples_dir.mkdir()
    (samples_dir / "ee-01.mp4").write_bytes(b"x")
    (samples_dir / "README.md").write_text("samples", encoding="utf-8")
    monkeypatch.setattr(samples, "SAMPLES_DIR", samples_dir)
    monkeypatch.setenv("APP_ENV", env_value)
    get_settings.cache_clear()
    caplog.set_level(logging.INFO)

    app = create_app(start_worker=False)
    async with app.router.lifespan_context(app):
        pass

    lines = [r.getMessage() for r in _lines(caplog)]
    if env_value == "demo":
        assert lines == ["event=samples_found count=1 files=ee-01.mp4"]
    else:
        assert lines == []
    # The migrations made the tables; the check seeded nothing into them.
    assert await _row_counts(database_url) == {"users": 0, "clips": 0, "analyses": 0}
