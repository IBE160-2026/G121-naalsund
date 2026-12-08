"""The chat answer policy (Story 6.3): `ask(llm, rules, facts, history, question) -> ChatReply`.

1. Up to two attempts, each `llm.answer(facts, history, question)` with identical arguments under
   `asyncio.timeout(timeout_seconds + TIMEOUT_GRACE_SECONDS)`: the adapter's own timeout (the same
   `LLM_TIMEOUT_SECONDS`) fires first and logs `outcome=timeout`; the grace only guards adapters
   without one.
2. An attempt fails when the adapter raises `CoachLLMError("invalid_output")`, returns something that
   is not a `ChatOut`, returns a refusal with `refusal_class` `None` (reserved for the fixed fallback,
   so free model text can never pass as it) or fails `grounding_check(kind="chat")`.
3. A `pain` refusal's text is replaced by `coach.medical_notice` before the check (kind, class and
   `based_on` unchanged), so a player who reports pain always gets the notice, never the fallback,
   whatever the model wrote. A `not_measured` refusal whose text is exactly `coach.refusals.not_measured`
   gets the Mock's `not_measured_text` instead (the main verified fault's drill as the next step when
   there is one, UJ-7 / BI-1); the outside-rule-table text of the same class is left alone. An answer
   to a "why / feel" question on a verified result gets the main fault's deciding measurement and the
   impact key frame first in `based_on` (`mock_chat.with_why_evidence`, the Mock's own helper, BI-1);
   the text is never changed. A passing reply is returned with `source` `mock` (Mock adapter) or `llm`.
4. Two failed attempts give the fixed refusal: `coach.refusals.fallback`, `refusal_class` `None`,
   `based_on` the rule table, `source` `refusal`.
5. A transport error or timeout (`CoachLLMError` `unavailable`/`timeout`, or this function's own
   timeout) on either attempt raises `LlmUnavailable` (cause chained) and returns nothing. The Mock
   never raises it.

Each `ask` that returns or raises `LlmUnavailable` logs exactly one line, `event=chat_answer analysis_id kind refusal_class source attempts
outcome` (`ok` | `llm_unavailable`), never the question, the answer, the history or an exception
message. `analysis_id` is only for log lines and never reaches the model. Any other exception from
the adapter is a bug and passes through unchanged.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Literal

from aicoach_engine import RuleTable
from pydantic import BaseModel, ConfigDict

from app.modules.coach.facts import ChatTurn, CoachFacts
from app.modules.coach.grounding import BasedOn, BasedOnFact, ChatOut, ChatRefusalClass, grounding_check
from app.modules.coach.llm import CoachLLM, CoachLLMError
from app.modules.coach.mock_chat import not_measured_text, with_why_evidence

__all__ = ["MAX_ATTEMPTS", "TIMEOUT_GRACE_SECONDS", "ChatReply", "ChatSource", "LlmUnavailable", "ask"]

log = logging.getLogger("app.coach.chat")

MAX_ATTEMPTS = 2
TIMEOUT_GRACE_SECONDS = 1.0
ChatSource = Literal["llm", "mock", "refusal"]


class LlmUnavailable(Exception):
    """The model could not be reached or timed out: nothing is answered, nothing is stored."""


class ChatReply(BaseModel):
    """One coach reply as the chat stores and shows it."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["answer", "refusal"]
    refusal_class: ChatRefusalClass | None
    text: str
    based_on: list[BasedOn]
    source: ChatSource
    attempts: int


def _log(
    analysis_id: object,
    *,
    attempts: int,
    outcome: str,
    kind: str | None = None,
    refusal_class: str | None = None,
    source: str | None = None,
) -> None:
    log.info(
        "event=chat_answer analysis_id=%s kind=%s refusal_class=%s source=%s attempts=%d outcome=%s",
        analysis_id if analysis_id else "null",
        kind or "null",
        refusal_class or "null",
        source or "null",
        attempts,
        outcome,
    )


def _passes(out: object, facts: CoachFacts, analysis_id: object) -> bool:
    if not isinstance(out, ChatOut):
        return False
    if out.kind == "refusal" and out.refusal_class is None:
        return False
    return grounding_check(out, facts, "chat", analysis_id=analysis_id).passed


async def ask(
    llm: CoachLLM,
    rules: RuleTable,
    facts: CoachFacts,
    history: list[ChatTurn],
    question: str,
    *,
    analysis_id: str | None = None,
    timeout_seconds: float,
) -> ChatReply:
    """Answer `question` about one analysis: check, retry once, else the fixed refusal (module docstring)."""
    source: ChatSource = "mock" if getattr(llm, "adapter", None) == "mock" else "llm"
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            async with asyncio.timeout(timeout_seconds + TIMEOUT_GRACE_SECONDS):
                out = await llm.answer(facts, history, question, analysis_id=analysis_id)
        except CoachLLMError as exc:
            if exc.kind == "invalid_output":
                continue
            _log(analysis_id, attempts=attempt, outcome="llm_unavailable")
            raise LlmUnavailable(exc.kind) from exc
        except TimeoutError as exc:
            _log(analysis_id, attempts=attempt, outcome="llm_unavailable")
            raise LlmUnavailable("timeout") from exc

        if isinstance(out, ChatOut) and out.refusal_class == "pain":
            out = out.model_copy(update={"text": rules.coach.medical_notice})
        elif (
            isinstance(out, ChatOut)
            and out.refusal_class == "not_measured"
            and out.text == rules.coach.refusals.not_measured
        ):
            out = out.model_copy(update={"text": not_measured_text(facts, rules)})
        elif isinstance(out, ChatOut):
            out = with_why_evidence(out, facts, question, rules)
        if not _passes(out, facts, analysis_id):
            continue
        reply = ChatReply(
            kind=out.kind,
            refusal_class=out.refusal_class,
            text=out.text,
            based_on=list(out.based_on),
            source=source,
            attempts=attempt,
        )
        _log(
            analysis_id,
            attempts=attempt,
            outcome="ok",
            kind=reply.kind,
            refusal_class=reply.refusal_class,
            source=reply.source,
        )
        return reply

    reply = ChatReply(
        kind="refusal",
        refusal_class=None,
        text=rules.coach.refusals.fallback,
        based_on=[BasedOnFact(type="fact", key="rule_table")],
        source="refusal",
        attempts=MAX_ATTEMPTS,
    )
    _log(analysis_id, attempts=MAX_ATTEMPTS, outcome="ok", kind=reply.kind, source=reply.source)
    return reply
