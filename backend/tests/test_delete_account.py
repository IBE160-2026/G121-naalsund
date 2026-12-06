"""`DELETE /api/me` (FR-3, AR-25, AD-8): deletes the account, expires the cookie, auth + CSRF required."""

import logging
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select

from app.core import db, security
from app.modules.identity import service
from app.modules.identity.models import User
from tests.conftest import CSRF, PlayerClient, signup_body

ME = "/api/me"
SIGNIN = "/api/auth/signin"
SIGNUP = "/api/auth/signup"


def _cookie_attrs(header: str) -> tuple[str, dict[str, str | bool]]:
    parts = [p.strip() for p in header.split(";")]
    attrs = {p.split("=", 1)[0].lower(): (p.split("=", 1)[1] if "=" in p else True) for p in parts[1:]}
    return parts[0], attrs


def _user_id(client: AsyncClient) -> UUID:
    return UUID(security.decode_session_token(client.cookies[security.SESSION_COOKIE])["sub"])


async def _row_count(user_id: UUID) -> int:
    async with db.get_sessionmaker()() as session:
        return await session.scalar(select(func.count()).select_from(User).where(User.id == user_id)) or 0


async def test_delete_answers_204_removes_the_row_and_expires_the_cookie(player_client: PlayerClient) -> None:
    player = await player_client()
    user_id = _user_id(player)
    assert await _row_count(user_id) == 1

    response = await player.delete(ME, headers=CSRF)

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
    assert await _row_count(user_id) == 0
    assert security.SESSION_COOKIE not in player.cookies
    me = await player.get(ME)
    assert me.status_code == 401
    assert me.json()["error"]["code"] == "not_authenticated"


async def test_delete_over_https_clears_a_secure_cookie(player_client: PlayerClient) -> None:
    player = await player_client()
    response = await player.delete(ME, headers={**CSRF, "X-Forwarded-Proto": "https"})
    assert response.status_code == 204
    _, attrs = _cookie_attrs(response.headers.get_list("set-cookie")[0])
    assert attrs["secure"] is True


async def test_delete_without_csrf_is_refused_and_nothing_is_deleted(player_client: PlayerClient) -> None:
    player = await player_client()
    user_id = _user_id(player)
    token = player.cookies[security.SESSION_COOKIE]

    response = await player.delete(ME)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_header_missing"
    assert response.headers.get_list("set-cookie") == []
    assert player.cookies[security.SESSION_COOKIE] == token
    assert await _row_count(user_id) == 1
    assert (await player.get(ME)).status_code == 200


async def test_delete_when_signed_out_is_not_authenticated(client: AsyncClient) -> None:
    response = await client.delete(ME, headers=CSRF)
    assert response.status_code == 401
    assert response.json() == {"error": {"code": "not_authenticated", "message": "Sign in to continue."}}
    assert response.headers.get_list("set-cookie") == []


async def test_the_old_cookie_is_session_invalid_and_cleared(player_client: PlayerClient) -> None:
    player = await player_client()
    token = player.cookies[security.SESSION_COOKIE]
    assert (await player.delete(ME, headers=CSRF)).status_code == 204

    player.cookies.set(security.SESSION_COOKIE, token)
    me = await player.get(ME)

    assert me.status_code == 401
    assert me.json()["error"]["code"] == "session_invalid"
    _, attrs = _cookie_attrs(me.headers.get_list("set-cookie")[0])
    assert attrs["max-age"] == "0"

    # A second delete with the replayed cookie deletes nothing and answers the same way.
    player.cookies.clear()
    player.cookies.set(security.SESSION_COOKIE, token)
    again = await player.delete(ME, headers=CSRF)
    assert again.status_code == 401
    assert again.json()["error"]["code"] == "session_invalid"


async def test_the_old_credentials_no_longer_sign_in(player_client: PlayerClient, client: AsyncClient) -> None:
    player = await player_client(email="gone@example.com")
    assert (await player.delete(ME, headers=CSRF)).status_code == 204

    response = await client.post(SIGNIN, json={"email": "gone@example.com", "password": "hunter22"}, headers=CSRF)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"
    assert response.headers.get_list("set-cookie") == []


async def test_the_same_email_can_sign_up_again_with_a_fresh_consent(
    player_client: PlayerClient, client: AsyncClient
) -> None:
    player = await player_client(email="again@example.com")
    old_id = _user_id(player)
    async with db.get_sessionmaker()() as session:
        old_consent = (await session.scalars(select(User.consent_accepted_at).where(User.id == old_id))).one()
    assert (await player.delete(ME, headers=CSRF)).status_code == 204

    response = await client.post(SIGNUP, json=signup_body(email="again@example.com"), headers=CSRF)

    assert response.status_code == 201
    new_id = _user_id(client)
    assert new_id != old_id
    async with db.get_sessionmaker()() as session:
        user = (await session.scalars(select(User).where(User.id == new_id))).one()
    assert user.email == "again@example.com"
    assert user.consent_accepted_at is not None
    assert user.consent_accepted_at > old_consent


async def test_deleting_one_player_leaves_the_other(player_client: PlayerClient) -> None:
    a = await player_client()
    b = await player_client()
    b_id = _user_id(b)

    assert (await a.delete(ME, headers=CSRF)).status_code == 204

    assert (await b.get(ME)).status_code == 200
    assert await _row_count(b_id) == 1


async def test_delete_logs_the_user_id_and_never_the_email_or_cookie(
    player_client: PlayerClient, caplog: pytest.LogCaptureFixture
) -> None:
    player = await player_client(email="rory@example.com")
    user_id = _user_id(player)
    token = player.cookies[security.SESSION_COOKIE]
    caplog.set_level(logging.INFO)

    assert (await player.delete(ME, headers=CSRF)).status_code == 204

    lines = [r.getMessage() for r in caplog.records if r.name == "app.identity"]
    assert lines == [f"event=delete_account outcome=deleted user_id={user_id}"]
    for secret in ("rory@example.com", token):
        assert secret not in caplog.text


async def test_lock_user_reports_whether_the_row_exists_and_does_not_commit(player_client: PlayerClient) -> None:
    player = await player_client()
    user_id = _user_id(player)

    async with db.get_sessionmaker()() as session:
        assert await service.lock_user(session, user_id) is True
        assert session.in_transaction()
        await session.rollback()

    assert (await player.delete(ME, headers=CSRF)).status_code == 204
    async with db.get_sessionmaker()() as session:
        assert await service.lock_user(session, user_id) is False


async def test_me_counts_come_from_the_swings_library(player_client: PlayerClient) -> None:
    from app.modules.swings import repo as swings_repo
    from app.modules.swings import service as swings_service

    player = await player_client()
    user_id = _user_id(player)
    before = (await player.get(ME)).json()
    assert (before["clips_count"], before["analyses_count"]) == (0, 0)
    async with db.get_sessionmaker()() as session:
        for _ in range(2):
            await swings_repo.insert_clip_and_analysis(
                session, user_id=user_id, clip_id=uuid4(), analysis_id=uuid4(), original_filename="a.mp4",
                ext="mp4", size_bytes=1, duration_ms=1000, progress=swings_service.initial_progress(), now=db.utcnow(),
            )  # fmt: skip
        await session.commit()

    me = (await player.get(ME)).json()
    assert (me["clips_count"], me["analyses_count"]) == (2, 2)
    # Sign-in answers with the same counts.
    signin = await player.post(SIGNIN, json={"email": me["email"], "password": "hunter22"}, headers=CSRF)
    assert (signin.json()["clips_count"], signin.json()["analyses_count"]) == (2, 2)


async def test_me_counts_a_clip_deleted_analysis_as_an_analysis_not_a_clip(player_client: PlayerClient) -> None:
    """Story 5.7: 3 uploads, one clip deleted keeping its analysis, one analysis deleted → 2 and 2."""
    from sqlalchemy import update

    from app.modules.swings import repo as swings_repo
    from app.modules.swings import service as swings_service
    from app.modules.swings.models import Analysis

    player = await player_client()
    user_id = _user_id(player)
    pairs = [(uuid4(), uuid4()) for _ in range(3)]
    async with db.get_sessionmaker()() as session:
        for clip_id, analysis_id in pairs:
            await swings_repo.insert_clip_and_analysis(
                session, user_id=user_id, clip_id=clip_id, analysis_id=analysis_id, original_filename="a.mp4",
                ext="mp4", size_bytes=1, duration_ms=1000, progress=swings_service.initial_progress(), now=db.utcnow(),
            )  # fmt: skip
        # Finished analyses (a queued or running one cannot be deleted).
        await session.execute(
            update(Analysis).where(Analysis.user_id == user_id).values(status="failed", error="engine_error")
        )
        await session.commit()

    kept = await player.delete(f"/api/clips/{pairs[0][0]}?keep_analysis=true", headers=CSRF)
    assert kept.status_code == 204, kept.text
    gone = await player.delete(f"/api/analyses/{pairs[1][1]}", headers=CSRF)
    assert gone.status_code == 204, gone.text

    me = (await player.get(ME)).json()
    assert (me["analyses_count"], me["clips_count"]) == (2, 2)
    # The library's count is the same clip count (the one the 50-clip upload check uses).
    library = (await player.get("/api/clips")).json()
    assert library["count"] == me["clips_count"]


async def test_me_without_a_cookie_is_401(client: AsyncClient) -> None:
    response = await client.get(ME)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"
