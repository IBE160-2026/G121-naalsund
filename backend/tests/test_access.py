"""Deny-by-default (AR-18, FR-2): every `/api` route depends on `current_user` unless it is one of
the public routes listed here. A new route that forgets `CurrentUser` fails this test."""

from collections.abc import Iterator

import pytest
from fastapi import Depends, FastAPI
from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute, APIRouter, RouteContext, iter_route_contexts
from httpx import AsyncClient
from starlette.routing import Route

from app.core.auth import AuthUser, CurrentUser, current_user
from tests.conftest import CSRF

# (method, path) pairs that are public on purpose.
PUBLIC: frozenset[tuple[str, str]] = frozenset({
    ("POST", "/api/auth/signup"),
    ("POST", "/api/auth/signin"),
    ("GET", "/api/config"),
    ("HEAD", "/api/config"),
    ("GET", "/api/health"),
    ("HEAD", "/api/health"),
})  # fmt: skip
# FastAPI's own schema and docs routes (plain Starlette routes, no dependencies).
FASTAPI_DOCS = frozenset({"/api/openapi.json", "/api/docs", "/api/docs/oauth2-redirect"})


def _calls(dependant: Dependant) -> Iterator[object]:
    for dep in dependant.dependencies:
        yield dep.call
        yield from _calls(dep)


def _is_api(path: str) -> bool:
    return path == "/api" or path.startswith("/api/")


def _api_routes(app: FastAPI) -> Iterator[tuple[RouteContext, str, list[str]]]:
    """Every `/api` route with its effective path and methods. Included routers are walked through
    FastAPI's own `iter_route_contexts` (the same walk the OpenAPI export uses), so router-level
    prefixes and dependencies count."""
    for context in iter_route_contexts(app.routes):
        path = context.path or ""
        if _is_api(path):
            yield context, path, sorted(context.methods or ())


def _is_protected(context: RouteContext) -> bool:
    dependant = getattr(context, "dependant", None)
    return dependant is not None and current_user in set(_calls(dependant))


def unprotected_routes(app: FastAPI) -> list[str]:
    """`"<METHOD> <path>"` for every `/api` route that is neither public nor behind `current_user`."""
    found: list[str] = []
    for context, path, methods in _api_routes(app):
        if isinstance(context.original_route, APIRoute):
            protected = _is_protected(context)
            found.extend(f"{m} {path}" for m in methods if not protected and (m, path) not in PUBLIC)
        elif not (isinstance(context.original_route, Route) and path in FASTAPI_DOCS):
            found.append(f"{','.join(methods) or 'ANY'} {path}")
    return found


def all_api_routes(app: FastAPI) -> set[tuple[str, str]]:
    return {(m, path) for _, path, methods in _api_routes(app) for m in methods}


def protected_routes(app: FastAPI) -> list[tuple[str, str]]:
    """(method, path) for every `/api` route behind `current_user`."""
    return [
        (m, path)
        for context, path, methods in _api_routes(app)
        if isinstance(context.original_route, APIRoute) and _is_protected(context)
        for m in methods
    ]


def _real_app() -> FastAPI:
    from app.main import create_app

    return create_app()


def test_every_api_route_is_protected_or_public() -> None:
    app = _real_app()
    # Not vacuous: the walk sees the included routers' routes.
    assert {("GET", "/api/me"), ("POST", "/api/auth/signin"), ("GET", "/api/openapi.json")} <= all_api_routes(app)
    assert unprotected_routes(app) == []


def test_the_public_routes_exist_and_are_not_protected() -> None:
    app = _real_app()
    assert PUBLIC <= all_api_routes(app)
    assert not PUBLIC & set(protected_routes(app))
    assert ("GET", "/api/me") in protected_routes(app)


def test_the_checker_sees_routes_in_included_routers_and_router_dependencies() -> None:
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    open_router = APIRouter(prefix="/api/open")
    guarded_router = APIRouter(prefix="/api/guarded", dependencies=[Depends(current_user)])

    @open_router.get("/a")
    async def a() -> dict[str, str]:
        return {}

    @guarded_router.get("/b")
    async def b() -> dict[str, str]:
        return {}

    app.include_router(open_router)
    app.include_router(guarded_router)
    assert unprotected_routes(app) == ["GET /api/open/a"]
    assert protected_routes(app) == [("GET", "/api/guarded/b")]


def test_the_checker_reports_a_route_that_forgets_current_user() -> None:
    app = FastAPI(openapi_url="/api/openapi.json", docs_url="/api/docs")

    @app.get("/api/x")
    async def x() -> dict[str, str]:
        return {}

    @app.get("/api/y")
    async def y(user: CurrentUser) -> dict[str, str]:
        return {"email": user.email}

    async def nested(user: AuthUser = Depends(current_user)) -> AuthUser:  # noqa: B008
        return user

    @app.post("/api/z")
    async def z(user: AuthUser = Depends(nested)) -> dict[str, str]:  # noqa: B008
        return {"email": user.email}

    @app.get("/api/config")  # a public (method, path) pair is never reported
    async def config() -> dict[str, str]:
        return {}

    @app.get("/elsewhere")
    async def elsewhere() -> dict[str, str]:
        return {}

    assert unprotected_routes(app) == ["GET /api/x"]


def test_the_checker_reports_a_plain_starlette_route_under_api() -> None:
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)

    async def raw(_request) -> None:  # noqa: ANN001
        return None

    app.router.routes.append(Route("/api/raw", raw, methods=["GET"]))
    assert unprotected_routes(app) == ["GET,HEAD /api/raw"]


def _protected_params() -> list[tuple[str, str]]:
    return protected_routes(_real_app())


@pytest.mark.parametrize(("method", "path"), _protected_params())
async def test_every_protected_route_is_401_without_a_cookie(client: AsyncClient, method: str, path: str) -> None:
    url = path.replace("{", "").replace("}", "")  # any value fills a path parameter: auth runs first
    response = await client.request(method, url, headers=CSRF, json={} if method not in {"GET", "HEAD"} else None)
    assert response.status_code == 401
    if method != "HEAD":
        assert response.json()["error"]["code"] == "not_authenticated"
