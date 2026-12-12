"""The rule table for the app: one loader entry, cached (AR-7).

`config/rules.yaml` is loaded once through the engine's `load_rules()`. The system schemas call
`get_rule_table()` at import (to build the `GuideStep` enum), so a rule file that does not pass stops
the app when `app.main` is imported; the lifespan calls it again as an explicit startup step (cached).
"""

from functools import lru_cache
from pathlib import Path

from aicoach_engine import RuleTable, load_rules

from app.core.settings import BACKEND_DIR, Settings, get_settings

REPO_ROOT = BACKEND_DIR.parent


def rules_path(settings: Settings) -> Path:
    """Resolve `RULES_PATH`: absolute as is; relative against the cwd if the file exists there
    (Docker `/app`, CLI from the repo root), else against the repository root (dev from `backend/`)."""
    path = Path(settings.RULES_PATH)
    if path.is_absolute():
        return path
    from_cwd = Path.cwd() / path
    if from_cwd.is_file():
        return from_cwd
    return REPO_ROOT / path


@lru_cache
def get_rule_table() -> RuleTable:
    """The loaded rule table. Raises `RulesError` on a bad file. `get_rule_table.cache_clear()` resets it."""
    return load_rules(rules_path(get_settings()))
