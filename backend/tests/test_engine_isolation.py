import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

FORBIDDEN = (
    "app", "fastapi", "starlette", "uvicorn", "sqlalchemy", "asyncpg", "alembic",
    "pydantic_settings", "jwt", "httpx", "requests", "aiohttp", "urllib3",
    "pydantic_ai", "openai", "anthropic", "litellm", "openrouter",
)


def test_engine_imports_nothing_from_app_web_db_or_llm() -> None:
    code = (
        "import sys, aicoach_engine; "
        f"bad=[m for m in {FORBIDDEN!r} if m in sys.modules]; "
        "print(','.join(bad))"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == ""


BACKEND_DIR = Path(__file__).parents[1]

# The import-linter contract may list only installed packages; the runtime check above keeps the wider list.
LINTED = (
    "app", "fastapi", "starlette", "uvicorn", "sqlalchemy", "asyncpg", "alembic",
    "pydantic_settings", "jwt", "httpx", "pydantic_ai",
)


def test_import_linter_contract_forbids_web_db_and_llm_imports() -> None:
    config = tomllib.loads((BACKEND_DIR / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["importlinter"]
    assert set(config["root_packages"]) == {"aicoach_engine", "app"}
    assert config["include_external_packages"] is True
    engine = [c for c in config["contracts"] if c["type"] == "forbidden" and c["source_modules"] == ["aicoach_engine"]]
    assert len(engine) == 1
    assert set(engine[0]["forbidden_modules"]) == set(LINTED)


def test_import_linter_contract_is_kept() -> None:
    lint = shutil.which("lint-imports", path=str(Path(sys.executable).parent))
    assert lint is not None, "import-linter is not installed; run `uv sync`"
    out = subprocess.run(
        [lint], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=BACKEND_DIR, check=False
    )
    assert out.returncode == 0, out.stdout + out.stderr
    assert "0 broken" in out.stdout
