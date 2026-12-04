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
    assert script.get_heads() == ["0002"]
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
    assert version == "0002"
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


async def test_migration_creates_clips_and_analyses(client: AsyncClient) -> None:
    def describe(sync_conn):  # noqa: ANN001, ANN202
        inspector = inspect(sync_conn)
        return {
            table: (
                {c["name"]: c for c in inspector.get_columns(table)},
                inspector.get_pk_constraint(table),
                inspector.get_foreign_keys(table),
                {i["name"]: (i["column_names"], bool(i["unique"])) for i in inspector.get_indexes(table)},
                {u["name"]: u["column_names"] for u in inspector.get_unique_constraints(table)},
            )
            for table in ("clips", "analyses")
        }

    async with db.get_engine().connect() as conn:
        tables = await conn.run_sync(describe)

    columns, pk, fks, indexes, _ = tables["clips"]
    assert set(columns) == {
        "id", "user_id", "original_filename", "ext", "size_bytes", "duration_ms", "playback_state", "created_at",
    }  # fmt: skip
    assert all(c["nullable"] is False for c in columns.values())
    assert pk["constrained_columns"] == ["id"]
    assert "pending" in str(columns["playback_state"]["default"])
    assert [(f["constrained_columns"], f["referred_table"], f["options"].get("ondelete")) for f in fks] == [
        (["user_id"], "users", "CASCADE")
    ]
    assert indexes == {"ix_clips_user_id": (["user_id"], False)}

    columns, pk, fks, indexes, uniques = tables["analyses"]
    assert set(columns) == {
        "id", "user_id", "clip_id", "status", "progress", "result", "error", "created_at", "started_at", "finished_at",
    }  # fmt: skip
    nullable = {name for name, c in columns.items() if c["nullable"]}
    assert nullable == {"clip_id", "result", "error", "started_at", "finished_at"}
    assert pk["constrained_columns"] == ["id"]
    assert sorted((f["constrained_columns"], f["referred_table"], f["options"].get("ondelete")) for f in fks) == [
        (["clip_id"], "clips", "SET NULL"),
        (["user_id"], "users", "CASCADE"),
    ]
    assert indexes["ix_analyses_status_created_at"] == (["status", "created_at"], False)
    assert list(uniques.values()) == [["clip_id"]]


async def test_check_constraints_refuse_unknown_enum_values(client: AsyncClient) -> None:
    import uuid

    from sqlalchemy.exc import IntegrityError

    user_id = uuid.uuid4()
    async with db.get_engine().connect() as conn:
        await conn.execute(
            text(
                "INSERT INTO users (id, email, password_hash, consent_version, consent_accepted_at, created_at) "
                "VALUES (:id, 'x@example.com', 'h', 'v', '2026-12-04', '2026-12-04')"
            ),
            {"id": user_id.hex},
        )
        with pytest.raises(IntegrityError):
            await conn.execute(
                text(
                    "INSERT INTO clips (id, user_id, original_filename, ext, size_bytes, duration_ms, created_at) "
                    "VALUES (:id, :uid, 'a.avi', 'avi', 1, 1, '2026-12-04')"
                ),
                {"id": uuid.uuid4().hex, "uid": user_id.hex},
            )
        await conn.rollback()
