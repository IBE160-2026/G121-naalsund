"""System slice response models (AR-24)."""

from typing import Literal

from app.core.schemas import ApiModel


class ConfigOut(ApiModel):
    """Public runtime config. Only fields whose feature exists (`mock_mode` now)."""

    mock_mode: bool


class HealthOut(ApiModel):
    status: Literal["ok"]
