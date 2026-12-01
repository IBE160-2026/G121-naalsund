"""Identity routes: `POST /api/auth/signup` (public)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.db import get_session
from app.core.errors import error_responses
from app.modules.identity import service
from app.modules.identity.schemas import MeOut, SignupIn

router = APIRouter(prefix="/api/auth", tags=["identity"])


@router.post(
    "/signup",
    status_code=201,
    response_model=MeOut,
    responses=error_responses(403, 409, 422, 500),
    operation_id="signup",
)
async def signup(
    data: SignupIn,
    request: Request,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> MeOut:
    created = await service.signup(session, data)
    security.set_session_cookie(response, request, security.create_session_token(created.user_id))
    return MeOut(email=created.email, analyses_count=0, clips_count=0)
