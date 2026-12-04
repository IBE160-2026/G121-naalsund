"""Identity service: the consent, email rules, sign-up, sign-in, the user loader, account deletion and the
per-user lock (FR-1, FR-3, AR-14, AR-18, AR-22, AR-31, AD-2, AD-8).

Other slices use only this module (and never the repo, models or schemas).
Logs carry the outcome code and the user ID, never the email, password or token.
"""

import asyncio
import logging
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.auth import AuthUser
from app.core.db import utcnow
from app.core.errors import MESSAGES, ApiError, ErrorCode
from app.modules.identity import repo
from app.modules.identity.consent import CURRENT_CONSENT, Consent
from app.modules.identity.schemas import MeOut, SigninIn, SignupIn
from app.modules.swings import service as swings_service

log = logging.getLogger("app.identity")

EMAIL_MAX_CHARS = 254


def current_consent() -> Consent:
    return CURRENT_CONSENT


def normalize_email(raw: str) -> str:
    return raw.strip().lower()


def email_is_valid(email: str) -> bool:
    """The rule the client mirrors: one `@`, both parts non-empty, at most 254 characters (trimmed)."""
    if not email or len(email) > EMAIL_MAX_CHARS or email.count("@") != 1:
        return False
    local, domain = email.split("@")
    if not local or not domain:
        return False
    try:
        email.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


@dataclass(frozen=True)
class SignedUp:
    user_id: UUID
    email: str


def _refuse(status: int, code: ErrorCode) -> ApiError:
    log.info("event=signup outcome=%s", code.value)
    return ApiError(status, code, MESSAGES[code])


async def signup(session: AsyncSession, data: SignupIn) -> SignedUp:
    """Create an account. Every check runs before bcrypt; nothing is written on a refusal."""
    email = normalize_email(data.email)
    if not email_is_valid(email):
        raise _refuse(422, ErrorCode.EMAIL_INVALID)
    if not security.password_is_valid(data.password):
        raise _refuse(422, ErrorCode.PASSWORD_INVALID)
    if data.consent is not True:
        raise _refuse(422, ErrorCode.CONSENT_REQUIRED)
    consent = current_consent()
    if data.consent_version != consent.version:
        raise _refuse(422, ErrorCode.CONSENT_OUTDATED)

    password_hash = await asyncio.to_thread(security.hash_password, data.password)
    user_id = await repo.insert_user(
        session,
        email=email,
        password_hash=password_hash,
        consent_version=consent.version,
        now=utcnow(),
    )
    if user_id is None:
        raise _refuse(409, ErrorCode.EMAIL_TAKEN)
    await session.commit()
    log.info("event=signup outcome=created user_id=%s", user_id)
    return SignedUp(user_id=user_id, email=email)


# --- Sign in and the signed-in player (Story 1.5) -----------------------------------------


def _refuse_signin(status: int, code: ErrorCode) -> ApiError:
    log.info("event=signin outcome=%s", code.value)
    return ApiError(status, code, MESSAGES[code])


async def signin(session: AsyncSession, data: SigninIn) -> SignedUp:
    """Check email + password. Unknown email and wrong password answer the same and cost the same
    (one `bcrypt.checkpw` either way); only an over-long password is refused before bcrypt."""
    email = normalize_email(data.email)
    length = security.password_byte_length(data.password)
    if length is None or length > security.PASSWORD_MAX_BYTES:
        raise _refuse_signin(422, ErrorCode.PASSWORD_INVALID)
    # An address no account can have (bad shape, NUL, not encodable) is never looked up: asyncpg
    # refuses NUL, which would answer 500. bcrypt still runs once below, so the cost is the same.
    lookup = email_is_valid(email) and chr(0) not in email
    user = await repo.get_user_by_email(session, email=email) if lookup else None
    matched = await asyncio.to_thread(
        security.check_password, data.password, user.password_hash if user is not None else None
    )
    if user is None or not matched:
        raise _refuse_signin(401, ErrorCode.INVALID_CREDENTIALS)
    log.info("event=signin outcome=signed_in user_id=%s", user.id)
    return SignedUp(user_id=user.id, email=user.email)


async def load_user(session: AsyncSession, user_id: UUID) -> AuthUser | None:
    """The user loader `app.core.auth.current_user` calls on every request (registered in `create_app`)."""
    user = await repo.get_user(session, user_id=user_id)
    if user is None:
        return None
    return AuthUser(id=user.id, email=user.email)


async def me(session: AsyncSession, user: AuthUser) -> MeOut:
    """`GET /api/me` for the caller; the library counts come from the swings public interface."""
    return MeOut(
        email=user.email,
        analyses_count=await swings_service.count_analyses(session, user.id),
        clips_count=await swings_service.count_clips(session, user.id),
    )


def signout(user: AuthUser) -> None:
    """Sign the caller out. The session lives only in the cookie, which the route expires; this logs it."""
    log.info("event=signout outcome=signed_out user_id=%s", user.id)


# --- Delete my account and the per-user lock (Story 1.8) -----------------------------------


async def delete_account(session: AsyncSession, user_id: UUID) -> None:
    """Delete the player's account: commit the `users` delete, then run the post-commit steps (FR-3, AD-8).

    Always allowed: there is no in-progress guard. `clips` and `analyses` go with the `users` row
    through `ON DELETE CASCADE`; the player's files are purged after the commit.
    """
    await repo.delete_user(session, user_id=user_id)
    await session.commit()
    log.info("event=delete_account outcome=deleted user_id=%s", user_id)

    # --- Post-commit steps (run only after the rows are gone) -------------------------------
    # The player's files: never raises; a failed delete is logged and swept on the next start.
    # In a worker thread: removing up to 50 large clips must not block the event loop.
    await asyncio.to_thread(swings_service.purge_user_files, user_id)


async def lock_user(session: AsyncSession, user_id: UUID) -> bool:
    """Take the per-user lock: `SELECT users.id FROM users WHERE id = :user_id FOR UPDATE` (AD-2, AR-14).

    This is the only per-user lock; Epic 3's upload takes it before writing for a player. It runs
    inside the caller's transaction and holds until the caller commits or rolls back (this never
    commits). Returns False when the user row is gone, so the caller can refuse cleanly.
    """
    return await repo.lock_user_row(session, user_id=user_id)
