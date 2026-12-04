"""Upload response model (AR-23)."""

from uuid import UUID

from app.core.schemas import ApiModel


class UploadOut(ApiModel):
    """`201` answer of `POST /api/clips`: the queued analysis and the stored clip."""

    analysis_id: UUID
    clip_id: UUID
