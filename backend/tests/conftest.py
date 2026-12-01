"""Shared test fixtures.

Tests run against a temp-file SQLite database (aiosqlite) by default. Tests marked
`pg` run against Postgres and are skipped unless TEST_DATABASE_URL is set.
Tests marked `models` run the real pose model and are skipped unless MODELS_DIR
holds its file. Tests marked `eval` run the tuning split and are skipped unless
EVAL_DATA_DIR is set and MODELS_DIR holds the model file.
"""

import os
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.core import db, security
from app.core.settings import get_settings

CSRF = {"X-Requested-With": "aicoach"}


def _reset_caches() -> None:
    get_settings.cache_clear()
    db.get_sessionmaker.cache_clear()
    db.get_engine.cache_clear()
    security.reset_jwt_secret()


def _isolate_data(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Tests never touch the real DATA_DIR (`/data`, `D:/aicoach-data`) or a configured secret."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("JWT_SECRET", "")


MODEL_FILE = "pose_landmarker_full.task"  # the MANIFEST.yaml model the `models` tests run


def _models_present() -> bool:
    models_dir = os.environ.get("MODELS_DIR")
    return bool(models_dir) and (Path(models_dir) / MODEL_FILE).is_file()


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    skip_pg = None if os.environ.get("TEST_DATABASE_URL") else pytest.mark.skip(reason="TEST_DATABASE_URL not set")
    skip_models = (
        None if _models_present() else pytest.mark.skip(reason=f"MODELS_DIR does not hold {MODEL_FILE}")
    )
    skip_eval = None
    if not (os.environ.get("EVAL_DATA_DIR") or "").strip():
        skip_eval = pytest.mark.skip(reason="EVAL_DATA_DIR not set")
    elif skip_models is not None:
        skip_eval = skip_models
    for item in items:
        if skip_eval is not None and item.get_closest_marker("eval") is not None:
            item.add_marker(skip_eval)
        if skip_pg is not None and "pg" in item.keywords:
            item.add_marker(skip_pg)
        if skip_models is not None and item.get_closest_marker("models") is not None:
            item.add_marker(skip_models)


@pytest.fixture
def database_url(tmp_path: Path) -> str:
    return f"sqlite+aiosqlite:///{(tmp_path / 'test.db').as_posix()}"


@pytest.fixture
def app_env(monkeypatch: pytest.MonkeyPatch, database_url: str, tmp_path: Path) -> Iterator[None]:
    monkeypatch.setenv("DATABASE_URL", database_url)
    _isolate_data(monkeypatch, tmp_path)
    monkeypatch.setenv("APP_ENV", "local")
    # All tests run in mock mode; the real env and `.env` never decide it.
    monkeypatch.setenv("LLM_MODE", "mock")
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    _reset_caches()
    yield
    _reset_caches()


async def _client_for(database_url: str, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[AsyncClient]:
    monkeypatch.setenv("DATABASE_URL", database_url)
    _reset_caches()
    from app.main import create_app

    app = create_app()
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client
    _reset_caches()


@pytest.fixture
async def client(app_env: None, database_url: str, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[AsyncClient]:
    """App client on SQLite, with the lifespan (Alembic upgrade) run first."""
    async for c in _client_for(database_url, monkeypatch):
        yield c


@pytest.fixture
async def pg_client(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> AsyncIterator[AsyncClient]:
    """App client on the Postgres from TEST_DATABASE_URL (a scratch database on the Compose `db`)."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL not set")
    _isolate_data(monkeypatch, tmp_path)
    monkeypatch.setenv("LLM_MODE", "mock")
    async for c in _client_for(url, monkeypatch):
        yield c


def signup_body(**overrides: object) -> dict[str, object]:
    """A valid sign-up body; pass a field to change it, or `field=MISSING` to drop it."""
    from app.modules.identity.consent import CONSENT_VERSION

    body: dict[str, object] = {
        "email": " Rory@Example.COM ",
        "password": "hunter22",
        "consent": True,
        "consent_version": CONSENT_VERSION,
    }
    body.update(overrides)
    return {k: v for k, v in body.items() if v is not MISSING}


MISSING = object()
