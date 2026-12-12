from pathlib import Path

import pytest

from app.core.settings import ENV_FILES, Settings

OPTIONAL = ["JWT_SECRET", "OPENROUTER_API_KEY", "POSE_BACKEND", "EVAL_DATA_DIR", "DEV_LAN_ORIGIN", "OPENROUTER_MODEL"]


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in Settings.model_fields:
        monkeypatch.delenv(name, raising=False)


def test_defaults_without_env(clean_env: None) -> None:
    settings = Settings(_env_file=None)
    for name in OPTIONAL:
        assert getattr(settings, name) == ""
    assert settings.OPENROUTER_MODEL == ""
    assert settings.APP_ENV == "local"
    assert settings.LLM_MODE == "auto"
    assert settings.ACCESS_TOKEN_EXPIRE_MINUTES == 43200
    assert settings.MAX_UPLOAD_MB == 300
    assert settings.FEATURE_CHAT is True
    assert settings.FEATURE_HISTORY is False


def test_unknown_env_vars_are_ignored(clean_env: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SOME_LATER_SLICE_VARIABLE", "x")
    settings = Settings(_env_file=None)
    assert not hasattr(settings, "SOME_LATER_SLICE_VARIABLE")


def test_env_overrides_default(clean_env: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "demo")
    assert Settings(_env_file=None).APP_ENV == "demo"


def test_invalid_app_env_and_llm_mode_are_rejected(clean_env: None, monkeypatch: pytest.MonkeyPatch) -> None:
    from pydantic import ValidationError

    monkeypatch.setenv("APP_ENV", "Demo")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
    monkeypatch.setenv("APP_ENV", "local")
    monkeypatch.setenv("LLM_MODE", "real")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_env_files_order_root_then_backend(clean_env: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert (ENV_FILES[0].parent / "docker-compose.yml").is_file()
    assert ENV_FILES[0].name == ".env" and ENV_FILES[1].name == ".env"

    root_env = tmp_path / "root.env"
    backend_env = tmp_path / "backend.env"
    root_env.write_text("POSE_BACKEND=mediapipe\nEVENT_DETECTOR=swingnet\n", encoding="utf-8")
    backend_env.write_text("POSE_BACKEND=rtmpose\n", encoding="utf-8")

    settings = Settings(_env_file=(root_env, backend_env))
    assert settings.POSE_BACKEND == "rtmpose"  # second file wins
    assert settings.EVENT_DETECTOR == "swingnet"  # first file still applies

    monkeypatch.setenv("POSE_BACKEND", "from-env")
    assert Settings(_env_file=(root_env, backend_env)).POSE_BACKEND == "from-env"  # real env wins


def test_env_example_starts_in_mock_mode_with_the_chosen_model(clean_env: None) -> None:
    """A fresh `copy .env.example .env` start: the model is set, the key is blank, mock mode (Story 6.1)."""
    from aicoach_engine import load_rules

    from app.core.settings import is_mock_mode
    from app.modules.coach.llm import MODEL_PRICES_USD_PER_MTOK, MockCoachLLM, get_coach_llm
    from app.modules.system.service import get_config

    repo = ENV_FILES[0].parent
    settings = Settings(_env_file=repo / ".env.example")
    assert settings.OPENROUTER_MODEL == "google/gemini-2.5-flash-lite"
    assert settings.OPENROUTER_MODEL in MODEL_PRICES_USD_PER_MTOK  # an unreported cost is never null
    assert settings.LLM_MODE == "auto"
    assert settings.OPENROUTER_API_KEY == ""
    assert settings.LLM_TIMEOUT_SECONDS == 20
    assert settings.AI_USD_NOK == 10.5
    assert is_mock_mode(settings) is True
    assert get_config(settings).mock_mode is True
    assert isinstance(get_coach_llm(settings, load_rules(repo / "config" / "rules.yaml")), MockCoachLLM)
