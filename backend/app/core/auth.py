"""Who is calling: the `current_user` dependency (AR-18, deny-by-default).

Every protected `/api` route depends on `current_user` (or `CurrentUser`). It reads the
`aicoach_session` cookie, checks the token and loads the user row on every request (never
cached), through a loader the composition root registers (`create_app()` calls
`set_user_loader(identity.service.load_user)`), so `app.core` never imports a slice.

Logs carry the outcome and the user ID only, never the cookie, token or email.
"""

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.db import get_session
from app.core.errors import MESSAGES, ApiError, ErrorCode

log = logging.getLogger("app.auth")


@dataclass(frozen=True)
class AuthUser:
    """The signed-in player, as loaded for this request."""

    id: UUID
    email: str


UserLoader = Callable[[AsyncSession, UUID], Awaitable[AuthUser | None]]

_user_loader: UserLoader | None = None


def set_user_loader(loader: UserLoader) -> None:
    """Register how a user row is loaded (composition root only)."""
    global _user_loader
    _user_loader = loader


def _load_user() -> UserLoader:
    if _user_loader is None:
        raise RuntimeError("No user loader registered: create_app() calls auth.set_user_loader().")
    return _user_loader


def _not_authenticated() -> ApiError:
    log.info("event=auth outcome=not_authenticated")
    return ApiError(401, ErrorCode.NOT_AUTHENTICATED, MESSAGES[ErrorCode.NOT_AUTHENTICATED])


def _user_id_from(request: Request) -> UUID:
    token = request.cookies.get(security.SESSION_COOKIE)
    if not token:
        raise _not_authenticated()
    try:
        claims = security.decode_session_token(token)
    except jwt.InvalidTokenError:
        raise _not_authenticated() from None
    subject = claims.get("sub")
    if not isinstance(subject, str):
        raise _not_authenticated()
    try:
        return UUID(subject)
    except ValueError:
        raise _not_authenticated() from None


async def current_user(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AuthUser:
    """FastAPI dependency: the caller, or `401 not_authenticated` / `401 session_invalid`."""
    user_id = _user_id_from(request)
    user = await _load_user()(session, user_id)
    if user is None:
        # A valid token for a row that is gone (deleted account): clear the cookie.
        log.info("event=auth outcome=session_invalid user_id=%s", user_id)
        raise ApiError(
            401,
            ErrorCode.SESSION_INVALID,
            MESSAGES[ErrorCode.SESSION_INVALID],
            headers={"set-cookie": security.clear_session_cookie_header(request)},
        )
    return user


CurrentUser = Annotated[AuthUser, Depends(current_user)]
