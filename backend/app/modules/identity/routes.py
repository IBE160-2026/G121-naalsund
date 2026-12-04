"""Identity routes: `POST /api/auth/signup`, `POST /api/auth/signin` (public), `POST /api/auth/signout`,
`GET /api/me` and `DELETE /api/me`."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.auth import AuthUser, CurrentUser
from app.core.db import get_session
from app.core.errors import error_responses
from app.modules.identity import service
from app.modules.identity.schemas import MeOut, SigninIn, SignupIn

router = APIRouter(prefix="/api", tags=["identity"])


@router.post(
    "/auth/signup",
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
    return await service.me(session, AuthUser(id=created.user_id, email=created.email))


@router.post(
    "/auth/signin",
    status_code=200,
    response_model=MeOut,
    responses=error_responses(401, 403, 422, 500),
    operation_id="signin",
)
async def signin(
    data: SigninIn,
    request: Request,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> MeOut:
    signed_in = await service.signin(session, data)
    security.set_session_cookie(response, request, security.create_session_token(signed_in.user_id))
    return await service.me(session, AuthUser(id=signed_in.user_id, email=signed_in.email))


@router.get("/me", response_model=MeOut, responses=error_responses(401, 500), operation_id="get_me")
async def get_me(user: CurrentUser, session: Annotated[AsyncSession, Depends(get_session)]) -> MeOut:
    return await service.me(session, user)


@router.post(
    "/auth/signout",
    status_code=204,
    response_class=Response,
    responses=error_responses(401, 403, 500),
    operation_id="signout",
)
async def signout(user: CurrentUser, request: Request) -> Response:
    service.signout(user)
    response = Response(status_code=204)
    security.clear_session_cookie(response, request)
    return response


@router.delete(
    "/me",
    status_code=204,
    response_class=Response,
    responses=error_responses(401, 403, 500),
    operation_id="delete_me",
)
async def delete_me(
    user: CurrentUser,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Response:
    await service.delete_account(session, user.id)
    response = Response(status_code=204)
    security.clear_session_cookie(response, request)
    return response
