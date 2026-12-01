"""Identity database access."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity.models import User


async def insert_user(
    session: AsyncSession,
    *,
    email: str,
    password_hash: str,
    consent_version: str,
    now: datetime,
) -> UUID | None:
    """`INSERT … ON CONFLICT (email) DO NOTHING RETURNING id` (AR-30).

    Returns the new user's ID, or None when the email is taken. Nothing is written on a
    conflict, so the session never needs a rollback.
    """
    dialect = session.bind.dialect.name if session.bind is not None else ""
    insert = postgresql.insert if dialect == "postgresql" else sqlite.insert
    stmt = (
        insert(User)
        .values(
            id=uuid4(),
            email=email,
            password_hash=password_hash,
            consent_version=consent_version,
            consent_accepted_at=now,
            created_at=now,
        )
        .on_conflict_do_nothing(index_elements=["email"])
        .returning(User.id)
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()
