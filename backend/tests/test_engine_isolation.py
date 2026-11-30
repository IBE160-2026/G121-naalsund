import subprocess
import sys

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
