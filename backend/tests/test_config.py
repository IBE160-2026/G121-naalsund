"""Runtime config: `GET /api/config` (AR-25)."""

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.settings import Settings
from app.modules.system.schemas import ConfigOut
from app.modules.system.service import is_mock_mode


async def _config(monkeypatch: pytest.MonkeyPatch, mode: str, key: str) -> dict:
    from app.core.settings import get_settings
    from app.main import create_app

    monkeypatch.setenv("LLM_MODE", mode)
    monkeypatch.setenv("OPENROUTER_API_KEY", key)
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
    assert await _config(monkeypatch, mode, key) == {"mock_mode": expected}


async def test_config_is_public_and_holds_only_mock_mode(client: AsyncClient) -> None:
    response = await client.get("/api/config")
    assert response.status_code == 200
    assert response.json() == {"mock_mode": True}
    assert set(ConfigOut.model_fields) == {"mock_mode"}


def test_is_mock_mode_never_raises_on_a_missing_key() -> None:
    assert is_mock_mode(Settings(_env_file=None, LLM_MODE="auto", OPENROUTER_API_KEY="")) is True
    assert is_mock_mode(Settings(_env_file=None, LLM_MODE="auto", OPENROUTER_API_KEY="k")) is False
