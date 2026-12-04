"""Analysis read model and explanation-writer output (AR-16, AR-23).

`AnalysisResult` is the engine's typed result document, referenced directly (AD-9, AD-21).
"""

from datetime import datetime
from typing import Literal
from uuid import UUID

from aicoach_engine.result import AnalysisResult, EvidenceItem, ExplanationSource, StepId, StepState
from pydantic import BaseModel, Field

from app.core.schemas import ApiModel

AnalysisStatusValue = Literal["queued", "running", "result", "rejection", "failed"]


class StepProgress(ApiModel):
    id: StepId
    state: StepState
    # The engine's display string (e.g. "Read 300 frames at 120 fps"), or null.
    detail: str | None = None


class AnalysisProgress(ApiModel):
    """`analyses.progress`: all five steps in order, the evidence known so far, and the fps once Pose is done."""

    steps: list[StepProgress]
    partial_evidence: list[EvidenceItem] = Field(default_factory=list)
    fps: int | None = None
    # The server-written warning text when the clip is 30-119 fps; null otherwise.
    fps_warning: str | None = None


class ClipSummary(ApiModel):
    clip_id: UUID
    # Display only.
    original_filename: str
    duration_ms: int


class AnalysisView(ApiModel):
    """`GET /api/analyses/{analysis_id}`: one analysis as its thread page reads it."""

    id: UUID
    status: AnalysisStatusValue
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    clip: ClipSummary | None
    progress: AnalysisProgress
    fps: int | None
    fps_warning: str | None
    # Server clock (AR-20): true only while `running` and at least `SLOW_ANALYSIS_SECONDS` since `started_at`.
    slow: bool
    # Set only for `result` and `rejection`.
    result: AnalysisResult | None


class ExplanationOut(BaseModel):
    """What an `ExplanationWriter` returns for one result."""

    explanation_text: str
    observation_text: str | None = None
    source: ExplanationSource
