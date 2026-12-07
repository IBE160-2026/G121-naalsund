"""Chat API models (Story 6.4): `GET`/`POST /api/analyses/{analysis_id}/chat`."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.modules.coach.grounding import ChatRefusalClass

__all__ = ["BasedOnItem", "ChatExchangeOut", "ChatHistoryOut", "ChatMessageOut", "ChatQuestionIn"]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ChatQuestionIn(_Model):
    """The player's question. Its length (1–500 characters, not only whitespace) is checked by the
    service so the refusal is `422 question_invalid`, not the generic `validation_error`."""

    question: str


class BasedOnItem(_Model):
    """One thing a coach message rests on: an evidence item (`id`) or a fact (`key`), with a label the
    server resolves from the result snapshot (the frontend derives no labels)."""

    type: Literal["evidence", "fact"]
    id: str | None
    key: str | None
    label: str


class ChatMessageOut(_Model):
    """One stored chat message. A player message has `kind`, `refusal_class` and `source` null and `based_on` empty."""

    id: UUID
    role: Literal["player", "coach"]
    text: str
    kind: Literal["answer", "refusal"] | None
    refusal_class: ChatRefusalClass | None
    source: Literal["llm", "mock", "refusal"] | None
    based_on: list[BasedOnItem]
    created_at: datetime


class ChatExchangeOut(_Model):
    """One question and its answer, as stored, and the suggested prompts left after it (Story 6.6)."""

    question: ChatMessageOut
    answer: ChatMessageOut
    suggested_prompts: list[str]


class ChatHistoryOut(_Model):
    """The chat on one analysis, oldest first, and the suggested prompts for its result type that the player
    has not asked yet (Story 6.6)."""

    messages: list[ChatMessageOut]
    suggested_prompts: list[str]
