"""System slice response models (AR-24)."""

from enum import Enum
from typing import Literal

from app.core.rules import get_rule_table
from app.core.schemas import ApiModel

# The filming-guide step slugs, in rules order, built from `rules.yaml` `guide_steps` (never a
# hand-written list): a renamed slug changes the OpenAPI enum and fails the freshness checks (AR-28).
GuideStep = Enum("GuideStep", [(slug, slug) for slug in get_rule_table().guide_steps], type=str)  # type: ignore[misc]
GuideStep.__doc__ = "A filming-guide step slug from `rules.yaml` `guide_steps`, in guide order."


class ConsentOut(ApiModel):
    """The one library consent: its version and the exact label text (AR-22, UX-DR36)."""

    version: str
    text: str


class UploadLimitsOut(ApiModel):
    """The clip upload limits the frontend reads instead of hard-coding them (AR-24)."""

    formats: list[str]
    max_clip_seconds: int
    max_upload_mb: int
    max_clips_per_player: int


class ConfigOut(ApiModel):
    """Public runtime config. Only fields whose feature exists."""

    mock_mode: bool
    chat_enabled: bool
    history_enabled: bool
    consent: ConsentOut
    guide_steps: list[GuideStep]  # type: ignore[valid-type]
    upload: UploadLimitsOut


class HealthOut(ApiModel):
    status: Literal["ok"]
