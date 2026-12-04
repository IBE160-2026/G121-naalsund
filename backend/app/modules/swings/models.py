"""Swings tables: `clips` and `analyses` (AR-14, AR-29, AR-30). The migration is `0002_create_clips_analyses`."""

from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, Integer, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, JSONType, UtcDateTime


class ClipExt(StrEnum):
    MP4 = "mp4"
    MOV = "mov"


class ClipPlayback(StrEnum):
    PENDING = "pending"
    READY = "ready"
    FAILED = "failed"


class AnalysisStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    RESULT = "result"
    REJECTION = "rejection"
    FAILED = "failed"


class AnalysisError(StrEnum):
    """`analyses.error` of a `failed` analysis: the engine raised or died (`engine_error`), the job ran
    past `ANALYSIS_TIMEOUT_SECONDS` (`timeout`), or the backend restarted while it was `running`
    (`restart`). Free text in the database: no migration."""

    ENGINE_ERROR = "engine_error"
    TIMEOUT = "timeout"
    RESTART = "restart"


def _in(column: str, values: type[StrEnum]) -> str:
    return f"{column} IN ({', '.join(repr(v.value) for v in values)})"


class Clip(Base):
    __tablename__ = "clips"
    __table_args__ = (
        CheckConstraint(_in("ext", ClipExt), name="ck_clips_ext"),
        CheckConstraint(_in("playback_state", ClipPlayback), name="ck_clips_playback_state"),
        Index("ix_clips_user_id", "user_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(), ForeignKey("users.id", ondelete="CASCADE", name="fk_clips_user_id_users"), nullable=False
    )
    # Display only: never used to build a path and never logged.
    original_filename: Mapped[str] = mapped_column(Text(), nullable=False)
    ext: Mapped[str] = mapped_column(Text(), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger(), nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer(), nullable=False)
    playback_state: Mapped[str] = mapped_column(
        Text(), nullable=False, default=ClipPlayback.PENDING.value, server_default=ClipPlayback.PENDING.value
    )
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), nullable=False)


class Analysis(Base):
    __tablename__ = "analyses"
    __table_args__ = (
        CheckConstraint(_in("status", AnalysisStatus), name="ck_analyses_status"),
        UniqueConstraint("clip_id", name="uq_analyses_clip_id"),
        Index("ix_analyses_status_created_at", "status", "created_at"),
        Index("ix_analyses_user_id", "user_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(), ForeignKey("users.id", ondelete="CASCADE", name="fk_analyses_user_id_users"), nullable=False
    )
    clip_id: Mapped[UUID | None] = mapped_column(
        Uuid(),
        ForeignKey("clips.id", ondelete="SET NULL", name="fk_analyses_clip_id_clips"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(Text(), nullable=False)
    progress: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    error: Mapped[str | None] = mapped_column(Text(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(UtcDateTime(), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(UtcDateTime(), nullable=True)
