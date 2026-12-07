"""Async Alembic environment. The URL comes from app settings (DATABASE_URL)."""

import asyncio
import logging
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

import app.modules.coach.models  # noqa: F401 - registers `chat_messages` on Base.metadata
import app.modules.identity.models  # noqa: F401 - registers `users` on Base.metadata
import app.modules.swings.models  # noqa: F401 - registers `clips` and `analyses` on Base.metadata
from app.core.db import Base
from app.core.settings import get_settings

config = context.config

# Configure logging from alembic.ini only for the CLI (`uv run alembic ...`).
# Inside the app (lifespan), the app's logging is already set up and must not be replaced.
if config.config_file_name is not None and not logging.getLogger().handlers:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

# Each slice's models register their tables on this metadata (import them above).
target_metadata = Base.metadata


def get_url() -> str:
    return config.attributes.get("database_url") or get_settings().DATABASE_URL


def run_migrations_offline() -> None:
    context.configure(
        url=get_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = get_url()
    connectable = async_engine_from_config(section, prefix="sqlalchemy.", poolclass=pool.NullPool)
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
