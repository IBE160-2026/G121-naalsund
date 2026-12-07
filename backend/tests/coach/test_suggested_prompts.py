"""Every suggested prompt can be answered in mock mode (Story 6.6).

For each SM-13 fixture, every prompt of its result type (`suggested_prompts` with nothing asked) goes
through the Mock adapter (`get_coach_llm` with `LLM_MODE=mock`): it must be an answer, not a refusal,
and pass `grounding_check(kind="chat")`.
"""

from __future__ import annotations

import pytest

from app.core.settings import Settings
from app.modules.coach.chat.api import suggested_prompts
from app.modules.coach.facts import build_coach_facts
from app.modules.coach.grounding import grounding_check
from app.modules.coach.llm import MockCoachLLM, get_coach_llm
from tests.coach.fixtures import SM13, rules


@pytest.mark.parametrize("name", list(SM13))
async def test_every_prompt_is_answered_and_passes_the_chat_check(name: str) -> None:
    result = SM13[name]()
    facts = build_coach_facts(result, rules())
    adapter = get_coach_llm(Settings(_env_file=None, LLM_MODE="mock"), rules())
    assert isinstance(adapter, MockCoachLLM)

    prompts = suggested_prompts(result, rules(), [])
    expected = rules().coach.suggested_prompts
    assert prompts == (expected.no_fault if result.main_finding == "no_fault" else expected.verified_fault)
    assert prompts

    for prompt in prompts:
        out = await adapter.answer(facts, [], prompt)
        assert out.kind == "answer", (prompt, out)
        check = grounding_check(out, facts, "chat")
        assert check.passed, (prompt, check)


def test_asked_prompts_are_left_out_in_any_case_and_spacing() -> None:
    result = SM13["ee_high"]()
    prompts = rules().coach.suggested_prompts.verified_fault
    asked = ["  how do I KNOW the drill is working?", "Something else"]
    assert suggested_prompts(result, rules(), asked) == prompts[1:]
    assert suggested_prompts(result, rules(), list(prompts)) == []
