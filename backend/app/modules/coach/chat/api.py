"""The chat endpoints' service (Story 6.4): read, ask, store and reopen the chat on one result.

Check order (each failure stores nothing): `FEATURE_CHAT` (`404 feature_disabled`) → ownership
(`404 not_found`) → schema version (`409 result_outdated`, only when a result is stored) → status
(`409 chat_not_available`) → question (`422 question_invalid`, POST only). Auth (401) and CSRF (403)
come before, in the route dependency and the middleware.

The analysis is read only through `swings.service.load_analysis_for_chat` with the caller's
`user_id`. The read transaction is committed before `ask` runs, so no transaction is open during the
model call; the question and the reply are then inserted and committed together. An analysis deleted
meanwhile makes the insert fail on the foreign key: rollback, `404 not_found`, no rows.

`based_on` is stored as `ask` returns it (`{type, id}` / `{type, key}`); labels are resolved from the
result snapshot on every read (`resolve_based_on`). Logs carry IDs only, never the question or answer.
"""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from aicoach_engine import AnalysisResult, RuleTable
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import MESSAGES, ApiError, ErrorCode, not_found
from app.core.rules import get_rule_table
from app.core.settings import get_settings
from app.modules.coach import repo
from app.modules.coach.chat.schemas import BasedOnItem, ChatExchangeOut, ChatHistoryOut, ChatMessageOut
from app.modules.coach.chat.service import LlmUnavailable, ask
from app.modules.coach.facts import ChatTurn, build_coach_facts
from app.modules.coach.llm import CoachLLM, get_coach_llm
from app.modules.coach.models import ChatMessage
from app.modules.swings import service as swings_service

__all__ = [
    "MAX_QUESTION_CHARS",
    "get_chat_llm",
    "get_history",
    "post_question",
    "resolve_based_on",
    "suggested_prompts",
]

log = logging.getLogger("app.coach.chat")

MAX_QUESTION_CHARS = 500
OBSERVATION_LABEL = "unverified observation (confidence: low)"
_FACT_LABELS = {"rule_table": "rule table", "explanation": "explanation", "observation": OBSERVATION_LABEL}


def get_chat_llm() -> CoachLLM:
    """FastAPI dependency: the coach's model adapter (Mock in mock mode). Tests override it."""
    return get_coach_llm(get_settings(), get_rule_table())


def _lower_first(text: str) -> str:
    return text[:1].lower() + text[1:]


def _fact_label(key: str, result: AnalysisResult) -> str:
    if key in ("drill", "mobility"):
        verified = next((f for f in result.faults if f.outcome == "verified"), None)
        exercise = None if verified is None else (verified.drill if key == "drill" else verified.mobility)
        if exercise is not None:
            return exercise.name
        return "drill" if key == "drill" else "mobility exercise"
    return _FACT_LABELS.get(key, key)


def resolve_based_on(items: list[dict[str, Any]], result: AnalysisResult) -> list[BasedOnItem]:
    """Stored `based_on` items with their server-side labels (first letter lowercased for evidence:
    the labels run inside a footnote, "Based on: [2] impact frame · rule table")."""
    evidence = {e.id: e.label for e in result.evidence}
    out: list[BasedOnItem] = []
    for item in items:
        if item.get("type") == "evidence":
            evidence_id = str(item.get("id"))
            label = _lower_first(evidence[evidence_id]) if evidence_id in evidence else evidence_id
            out.append(BasedOnItem(type="evidence", id=evidence_id, key=None, label=label))
        else:
            key = str(item.get("key"))
            out.append(BasedOnItem(type="fact", id=None, key=key, label=_fact_label(key, result)))
    return out


def _normal(text: str) -> str:
    """The mock classifier's comparison form (any case, hyphen = space, whitespace collapsed)."""
    return " ".join(text.replace("-", " ").casefold().split())


def suggested_prompts(result: AnalysisResult, rules: RuleTable, asked: list[str]) -> list[str]:
    """The `rules.yaml` prompts for the result type (no-fault or verified fault), in file order, minus
    every prompt equal (normalised) to a question the player has already asked (Story 6.6)."""
    prompts = rules.coach.suggested_prompts
    listed = prompts.no_fault if result.main_finding == "no_fault" else prompts.verified_fault
    done = {_normal(text) for text in asked}
    return [prompt for prompt in listed if _normal(prompt) not in done]


def _asked(rows: list[ChatMessage]) -> list[str]:
    return [row.text for row in rows if row.role == "player"]


def _message_out(row: ChatMessage, result: AnalysisResult) -> ChatMessageOut:
    return ChatMessageOut(
        id=row.id,
        role=row.role,  # type: ignore[arg-type]
        text=row.text,
        kind=row.kind,  # type: ignore[arg-type]
        refusal_class=row.refusal_class,  # type: ignore[arg-type]
        source=row.source,  # type: ignore[arg-type]
        based_on=resolve_based_on(row.based_on, result),
        created_at=row.created_at,
    )


async def _chat_result(session: AsyncSession, *, user_id: UUID, analysis_id: UUID) -> AnalysisResult:
    """The checks every chat request shares: flag, ownership, schema version, status."""
    if not get_settings().FEATURE_CHAT:
        raise ApiError(404, ErrorCode.FEATURE_DISABLED, MESSAGES[ErrorCode.FEATURE_DISABLED])
    found = await swings_service.load_analysis_for_chat(session, user_id=user_id, analysis_id=analysis_id)
    if found is None:
        raise not_found()
    if found.status != "result" or found.result is None:
        raise ApiError(409, ErrorCode.CHAT_NOT_AVAILABLE, MESSAGES[ErrorCode.CHAT_NOT_AVAILABLE])
    return found.result


async def get_history(session: AsyncSession, *, user_id: UUID, analysis_id: UUID) -> ChatHistoryOut:
    result = await _chat_result(session, user_id=user_id, analysis_id=analysis_id)
    rows = await repo.list_messages(session, user_id=user_id, analysis_id=analysis_id)
    return ChatHistoryOut(
        messages=[_message_out(row, result) for row in rows],
        suggested_prompts=suggested_prompts(result, get_rule_table(), _asked(rows)),
    )


async def post_question(
    session: AsyncSession, llm: CoachLLM, *, user_id: UUID, analysis_id: UUID, question: str
) -> ChatExchangeOut:
    result = await _chat_result(session, user_id=user_id, analysis_id=analysis_id)
    if not question.strip() or len(question) > MAX_QUESTION_CHARS:
        raise ApiError(422, ErrorCode.QUESTION_INVALID, MESSAGES[ErrorCode.QUESTION_INVALID])
    rows = await repo.list_messages(session, user_id=user_id, analysis_id=analysis_id)
    history = [ChatTurn(role=row.role, text=row.text) for row in rows]  # type: ignore[arg-type]
    asked = _asked(rows)
    # End the read transaction: none is held while the model answers.
    await session.commit()

    rules = get_rule_table()
    facts = build_coach_facts(result, rules)
    try:
        reply = await ask(
            llm,
            rules,
            facts,
            history,
            question,
            analysis_id=str(analysis_id),
            timeout_seconds=get_settings().LLM_TIMEOUT_SECONDS,
        )
    except LlmUnavailable as exc:
        raise ApiError(503, ErrorCode.LLM_UNAVAILABLE, MESSAGES[ErrorCode.LLM_UNAVAILABLE]) from exc

    try:
        player, coach = await repo.add_exchange(
            session, user_id=user_id, analysis_id=analysis_id, question=question, reply=reply
        )
        await session.commit()
    except IntegrityError as exc:
        # The analysis was deleted while the model answered: nothing is stored.
        await session.rollback()
        log.info("event=chat_stored analysis_id=%s messages=0 outcome=analysis_gone", analysis_id)
        raise not_found() from exc
    log.info("event=chat_stored analysis_id=%s messages=2", analysis_id)
    return ChatExchangeOut(
        question=_message_out(player, result),
        answer=_message_out(coach, result),
        suggested_prompts=suggested_prompts(result, rules, [*asked, question]),
    )
