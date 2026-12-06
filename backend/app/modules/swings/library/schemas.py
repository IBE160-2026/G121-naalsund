"""Swing library read model (Story 5.2): one `LibraryRow` per clip, or per analysis whose clip is gone."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from app.core.schemas import ApiModel

LibraryState = Literal["analysing", "result", "rejection", "failed", "clip_deleted", "analysis_deleted"]
BandValue = Literal["high", "medium", "low"]
PlaybackStateValue = Literal["pending", "ready", "failed"]


class LibraryRow(ApiModel):
    """One library row. Every field is worked out on the server; the page only maps it to copy."""

    # The clip ID, or the analysis ID once the clip is deleted.
    row_id: UUID
    clip_id: UUID | None
    analysis_id: UUID | None
    created_at: datetime
    state: LibraryState
    # The main finding's label ("Early extension", "No verified fault found", "Cannot analyse"), or null.
    main_finding_label: str | None
    # The main fault's confidence band; null for no fault, rejections and anything unfinished.
    band: BandValue | None
    # Null once the clip is deleted.
    playback_state: PlaybackStateValue | None
    # `/api/clips/{clip_id}/thumb` once the thumbnail file exists, else null.
    thumbnail_url: str | None


class LibraryOut(ApiModel):
    """`GET /api/clips`: the player's library, newest first."""

    rows: list[LibraryRow]
    # The clips the player holds (what the upload limit check counts); clip-deleted rows never count.
    count: int
    limit: int
