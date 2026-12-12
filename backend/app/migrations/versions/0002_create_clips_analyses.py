"""Create clips and analyses (Story 3.2; the one migration of Epic 3).

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-04

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "clips",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("original_filename", sa.Text(), nullable=False),
        sa.Column("ext", sa.Text(), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("playback_state", sa.Text(), server_default="pending", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_clips"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_clips_user_id_users", ondelete="CASCADE"),
        sa.CheckConstraint("ext IN ('mp4', 'mov')", name="ck_clips_ext"),
        sa.CheckConstraint(
            "playback_state IN ('pending', 'ready', 'failed')", name="ck_clips_playback_state"
        ),
    )
    op.create_index("ix_clips_user_id", "clips", ["user_id"])

    op.create_table(
        "analyses",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("clip_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("progress", JSON_TYPE, nullable=False),
        sa.Column("result", JSON_TYPE, nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_analyses"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_analyses_user_id_users", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["clip_id"], ["clips.id"], name="fk_analyses_clip_id_clips", ondelete="SET NULL"),
        sa.UniqueConstraint("clip_id", name="uq_analyses_clip_id"),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'result', 'rejection', 'failed')", name="ck_analyses_status"
        ),
    )
    op.create_index("ix_analyses_status_created_at", "analyses", ["status", "created_at"])
    op.create_index("ix_analyses_user_id", "analyses", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_analyses_user_id", table_name="analyses")
    op.drop_index("ix_analyses_status_created_at", table_name="analyses")
    op.drop_table("analyses")
    op.drop_index("ix_clips_user_id", table_name="clips")
    op.drop_table("clips")
