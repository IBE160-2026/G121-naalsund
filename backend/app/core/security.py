"""Passwords, the JWT secret and the session cookie (AR-22, AR-31).

Never log a password, a hash, a token, a cookie or the secret.
"""

import logging
import os
import secrets
from datetime import timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any
from uuid import UUID

import bcrypt
import jwt
from fastapi import Request, Response

from app.core.db import utcnow
from app.core.settings import Settings, get_settings

log = logging.getLogger("app.security")

SESSION_COOKIE = "aicoach_session"
JWT_ALGORITHM = "HS256"

PASSWORD_MIN_BYTES = 8
PASSWORD_MAX_BYTES = 72  # bcrypt reads at most 72 bytes

# `JWT_SECRET` values that are refused at startup (compared after strip + lower).
KNOWN_DEFAULT_SECRETS = frozenset({"changeme", "change-me", "secret", "jwt-secret"})
SECRET_FILE_MIN_CHARS = 32

_jwt_secret: str | None = None


# --- Passwords -----------------------------------------------------------------------------


def password_byte_length(password: str) -> int | None:
    """UTF-8 length in bytes, or None when the string cannot be encoded (e.g. a lone surrogate)."""
    try:
        return len(password.encode("utf-8"))
    except UnicodeEncodeError:
        return None


def password_is_valid(password: str) -> bool:
    length = password_byte_length(password)
    return length is not None and PASSWORD_MIN_BYTES <= length <= PASSWORD_MAX_BYTES


def hash_password(password: str) -> str:
    """bcrypt `$2b$` hash. Slow and synchronous: call it via `asyncio.to_thread`."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    """Synchronous too: call it via `asyncio.to_thread`."""
    if not password_is_valid(password):
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii"))
    except ValueError:
        return False


# A fixed password the dummy hash is made from; nobody can sign in with it (no row has this hash).
_DUMMY_PASSWORD = b"aicoach-no-such-account"


@lru_cache(maxsize=1)
def _dummy_hash() -> bytes:
    """Computed once per process: the hash an unknown email is checked against (same bcrypt cost)."""
    return bcrypt.hashpw(_DUMMY_PASSWORD, bcrypt.gensalt())


def check_password(password: str, password_hash: str | None) -> bool:
    """Sign-in check that always runs `bcrypt.checkpw` exactly once, so an unknown email (hash
    None, checked against a fixed dummy hash) costs the same as a wrong password.

    The caller has already refused passwords over 72 bytes or not encodable. Synchronous and
    slow: call it via `asyncio.to_thread`.
    """
    candidate = password.encode("utf-8")
    stored = password_hash.encode("ascii") if password_hash is not None else _dummy_hash()
    try:
        matched = bcrypt.checkpw(candidate, stored)
    except ValueError:
        return False
    return matched and password_hash is not None


# --- JWT secret ----------------------------------------------------------------------------


class StartupRefused(RuntimeError):
    """The backend must not start with this configuration."""


def secret_file(settings: Settings) -> Path:
    return Path(settings.DATA_DIR) / "system" / "jwt_secret"


def _refuse(reason: str, message: str) -> StartupRefused:
    log.error("event=startup_refused reason=%s variable=JWT_SECRET", reason)
    return StartupRefused(message)


def _resolve_secret(settings: Settings) -> str:
    configured = settings.JWT_SECRET
    if configured.strip():
        if configured.strip().lower() in KNOWN_DEFAULT_SECRETS:
            raise _refuse(
                "known_default_secret",
                "JWT_SECRET is set to a known default value: set a long random value or leave it empty.",
            )
        return configured.strip()
    path = secret_file(settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    generated = secrets.token_urlsafe(48)
    try:
        # Created owner-only from the start; O_EXCL never overwrites an existing secret.
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        stored = path.read_text(encoding="utf-8").strip()
        if len(stored) < SECRET_FILE_MIN_CHARS:
            raise _refuse(
                "jwt_secret_file_invalid",
                f"The stored JWT secret in {path} is too short or empty (JWT_SECRET is empty): "
                "restore the file or set JWT_SECRET.",
            )
        return stored
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(generated)
    log.info("event=jwt_secret_generated")
    return generated


def init_jwt_secret(settings: Settings) -> None:
    """Resolve the one process-wide secret (lifespan, before migrations)."""
    global _jwt_secret
    _jwt_secret = _resolve_secret(settings)


def reset_jwt_secret() -> None:
    """Forget the secret (tests)."""
    global _jwt_secret
    _jwt_secret = None


def get_jwt_secret() -> str:
    if _jwt_secret is None:
        raise RuntimeError("The JWT secret is not initialised: init_jwt_secret() runs in the app lifespan.")
    return _jwt_secret


# --- Session token and cookie --------------------------------------------------------------


def create_session_token(user_id: UUID) -> str:
    expires = utcnow() + timedelta(minutes=get_settings().ACCESS_TOKEN_EXPIRE_MINUTES)
    return jwt.encode({"sub": str(user_id), "exp": expires}, get_jwt_secret(), algorithm=JWT_ALGORITHM)


def decode_session_token(token: str) -> dict[str, Any]:
    """Claims of a valid token; raises `jwt.InvalidTokenError` otherwise."""
    return jwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM], options={"require": ["sub", "exp"]})


def request_is_https(request: Request) -> bool:
    if request.url.scheme == "https":
        return True
    forwarded = request.headers.get("x-forwarded-proto", "")
    return forwarded.split(",", 1)[0].strip().lower() == "https"


def set_session_cookie(response: Response, request: Request, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=get_settings().ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
        httponly=True,
        samesite="lax",
        secure=request_is_https(request),
    )


def clear_session_cookie(response: Response, request: Request) -> None:
    """Expire the session cookie (`Max-Age=0`) with the same attributes it was set with."""
    response.delete_cookie(
        SESSION_COOKIE,
        path="/",
        httponly=True,
        samesite="lax",
        secure=request_is_https(request),
    )


def clear_session_cookie_header(request: Request) -> str:
    """The `Set-Cookie` value that expires the session cookie (for an error response)."""
    response = Response()
    clear_session_cookie(response, request)
    return response.headers["set-cookie"]
