"""System slice service: runtime config (AR-25)."""

from app.core.settings import Settings
from app.modules.system.schemas import ConfigOut


def is_mock_mode(settings: Settings) -> bool:
    """Mock mode when `LLM_MODE=mock` or no OpenRouter key is set. Never raises on a missing key."""
    return settings.LLM_MODE == "mock" or (settings.OPENROUTER_API_KEY or "").strip() == ""


def get_config(settings: Settings) -> ConfigOut:
    return ConfigOut(mock_mode=is_mock_mode(settings))
