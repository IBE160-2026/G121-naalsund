"""`.env.example` guard (Story 8.6): the examiner copies it unchanged, so it must hold every settings
field and every setup-guide §3 variable, keep the secrets empty, start in mock mode and never carry
a real OpenRouter key."""

import re
from pathlib import Path

import pytest

from app.core.settings import ENV_FILES, Settings

REPO_ROOT = ENV_FILES[0].parent
ENV_EXAMPLE = REPO_ROOT / ".env.example"
SETUP_GUIDE = (
    REPO_ROOT
    / "docs/_bmad-output/planning-artifacts/architecture/architecture-AIcoach-2026-11-25/setup-guide.md"
)
KEY_PATTERN = re.compile(r"sk-or-v1-[0-9a-f]{64}")

REQUIRED_VALUES = {
    "LLM_MODE": "auto",
    "EVENT_DETECTOR": "wrist",
    "FEATURE_HISTORY": "false",
    "FEATURE_CHAT": "true",
    "JWT_SECRET": "",
    "OPENROUTER_API_KEY": "",
}


def _pairs() -> list[tuple[str, str]]:
    pairs = []
    for line in ENV_EXAMPLE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, value = line.partition("=")
        assert sep, f"not a KEY=value line: {line!r}"
        pairs.append((key.strip(), value.strip()))
    return pairs


def _values() -> dict[str, str]:
    return dict(_pairs())


def _setup_guide_variables() -> set[str]:
    text = SETUP_GUIDE.read_text(encoding="utf-8")
    start = text.index("## 3. Environment variables")
    section = text[start : text.index("\n## 4.", start)]
    names: set[str] = set()
    for row in re.findall(r"^\| (`[A-Z0-9_]+`(?: / `[A-Z0-9_]+`)*) \|", section, re.MULTILINE):
        names.update(re.findall(r"`([A-Z0-9_]+)`", row))
    return names


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in Settings.model_fields:
        monkeypatch.delenv(name, raising=False)


def test_no_duplicate_keys() -> None:
    keys = [k for k, _ in _pairs()]
    dupes = sorted({k for k in keys if keys.count(k) > 1})
    assert not dupes, f"duplicate keys in .env.example: {dupes}"


def test_setup_guide_section_3_is_parsed() -> None:
    names = _setup_guide_variables()
    # rows with several names are split, e.g. `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB`
    assert {"APP_ENV", "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB", "DEV_LAN_ORIGIN"} <= names


def test_every_settings_field_is_present() -> None:
    missing = sorted(set(Settings.model_fields) - set(_values()))
    assert not missing, f".env.example lacks settings fields: {missing}"


def test_every_setup_guide_variable_is_present() -> None:
    missing = sorted(_setup_guide_variables() - set(_values()))
    assert not missing, f".env.example lacks setup-guide §3 variables: {missing}"


def test_no_unknown_keys() -> None:
    """The key set is exactly the settings fields plus the setup-guide §3 variables (POSTGRES_* are
    read by the `db` service, not by `Settings`)."""
    extra = sorted(set(_values()) - set(Settings.model_fields) - _setup_guide_variables())
    assert not extra, f".env.example has keys no settings field or §3 row names: {extra}"


@pytest.mark.parametrize(("key", "expected"), sorted(REQUIRED_VALUES.items()))
def test_required_value(key: str, expected: str) -> None:
    assert _values()[key] == expected, f"{key} must be {expected!r} in .env.example"


def test_env_example_has_no_openrouter_key() -> None:
    text = ENV_EXAMPLE.read_text(encoding="utf-8")
    assert len(KEY_PATTERN.findall(text)) == 0, ".env.example holds a real OpenRouter key"


def test_settings_load_from_env_example_in_mock_mode(clean_env: None) -> None:
    from app.core.settings import is_mock_mode

    settings = Settings(_env_file=ENV_EXAMPLE)
    assert settings.LLM_MODE == "auto"
    assert settings.EVENT_DETECTOR == "wrist"
    assert settings.FEATURE_CHAT is True
    assert settings.FEATURE_HISTORY is False
    assert settings.JWT_SECRET == ""
    assert settings.OPENROUTER_API_KEY == ""
    assert is_mock_mode(settings) is True
