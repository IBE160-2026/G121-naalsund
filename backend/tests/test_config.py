"""Runtime config: `GET /api/config` (AR-25)."""

from pathlib import Path

import pytest
from aicoach_engine import load_rules
from httpx import ASGITransport, AsyncClient

from app.core.settings import Settings, is_mock_mode
from app.modules.system.schemas import ConfigOut

CONSENT = {
    "version": "2026-11-25",
    "text": "I understand that every swing clip I send is stored in my swing library on the AIcoach server "
    "until I delete it.",
}

REPO_RULES = Path(__file__).resolve().parents[2] / "config" / "rules.yaml"
GUIDE_STEPS = list(load_rules(REPO_RULES).guide_steps)
UPLOAD = {"formats": ["mp4", "mov"], "max_clip_seconds": 15, "max_upload_mb": 300, "max_clips_per_player": 50}


async def _config(
    monkeypatch: pytest.MonkeyPatch, mode: str, key: str, feature_chat: str = "true", feature_history: str = "false"
) -> dict:
    from app.core.settings import get_settings
    from app.main import create_app

    monkeypatch.setenv("LLM_MODE", mode)
    monkeypatch.setenv("OPENROUTER_API_KEY", key)
    monkeypatch.setenv("FEATURE_CHAT", feature_chat)
    monkeypatch.setenv("FEATURE_HISTORY", feature_history)
    get_settings.cache_clear()
    transport = ASGITransport(app=create_app())
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        response = await c.get("/api/config")
    get_settings.cache_clear()
    assert response.status_code == 200
    return response.json()


@pytest.mark.parametrize(
    ("mode", "key", "expected"),
    [
        ("mock", "", True),
        ("mock", "sk-test-not-real", True),
        ("auto", "", True),
        ("auto", "   ", True),
        ("auto", "sk-test-not-real", False),
    ],
)
async def test_config_mock_mode(app_env: None, monkeypatch, mode: str, key: str, expected: bool) -> None:
    assert await _config(monkeypatch, mode, key) == {
        "mock_mode": expected,
        "chat_enabled": True,
        "history_enabled": False,
        "consent": CONSENT,
        "guide_steps": GUIDE_STEPS,
        "upload": UPLOAD,
    }


@pytest.mark.parametrize(("feature_chat", "expected"), [("true", True), ("false", False)])
async def test_config_chat_enabled_equals_feature_chat(
    app_env: None, monkeypatch, feature_chat: str, expected: bool
) -> None:
    """Story 4.10: `chat_enabled` is `FEATURE_CHAT`; nothing else in the config changes with it."""
    assert await _config(monkeypatch, "mock", "", feature_chat) == {
        "mock_mode": True,
        "chat_enabled": expected,
        "history_enabled": False,
        "consent": CONSENT,
        "guide_steps": GUIDE_STEPS,
        "upload": UPLOAD,
    }


async def test_config_is_public_and_holds_mock_mode_and_consent(client: AsyncClient) -> None:
    from app.core.settings import get_settings

    response = await client.get("/api/config")
    assert response.status_code == 200
    assert response.json() == {
        "mock_mode": True,
        "chat_enabled": get_settings().FEATURE_CHAT,
        "history_enabled": get_settings().FEATURE_HISTORY,
        "consent": CONSENT,
        "guide_steps": GUIDE_STEPS,
        "upload": UPLOAD,
    }
    assert set(ConfigOut.model_fields) == {"mock_mode", "chat_enabled", "history_enabled", "consent", "guide_steps", "upload"}


def test_config_upload_limits_follow_the_settings() -> None:
    """AR-24: the limits come from `Settings` and `CLIP_EXTENSIONS`, never from a literal in the config."""
    from app.core.files import CLIP_EXTENSIONS
    from app.modules.system.service import get_config

    config = get_config(
        Settings(_env_file=None, LLM_MODE="mock", MAX_CLIP_SECONDS=9, MAX_UPLOAD_MB=120, MAX_CLIPS_PER_PLAYER=3)
    )
    assert config.upload.model_dump() == {
        "formats": ["mp4", "mov"],
        "max_clip_seconds": 9,
        "max_upload_mb": 120,
        "max_clips_per_player": 3,
    }
    assert set(config.upload.formats) == set(CLIP_EXTENSIONS)


async def test_config_guide_steps_equal_the_rule_table_and_cover_every_reason(client: AsyncClient) -> None:
    """AR-7: `guide_steps` is `load_rules().guide_steps`, in order, and every reason links to one of them."""
    table = load_rules(REPO_RULES)
    response = await client.get("/api/config")
    steps = response.json()["guide_steps"]
    assert steps == list(table.guide_steps)
    assert steps == ["view", "position", "distance", "frame-rate", "framing", "one-swing-light"]
    assert table.reasons, "rules.yaml has reasons"
    for code, reason in table.reasons.items():
        assert reason.guide_step in steps, code


async def test_config_head_still_answers(client: AsyncClient) -> None:
    response = await client.head("/api/config")
    assert response.status_code == 200


def test_config_consent_comes_from_the_identity_slice(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.modules.identity import service as identity_service
    from app.modules.identity.consent import Consent
    from app.modules.system.service import get_config

    monkeypatch.setattr(identity_service, "current_consent", lambda: Consent(version="v-test", text="t-test"))
    config = get_config(Settings(_env_file=None, LLM_MODE="mock"))
    assert config.consent.model_dump() == {"version": "v-test", "text": "t-test"}


def test_is_mock_mode_never_raises_on_a_missing_key() -> None:
    assert is_mock_mode(Settings(_env_file=None, LLM_MODE="auto", OPENROUTER_API_KEY="")) is True
    assert is_mock_mode(Settings(_env_file=None, LLM_MODE="auto", OPENROUTER_API_KEY="k")) is False


def test_is_mock_mode_has_one_definition_in_core_settings() -> None:
    """Story 4.2: the system slice uses the core function; it does not define its own."""
    from app.core import settings as core_settings
    from app.modules.system import service

    assert service.is_mock_mode is core_settings.is_mock_mode
    assert is_mock_mode(Settings(_env_file=None, LLM_MODE="mock", OPENROUTER_API_KEY="k")) is True
    assert is_mock_mode(Settings(_env_file=None, LLM_MODE="auto", OPENROUTER_API_KEY="   ")) is True
