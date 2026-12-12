"""Compare response `GET /api/analyses/compare` (Story 7.2, AR-23).

Each side's measurement is the engine's stored `MeasurementItem`, referenced directly (no `dict`/`Any`).
"""

from datetime import datetime
from uuid import UUID

from aicoach_engine.result import MeasurementItem
from aicoach_engine.rules import MeasurementKey

from app.core.schemas import ApiModel


class CompareSide(ApiModel):
    analysis_id: UUID
    created_at: datetime
    # The same label as the analysis's history row (`swings/library/rows._finding`).
    main_finding_label: str | None
    clip_deleted: bool


class CompareMeasurement(ApiModel):
    """One measurement key both stored results have, with each side's stored item as is."""

    key: MeasurementKey
    older: MeasurementItem
    newer: MeasurementItem
    # Computed by the service (`older.band != newer.band`, Story 7.3); the frontend reads it as given.
    bands_differ: bool


class CompareOut(ApiModel):
    """The older analysis (by `created_at`, then ID) and the newer one, whatever order they were asked in."""

    older: CompareSide
    newer: CompareSide
    measurements: list[CompareMeasurement]
