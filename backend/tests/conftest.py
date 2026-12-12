"""Shared test fixtures.

Tests run against a temp-file SQLite database (aiosqlite) by default. Tests marked
`pg` run against Postgres and are skipped unless TEST_DATABASE_URL is set.
Tests marked `models` run the real pose model and are skipped unless MODELS_DIR
holds its file. Tests marked `eval` run the tuning split and are skipped unless
EVAL_DATA_DIR is set and MODELS_DIR holds the model file. Tests marked `llm` call the
real OpenRouter model and are skipped unless the `-m` expression selects `llm` and
`OPENROUTER_API_KEY` (real environment or `.env`) is set (D3); the key is never printed.
"""

import os
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi import FastAPI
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


def _llm_selected(config: pytest.Config) -> bool:
    """Whether `-m` explicitly selects `llm`: true for a test with only the `llm` marker, false for one
    with no marker (so `-m "not pg"` never turns real-model calls on)."""
    from _pytest.mark.expression import Expression

    markexpr = (config.getoption("markexpr", default="") or "").strip()
    if not markexpr:
        return False
    expr = Expression.compile(markexpr)
    only_llm = expr.evaluate(lambda name, /, **kwargs: name == "llm" and not kwargs)
    no_marker = expr.evaluate(lambda name, /, **kwargs: False)
    return only_llm and not no_marker


def _llm_skip(config: pytest.Config) -> pytest.MarkDecorator | None:
    if not _llm_selected(config):
        return pytest.mark.skip(reason="llm tests run only with -m llm")
    from app.core.settings import Settings

    if not (Settings().OPENROUTER_API_KEY or "").strip():
        return pytest.mark.skip(reason="OPENROUTER_API_KEY not set")
    return None


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    skip_llm = _llm_skip(config)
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
        if skip_llm is not None and item.get_closest_marker("llm") is not None:
            item.add_marker(skip_llm)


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


async def _app_for(database_url: str, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[FastAPI]:
    """The app with its lifespan (JWT secret, Alembic upgrade) running."""
    monkeypatch.setenv("DATABASE_URL", database_url)
    _reset_caches()
    from app.main import create_app

    # The analysis worker has its own tests: API tests never spawn engines.
    app = create_app(start_worker=False)
    async with app.router.lifespan_context(app):
        yield app
    _reset_caches()


def _http_client(app: FastAPI) -> AsyncClient:
    """A client with its own cookie jar for this app."""
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def _client_for(database_url: str, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[AsyncClient]:
    async for app in _app_for(database_url, monkeypatch):
        async with _http_client(app) as client:
            yield client


@pytest.fixture
async def api_app(app_env: None, database_url: str, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[FastAPI]:
    """The app on SQLite, with the lifespan (Alembic upgrade) run first. `client` and
    `player_client` share it, so they see one database."""
    async for app in _app_for(database_url, monkeypatch):
        yield app


@pytest.fixture
async def client(api_app: FastAPI) -> AsyncIterator[AsyncClient]:
    """Signed-out app client on SQLite."""
    async with _http_client(api_app) as c:
        yield c


PlayerClient = Callable[..., Awaitable[AsyncClient]]


@pytest.fixture
async def player_client(api_app: FastAPI) -> AsyncIterator[PlayerClient]:
    """Factory for signed-in players (FR-2 isolation tests): `await player_client(email=None)`.

    Each call signs up through `POST /api/auth/signup` (with consent) under a unique email unless
    one is given, and returns a client with its own cookie jar on the same app and database.
    All clients are closed at teardown.
    """
    clients: list[AsyncClient] = []

    async def make(email: str | None = None) -> AsyncClient:
        c = _http_client(api_app)
        clients.append(c)
        address = email if email is not None else f"player-{uuid4().hex[:12]}@example.com"
        response = await c.post("/api/auth/signup", json=signup_body(email=address), headers=CSRF)
        assert response.status_code == 201, response.text
        assert c.cookies.get(security.SESSION_COOKIE), "sign-up did not set the session cookie"
        return c

    yield make
    for c in clients:
        await c.aclose()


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


# --- Synthetic upload clips (Story 3.2) -----------------------------------------------------


def _ffmpeg(*args: str) -> None:
    import subprocess

    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *args], check=True, capture_output=True)


@pytest.fixture(scope="session")
def clip_files(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """Small ffmpeg-built clips for upload tests: `mp4_4s`, `mov_4s`, `mp4_16s`, `audio_mp4`, `text`.

    Skips when ffmpeg or ffprobe is not on PATH (the upload route needs ffprobe).
    """
    import shutil

    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        pytest.skip("ffmpeg/ffprobe is not on PATH")
    folder = tmp_path_factory.mktemp("upload-clips")
    video = ["-f", "lavfi", "-i", "testsrc=s=64x48:r=10", "-c:v", "libx264", "-pix_fmt", "yuv420p"]
    clips = {
        "mp4_4s": folder / "a.mp4",
        "mov_4s": folder / "b.mov",
        "mp4_16s": folder / "c.mp4",
        "audio_mp4": folder / "d.mp4",
        "text": folder / "e.txt",
    }
    _ffmpeg(*video, "-t", "4", str(clips["mp4_4s"]))
    _ffmpeg(*video, "-t", "4", "-f", "mov", str(clips["mov_4s"]))
    _ffmpeg(*video, "-t", "16", str(clips["mp4_16s"]))
    _ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-c:a", "aac", str(clips["audio_mp4"]))
    clips["text"].write_text("this is not a video\n" * 50, encoding="utf-8")
    return clips
