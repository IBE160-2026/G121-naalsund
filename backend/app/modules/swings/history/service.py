"""Compare two of the player's analyses (Story 7.2, FR-17).

Check order: flag (`404 feature_disabled`) -> same ID (`422 compare_same_analysis`) -> ownership of
both (`404 not_found`, nothing of either side) -> both `result` (`409 compare_not_available`) -> both
stored under the current `SCHEMA_VERSION` (`409 result_outdated`). Values are copied from the stored
results, never recomputed or reformatted; `bands_differ` (Story 7.3) is the one derived field.
"""

from uuid import UUID

from aicoach_engine import SCHEMA_VERSION, AnalysisResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import MESSAGES, ApiError, ErrorCode, not_found
from app.core.settings import get_settings
from app.modules.swings import repo
from app.modules.swings.history.schemas import CompareMeasurement, CompareOut, CompareSide
from app.modules.swings.library.rows import _finding
from app.modules.swings.models import Analysis, AnalysisStatus, Clip


def _side(analysis: Analysis, clip: Clip | None) -> CompareSide:
    label, _ = _finding(analysis)
    return CompareSide(
        analysis_id=analysis.id,
        created_at=analysis.created_at,
        main_finding_label=label,
        clip_deleted=clip is None,
    )


async def compare(session: AsyncSession, *, user_id: UUID, a: UUID, b: UUID) -> CompareOut:
    if not get_settings().FEATURE_HISTORY:
        raise ApiError(404, ErrorCode.FEATURE_DISABLED, MESSAGES[ErrorCode.FEATURE_DISABLED])
    if a == b:
        raise ApiError(422, ErrorCode.COMPARE_SAME_ANALYSIS, MESSAGES[ErrorCode.COMPARE_SAME_ANALYSIS])
    found_a = await repo.get_analysis_with_clip(session, user_id=user_id, analysis_id=a)
    found_b = await repo.get_analysis_with_clip(session, user_id=user_id, analysis_id=b)
    if found_a is None or found_b is None:
        raise not_found()
    pairs = [found_a, found_b]
    if any(analysis.status != AnalysisStatus.RESULT.value or analysis.result is None for analysis, _ in pairs):
        raise ApiError(409, ErrorCode.COMPARE_NOT_AVAILABLE, MESSAGES[ErrorCode.COMPARE_NOT_AVAILABLE])
    if any(analysis.result.get("schema_version") != SCHEMA_VERSION for analysis, _ in pairs):  # type: ignore[union-attr]
        raise ApiError(409, ErrorCode.RESULT_OUTDATED, MESSAGES[ErrorCode.RESULT_OUTDATED])

    pairs.sort(key=lambda pair: (pair[0].created_at, str(pair[0].id)))
    (older, older_clip), (newer, newer_clip) = pairs
    older_result = AnalysisResult.model_validate(older.result)
    newer_result = AnalysisResult.model_validate(newer.result)
    newer_by_key = {item.key: item for item in newer_result.measurements}
    measurements = [
        CompareMeasurement(
            key=item.key,
            older=item,
            newer=newer_by_key[item.key],
            bands_differ=item.band != newer_by_key[item.key].band,
        )
        for item in older_result.measurements
        if item.key in newer_by_key
    ]
    return CompareOut(
        older=_side(older, older_clip),
        newer=_side(newer, newer_clip),
        measurements=measurements,
    )
