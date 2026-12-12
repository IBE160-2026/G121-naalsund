"""`CITATION_RE` and `count_words` against the shared fixture `tests/fixtures/citations.json` (Story 4.1).

The frontend's `citations.ts` (Story 4.6) is tested against the same file.
"""

import json
from typing import Any

import pytest

from app.modules.coach import grounding
from app.modules.coach.grounding import CITATION_RE, count_words
from tests.coach.fixtures import REPO_ROOT

CASES: list[dict[str, Any]] = json.loads((REPO_ROOT / "tests" / "fixtures" / "citations.json").read_text("utf-8"))


@pytest.mark.parametrize("case", CASES, ids=[repr(c["input"]) for c in CASES])
def test_citations_and_words_match_the_shared_fixture(case: dict[str, Any]) -> None:
    assert CITATION_RE.findall(case["input"]) == case["citations"]
    assert count_words(case["input"]) == case["words"]


def test_fixture_covers_the_matrix_cases() -> None:
    inputs = {c["input"] for c in CASES}
    for needed in ("[E3]", "[E12]", "[e3]", "[E]", "[E 3]", "E3", "[3]", "[E0]", ""):
        assert needed in inputs
    assert any("×" in i for i in inputs)
    assert any("\n" in i and "  " in i for i in inputs)


def test_citation_re_is_the_only_citation_parser_in_the_backend() -> None:
    app_dir = REPO_ROOT / "backend" / "app"
    owners = [
        path.relative_to(app_dir).as_posix()
        for path in app_dir.rglob("*.py")
        if r"\[(E" in path.read_text(encoding="utf-8") or r"\[E" in path.read_text(encoding="utf-8")
    ]
    assert owners == ["modules/coach/grounding.py"]
    assert grounding.CITATION_RE.pattern == r"\[(E[1-9][0-9]*)\]"
