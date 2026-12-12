"""JWT secret: generated once, persisted, reused; known defaults refused; never logged (AR-22, AD-4, AR-31)."""

import logging
import sqlite3
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.core import security
from app.core.settings import Settings, get_settings
from tests.conftest import CSRF, _reset_caches, signup_body


async def _start_and_signup(email: str) -> str:
    """Run one full app lifespan, sign up, and return the session token."""
    from app.main import create_app

    _reset_caches()
    app = create_app()
    async with app.router.lifespan_context(app):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            response = await c.post("/api/auth/signup", json=signup_body(email=email), headers=CSRF)
    assert response.status_code == 201
    return response.cookies[security.SESSION_COOKIE]


async def test_empty_secret_is_generated_persisted_and_reused(
    app_env: None, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    path = security.secret_file(get_settings())
    assert not path.exists()

    first_token = await _start_and_signup("one@example.com")
    assert path.is_file()
    stored = path.read_text(encoding="utf-8")
    assert len(stored) >= 32
    first_secret = security.get_jwt_secret()
    assert first_secret == stored

    # A restart (new lifespan, caches cleared) reuses the file; the old cookie still verifies.
    second_token = await _start_and_signup("two@example.com")
    assert path.read_text(encoding="utf-8") == stored
    assert security.get_jwt_secret() == first_secret
    assert security.decode_session_token(first_token)["sub"]
    assert security.decode_session_token(second_token)["sub"]
    assert stored not in caplog.text
    assert first_token not in caplog.text


def _settings(tmp_path: Path, secret: str) -> Settings:
    return Settings(_env_file=None, JWT_SECRET=secret, DATA_DIR=str(tmp_path / "data"))


@pytest.mark.parametrize("value", ["changeme", "ChangeMe", "CHANGE-ME", " secret ", "Jwt-Secret"])
def test_known_default_secret_stops_startup(tmp_path: Path, caplog: pytest.LogCaptureFixture, value: str) -> None:
    caplog.set_level(logging.INFO)
    with pytest.raises(security.StartupRefused) as excinfo:
        security.init_jwt_secret(_settings(tmp_path, value))
    # Fixed texts: they name the variable and can never carry the value.
    assert str(excinfo.value) == (
        "JWT_SECRET is set to a known default value: set a long random value or leave it empty."
    )
    assert [r.getMessage() for r in caplog.records if r.name == "app.security"] == [
        "event=startup_refused reason=known_default_secret variable=JWT_SECRET"
    ]
    assert value not in caplog.text
    assert not (tmp_path / "data").exists()


async def test_known_default_secret_stops_the_app_lifespan(app_env: None, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.main import create_app

    monkeypatch.setenv("JWT_SECRET", "changeme")
    _reset_caches()
    app = create_app()
    with pytest.raises(security.StartupRefused):
        async with app.router.lifespan_context(app):
            pass
    # Refused before migrations: the test database holds no tables.
    db_path = Path(get_settings().DATABASE_URL.split("///", 1)[1])
    if db_path.exists():
        with sqlite3.connect(db_path) as conn:
            tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert not tables & {"alembic_version", "users"}


def test_configured_secret_is_stripped(tmp_path: Path) -> None:
    security.init_jwt_secret(_settings(tmp_path, "  a-real-long-random-configured-secret-value-xyz \n"))
    try:
        assert security.get_jwt_secret() == "a-real-long-random-configured-secret-value-xyz"
    finally:
        security.reset_jwt_secret()


def test_configured_secret_is_used_and_never_logged(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    value = "a-real-long-random-configured-secret-value-xyz"
    security.init_jwt_secret(_settings(tmp_path, value))
    try:
        assert security.get_jwt_secret() == value
        assert not (tmp_path / "data").exists()  # no file when the variable is set
        assert value not in caplog.text
    finally:
        security.reset_jwt_secret()


@pytest.mark.parametrize("content", ["", "   \n", "x" * 31])
def test_short_secret_file_stops_startup(tmp_path: Path, caplog: pytest.LogCaptureFixture, content: str) -> None:
    caplog.set_level(logging.INFO)
    settings = _settings(tmp_path, "")
    path = security.secret_file(settings)
    path.parent.mkdir(parents=True)
    path.write_text(content, encoding="utf-8")
    with pytest.raises(security.StartupRefused):
        security.init_jwt_secret(settings)
    assert "event=startup_refused reason=jwt_secret_file_invalid variable=JWT_SECRET" in caplog.text
    assert path.read_text(encoding="utf-8") == content  # never silently rotated


def test_generated_secret_is_not_logged(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    settings = _settings(tmp_path, "")
    security.init_jwt_secret(settings)
    try:
        secret = security.get_jwt_secret()
        assert len(secret) >= 32
        assert security.secret_file(settings).read_text(encoding="utf-8") == secret
        assert "event=jwt_secret_generated" in caplog.text
        assert secret not in caplog.text
    finally:
        security.reset_jwt_secret()


def test_uninitialised_secret_raises() -> None:
    security.reset_jwt_secret()
    with pytest.raises(RuntimeError):
        security.get_jwt_secret()


@pytest.mark.parametrize(
    ("password", "valid"),
    [("a" * 7, False), ("a" * 8, True), ("a" * 72, True), ("a" * 73, False), ("é" * 36, True), ("é" * 36 + "a", False),
     ("\ud800" * 8, False)],
)  # fmt: skip
def test_password_rule_counts_utf8_bytes(password: str, valid: bool) -> None:
    assert security.password_is_valid(password) is valid


def test_hash_and_verify() -> None:
    hashed = security.hash_password("hunter22")
    assert hashed.startswith("$2b$")
    assert security.verify_password("hunter22", hashed)
    assert not security.verify_password("hunter23", hashed)
    assert not security.verify_password("hunter22", "not-a-hash")
