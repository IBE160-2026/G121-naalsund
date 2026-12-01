"""CSRF guard (AR-22): pure ASGI middleware that runs before routing.

Any `/api` request whose method is not GET or HEAD must carry exactly
`X-Requested-With: aicoach`; otherwise it is refused with 403 `csrf_header_missing`.
Paths outside `/api` are never touched.
"""

from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.errors import ErrorCode, error_json

HEADER = b"x-requested-with"
VALUE = b"aicoach"
SAFE_METHODS = frozenset({"GET", "HEAD"})


def is_api_path(path: str) -> bool:
    return path == "/api" or path.startswith("/api/")


class CSRFMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] in SAFE_METHODS or not is_api_path(scope["path"]):
            await self.app(scope, receive, send)
            return
        values = [value for name, value in scope["headers"] if name == HEADER]
        if values == [VALUE]:
            await self.app(scope, receive, send)
            return
        response = error_json(403, ErrorCode.CSRF_HEADER_MISSING)
        await response(scope, receive, send)
