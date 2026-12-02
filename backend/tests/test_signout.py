"""`POST /api/auth/signout` (FR-1, AR-25): expires the session cookie, auth + CSRF required."""

import logging
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import delete

from app.core import db, security
from app.modules.identity.models import User
from tests.conftest import CSRF, PlayerClient

SIGNOUT = "/api/auth/signout"
ME = "/api/me"


def _cookie_attrs(header: str) -> tuple[str, dict[str, str | bool]]:
    parts = [p.strip() for p in header.split(";")]
    attrs = {p.split("=", 1)[0].lower(): (p.split("=", 1)[1] if "=" in p else True) for p in parts[1:]}
    return parts[0], attrs


async def _user_id(client: AsyncClient) -> UUID:
    return UUID(security.decode_session_token(client.cookies[security.SESSION_COOKIE])["sub"])


async def test_signout_answers_204_and_expires_the_cookie(player_client: PlayerClient) -> None:
    player = await player_client()
    assert (await player.get(ME)).status_code == 200

    response = await player.post(SIGNOUT, headers=CSRF)

    assert response.status_code == 204
    assert response.content == b""
    headers = response.headers.get_list("set-cookie")
    assert len(headers) == 1
    first, attrs = _cookie_attrs(headers[0])
    assert first in (f"{security.SESSION_COOKIE}=", f'{security.SESSION_COOKIE}=""')
    assert attrs["max-age"] == "0"
    assert attrs["path"] == "/"
    assert attrs["httponly"] is True
    assert attrs["samesite"] == "lax"
    assert "secure" not in attrs
    # The client dropped the cookie, so the player is signed out.
    assert security.SESSION_COOKIE not in player.cookies
    me = await player.get(ME)
    assert me.status_code == 401
    assert me.json()["error"]["code"] == "not_authenticated"


async def test_signout_over_https_clears_a_secure_cookie(player_client: PlayerClient) -> None:
    player = await player_client()
    response = await player.post(SIGNOUT, headers={**CSRF, "X-Forwarded-Proto": "https"})
    assert response.status_code == 204
    _, attrs = _cookie_attrs(response.headers.get_list("set-cookie")[0])
    assert attrs["secure"] is True


async def test_signout_without_csrf_is_refused_and_the_cookie_kept(player_client: PlayerClient) -> None:
    player = await player_client()
    token = player.cookies[security.SESSION_COOKIE]

    response = await player.post(SIGNOUT)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_header_missing"
    assert response.headers.get_list("set-cookie") == []
    assert player.cookies[security.SESSION_COOKIE] == token
    assert (await player.get(ME)).status_code == 200


async def test_signout_when_signed_out_is_not_authenticated(client: AsyncClient) -> None:
    response = await client.post(SIGNOUT, headers=CSRF)
    assert response.status_code == 401
    assert response.json() == {"error": {"code": "not_authenticated", "message": "Sign in to continue."}}
    assert response.headers.get_list("set-cookie") == []


async def test_signout_for_a_deleted_user_is_session_invalid_and_clears_the_cookie(
    player_client: PlayerClient,
) -> None:
    player = await player_client()
    user_id = await _user_id(player)
    async with db.get_sessionmaker()() as session:
        await session.execute(delete(User).where(User.id == user_id))
        await session.commit()

    response = await player.post(SIGNOUT, headers=CSRF)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "session_invalid"
    _, attrs = _cookie_attrs(response.headers.get_list("set-cookie")[0])
    assert attrs["max-age"] == "0"
    assert security.SESSION_COOKIE not in player.cookies


async def test_signout_logs_the_user_id_and_never_the_email_or_cookie(
    player_client: PlayerClient, caplog: pytest.LogCaptureFixture
) -> None:
    player = await player_client(email="rory@example.com")
    user_id = await _user_id(player)
    token = player.cookies[security.SESSION_COOKIE]
    caplog.set_level(logging.INFO)

    assert (await player.post(SIGNOUT, headers=CSRF)).status_code == 204

    lines = [r.getMessage() for r in caplog.records if r.name == "app.identity"]
    assert lines == [f"event=signout outcome=signed_out user_id={user_id}"]
    for secret in ("rory@example.com", token):
        assert secret not in caplog.text
