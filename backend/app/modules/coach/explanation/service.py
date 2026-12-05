"""Registering the coach's explanation writer with the swings worker at startup (Story 4.3).

`register_coach_explanation_writer(settings, rules)` builds a `CoachExplanationWriter` with
`get_coach_llm(settings, rules)`, `source="mock"` in mock mode (`is_mock_mode`) else `"llm"`, and
`timeout_seconds=settings.LLM_TIMEOUT_SECONDS`, and registers it through
`swings.service.register_explanation_writer`. It never raises because a key or model is missing: a
key with a blank `OPENROUTER_MODEL` gives an adapter that refuses every call, so the writer falls back
to the template (`reason=llm_unavailable`).
"""

from __future__ import annotations

from aicoach_engine import RuleTable

from app.core.settings import Settings, is_mock_mode
from app.modules.coach.explanation.writer import CoachExplanationWriter
from app.modules.coach.llm import get_coach_llm
from app.modules.swings.service import register_explanation_writer

__all__ = ["build_coach_explanation_writer", "register_coach_explanation_writer"]


def build_coach_explanation_writer(settings: Settings, rules: RuleTable) -> CoachExplanationWriter:
    return CoachExplanationWriter(
        get_coach_llm(settings, rules),
        rules,
        source="mock" if is_mock_mode(settings) else "llm",
        timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
    )


def register_coach_explanation_writer(settings: Settings, rules: RuleTable) -> CoachExplanationWriter:
    """Build the writer and register it as the worker's explanation writer; returns it."""
    writer = build_coach_explanation_writer(settings, rules)
    register_explanation_writer(writer)
    return writer
