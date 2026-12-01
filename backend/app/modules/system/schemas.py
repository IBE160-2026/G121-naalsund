"""System slice response models (AR-24)."""

from typing import Literal

from app.core.schemas import ApiModel


class ConsentOut(ApiModel):
    """The one library consent: its version and the exact label text (AR-22, UX-DR36)."""

    version: str
    text: str


class ConfigOut(ApiModel):
    """Public runtime config. Only fields whose feature exists."""

    mock_mode: bool
    consent: ConsentOut


class HealthOut(ApiModel):
    status: Literal["ok"]
