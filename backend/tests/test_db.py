"""Database base: one Alembic head, the `users` migration, SQLite foreign keys, JSON type (AR-30)."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from alembic.config import Config
from alembic.script import ScriptDirectory
from httpx import AsyncClient
from sqlalchemy import inspect, text
from sqlalchemy.dialects import postgresql, sqlite

from app.core import db

BACKEND_DIR = Path(__file__).parents[1]


def _script() -> ScriptDirectory:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "app" / "migrations"))
    return ScriptDirectory.from_config(cfg)


def test_exactly_one_alembic_head() -> None:
    script = _script()
    assert len(script.get_heads()) == 1
    assert script.get_base() == "0001"


async def test_migration_creates_users(client: AsyncClient) -> None:
    def describe(sync_conn):  # noqa: ANN001, ANN202
        inspector = inspect(sync_conn)
        return (
            {c["name"]: c for c in inspector.get_columns("users")},
            inspector.get_pk_constraint("users"),
            inspector.get_indexes("users"),
        )

    async with db.get_engine().connect() as conn:
        columns, pk, indexes = await conn.run_sync(describe)
        version = (await conn.execute(text("SELECT version_num FROM alembic_version"))).scalar_one()
    assert version == "0001"
    assert set(columns) == {"id", "email", "password_hash", "consent_version", "consent_accepted_at", "created_at"}
    assert all(c["nullable"] is False for c in columns.values())
    assert pk["constrained_columns"] == ["id"]
    for name in ("email", "password_hash", "consent_version"):
        assert str(columns[name]["type"]).upper() == "TEXT"
    for name in ("consent_accepted_at", "created_at"):
        assert "DATETIME" in str(columns[name]["type"]).upper() or "TIMESTAMP" in str(columns[name]["type"]).upper()
    assert [(i["name"], i["column_names"], bool(i["unique"])) for i in indexes] == [("ix_users_email", ["email"], True)]


async def test_sqlite_foreign_keys_on_for_every_connection(client: AsyncClient) -> None:
    engine = db.get_engine()
    async with engine.connect() as first, engine.connect() as second:
        assert (await first.execute(text("PRAGMA foreign_keys"))).scalar_one() == 1
        assert (await second.execute(text("PRAGMA foreign_keys"))).scalar_one() == 1
        raw_first = await first.get_raw_connection()
        raw_second = await second.get_raw_connection()
        assert raw_first.driver_connection is not raw_second.driver_connection


def test_json_type_is_jsonb_on_postgres_and_json_on_sqlite() -> None:
    assert db.JSONType.compile(dialect=postgresql.dialect()) == "JSONB"
    assert db.JSONType.compile(dialect=sqlite.dialect()) == "JSON"


def test_utcnow_is_aware_utc() -> None:
    now = db.utcnow()
    assert now.tzinfo is not None and now.utcoffset().total_seconds() == 0


def test_utc_datetime_refuses_naive_and_reads_back_utc() -> None:
    column = db.UtcDateTime()
    dialect = sqlite.dialect()
    with pytest.raises(ValueError):
        column.process_bind_param(datetime(2026, 12, 1, 12, 0), dialect)
    aware = datetime(2026, 12, 1, 14, 0, tzinfo=timezone(timedelta(hours=2)))
    bound = column.process_bind_param(aware, dialect)
    read = column.process_result_value(bound.replace(tzinfo=None), dialect)  # SQLite drops the offset
    assert read == aware
    assert read.utcoffset() == timedelta(0) and read.hour == 12
