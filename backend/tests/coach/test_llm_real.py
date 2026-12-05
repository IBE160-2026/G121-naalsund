"""The real OpenRouter adapter on the SM-7 fixtures (Story 4.2, D3).

Marked `llm`: skipped unless selected with `-m llm` and `OPENROUTER_API_KEY` is set (`tests/conftest.py`).
Each fixture's explanation must pass the grounding check; violations are reported per fixture, never
the key.
"""

from __future__ import annotations

import pytest

from app.core.settings import Settings
from app.modules.coach.facts import build_coach_facts
from app.modules.coach.grounding import ObservationOut, grounding_check
from app.modules.coach.llm import OpenRouterCoachLLM, get_coach_llm
from tests.coach.fixtures import SM7, rules

pytestmark = pytest.mark.llm


@pytest.mark.parametrize("name", list(SM7))
async def test_the_real_model_passes_grounding(name: str) -> None:
    settings = Settings()
    adapter = get_coach_llm(settings, rules())
    if not isinstance(adapter, OpenRouterCoachLLM):
        pytest.skip("mock mode: LLM_MODE=mock or no OPENROUTER_API_KEY")
    if not settings.OPENROUTER_MODEL.strip():
        pytest.skip("OPENROUTER_MODEL not set (chosen in Story 6.1)")
    facts = build_coach_facts(SM7[name](), rules())
    out = await adapter.explain(facts)
    checked = grounding_check(out, facts, "explanation")
    assert checked.passed, f"{name}: {[v.code for v in checked.violations]}"
    if out.observation_text is not None:
        obs = grounding_check(ObservationOut(text=out.observation_text), facts, "observation")
        assert obs.passed, f"{name} observation: {[v.code for v in obs.violations]}"
