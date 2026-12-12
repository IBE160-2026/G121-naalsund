"""`POST /api/auth/signin` (FR-1, AR-22, AR-31)."""

import json
import logging

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core import db, security
from app.modules.identity.models import User
from tests.conftest import CSRF, signup_body

URL = "/api/auth/signin"
PASSWORD = "hunter22"
LONE_SURROGATE = chr(0xD800)
JSON_CSRF = {**CSRF, "Content-Type": "application/json"}
MISMATCH = {"error": {"code": "invalid_credentials", "message": "That email and password don't match."}}


def _session_cookie_headers(response) -> list[str]:  # noqa: ANN001
    return [h for h in response.headers.get_list("set-cookie") if h.startswith(f"{security.SESSION_COOKIE}=")]


async def _post(client: AsyncClient, body: object, headers: dict[str, str] = JSON_CSRF):  # noqa: ANN202
    # Sent ASCII-escaped, so a lone surrogate reaches the server as the JSON escape it would be.
    return await client.post(URL, content=json.dumps(body), headers=headers)


async def _signup(client: AsyncClient, email: str = "rory@example.com") -> None:
    response = await client.post("/api/auth/signup", json=signup_body(email=email), headers=CSRF)
    assert response.status_code == 201
    client.cookies.clear()  # the sign-in tests start signed out


async def _user_id(email: str = "rory@example.com") -> str:
    async with db.get_sessionmaker()() as session:
        user = (await session.scalars(select(User).where(User.email == email))).one()
        return str(user.id)


def _count_checkpw(monkeypatch: pytest.MonkeyPatch) -> list[object]:
    calls: list[object] = []
    real = security.bcrypt.checkpw

    def counting(password: bytes, hashed: bytes) -> bool:
        calls.append(hashed)
        return real(password, hashed)

    monkeypatch.setattr(security.bcrypt, "checkpw", counting)
    return calls


async def test_correct_credentials_sign_in_with_the_session_cookie(client: AsyncClient) -> None:
    await _signup(client)
    response = await _post(client, {"email": " RORY@example.com ", "password": PASSWORD})
    assert response.status_code == 200
    assert response.json() == {"email": "rory@example.com", "analyses_count": 0, "clips_count": 0}

    cookies = _session_cookie_headers(response)
    assert len(cookies) == 1
    parts = [p.strip() for p in cookies[0].split(";")]
    token = parts[0].split("=", 1)[1]
    attrs = {p.split("=", 1)[0].lower(): (p.split("=", 1)[1] if "=" in p else True) for p in parts[1:]}
    assert attrs == {"httponly": True, "max-age": "2592000", "path": "/", "samesite": "lax"}
    assert security.decode_session_token(token)["sub"] == await _user_id()

    me = await client.get("/api/me")
    assert me.status_code == 200 and me.json()["email"] == "rory@example.com"


async def test_cookie_is_secure_over_https(client: AsyncClient) -> None:
    await _signup(client)
    response = await _post(
        client, {"email": "rory@example.com", "password": PASSWORD}, {**JSON_CSRF, "X-Forwarded-Proto": "https"}
    )
    assert response.status_code == 200
    assert "secure" in [p.strip().lower() for p in _session_cookie_headers(response)[0].split(";")]


@pytest.mark.parametrize(
    ("email", "password"),
    [
        ("rory@example.com", "hunter23"),  # wrong password
        ("nobody@example.com", PASSWORD),  # unknown email
        ("rory@example.com", ""),  # empty password
        ("rory@example.com", "short"),  # shorter than any stored password
        ("", ""),  # nothing at all
        (LONE_SURROGATE + "@example.com", PASSWORD),  # an email that cannot be encoded
        ("rory" + chr(0) + "@example.com", PASSWORD),  # NUL: never looked up (asyncpg would refuse it)
        ("not-an-email", PASSWORD),  # a shape no account can have
    ],
    ids=[
        "wrong-password", "unknown-email", "empty-password", "short-password", "empty", "unencodable-email",
        "nul-email", "bad-shape-email",
    ],
)
async def test_bad_credentials_are_one_identical_401_without_a_cookie(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch, email: str, password: str
) -> None:
    await _signup(client)
    calls = _count_checkpw(monkeypatch)
    response = await _post(client, {"email": email, "password": password})
    assert response.status_code == 401
    assert response.json() == MISMATCH
    assert response.headers.get_list("set-cookie") == []
    # Unknown email and wrong password cost the same: bcrypt runs exactly once either way.
    assert len(calls) == 1


async def test_unknown_email_and_wrong_password_have_identical_bodies(client: AsyncClient) -> None:
    await _signup(client)
    wrong = await _post(client, {"email": "rory@example.com", "password": "hunter23"})
    unknown = await _post(client, {"email": "nobody@example.com", "password": PASSWORD})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.content == unknown.content


async def test_unknown_email_is_checked_against_the_dummy_hash(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = _count_checkpw(monkeypatch)
    for _ in range(2):
        response = await _post(client, {"email": "nobody@example.com", "password": PASSWORD})
        assert response.status_code == 401
    assert len(calls) == 2 and calls[0] == calls[1]  # computed once, reused
    assert isinstance(calls[0], bytes) and calls[0].startswith(b"$2b$")


@pytest.mark.parametrize(
    "password", ["é" * 36 + "a", "a" * 73, LONE_SURROGATE * 8], ids=["73-bytes", "73-ascii", "unencodable"]
)
async def test_long_or_unencodable_password_is_422_before_bcrypt(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch, password: str
) -> None:
    await _signup(client)
    calls = _count_checkpw(monkeypatch)
    response = await _post(client, {"email": "rory@example.com", "password": password})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "password_invalid"
    assert calls == []
    assert response.headers.get_list("set-cookie") == []


async def test_a_72_byte_password_is_checked(client: AsyncClient) -> None:
    response = await client.post(
        "/api/auth/signup", json=signup_body(email="long@example.com", password="é" * 36), headers=CSRF
    )
    assert response.status_code == 201
    client.cookies.clear()
    response = await _post(client, {"email": "long@example.com", "password": "é" * 36})
    assert response.status_code == 200


async def test_missing_csrf_header_is_403(client: AsyncClient) -> None:
    await _signup(client)
    response = await client.post(URL, json={"email": "rory@example.com", "password": PASSWORD})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_header_missing"
    assert response.headers.get_list("set-cookie") == []


@pytest.mark.parametrize("body", [{"email": 5}, {"password": ["x"]}, ["rory@example.com"], "x"])
async def test_wrong_body_types_are_validation_error(client: AsyncClient, body: object) -> None:
    response = await _post(client, body)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


async def test_logs_carry_outcome_and_user_id_never_email_password_or_token(
    client: AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    await _signup(client)
    caplog.set_level(logging.INFO)  # the app's level (aiosqlite's DEBUG lines echo SQL parameters)
    ok = await _post(client, {"email": "rory@example.com", "password": PASSWORD})
    await _post(client, {"email": "rory@example.com", "password": "wrong-pass-xyz"})
    await _post(client, {"email": "ghost-xyz@example.com", "password": PASSWORD})
    await _post(client, {"email": "rory@example.com", "password": "é" * 37})

    lines = [r.getMessage() for r in caplog.records if r.name == "app.identity"]
    user_id = await _user_id()
    assert f"event=signin outcome=signed_in user_id={user_id}" in lines
    assert lines.count("event=signin outcome=invalid_credentials") == 2
    assert "event=signin outcome=password_invalid" in lines

    token = ok.cookies.get(security.SESSION_COOKIE)
    assert token
    text = caplog.text
    for secret in ("rory@example.com", "ghost-xyz", PASSWORD, "wrong-pass-xyz", "é" * 37, token, security.get_jwt_secret()):
        assert secret not in text
