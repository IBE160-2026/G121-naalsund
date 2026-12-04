"""Postgres-only checks (`pytest -m pg` with TEST_DATABASE_URL on a scratch database, never the dev one)."""

import asyncio
import os
import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from httpx import AsyncClient
from sqlalchemy import func, select

from app.core import db, security
from app.modules.identity import service
from app.modules.identity.models import User
from tests.conftest import CSRF, signup_body

pytestmark = pytest.mark.pg

BACKEND_DIR = Path(__file__).parents[1]


async def test_health_on_postgres(pg_client: AsyncClient) -> None:
    response = await pg_client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_migrations_upgrade_downgrade_upgrade() -> None:
    # Sync test: env.py runs its own event loop (asyncio.run).
    url = os.environ["TEST_DATABASE_URL"]
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "app" / "migrations"))
    cfg.attributes["database_url"] = url
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


async def test_concurrent_signups_with_one_email_give_201_and_409(pg_client: AsyncClient) -> None:
    email = f"race-{uuid.uuid4().hex}@example.com"
    responses = await asyncio.gather(
        *(pg_client.post("/api/auth/signup", json=signup_body(email=email), headers=CSRF) for _ in range(2))
    )
    assert sorted(r.status_code for r in responses) == [201, 409]
    async with db.get_sessionmaker()() as session:
        count = await session.scalar(select(func.count()).select_from(User).where(User.email == email))
    assert count == 1


async def test_signup_stores_aware_utc_timestamps_on_postgres(pg_client: AsyncClient) -> None:
    email = f"pg-{uuid.uuid4().hex}@example.com"
    response = await pg_client.post("/api/auth/signup", json=signup_body(email=email.upper()), headers=CSRF)
    assert response.status_code == 201
    async with db.get_sessionmaker()() as session:
        user = (await session.scalars(select(User).where(User.email == email))).one()
    assert user.password_hash.startswith("$2b$")
    assert user.created_at.utcoffset().total_seconds() == 0


async def _signed_up_user_id(client: AsyncClient) -> uuid.UUID:
    email = f"pg-{uuid.uuid4().hex}@example.com"
    response = await client.post("/api/auth/signup", json=signup_body(email=email), headers=CSRF)
    assert response.status_code == 201
    return uuid.UUID(security.decode_session_token(client.cookies[security.SESSION_COOKIE])["sub"])


async def test_lock_user_makes_a_second_caller_wait_until_the_first_commits(pg_client: AsyncClient) -> None:
    user_id = await _signed_up_user_id(pg_client)
    maker = db.get_sessionmaker()
    async with maker() as a, maker() as b:
        assert await service.lock_user(a, user_id) is True

        async def second() -> bool:
            locked = await service.lock_user(b, user_id)
            await b.commit()
            return locked

        task = asyncio.create_task(second())
        try:
            await asyncio.sleep(0.3)
            assert not task.done(), "the second lock_user did not wait for the first transaction"

            await a.commit()
            assert await asyncio.wait_for(task, timeout=5) is True
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)


async def test_delete_account_on_postgres(pg_client: AsyncClient) -> None:
    user_id = await _signed_up_user_id(pg_client)

    response = await pg_client.delete("/api/me", headers=CSRF)

    assert response.status_code == 204
    async with db.get_sessionmaker()() as session:
        count = await session.scalar(select(func.count()).select_from(User).where(User.id == user_id))
    assert count == 0
    assert (await pg_client.get("/api/me")).status_code == 401
