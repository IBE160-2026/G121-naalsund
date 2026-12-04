"""System slice service: runtime config (AR-25)."""

from app.core.rules import get_rule_table
from app.core.settings import Settings
from app.modules.identity import service as identity_service
from app.modules.system.schemas import ConfigOut, ConsentOut, GuideStep


def is_mock_mode(settings: Settings) -> bool:
    """Mock mode when `LLM_MODE=mock` or no OpenRouter key is set. Never raises on a missing key."""
    return settings.LLM_MODE == "mock" or (settings.OPENROUTER_API_KEY or "").strip() == ""


def get_config(settings: Settings) -> ConfigOut:
    consent = identity_service.current_consent()
    return ConfigOut(
        mock_mode=is_mock_mode(settings),
        consent=ConsentOut(version=consent.version, text=consent.text),
        guide_steps=[GuideStep(slug) for slug in get_rule_table().guide_steps],
    )
