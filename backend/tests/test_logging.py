"""Request log line (AR-31) and the shared API model base (AR-29)."""

import logging
from datetime import UTC, datetime, timedelta, timezone

import pytest
from httpx import AsyncClient

from app.core.schemas import ApiModel


async def test_request_line_has_method_path_status_duration(client: AsyncClient, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    response = await client.get(
        "/api/config?token=query-secret-xyz",
        headers={"Cookie": "session=cookie-secret-xyz", "Authorization": "Bearer header-secret-xyz"},
    )
    assert response.status_code == 200
    lines = [r.getMessage() for r in caplog.records if r.name == "app.request"]
    assert len(lines) == 1
    line = lines[0]
    assert line.startswith("event=request method=GET path=/api/config status=200 duration_ms=")
    float(line.rsplit("duration_ms=", 1)[1])
    app_text = " | ".join(r.getMessage() for r in caplog.records if r.name.startswith(("app", "uvicorn")))
    for leak in ("query-secret-xyz", "cookie-secret-xyz", "header-secret-xyz", "token="):
        assert leak not in app_text


def test_uvicorn_access_log_is_off() -> None:
    from app.core.logging import configure_logging

    configure_logging()
    assert logging.getLogger("uvicorn.access").disabled is True


async def test_csrf_refusal_is_logged_with_its_status(client: AsyncClient, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    await client.post("/api/health", content=b'{"password": "body-secret-xyz"}')
    lines = [r.getMessage() for r in caplog.records if r.name == "app.request"]
    assert any("method=POST path=/api/health status=403" in line for line in lines)
    assert "body-secret-xyz" not in caplog.text


async def test_request_line_escapes_spaces_and_control_characters(
    client: AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    await client.get("/api/x%0Aevent=request%20method=GET%20status=200")
    lines = [r.getMessage() for r in caplog.records if r.name == "app.request"]
    assert len(lines) == 1
    line = lines[0]
    assert "\n" not in line
    assert len(line.split(" ")) == 5  # event, method, path, status, duration_ms
    assert "path=/api/x%0Aevent=request%20method=GET%20status=200 status=404" in line


class Stamp(ApiModel):
    created_at: datetime
    note_text: str = "x"


def test_api_model_datetime_is_utc_with_z() -> None:
    aware = Stamp(created_at=datetime(2026, 12, 1, 13, 30, tzinfo=timezone(timedelta(hours=1))))
    assert aware.model_dump(mode="json")["created_at"] == "2026-12-01T12:30:00Z"
    naive = Stamp(created_at=datetime(2026, 12, 1, 12, 30, 5))
    assert naive.model_dump_json() == '{"created_at":"2026-12-01T12:30:05Z","note_text":"x"}'
    utc = Stamp(created_at=datetime(2026, 12, 1, 12, 30, tzinfo=UTC))
    assert utc.model_dump(mode="json")["created_at"].endswith("Z")
    assert isinstance(utc.model_dump()["created_at"], datetime)  # python mode keeps the datetime


def test_api_model_keeps_the_datetime_schema() -> None:
    schema = Stamp.model_json_schema(mode="serialization")
    assert schema["properties"]["created_at"] == {"format": "date-time", "title": "Created At", "type": "string"}
    assert "note_text" in schema["properties"]
