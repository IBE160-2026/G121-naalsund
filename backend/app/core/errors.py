"""The one error envelope and the one list of error codes (AR-23, AR-29).

Every `/api` failure body is exactly `{"error": {"code": "<code>", "message": "<text>"}}`.
Codes come only from `ErrorCode`; a slice that needs a new code adds it here.
"""

import logging
import traceback
from enum import StrEnum
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

log = logging.getLogger("app.errors")


class ErrorCode(StrEnum):
    """The one list of error codes the API may emit."""

    NOT_FOUND = "not_found"
    METHOD_NOT_ALLOWED = "method_not_allowed"
    VALIDATION_ERROR = "validation_error"
    INTERNAL_ERROR = "internal_error"
    DATABASE_UNAVAILABLE = "database_unavailable"
    CSRF_HEADER_MISSING = "csrf_header_missing"
    EMAIL_INVALID = "email_invalid"
    PASSWORD_INVALID = "password_invalid"
    CONSENT_REQUIRED = "consent_required"
    CONSENT_OUTDATED = "consent_outdated"
    EMAIL_TAKEN = "email_taken"
    INVALID_CREDENTIALS = "invalid_credentials"
    NOT_AUTHENTICATED = "not_authenticated"
    SESSION_INVALID = "session_invalid"
    LIBRARY_FULL = "library_full"
    UNSUPPORTED_FORMAT = "unsupported_format"
    NO_VIDEO_STREAM = "no_video_stream"
    CLIP_TOO_LONG = "clip_too_long"
    UPLOAD_TOO_LARGE = "upload_too_large"
    RESULT_OUTDATED = "result_outdated"
    RETRY_NOT_ALLOWED = "retry_not_allowed"
    PLAYBACK_NOT_READY = "playback_not_ready"
    PLAYBACK_UNAVAILABLE = "playback_unavailable"
    RANGE_NOT_SATISFIABLE = "range_not_satisfiable"
    ANALYSIS_IN_PROGRESS = "analysis_in_progress"
    CHAT_NOT_AVAILABLE = "chat_not_available"
    LLM_UNAVAILABLE = "llm_unavailable"
    FEATURE_DISABLED = "feature_disabled"
    QUESTION_INVALID = "question_invalid"
    COMPARE_SAME_ANALYSIS = "compare_same_analysis"
    COMPARE_NOT_AVAILABLE = "compare_not_available"


class ErrorBody(BaseModel):
    code: ErrorCode
    message: str


class ErrorResponse(BaseModel):
    """The error envelope: `{"error": {"code", "message"}}`."""

    error: ErrorBody


class ApiError(Exception):
    """Raise from a route or service to answer with the envelope."""

    def __init__(
        self, status: int, code: ErrorCode | str, message: str, headers: dict[str, str] | None = None
    ) -> None:
        # Only members of the one list are accepted (ValueError otherwise).
        self.code = ErrorCode(code)
        self.status = status
        self.message = message
        # Extra response headers, e.g. the `Set-Cookie` that clears a dead session.
        self.headers = headers
        super().__init__(f"{status} {self.code}")


MESSAGES: dict[ErrorCode, str] = {
    ErrorCode.NOT_FOUND: "Not found.",
    ErrorCode.METHOD_NOT_ALLOWED: "Method not allowed.",
    ErrorCode.VALIDATION_ERROR: "The request is not valid.",
    ErrorCode.INTERNAL_ERROR: "Something went wrong on the server.",
    ErrorCode.DATABASE_UNAVAILABLE: "The database is not reachable.",
    ErrorCode.CSRF_HEADER_MISSING: "The X-Requested-With header is missing or wrong.",
    ErrorCode.EMAIL_INVALID: "Enter a valid email address.",
    ErrorCode.PASSWORD_INVALID: "Use a password of 8 to 72 characters.",
    ErrorCode.CONSENT_REQUIRED: "Tick the box to create your account.",
    ErrorCode.CONSENT_OUTDATED: "The consent text has changed. Read it and tick the box again.",
    ErrorCode.EMAIL_TAKEN: "An account with this email already exists.",
    ErrorCode.INVALID_CREDENTIALS: "That email and password don't match.",
    ErrorCode.NOT_AUTHENTICATED: "Sign in to continue.",
    ErrorCode.SESSION_INVALID: "Your session has ended. Sign in again.",
    ErrorCode.LIBRARY_FULL: "Your swing library is full (50 clips). Delete a clip before sending a new one.",
    ErrorCode.UNSUPPORTED_FORMAT: "Send an mp4 or mov clip.",
    ErrorCode.NO_VIDEO_STREAM: "I couldn't find a video in that file. Send an mp4 or mov clip.",
    ErrorCode.CLIP_TOO_LONG: "That clip is longer than 15 s. Trim it to one swing and send it again.",
    ErrorCode.UPLOAD_TOO_LARGE: "That file is over 300 MB. Trim it and send it again.",
    ErrorCode.RESULT_OUTDATED: "This result was made by an older version of AIcoach and can't be shown.",
    ErrorCode.RETRY_NOT_ALLOWED: "This analysis can't be run again. Send the clip as a new swing.",
    ErrorCode.PLAYBACK_NOT_READY: "This clip is still being prepared for playback.",
    ErrorCode.PLAYBACK_UNAVAILABLE: "This clip can't be played back.",
    ErrorCode.RANGE_NOT_SATISFIABLE: "The requested byte range is outside the file.",
    ErrorCode.ANALYSIS_IN_PROGRESS: "You can delete this once the analysis has finished.",
    ErrorCode.CHAT_NOT_AVAILABLE: "You can ask the coach once the result is ready.",
    ErrorCode.LLM_UNAVAILABLE: "The coach can't answer questions right now. Your result is complete.",
    ErrorCode.FEATURE_DISABLED: "This feature is turned off.",
    ErrorCode.QUESTION_INVALID: "Ask a question of 1 to 500 characters.",
    ErrorCode.COMPARE_SAME_ANALYSIS: "Choose two different analyses to compare.",
    ErrorCode.COMPARE_NOT_AVAILABLE: "You can compare two analyses once both have a result.",
}


def not_found() -> ApiError:
    """`404 not_found`: the one answer for a thing that does not exist or is not the caller's (FR-2)."""
    return ApiError(404, ErrorCode.NOT_FOUND, MESSAGES[ErrorCode.NOT_FOUND])


def envelope(code: ErrorCode, message: str) -> dict[str, Any]:
    return ErrorResponse(error=ErrorBody(code=code, message=message)).model_dump(mode="json")


def error_json(status: int, code: ErrorCode, message: str | None = None, headers: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse(status_code=status, content=envelope(code, message or MESSAGES[code]), headers=headers)


def code_for_status(status: int) -> ErrorCode:
    """Map an HTTP status without a specific code to the closest list member."""
    if status == 404:
        return ErrorCode.NOT_FOUND
    if status == 405:
        return ErrorCode.METHOD_NOT_ALLOWED
    if 400 <= status < 500:
        return ErrorCode.VALIDATION_ERROR
    return ErrorCode.INTERNAL_ERROR


async def _api_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, ApiError)
    return error_json(exc.status, exc.code, exc.message, headers=exc.headers)


async def _http_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)
    # The detail text is never echoed: the message comes from the fixed list.
    return error_json(exc.status_code, code_for_status(exc.status_code), headers=exc.headers)


async def _validation_error(_: Request, exc: Exception) -> JSONResponse:
    # Never echo the input; the message is fixed.
    return error_json(422, ErrorCode.VALIDATION_ERROR)


def log_unhandled(exc: BaseException) -> None:
    """Type and traceback frames only: never the exception message (it may hold input or SQL parameters)."""
    frames = "".join(traceback.format_tb(exc.__traceback__)).rstrip()
    log.error("event=unhandled_error exc=%s\n%s", type(exc).__name__, frames)


class UnhandledErrorMiddleware:
    """Innermost app middleware: turns an unhandled exception into the 500 envelope.

    The exception never propagates past the app, so neither Starlette's ServerErrorMiddleware
    nor uvicorn logs it (with its message) a second time.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = False

        async def send_wrapper(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception as exc:  # noqa: BLE001 - the one place that catches everything
            log_unhandled(exc)
            if not started:
                await error_json(500, ErrorCode.INTERNAL_ERROR)(scope, receive, send)


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _api_error)
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    # Unhandled exceptions: `UnhandledErrorMiddleware` (added innermost in `create_app`).


def _response(description: str) -> dict[str, Any]:
    return {"model": ErrorResponse, "description": description}


# Envelope responses routers declare, e.g. `responses=error_responses(503)`.
ERROR_RESPONSES: dict[int, dict[str, Any]] = {
    401: _response("Not signed in (`invalid_credentials`, `not_authenticated`, `session_invalid`)"),
    403: _response("CSRF header missing (`csrf_header_missing`)"),
    404: _response("Not found (`not_found`, `feature_disabled`)"),
    405: _response("Method not allowed (`method_not_allowed`)"),
    409: _response(
        "Conflict (`email_taken`, `library_full`, `result_outdated`, `retry_not_allowed`, `playback_not_ready`, "
        "`playback_unavailable`, `analysis_in_progress`, `chat_not_available`, `compare_not_available`)"
    ),
    413: _response("Upload too large (`upload_too_large`)"),
    415: _response("Unsupported format (`unsupported_format`)"),
    416: _response("Range not satisfiable (`range_not_satisfiable`)"),
    422: _response(
        "Validation error (`validation_error`, `email_invalid`, `password_invalid`, `consent_required`, "
        "`consent_outdated`, `no_video_stream`, `clip_too_long`, `question_invalid`, `compare_same_analysis`)"
    ),
    500: _response("Internal error (`internal_error`)"),
    503: _response("Service unavailable (`database_unavailable`, `llm_unavailable`)"),
}


def error_responses(*statuses: int) -> dict[int | str, dict[str, Any]]:
    return {status: ERROR_RESPONSES[status] for status in statuses}
