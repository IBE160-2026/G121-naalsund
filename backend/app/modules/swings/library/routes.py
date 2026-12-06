"""Swing library routes: the list `GET /api/clips` (Story 5.2), one clip's row
`GET /api/clips/{clip_id}` (Story 5.4), deleting a clip `DELETE /api/clips/{clip_id}?keep_analysis=…`
(Story 5.5), the player's analyses `GET /api/analyses` and deleting one
`DELETE /api/analyses/{analysis_id}` (Story 5.6, not gated by `FEATURE_HISTORY`) and the clip media
`GET /api/clips/{clip_id}/video` (HTTP Range) and `GET /api/clips/{clip_id}/thumb` (Story 5.1).

Cookie auth, so a plain `<video>` / `<img>` works; owner only (another player's clip is `404`).
"""

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CurrentUser
from app.core.db import get_session
from app.core.errors import error_responses
from app.modules.swings.library import deletion, rows, service
from app.modules.swings.library.schemas import AnalysisListOut, LibraryOut, LibraryRow

router = APIRouter(prefix="/api", tags=["library"])

# The file can be rewritten (a transcode after the fallback), so the browser must revalidate;
# private: never a shared cache.
CACHE_CONTROL = "private, no-cache"
_BINARY = {"schema": {"type": "string", "format": "binary"}}
_VIDEO_CONTENT: dict[str, Any] = {"video/mp4": _BINARY, "video/quicktime": _BINARY}


@router.get(
    "/clips",
    response_model=LibraryOut,
    responses=error_responses(401, 422, 500),
    operation_id="list_clips",
)
async def list_clips(user: CurrentUser, session: Annotated[AsyncSession, Depends(get_session)]) -> LibraryOut:
    """The player's swing library, newest first: one row per clip, plus one per analysis whose clip is deleted."""
    return await rows.list_library(session, user_id=user.id)


@router.get(
    "/clips/{clip_id}",
    response_model=LibraryRow,
    responses=error_responses(401, 404, 422, 500),
    operation_id="get_clip",
)
async def get_clip(
    clip_id: UUID,
    user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> LibraryRow:
    """One of the player's clips as its swing library row (the same row as in `GET /api/clips`)."""
    return await rows.get_library_row(session, user_id=user.id, clip_id=clip_id)


@router.delete(
    "/clips/{clip_id}",
    status_code=204,
    response_class=Response,
    responses=error_responses(401, 403, 404, 409, 422, 500),
    operation_id="delete_clip",
)
async def delete_clip(
    clip_id: UUID,
    keep_analysis: Annotated[
        bool, Query(description="true: keep the clip's analysis (it becomes a clip-deleted row); false: delete it too")
    ],
    user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Response:
    """Delete one of the player's clips, keeping or deleting its analysis; `409` while it is being analysed."""
    await deletion.delete_clip(session, user_id=user.id, clip_id=clip_id, keep_analysis=keep_analysis)
    return Response(status_code=204)


@router.get(
    "/analyses",
    response_model=AnalysisListOut,
    responses=error_responses(401, 422, 500),
    operation_id="list_analyses",
)
async def list_analyses(user: CurrentUser, session: Annotated[AsyncSession, Depends(get_session)]) -> AnalysisListOut:
    """The player's analyses, newest first, with the main finding worked out on the server."""
    return await rows.list_analyses(session, user_id=user.id)


@router.delete(
    "/analyses/{analysis_id}",
    status_code=204,
    response_class=Response,
    responses=error_responses(401, 403, 404, 409, 422, 500),
    operation_id="delete_analysis",
)
async def delete_analysis(
    analysis_id: UUID,
    user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Response:
    """Delete one of the player's analyses and its key frames (the clip stays); `409` while it is being analysed."""
    await deletion.delete_analysis(session, user_id=user.id, analysis_id=analysis_id)
    return Response(status_code=204)


@router.get(
    "/clips/{clip_id}/video",
    response_class=Response,
    responses={
        200: {"description": "The whole playback video", "content": _VIDEO_CONTENT},
        206: {"description": "One byte range of the playback video (`Range: bytes=…`)", "content": _VIDEO_CONTENT},
        **error_responses(401, 404, 409, 416, 422, 500),
    },
    operation_id="get_clip_video",
)
async def get_clip_video(
    clip_id: UUID,
    request: Request,
    user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Response:
    """The player's clip as H.264 video (or the H.264 original); a single `Range` gives `206`."""
    path, media_type = await service.video_file(session, user_id=user.id, clip_id=clip_id)
    # The database is done with: give the connection back before a long stream starts.
    await session.close()
    body = service.open_video(path, request.headers.get("range"))
    headers = {
        "Accept-Ranges": "bytes",
        "Cache-Control": CACHE_CONTROL,
        "Content-Length": str(body.length),
    }
    if body.partial:
        headers["Content-Range"] = f"bytes {body.start}-{body.end}/{body.size}"
    return StreamingResponse(
        body.chunks(), status_code=206 if body.partial else 200, media_type=media_type, headers=headers
    )


@router.get(
    "/clips/{clip_id}/thumb",
    response_class=Response,
    responses={
        200: {
            "description": "The clip's thumbnail JPEG (320 px wide, upright, never cropped)",
            "content": {"image/jpeg": _BINARY},
        },
        **error_responses(401, 404, 409, 422, 500),
    },
    operation_id="get_clip_thumb",
)
async def get_clip_thumb(
    clip_id: UUID,
    user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Response:
    """The player's clip thumbnail."""
    jpeg = await service.thumb_bytes(session, user_id=user.id, clip_id=clip_id)
    return Response(content=jpeg, media_type="image/jpeg", headers={"Cache-Control": CACHE_CONTROL})
