"""Identity database access."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import delete, select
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


async def get_user(session: AsyncSession, *, user_id: UUID) -> User | None:
    """The row with this ID, read fresh from the database (never a cached identity-map copy)."""
    stmt = select(User).where(User.id == user_id).execution_options(populate_existing=True)
    return (await session.scalars(stmt)).one_or_none()


async def get_user_by_email(session: AsyncSession, *, email: str) -> User | None:
    """The row with this (already normalised) email."""
    return (await session.scalars(select(User).where(User.email == email))).one_or_none()


async def delete_user(session: AsyncSession, *, user_id: UUID) -> None:
    """`DELETE FROM users WHERE id = :user_id`. Child rows go by `ON DELETE CASCADE`; the caller commits."""
    await session.execute(delete(User).where(User.id == user_id))


async def lock_user_row(session: AsyncSession, *, user_id: UUID) -> bool:
    """`SELECT users.id FROM users WHERE id = :user_id FOR UPDATE` in the caller's transaction.

    Returns whether the row exists. `FOR UPDATE` is a no-op on SQLite. Never commits.
    """
    stmt = select(User.id).where(User.id == user_id).with_for_update()
    return (await session.execute(stmt)).scalar_one_or_none() is not None
