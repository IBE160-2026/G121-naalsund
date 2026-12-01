"""CSRF guard (AR-22): non-GET/HEAD `/api` requests need `X-Requested-With: aicoach`."""

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.core.csrf import CSRFMiddleware

EXPECTED = {"error": {"code": "csrf_header_missing", "message": "The X-Requested-With header is missing or wrong."}}


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
async def test_unsafe_method_without_header_is_403(client: AsyncClient, method: str) -> None:
    response = await client.request(method, "/api/health")
    assert response.status_code == 403
    assert response.json() == EXPECTED


async def test_wrong_header_value_is_403(client: AsyncClient) -> None:
    response = await client.post("/api/health", headers={"X-Requested-With": "XMLHttpRequest"})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_header_missing"


async def test_value_is_exact(client: AsyncClient) -> None:
    for value in ("AIcoach", "aicoach ", "aicoachx"):
        response = await client.post("/api/health", headers={"X-Requested-With": value})
        assert response.status_code == 403, value


async def test_header_ok_reaches_routing(client: AsyncClient) -> None:
    response = await client.post("/api/health", headers={"X-Requested-With": "aicoach"})
    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"


async def test_runs_before_routing_on_unknown_paths(client: AsyncClient) -> None:
    response = await client.post("/api/does-not-exist")
    assert response.status_code == 403


@pytest.mark.parametrize("method", ["GET", "HEAD"])
async def test_safe_methods_need_no_header(client: AsyncClient, method: str) -> None:
    response = await client.request(method, "/api/config")
    assert response.status_code == 200


async def test_non_api_paths_are_untouched(client: AsyncClient) -> None:
    for path in ("/not-api", "/apix", "/"):
        response = await client.post(path)
        assert response.status_code != 403, path


async def test_middleware_passes_non_api_requests_through() -> None:
    inner = FastAPI()

    @inner.post("/not-api")
    async def ok() -> dict[str, bool]:
        return {"ok": True}

    async with AsyncClient(transport=ASGITransport(app=CSRFMiddleware(inner)), base_url="http://test") as c:
        response = await c.post("/not-api")
    assert response.status_code == 200
    assert response.json() == {"ok": True}
