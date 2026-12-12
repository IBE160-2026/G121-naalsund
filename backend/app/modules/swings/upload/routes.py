"""Upload route: `POST /api/clips` (multipart, field `file`).

The handler takes the raw `Request` and streams the body itself: a FastAPI `UploadFile`/`Form`
parameter would read the whole body before the handler runs, so the library-count pre-check could
not come first and the size limit could not stop the read.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CurrentUser
from app.core.db import get_session
from app.core.errors import error_responses
from app.modules.swings.upload import service
from app.modules.swings.upload.schemas import UploadOut

router = APIRouter(prefix="/api", tags=["swings"])

_MULTIPART_BODY = {
    "requestBody": {
        "required": True,
        "content": {
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": ["file"],
                    "properties": {"file": {"type": "string", "format": "binary"}},
                }
            }
        },
    }
}


@router.post(
    "/clips",
    status_code=201,
    response_model=UploadOut,
    responses=error_responses(401, 403, 404, 409, 413, 415, 422, 500),
    operation_id="upload_clip",
    openapi_extra=_MULTIPART_BODY,
)
async def upload_clip(
    request: Request,
    user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> UploadOut:
    return await service.upload_clip(session, user.id, request.stream(), request.headers.get("content-type"))
