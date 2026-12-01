import os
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
    engine = [
        c
        for c in config["contracts"]
        if c["type"] == "forbidden" and c["source_modules"] == ["aicoach_engine"] and "app" in c["forbidden_modules"]
    ]
    assert len(engine) == 1
    assert set(engine[0]["forbidden_modules"]) == set(LINTED)


def _pose_contract() -> dict:
    config = tomllib.loads((BACKEND_DIR / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["importlinter"]
    found = [
        c
        for c in config["contracts"]
        if c["type"] == "forbidden" and set(c["forbidden_modules"]) == {"mediapipe", "rtmlib"}
    ]
    assert len(found) == 1, "the pose-library contract is missing"
    return found[0]


def test_import_linter_contract_keeps_pose_libraries_in_the_adapters() -> None:
    contract = _pose_contract()
    assert contract["source_modules"] == ["aicoach_engine"]
    assert set(contract["ignore_imports"]) == {
        "aicoach_engine.adapters.** -> mediapipe",
        "aicoach_engine.adapters.** -> rtmlib",
    }


def _lint_imports() -> str:
    lint = shutil.which("lint-imports", path=str(Path(sys.executable).parent))
    assert lint is not None, "import-linter is not installed; run `uv sync`"
    return lint


def test_pose_contract_breaks_when_a_non_adapter_module_imports_mediapipe(tmp_path: Path) -> None:
    engine_src = BACKEND_DIR / "engine" / "src" / "aicoach_engine"
    copy = tmp_path / "src" / "aicoach_engine"
    shutil.copytree(engine_src, copy, ignore=shutil.ignore_patterns("__pycache__"))
    (copy / "sneaky.py").write_text("import mediapipe\n", encoding="utf-8")
    contract = _pose_contract()
    ignores = "".join(f'    "{i}",\n' for i in contract["ignore_imports"])
    (tmp_path / "pyproject.toml").write_text(
        "[tool.importlinter]\n"
        'root_packages = ["aicoach_engine"]\n'
        "include_external_packages = true\n\n"
        "[[tool.importlinter.contracts]]\n"
        f'name = "{contract["name"]}"\n'
        'type = "forbidden"\n'
        'source_modules = ["aicoach_engine"]\n'
        'forbidden_modules = ["mediapipe", "rtmlib"]\n'
        f"ignore_imports = [\n{ignores}]\n",
        encoding="utf-8",
    )
    env = {**os.environ, "PYTHONPATH": str(tmp_path / "src")}
    out = subprocess.run(
        [_lint_imports(), "--no-cache", "--config", str(tmp_path / "pyproject.toml")],
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=tmp_path, env=env, check=False,
    )  # fmt: skip
    assert out.returncode != 0, out.stdout + out.stderr
    assert "aicoach_engine.sneaky -> mediapipe" in out.stdout, out.stdout + out.stderr


def test_import_linter_contract_is_kept() -> None:
    lint = shutil.which("lint-imports", path=str(Path(sys.executable).parent))
    assert lint is not None, "import-linter is not installed; run `uv sync`"
    out = subprocess.run(
        [lint], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=BACKEND_DIR, check=False
    )
    assert out.returncode == 0, out.stdout + out.stderr
    assert "0 broken" in out.stdout
    assert "2 kept" in out.stdout  # AD-1 purity and the pose-library contract
