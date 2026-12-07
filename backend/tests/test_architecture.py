"""Import contracts in `backend/.importlinter` (AD-1, AD-13, slice boundaries).

`lint-imports` must keep every contract on the real code, and each contract must fire on a
tmp copy of the code that breaks it.
"""

import configparser
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).parents[1]
CONFIG = BACKEND_DIR / ".importlinter"

# The import-linter contract may list only installed packages; test_engine_isolation keeps the wider list.
LINTED = (
    "app", "fastapi", "starlette", "uvicorn", "sqlalchemy", "asyncpg", "alembic",
    "pydantic_settings", "jwt", "httpx", "pydantic_ai", "openai",
)  # fmt: skip


def _config() -> configparser.ConfigParser:
    parser = configparser.ConfigParser()
    parser.read(CONFIG, encoding="utf-8")
    return parser


def _list(value: str) -> list[str]:
    return [line.strip() for line in value.splitlines() if line.strip()]


def _contract(contract_id: str) -> configparser.SectionProxy:
    return _config()[f"importlinter:contract:{contract_id}"]


def _lint_imports() -> str:
    lint = shutil.which("lint-imports", path=str(Path(sys.executable).parent))
    assert lint is not None, "import-linter is not installed; run `uv sync`"
    return lint


def _run_lint(cwd: Path, config: Path, pythonpath: Path | None = None) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    if pythonpath is not None:
        env["PYTHONPATH"] = str(pythonpath)
    return subprocess.run(
        [_lint_imports(), "--no-cache", "--config", str(config)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=cwd, env=env, check=False,
    )  # fmt: skip


def test_contracts_live_only_in_dot_importlinter() -> None:
    pyproject = tomllib.loads((BACKEND_DIR / "pyproject.toml").read_text(encoding="utf-8"))
    assert "importlinter" not in pyproject.get("tool", {}), "keep the contracts in backend/.importlinter only"
    config = _config()
    assert set(_list(config["importlinter"]["root_packages"])) == {"aicoach_engine", "app"}
    assert config["importlinter"].getboolean("include_external_packages") is True


def test_engine_purity_contract_forbids_web_db_and_llm_imports() -> None:
    contract = _contract("engine-purity")
    assert contract["type"] == "forbidden"
    assert _list(contract["source_modules"]) == ["aicoach_engine"]
    assert set(_list(contract["forbidden_modules"])) == set(LINTED)


def test_pose_contract_keeps_pose_libraries_in_the_adapters() -> None:
    contract = _contract("pose-libraries")
    assert _list(contract["source_modules"]) == ["aicoach_engine"]
    assert set(_list(contract["forbidden_modules"])) == {"mediapipe", "rtmlib"}
    assert set(_list(contract["ignore_imports"])) == {
        "aicoach_engine.adapters.** -> mediapipe",
        "aicoach_engine.adapters.** -> rtmlib",
    }


def test_core_and_slice_contracts_are_declared() -> None:
    core = _contract("core-no-slices")
    assert _list(core["source_modules"]) == ["app.core"]
    assert _list(core["forbidden_modules"]) == ["app.modules"]
    slices = _contract("slice-boundaries")
    assert _list(slices["source_modules"]) == ["app.modules.*"]
    assert set(_list(slices["forbidden_modules"])) == {
        f"app.modules.*.{part}" for part in ("routes", "repo", "models", "schemas")
    }


def test_swings_no_coach_contract_is_declared() -> None:
    contract = _contract("swings-no-coach")
    assert contract["type"] == "forbidden"
    assert _list(contract["source_modules"]) == ["app.modules.swings"]
    assert _list(contract["forbidden_modules"]) == ["app.modules.coach"]


def test_import_linter_contracts_are_kept() -> None:
    out = _run_lint(BACKEND_DIR, CONFIG)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "0 broken" in out.stdout
    assert "5 kept" in out.stdout  # engine purity, pose libraries, core -> slices, slice boundaries, swings -> coach


def test_pose_contract_breaks_when_a_non_adapter_module_imports_mediapipe(tmp_path: Path) -> None:
    engine_src = BACKEND_DIR / "engine" / "src" / "aicoach_engine"
    copy = tmp_path / "src" / "aicoach_engine"
    shutil.copytree(engine_src, copy, ignore=shutil.ignore_patterns("__pycache__"))
    (copy / "sneaky.py").write_text("import mediapipe\n", encoding="utf-8")
    contract = _contract("pose-libraries")
    ignores = "".join(f"    {i}\n" for i in _list(contract["ignore_imports"]))
    config = tmp_path / ".importlinter"
    config.write_text(
        "[importlinter]\nroot_packages =\n    aicoach_engine\ninclude_external_packages = True\n\n"
        "[importlinter:contract:pose-libraries]\n"
        f"name = {contract['name']}\n"
        "type = forbidden\nsource_modules =\n    aicoach_engine\n"
        "forbidden_modules =\n    mediapipe\n    rtmlib\n"
        f"ignore_imports =\n{ignores}",
        encoding="utf-8",
    )
    out = _run_lint(tmp_path, config, pythonpath=tmp_path / "src")
    assert out.returncode != 0, out.stdout + out.stderr
    assert "aicoach_engine.sneaky -> mediapipe" in out.stdout, out.stdout + out.stderr


@pytest.fixture
def app_copy(tmp_path: Path) -> Path:
    """A tmp copy of `app` with a fake second slice, linted with the real `.importlinter`."""
    shutil.copytree(BACKEND_DIR / "app", tmp_path / "app", ignore=shutil.ignore_patterns("__pycache__"))
    fake = tmp_path / "app" / "modules" / "fake"
    fake.mkdir()
    (fake / "__init__.py").write_text("", encoding="utf-8")
    shutil.copy(CONFIG, tmp_path / ".importlinter")
    return tmp_path


def _lint_copy(root: Path) -> subprocess.CompletedProcess[str]:
    return _run_lint(root, root / ".importlinter", pythonpath=root)


def test_app_copy_with_a_clean_fake_slice_is_kept(app_copy: Path) -> None:
    (app_copy / "app" / "modules" / "fake" / "service.py").write_text(
        "from app.modules.system import service\n", encoding="utf-8"
    )
    out = _lint_copy(app_copy)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "5 kept" in out.stdout


@pytest.mark.parametrize("part", ["routes", "schemas"])
def test_slice_contract_breaks_on_a_deep_cross_slice_import(app_copy: Path, part: str) -> None:
    (app_copy / "app" / "modules" / "fake" / "sneaky.py").write_text(
        f"import app.modules.system.{part}\n", encoding="utf-8"
    )
    out = _lint_copy(app_copy)
    assert out.returncode != 0, out.stdout + out.stderr
    assert "1 broken" in out.stdout
    assert f"app.modules.fake.sneaky -> app.modules.system.{part}" in out.stdout, out.stdout


def test_core_contract_breaks_when_core_imports_a_slice(app_copy: Path) -> None:
    (app_copy / "app" / "core" / "sneaky.py").write_text("from app.modules.system import service\n", encoding="utf-8")
    out = _lint_copy(app_copy)
    assert out.returncode != 0, out.stdout + out.stderr
    assert "app.core.sneaky -> app.modules.system.service" in out.stdout, out.stdout


def test_swings_contract_breaks_when_swings_imports_coach(app_copy: Path) -> None:
    (app_copy / "app" / "modules" / "swings" / "sneaky.py").write_text(
        "from app.modules.coach.explanation import writer\n", encoding="utf-8"
    )
    out = _lint_copy(app_copy)
    assert out.returncode != 0, out.stdout + out.stderr
    assert "app.modules.swings.sneaky -> app.modules.coach.explanation.writer" in out.stdout, out.stdout


# --- Swings slice rules (Story 3.2) -----------------------------------------------------------

APP_DIR = BACKEND_DIR / "app"
# Cross-user swings functions: only the startup hook and (from Story 3.3) the worker may import them.
REPO_SYSTEM_IMPORTERS = {"app.modules.swings.startup", "app.modules.swings.analysis.worker"}


def _module_imports() -> dict[str, set[str]]:
    """Every module under `app/` and the absolute module names it imports (`from a import b` adds a and a.b)."""
    import ast

    found: dict[str, set[str]] = {}
    for path in APP_DIR.rglob("*.py"):
        parts = path.relative_to(BACKEND_DIR).with_suffix("").parts
        module = ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
        names: set[str] = set()
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.level == 0, f"{module}: use absolute imports"
                names.add(node.module)
                names.update(f"{node.module}.{alias.name}" for alias in node.names)
        found[module] = names
    return found


def test_repo_system_is_imported_only_by_the_startup_hook_and_the_worker() -> None:
    importers = {
        module
        for module, names in _module_imports().items()
        if any(n == "app.modules.swings.repo_system" for n in names)
    }
    assert importers, "nobody imports repo_system: the startup sweep should"
    assert importers <= REPO_SYSTEM_IMPORTERS, importers


def test_swings_never_imports_coach() -> None:
    for module, names in _module_imports().items():
        if module.startswith("app.modules.swings"):
            assert not [n for n in names if n.startswith("app.modules.coach")], module


def test_the_analysis_runner_imports_only_the_engine_and_the_standard_library() -> None:
    import sys

    names = _module_imports()["app.modules.swings.analysis.runner"]
    for name in names:
        top = name.split(".")[0]
        assert top in ("aicoach_engine", "__future__") or top in sys.stdlib_module_names, name


def test_the_worker_imports_repo_system() -> None:
    assert "app.modules.swings.repo_system" in _module_imports()["app.modules.swings.analysis.worker"]


def test_every_swings_repo_function_takes_a_keyword_required_user_id() -> None:
    import inspect

    from app.modules.swings import repo

    functions = [f for name, f in inspect.getmembers(repo, inspect.isfunction) if f.__module__ == repo.__name__]
    assert functions
    for function in functions:
        parameter = inspect.signature(function).parameters.get("user_id")
        assert parameter is not None, function.__name__
        assert parameter.kind is inspect.Parameter.KEYWORD_ONLY, function.__name__
        assert parameter.default is inspect.Parameter.empty, function.__name__


def test_every_coach_repo_function_takes_a_keyword_required_user_id() -> None:
    import inspect

    from app.modules.coach import repo

    functions = [f for name, f in inspect.getmembers(repo, inspect.isfunction) if f.__module__ == repo.__name__]
    assert {f.__name__ for f in functions} >= {"list_messages", "add_exchange"}
    for function in functions:
        parameter = inspect.signature(function).parameters.get("user_id")
        assert parameter is not None, function.__name__
        assert parameter.kind is inspect.Parameter.KEYWORD_ONLY, function.__name__
        assert parameter.default is inspect.Parameter.empty, function.__name__


def test_the_upload_route_streams_the_body_itself() -> None:
    names = _module_imports()["app.modules.swings.upload.routes"]
    for buffered in ("fastapi.UploadFile", "fastapi.Form", "fastapi.File", "starlette.datastructures.UploadFile"):
        assert buffered not in names, buffered
