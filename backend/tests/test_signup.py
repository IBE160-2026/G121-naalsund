"""`POST /api/auth/signup` (FR-1, AR-22, AR-25, AR-31)."""

import json
import logging
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select

from app.core import db, security
from app.modules.identity.models import User
from tests.conftest import CSRF, MISSING, signup_body

URL = "/api/auth/signup"
PASSWORD = "hunter22"


async def _users() -> list[User]:
    async with db.get_sessionmaker()() as session:
        return list((await session.scalars(select(User))).all())


async def _count() -> int:
    async with db.get_sessionmaker()() as session:
        return (await session.scalar(select(func.count()).select_from(User))) or 0


def _session_cookie_headers(response) -> list[str]:  # noqa: ANN001
    return [h for h in response.headers.get_list("set-cookie") if h.startswith(f"{security.SESSION_COOKIE}=")]


async def test_happy_path_creates_the_account_and_sets_the_cookie(client: AsyncClient) -> None:
    before = datetime.now(UTC)
    response = await client.post(URL, json=signup_body(), headers=CSRF)
    after = datetime.now(UTC)
    assert response.status_code == 201
    assert response.json() == {"email": "rory@example.com", "analyses_count": 0, "clips_count": 0}

    cookies = _session_cookie_headers(response)
    assert len(cookies) == 1
    header = cookies[0]
    parts = [p.strip() for p in header.split(";")]
    token = parts[0].split("=", 1)[1]
    attrs = {p.split("=", 1)[0].lower(): (p.split("=", 1)[1] if "=" in p else True) for p in parts[1:]}
    assert attrs == {"httponly": True, "max-age": "2592000", "path": "/", "samesite": "lax"}
    assert "secure" not in attrs

    claims = security.decode_session_token(token)
    users = await _users()
    assert len(users) == 1
    user = users[0]
    assert claims["sub"] == str(user.id)
    assert user.id.version == 4
    expected_exp = before + timedelta(minutes=43200)
    assert expected_exp.timestamp() - 2 <= claims["exp"] <= (after + timedelta(minutes=43200)).timestamp() + 2

    assert user.email == "rory@example.com"
    assert user.password_hash.startswith("$2b$")
    assert PASSWORD not in user.password_hash
    assert security.verify_password(PASSWORD, user.password_hash)
    assert user.consent_version == "2026-11-25"
    for stamp in (user.consent_accepted_at, user.created_at):
        assert stamp.tzinfo is not None and stamp.utcoffset() == timedelta(0)
        assert before - timedelta(seconds=1) <= stamp <= after + timedelta(seconds=1)


async def test_cookie_is_secure_over_https(client: AsyncClient) -> None:
    response = await client.post(URL, json=signup_body(), headers={**CSRF, "X-Forwarded-Proto": "https, http"})
    assert response.status_code == 201
    header = _session_cookie_headers(response)[0]
    assert "secure" in [p.strip().lower() for p in header.split(";")]


async def test_cookie_is_secure_when_the_request_scheme_is_https(client: AsyncClient) -> None:
    response = await client.post("https://test" + URL, json=signup_body(), headers=CSRF)
    assert response.status_code == 201
    assert "secure" in [p.strip().lower() for p in _session_cookie_headers(response)[0].split(";")]


async def test_forwarded_proto_http_is_not_secure(client: AsyncClient) -> None:
    response = await client.post(URL, json=signup_body(), headers={**CSRF, "X-Forwarded-Proto": "http, https"})
    assert response.status_code == 201
    assert "secure" not in [p.strip().lower() for p in _session_cookie_headers(response)[0].split(";")]


async def test_a_72_byte_multibyte_password_is_accepted(client: AsyncClient) -> None:
    password = "é" * 36
    assert len(password.encode("utf-8")) == 72
    response = await client.post(URL, json=signup_body(password=password), headers=CSRF)
    assert response.status_code == 201
    assert security.verify_password(password, (await _users())[0].password_hash)


async def _assert_refused(client: AsyncClient, body: object, status: int, code: str) -> None:
    # json.dumps escapes non-ASCII (also a lone surrogate) so any string can be sent.
    content = json.dumps(body).encode("ascii")
    response = await client.post(URL, content=content, headers={**CSRF, "Content-Type": "application/json"})
    assert response.status_code == status, response.text
    assert response.json()["error"]["code"] == code
    assert _session_cookie_headers(response) == []
    assert "set-cookie" not in response.headers
    assert await _count() == 0


@pytest.mark.parametrize("password", ["a" * 7, "é" * 36 + "a", "", "\ud800" * 8])
async def test_password_out_of_range_is_refused_before_bcrypt(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch, password: str
) -> None:
    calls: list[object] = []
    monkeypatch.setattr(security.bcrypt, "hashpw", lambda *a: calls.append(a))
    await _assert_refused(client, signup_body(password=password), 422, "password_invalid")
    assert calls == []


@pytest.mark.parametrize(
    "email", ["", "   ", "a@@b", "ab", "@b", "a@", "a@b@c", "a" * 251 + "@b.c", "\ud800@b.c", MISSING]
)
async def test_bad_email_is_refused(client: AsyncClient, email: object) -> None:
    await _assert_refused(client, signup_body(email=email), 422, "email_invalid")


async def test_a_254_character_email_is_accepted(client: AsyncClient) -> None:
    email = "a" * 250 + "@b.c"
    assert len(email) == 254
    response = await client.post(URL, json=signup_body(email=f"  {email}  "), headers=CSRF)
    assert response.status_code == 201


@pytest.mark.parametrize("consent", [MISSING, False, None, "true", 1])
async def test_consent_missing_or_not_true_is_refused(client: AsyncClient, consent: object) -> None:
    await _assert_refused(client, signup_body(consent=consent), 422, "consent_required")


@pytest.mark.parametrize("version", ["2020-01-01", "", MISSING])
async def test_outdated_consent_version_is_refused(client: AsyncClient, version: object) -> None:
    await _assert_refused(client, signup_body(consent_version=version), 422, "consent_outdated")


async def test_check_order_is_email_password_consent_version(client: AsyncClient) -> None:
    everything_wrong = {"email": "x", "password": "x", "consent": False, "consent_version": "old"}
    await _assert_refused(client, everything_wrong, 422, "email_invalid")
    await _assert_refused(client, {**everything_wrong, "email": "a@b"}, 422, "password_invalid")
    await _assert_refused(client, {**everything_wrong, "email": "a@b", "password": PASSWORD}, 422, "consent_required")
    await _assert_refused(
        client, {**everything_wrong, "email": "a@b", "password": PASSWORD, "consent": True}, 422, "consent_outdated"
    )


async def test_duplicate_email_in_any_case_is_409_and_leaves_the_row(client: AsyncClient) -> None:
    first = await client.post(URL, json=signup_body(email="rory@example.com"), headers=CSRF)
    assert first.status_code == 201
    [original] = await _users()

    response = await client.post(URL, json=signup_body(email=" RORY@example.com ", password="other-pass"), headers=CSRF)
    assert response.status_code == 409
    assert response.json() == {
        "error": {"code": "email_taken", "message": "An account with this email already exists."}
    }
    assert _session_cookie_headers(response) == []
    [after] = await _users()
    assert (after.id, after.password_hash, after.created_at, after.consent_accepted_at) == (
        original.id, original.password_hash, original.created_at, original.consent_accepted_at,
    )  # fmt: skip


async def test_missing_csrf_header_is_403(client: AsyncClient) -> None:
    response = await client.post(URL, json=signup_body())
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_header_missing"
    assert "set-cookie" not in response.headers
    assert await _count() == 0


@pytest.mark.parametrize(
    "body",
    [
        {"email": 5},
        {"email": "a@b", "password": ["hunter22-secret-xyz"]},
        ["not", "an", "object"],
        "a string",
    ],
)
async def test_wrong_body_types_are_validation_error_without_echo(client: AsyncClient, body: object) -> None:
    response = await client.post(URL, json=body, headers=CSRF)
    assert response.status_code == 422
    assert response.json() == {"error": {"code": "validation_error", "message": "The request is not valid."}}
    assert "hunter22-secret-xyz" not in response.text
    assert "set-cookie" not in response.headers
    assert await _count() == 0


async def test_logs_carry_outcome_and_user_id_never_email_password_or_token(
    client: AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)  # the app's level (aiosqlite's DEBUG lines echo SQL parameters)
    email, password = "Logged.Person@Example.com", "log-secret-pw-xyz"
    created = await client.post(URL, json=signup_body(email=email, password=password), headers=CSRF)
    assert created.status_code == 201
    token = _session_cookie_headers(created)[0].split(";", 1)[0].split("=", 1)[1]
    await client.post(URL, json=signup_body(email=email, password=password), headers=CSRF)
    await client.post(URL, json=signup_body(email="bad-email-xyz", password=password), headers=CSRF)
    await client.post(URL, json=signup_body(email="ok@example.com", password="short"), headers=CSRF)

    [user] = await _users()
    lines = [r.getMessage() for r in caplog.records if r.name == "app.identity"]
    assert f"event=signup outcome=created user_id={user.id}" in lines
    assert "event=signup outcome=email_taken" in lines
    assert "event=signup outcome=email_invalid" in lines
    assert "event=signup outcome=password_invalid" in lines
    text = caplog.text
    for leak in (email, email.lower(), "bad-email-xyz", password, token, user.password_hash,
                 security.get_jwt_secret()):  # fmt: skip
        assert leak not in text
