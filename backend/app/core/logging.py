"""Logging (AR-31): plain `key=value` lines to stdout, one request line per request.

The request line holds method, path (no query string), status and duration_ms only:
never bodies, cookies, headers, query strings or env values.
"""

import logging
import sys
import time
from urllib.parse import quote

from starlette.types import ASGIApp, Message, Receive, Scope, Send

request_log = logging.getLogger("app.request")

# `scope["path"]` is percent-decoded: re-encode spaces, control and non-ASCII characters so a
# path can never split or forge the key=value line.
_PATH_SAFE = "/!$&'()*+,;=:@-._~%"


def log_safe_path(path: str) -> str:
    return quote(path, safe=_PATH_SAFE)


def configure_logging() -> None:
    """Plain `key=value` lines to stdout. Never log env values."""
    if not logging.getLogger().handlers:
        logging.basicConfig(
            level=logging.INFO,
            stream=sys.stdout,
            format="ts=%(asctime)s level=%(levelname)s logger=%(name)s %(message)s",
        )
    # Uvicorn's access line carries the query string; the request line below replaces it.
    logging.getLogger("uvicorn.access").disabled = True


class RequestLogMiddleware:
    """Outermost app middleware: logs one line per HTTP request."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        start = time.perf_counter()
        status = 500

        async def send_wrapper(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            duration_ms = (time.perf_counter() - start) * 1000
            request_log.info(
                "event=request method=%s path=%s status=%d duration_ms=%.1f",
                scope["method"],
                log_safe_path(scope["path"]),
                status,
                duration_ms,
            )
