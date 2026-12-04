"""System slice service: runtime config (AR-25)."""

from app.core.files import CLIP_EXTENSIONS
from app.core.rules import get_rule_table
from app.core.settings import Settings
from app.modules.identity import service as identity_service
from app.modules.system.schemas import ConfigOut, ConsentOut, GuideStep, UploadLimitsOut

# `CLIP_EXTENSIONS` is a set; the config lists the accepted formats in this fixed display order,
# followed by any other accepted extension in sorted order.
CLIP_FORMAT_ORDER = ("mp4", "mov")


def is_mock_mode(settings: Settings) -> bool:
    """Mock mode when `LLM_MODE=mock` or no OpenRouter key is set. Never raises on a missing key."""
    return settings.LLM_MODE == "mock" or (settings.OPENROUTER_API_KEY or "").strip() == ""


def clip_formats() -> list[str]:
    ordered = [ext for ext in CLIP_FORMAT_ORDER if ext in CLIP_EXTENSIONS]
    return ordered + sorted(CLIP_EXTENSIONS - set(ordered))


def get_config(settings: Settings) -> ConfigOut:
    consent = identity_service.current_consent()
    return ConfigOut(
        mock_mode=is_mock_mode(settings),
        consent=ConsentOut(version=consent.version, text=consent.text),
        guide_steps=[GuideStep(slug) for slug in get_rule_table().guide_steps],
        upload=UploadLimitsOut(
            formats=clip_formats(),
            max_clip_seconds=settings.MAX_CLIP_SECONDS,
            max_upload_mb=settings.MAX_UPLOAD_MB,
            max_clips_per_player=settings.MAX_CLIPS_PER_PLAYER,
        ),
    )
