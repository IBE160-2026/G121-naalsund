"""The error envelope and the one code list (AR-23, AR-29)."""

import logging
import re
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from fastapi import FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel

from app.core.errors import ERROR_RESPONSES, ApiError, ErrorCode, code_for_status

APP_DIR = Path(__file__).parents[1] / "app"
CSRF = {"X-Requested-With": "aicoach"}
REQUIRED_CODES = {
    "not_found", "method_not_allowed", "validation_error", "internal_error",
    "database_unavailable", "csrf_header_missing",
    "email_invalid", "password_invalid", "consent_required", "consent_outdated", "email_taken",
    "invalid_credentials", "not_authenticated", "session_invalid",
}  # fmt: skip


class Probe(BaseModel):
    name: str


def _test_app() -> FastAPI:
    from app.main import create_app

    app = create_app()

    @app.get("/api/_probe/validate")
    async def validate(limit: int) -> dict[str, int]:
        return {"limit": limit}

    @app.post("/api/_probe/body")
    async def body(payload: Probe) -> dict[str, str]:
        return {"name": payload.name}

    @app.post("/api/_probe/crash")
    async def crash(payload: Probe) -> None:
        raise RuntimeError(f"boom-{payload.name}-message")  # built at runtime: only the message holds it

    @app.get("/api/_probe/http/{status}")
    async def http(status: int) -> None:
        raise HTTPException(status_code=status, detail="internal detail text")

    @app.get("/api/_probe/api-error")
    async def api_error() -> None:
        raise ApiError(404, ErrorCode.NOT_FOUND, "This thing does not exist.")

    @app.get("/api/_probe/api-error-headers")
    async def api_error_headers() -> None:
        raise ApiError(401, ErrorCode.SESSION_INVALID, "x", headers={"x-probe": "yes"})

    return app


@pytest.fixture
async def probe(app_env: None) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=_test_app(), raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


def _assert_envelope(body: object, code: str) -> None:
    assert isinstance(body, dict) and set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == code
    assert body["error"]["code"] in set(ErrorCode)
    assert isinstance(body["error"]["message"], str) and body["error"]["message"]


def test_code_list_holds_the_required_codes() -> None:
    assert REQUIRED_CODES <= {c.value for c in ErrorCode}


def test_api_error_only_accepts_list_members() -> None:
    assert ApiError(404, "not_found", "x").code is ErrorCode.NOT_FOUND
    with pytest.raises(ValueError):
        ApiError(400, "made_up_code", "x")


def test_every_status_maps_to_a_list_member() -> None:
    for status in range(400, 600):
        assert code_for_status(status) in set(ErrorCode)
    assert code_for_status(404) is ErrorCode.NOT_FOUND
    assert code_for_status(405) is ErrorCode.METHOD_NOT_ALLOWED
    assert code_for_status(500) is ErrorCode.INTERNAL_ERROR


def test_every_error_code_usage_in_the_source_is_a_member() -> None:
    members = {c.name for c in ErrorCode}
    used: set[str] = set()
    for path in APP_DIR.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        used |= set(re.findall(r"ErrorCode\.([A-Za-z_]+)", text))
        # No raw `"code": "<literal>"` outside the enum.
        for literal in re.findall(r"""["']code["']\s*:\s*["']([a-z_]+)["']""", text):
            assert literal in {c.value for c in ErrorCode}, f"{path}: code {literal!r} is not in ErrorCode"
    assert used and used <= members, used - members


def test_error_responses_all_use_the_envelope_model() -> None:
    from app.core.errors import ErrorResponse

    assert all(entry["model"] is ErrorResponse for entry in ERROR_RESPONSES.values())


async def test_unknown_api_path_is_404_envelope(probe: AsyncClient) -> None:
    response = await probe.get("/api/nope")
    assert response.status_code == 404
    _assert_envelope(response.json(), "not_found")


async def test_wrong_method_is_405_envelope(probe: AsyncClient) -> None:
    response = await probe.delete("/api/config", headers=CSRF)
    assert response.status_code == 405
    _assert_envelope(response.json(), "method_not_allowed")
    assert "GET" in response.headers.get("allow", "")


async def test_bad_query_is_422_without_echoing_input(probe: AsyncClient) -> None:
    response = await probe.get("/api/_probe/validate", params={"limit": "not-a-number-xyz"})
    assert response.status_code == 422
    _assert_envelope(response.json(), "validation_error")
    assert "not-a-number-xyz" not in response.text


async def test_bad_body_is_422_without_echoing_input(probe: AsyncClient) -> None:
    response = await probe.post("/api/_probe/body", json={"name": {"secret": "hunter2-xyz"}}, headers=CSRF)
    assert response.status_code == 422
    _assert_envelope(response.json(), "validation_error")
    assert "hunter2-xyz" not in response.text


async def test_api_error_passes_its_headers_through(probe: AsyncClient) -> None:
    response = await probe.get("/api/_probe/api-error-headers")
    assert response.status_code == 401
    assert response.headers["x-probe"] == "yes"
    assert response.json()["error"]["code"] == "session_invalid"


def test_not_found_helper() -> None:
    from app.core.errors import not_found

    error = not_found()
    assert (error.status, error.code, error.message, error.headers) == (404, ErrorCode.NOT_FOUND, "Not found.", None)


async def test_api_error_answers_with_its_status_code_and_message(probe: AsyncClient) -> None:
    response = await probe.get("/api/_probe/api-error")
    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "This thing does not exist."}}


@pytest.mark.parametrize("status", [400, 401, 403, 413, 418, 500, 502, 503])
async def test_other_http_statuses_map_to_a_member(probe: AsyncClient, status: int) -> None:
    response = await probe.get(f"/api/_probe/http/{status}")
    assert response.status_code == status
    _assert_envelope(response.json(), code_for_status(status).value)
    assert "internal detail text" not in response.text


async def test_crash_is_500_envelope_logged_by_type_never_body(
    probe: AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    response = await probe.post("/api/_probe/crash", json={"name": "body-secret-xyz"}, headers=CSRF)
    assert response.status_code == 500
    _assert_envelope(response.json(), "internal_error")
    assert "boom" not in response.text and "Traceback" not in response.text
    assert "event=unhandled_error exc=RuntimeError" in caplog.text
    assert "body-secret-xyz" not in caplog.text
    assert "boom-body-secret-xyz-message" not in caplog.text  # the exception message is never logged
    assert 'File "' in caplog.text and "in crash" in caplog.text  # traceback frames are kept
    request_lines = [r.getMessage() for r in caplog.records if r.name == "app.request"]
    assert any("path=/api/_probe/crash status=500" in line for line in request_lines)


async def test_crash_does_not_propagate_past_the_app(app_env: None) -> None:
    # raise_app_exceptions=True (the default) would re-raise anything that escapes the app.
    async with AsyncClient(transport=ASGITransport(app=_test_app()), base_url="http://test") as c:
        response = await c.post("/api/_probe/crash", json={"name": "x"}, headers=CSRF)
    assert response.status_code == 500
    _assert_envelope(response.json(), "internal_error")
