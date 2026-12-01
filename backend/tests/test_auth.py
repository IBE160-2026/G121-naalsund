"""`current_user`, `GET /api/me` and two-player isolation (AR-18, AR-25, FR-2)."""

import logging
from datetime import timedelta
from uuid import UUID, uuid4

import jwt
import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select, update

from app.core import auth, db, security
from app.modules.identity.models import User
from tests.conftest import CSRF, PlayerClient, signup_body

ME = "/api/me"


def _set_cookie_headers(response) -> list[str]:  # noqa: ANN001
    return response.headers.get_list("set-cookie")


def _token(sub: object, *, secret: str | None = None, expires_in: timedelta = timedelta(hours=1)) -> str:
    claims = {"sub": sub, "exp": db.utcnow() + expires_in}
    return jwt.encode(claims, secret or security.get_jwt_secret(), algorithm=security.JWT_ALGORITHM)


async def _user_id(client: AsyncClient) -> UUID:
    return UUID(security.decode_session_token(client.cookies[security.SESSION_COOKIE])["sub"])


def _assert_not_authenticated(response) -> None:  # noqa: ANN001
    assert response.status_code == 401
    assert response.json() == {"error": {"code": "not_authenticated", "message": "Sign in to continue."}}
    assert _set_cookie_headers(response) == []


async def test_me_returns_the_signed_in_player(player_client: PlayerClient) -> None:
    player = await player_client(email="rory@example.com")
    response = await player.get(ME)
    assert response.status_code == 200
    assert response.json() == {"email": "rory@example.com", "analyses_count": 0, "clips_count": 0}


async def test_two_players_each_see_only_themselves(player_client: PlayerClient) -> None:
    rory = await player_client(email="rory@example.com")
    ada = await player_client()
    assert (await rory.get(ME)).json()["email"] == "rory@example.com"
    ada_email = (await ada.get(ME)).json()["email"]
    assert ada_email.startswith("player-") and ada_email != "rory@example.com"
    assert await _user_id(rory) != await _user_id(ada)


async def test_player_client_gives_unique_emails_and_separate_cookie_jars(player_client: PlayerClient) -> None:
    first, second = await player_client(), await player_client()
    emails = {(await c.get(ME)).json()["email"] for c in (first, second)}
    assert len(emails) == 2
    assert first.cookies[security.SESSION_COOKIE] != second.cookies[security.SESSION_COOKIE]


async def test_player_client_shares_the_database_with_client(client: AsyncClient, player_client: PlayerClient) -> None:
    await player_client(email="rory@example.com")
    response = await client.post("/api/auth/signup", json=signup_body(), headers=CSRF)
    assert response.status_code == 409


async def test_no_cookie_is_not_authenticated(client: AsyncClient) -> None:
    _assert_not_authenticated(await client.get(ME))


async def test_malformed_token_is_not_authenticated(client: AsyncClient) -> None:
    client.cookies.set(security.SESSION_COOKIE, "abc")
    _assert_not_authenticated(await client.get(ME))


async def test_token_signed_with_another_secret_is_not_authenticated(player_client: PlayerClient) -> None:
    player = await player_client()
    forged = _token(str(await _user_id(player)), secret="another-secret-that-is-long-enough-for-hs256")
    player.cookies.set(security.SESSION_COOKIE, forged)
    _assert_not_authenticated(await player.get(ME))


async def test_expired_token_is_not_authenticated(player_client: PlayerClient) -> None:
    player = await player_client()
    expired = _token(str(await _user_id(player)), expires_in=timedelta(minutes=-5))
    player.cookies.set(security.SESSION_COOKIE, expired)
    _assert_not_authenticated(await player.get(ME))


@pytest.mark.parametrize("sub", ["not-a-uuid", "", 42])
async def test_subject_that_is_not_a_uuid_is_not_authenticated(client: AsyncClient, sub: object) -> None:
    client.cookies.set(security.SESSION_COOKIE, _token(sub))
    _assert_not_authenticated(await client.get(ME))


async def test_token_without_exp_is_not_authenticated(client: AsyncClient) -> None:
    token = jwt.encode({"sub": str(uuid4())}, security.get_jwt_secret(), algorithm=security.JWT_ALGORITHM)
    client.cookies.set(security.SESSION_COOKIE, token)
    _assert_not_authenticated(await client.get(ME))


async def test_deleted_user_is_session_invalid_and_the_cookie_is_cleared(player_client: PlayerClient) -> None:
    player = await player_client()
    user_id = await _user_id(player)
    async with db.get_sessionmaker()() as session:
        await session.execute(delete(User).where(User.id == user_id))
        await session.commit()

    response = await player.get(ME)
    assert response.status_code == 401
    assert response.json() == {
        "error": {"code": "session_invalid", "message": "Your session has ended. Sign in again."}
    }
    headers = _set_cookie_headers(response)
    assert len(headers) == 1
    parts = [p.strip() for p in headers[0].split(";")]
    assert parts[0].startswith(f"{security.SESSION_COOKIE}=")
    attrs = {p.split("=", 1)[0].lower(): (p.split("=", 1)[1] if "=" in p else True) for p in parts[1:]}
    assert attrs["max-age"] == "0"
    assert attrs["path"] == "/"
    assert attrs["httponly"] is True
    assert attrs["samesite"] == "lax"
    assert "secure" not in attrs
    # The client dropped the expired cookie, so the next call is simply signed out.
    assert security.SESSION_COOKIE not in player.cookies
    _assert_not_authenticated(await player.get(ME))


async def test_cleared_cookie_is_secure_over_https(client: AsyncClient) -> None:
    client.cookies.set(security.SESSION_COOKIE, _token(str(uuid4())))
    response = await client.get(ME, headers={"X-Forwarded-Proto": "https"})
    assert response.status_code == 401 and response.json()["error"]["code"] == "session_invalid"
    assert "secure" in [p.strip().lower() for p in _set_cookie_headers(response)[0].split(";")]


async def test_the_row_is_reloaded_on_every_request(player_client: PlayerClient) -> None:
    player = await player_client(email="rory@example.com")
    assert (await player.get(ME)).json()["email"] == "rory@example.com"
    async with db.get_sessionmaker()() as session:
        await session.execute(update(User).where(User.id == await _user_id(player)).values(email="new@example.com"))
        await session.commit()
    assert (await player.get(ME)).json()["email"] == "new@example.com"


async def test_the_loader_is_called_on_every_request(
    player_client: PlayerClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    player = await player_client()
    real = auth._load_user()
    calls: list[UUID] = []

    async def counting(session, user_id):  # noqa: ANN001, ANN202
        calls.append(user_id)
        return await real(session, user_id)

    monkeypatch.setattr(auth, "_user_loader", counting)
    for _ in range(3):
        assert (await player.get(ME)).status_code == 200
    assert calls == [await _user_id(player)] * 3


async def test_signed_in_unknown_api_path_is_404_envelope(player_client: PlayerClient) -> None:
    player = await player_client()
    response = await player.get("/api/nope")
    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "Not found."}}


async def test_auth_logs_outcome_and_user_id_only(
    player_client: PlayerClient, client: AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    player = await player_client(email="rory@example.com")
    user_id = await _user_id(player)
    token = player.cookies[security.SESSION_COOKIE]
    caplog.set_level(logging.INFO)
    await client.get(ME)
    async with db.get_sessionmaker()() as session:
        await session.execute(delete(User).where(User.id == user_id))
        await session.commit()
    await player.get(ME)
    lines = [r.getMessage() for r in caplog.records if r.name == "app.auth"]
    assert lines == ["event=auth outcome=not_authenticated", f"event=auth outcome=session_invalid user_id={user_id}"]
    for secret in ("rory@example.com", token, security.get_jwt_secret()):
        assert secret not in caplog.text


async def test_current_user_without_a_registered_loader_fails_loudly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth, "_user_loader", None)
    with pytest.raises(RuntimeError, match="set_user_loader"):
        auth._load_user()


async def test_repo_keys_are_required_keyword_arguments(api_app: object) -> None:
    from app.modules.identity import repo

    async with db.get_sessionmaker()() as session:
        with pytest.raises(TypeError):
            await repo.get_user(session, uuid4())  # type: ignore[misc]
        with pytest.raises(TypeError):
            await repo.get_user_by_email(session, "rory@example.com")  # type: ignore[misc]
        with pytest.raises(TypeError):
            await repo.get_user(session)  # type: ignore[call-arg]
        assert await repo.get_user(session, user_id=uuid4()) is None
        assert (await session.scalars(select(User))).all() == []
