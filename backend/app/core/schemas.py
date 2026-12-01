"""Shared base for API models (AR-29).

Fields are snake_case (as written; no aliases). Datetimes are serialised to JSON as
UTC ISO 8601 with a `Z` suffix; a naive datetime is treated as UTC.
"""

from datetime import UTC, datetime

from pydantic import BaseModel, field_serializer


def to_utc_z(value: datetime) -> str:
    value = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
    return value.isoformat().replace("+00:00", "Z")


class ApiModel(BaseModel):
    """Base for every request/response model of the API."""

    @field_serializer("*", mode="wrap", when_used="json", check_fields=False)
    def _utc_datetimes(self, value, handler):  # noqa: ANN001 - no return annotation keeps the field's schema
        if isinstance(value, datetime):
            return to_utc_z(value)
        return handler(value)
