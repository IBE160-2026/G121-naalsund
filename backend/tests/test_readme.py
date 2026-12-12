"""README guard (Story 8.2): the examiner section comes first, the sections keep their order, the
commands the examiner and developer need are present, and every relative link (and its `#anchor`
into a Markdown file) resolves the way GitHub resolves it."""

import re
from pathlib import Path
from urllib.parse import unquote

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
README = REPO_ROOT / "README.md"

SECTIONS = [
    "Run AIcoach (examiner, mock mode)",
    "Open it from a phone",
    "Develop",
    "Engine and evaluation",
    "Options",
    "Tests",
    "Licences",
    "Next phase",
    "Medlemmer",
]

REQUIRED = [
    "https://github.com/IBE160-2026/G121-naalsund.git",
    "cd G121-naalsund",
    "cp .env.example .env",
    "copy .env.example .env",
    "docker compose up --build",
    "http://localhost:8080",
    "samples/ee-01.mp4",
    "samples/ott-01.mp4",
    "New swing",
    "Mock mode",
    "Likely cause",
    "Generic guidance, not medical advice — see a physiotherapist if you feel pain.",
    "ipconfig",
    "New-NetFirewallRule",
    "-Profile Private",
    "http://<laptop-ip>:8080",
    "DEV_LAN_ORIGIN",
    "docker compose up db proxy",
    "uv run alembic upgrade head",
    "npm run dev",
    "aicoach-engine analyse",
    "aicoach-engine bench /app/samples/ee-01.mp4 --runs 5",
    "--split tuning",
    "--split evaluation",
    "EVAL_DATA_DIR",
    "OPENROUTER_API_KEY",
    "LLM_MODE=mock",
    "FEATURE_CHAT",
    "FEATURE_HISTORY",
    "npm test",
    "npm run test:e2e",
    "Apache-2.0",
    "CC BY-NC",
    "GPL",
    "YOLO-pose",
    "RTMPose",
    "technology.md",
]

FENCE = re.compile(r"^[ \t]*(```|~~~).*?^[ \t]*\1", re.MULTILINE | re.DOTALL)
LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)")


def _text() -> str:
    return README.read_text(encoding="utf-8")


def _headings(text: str, level: str) -> list[str]:
    body = FENCE.sub("", text)
    return [
        m.group(1).strip() for m in re.finditer(rf"^{level} (.+)$", body, re.MULTILINE)
    ]


def _slug(heading: str) -> str:
    """GitHub's heading anchor: lower case, punctuation dropped, spaces to hyphens."""
    text = re.sub(r"`([^`]*)`", r"\1", heading).strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def _anchors(path: Path) -> set[str]:
    body = FENCE.sub("", path.read_text(encoding="utf-8"))
    seen: dict[str, int] = {}
    anchors = set()
    for m in re.finditer(r"^#{1,6} (.+?)\s*#*\s*$", body, re.MULTILINE):
        slug = _slug(m.group(1))
        n = seen.get(slug, 0)
        seen[slug] = n + 1
        anchors.add(slug if n == 0 else f"{slug}-{n}")
    return anchors


def test_sections_in_order_with_the_examiner_run_first() -> None:
    assert _headings(_text(), "##") == SECTIONS


@pytest.mark.parametrize("needle", REQUIRED)
def test_required_text_present(needle: str) -> None:
    assert needle in _text()


def test_examiner_section_has_seven_steps_and_no_keys_statement() -> None:
    text = _text()
    start = text.index("## Run AIcoach (examiner, mock mode)")
    section = text[start : text.index("\n## ", start + 1)]
    steps = re.findall(r"^(\d+)\. ", section, re.MULTILINE)
    assert steps == [str(n) for n in range(1, 8)]
    assert "no API keys" in section
    assert "Git LFS is not needed" in section
    assert "several minutes" in section


def test_examiner_step_7_drops_ott_01() -> None:
    """The examiner starts with ott-01.mp4, the clip with the full verified result (author, 2026-12-12)."""
    text = _text()
    start = text.index("## Run AIcoach (examiner, mock mode)")
    section = text[start : text.index("\n## ", start + 1)]
    step_7 = re.search(r"^7\. (.+)$", section, re.MULTILINE)
    assert step_7 is not None
    assert "samples/ott-01.mp4" in step_7.group(1)
    assert "samples/ee-01.mp4" not in step_7.group(1)
    # "What you will see" describes the ott-01 result, not the ee-01 one.
    for needle in ("Verified fault", "Over the top", "Likely cause"):
        assert needle in section


def test_relative_links_and_anchors_resolve() -> None:
    links = [
        t for t in LINK.findall(FENCE.sub("", _text())) if not re.match(r"^[a-z]+:", t)
    ]
    assert links, "the README has relative links"
    targets = {t.split("#", 1)[0] for t in links}
    assert (
        "docs/_bmad-output/planning-artifacts/architecture/architecture-AIcoach-2026-11-25/setup-guide.md"
        in targets
    )
    for link in links:
        path_part, _, anchor = link.partition("#")
        target = REPO_ROOT / unquote(path_part) if path_part else README
        assert target.exists(), f"{link}: {target} does not exist"
        if anchor:
            assert target.suffix == ".md", f"{link}: anchor into a non-Markdown file"
            assert unquote(anchor) in _anchors(target), (
                f"{link}: no heading with that anchor"
            )


def test_setup_guide_links_point_at_6_1_and_6_3() -> None:
    text = _text()
    assert "setup-guide.md#61-demo--examiner-uj-5-the-readme-path" in text
    assert "setup-guide.md#63-phone-on-the-same-wi-fi-nfr-2" in text
