"""The app's rule-table loader: `RULES_PATH` resolution, caching, and a bad file stopping startup (AR-7)."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from aicoach_engine import RulesError, load_rules

from app.core import rules
from app.core.rules import get_rule_table, rules_path
from app.core.settings import Settings, get_settings

REPO_ROOT = Path(__file__).resolve().parents[2]
REPO_RULES = REPO_ROOT / "config" / "rules.yaml"


@pytest.fixture
def fresh_rule_table() -> Iterator[None]:
    """Clear the cached table (and settings) before and after, so other tests get the real file."""
    get_rule_table.cache_clear()
    get_settings.cache_clear()
    yield
    get_rule_table.cache_clear()
    get_settings.cache_clear()


def test_backend_dir_parent_is_the_repo_root() -> None:
    assert rules.REPO_ROOT == REPO_ROOT
    assert REPO_RULES.is_file()


def test_absolute_rules_path_is_used_as_is(tmp_path: Path) -> None:
    target = tmp_path / "elsewhere" / "rules.yaml"
    assert rules_path(Settings(_env_file=None, RULES_PATH=str(target))) == target


def test_relative_rules_path_prefers_the_cwd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "rules.yaml").write_text("x", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert rules_path(Settings(_env_file=None, RULES_PATH="config/rules.yaml")) == tmp_path / "config" / "rules.yaml"


def test_relative_rules_path_falls_back_to_the_repo_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)  # like `uvicorn` from backend/: no config/ under the cwd
    assert rules_path(Settings(_env_file=None, RULES_PATH="config/rules.yaml")) == REPO_RULES


def test_rule_table_is_loaded_once_and_equals_the_repo_file(fresh_rule_table: None, monkeypatch) -> None:
    monkeypatch.setenv("RULES_PATH", "config/rules.yaml")
    first = get_rule_table()
    assert get_rule_table() is first
    assert first.guide_steps == load_rules(REPO_RULES).guide_steps
    assert first.rules_hash == load_rules(REPO_RULES).rules_hash


def test_bad_rules_file_raises(fresh_rule_table: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bad = tmp_path / "rules.yaml"
    bad.write_text("not: [a, rule, table]\n", encoding="utf-8")
    monkeypatch.setenv("RULES_PATH", str(bad))
    with pytest.raises(RulesError):
        get_rule_table()


async def test_bad_rules_file_stops_the_app_lifespan(
    app_env: None, fresh_rule_table: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.main import create_app

    bad = tmp_path / "broken.yaml"
    bad.write_text("guide_steps: [view\n", encoding="utf-8")
    monkeypatch.setenv("RULES_PATH", str(bad))
    get_settings.cache_clear()
    app = create_app()
    with pytest.raises(RulesError):
        async with app.router.lifespan_context(app):
            pass  # pragma: no cover - startup must not get here
