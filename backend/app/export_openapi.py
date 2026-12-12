"""Write the API contract to `frontend/openapi.json`: `uv run python -m app.export_openapi`.

The output is deterministic (sorted keys, 2-space indent, UTF-8, LF, trailing newline), so the
committed file only changes when the API does; `tests/test_openapi.py` fails on a stale copy.
"""

import json
from pathlib import Path

OUTPUT = Path(__file__).resolve().parents[2] / "frontend" / "openapi.json"


def render() -> str:
    from app.main import create_app

    schema = create_app().openapi()
    return json.dumps(schema, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def main() -> None:
    OUTPUT.write_text(render(), encoding="utf-8", newline="\n")
    print(f"wrote {OUTPUT}")


if __name__ == "__main__":
    main()
