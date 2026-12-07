"""Coach tables: `chat_messages` (Story 6.4). The migration is `0003_create_chat_messages`.

One row per chat message: the player's question (`role` `player`, reply fields null, `based_on` `[]`)
and the coach's reply (`role` `coach`). Both cascade with the user and the analysis, so deleting an
analysis, a clip with its analysis or the account removes its chat; "delete clip, keep analysis"
keeps it (the analysis row stays).
"""

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, JSONType, UtcDateTime

ROLES = ("player", "coach")
KINDS = ("answer", "refusal")
REFUSAL_CLASSES = ("not_measured", "other_swings", "pain", "competition", "off_topic")
SOURCES = ("llm", "mock", "refusal")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (
        CheckConstraint(_in("role", ROLES), name="ck_chat_messages_role"),
        CheckConstraint(_in("kind", KINDS), name="ck_chat_messages_kind"),
        CheckConstraint(_in("refusal_class", REFUSAL_CLASSES), name="ck_chat_messages_refusal_class"),
        CheckConstraint(_in("source", SOURCES), name="ck_chat_messages_source"),
        Index("ix_chat_messages_analysis_id_created_at", "analysis_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(), ForeignKey("users.id", ondelete="CASCADE", name="fk_chat_messages_user_id_users"), nullable=False
    )
    analysis_id: Mapped[UUID] = mapped_column(
        Uuid(),
        ForeignKey("analyses.id", ondelete="CASCADE", name="fk_chat_messages_analysis_id_analyses"),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(Text(), nullable=False)
    # Never logged.
    text: Mapped[str] = mapped_column(Text(), nullable=False)
    kind: Mapped[str | None] = mapped_column(Text(), nullable=True)
    refusal_class: Mapped[str | None] = mapped_column(Text(), nullable=True)
    source: Mapped[str | None] = mapped_column(Text(), nullable=True)
    # `[{type: "evidence", id} | {type: "fact", key}]` as `ask` returns it; labels are resolved on read.
    based_on: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), nullable=False)
