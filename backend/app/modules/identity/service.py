"""Identity service: the consent, email rules and sign-up (FR-1, AR-22, AR-31).

Other slices use only this module (and never the repo, models or schemas).
Logs carry the outcome code and the user ID, never the email, password or token.
"""

import asyncio
import logging
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.db import utcnow
from app.core.errors import MESSAGES, ApiError, ErrorCode
from app.modules.identity import repo
from app.modules.identity.consent import CURRENT_CONSENT, Consent
from app.modules.identity.schemas import SignupIn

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
