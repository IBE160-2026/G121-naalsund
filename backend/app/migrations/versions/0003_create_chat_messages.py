"""Create chat_messages (Story 6.4; the one migration of Epic 6).

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-07

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "chat_messages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("analysis_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=True),
        sa.Column("refusal_class", sa.Text(), nullable=True),
        sa.Column("source", sa.Text(), nullable=True),
        sa.Column("based_on", JSON_TYPE, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_chat_messages"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_chat_messages_user_id_users", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["analysis_id"], ["analyses.id"], name="fk_chat_messages_analysis_id_analyses", ondelete="CASCADE"
        ),
        sa.CheckConstraint("role IN ('player', 'coach')", name="ck_chat_messages_role"),
        sa.CheckConstraint("kind IN ('answer', 'refusal')", name="ck_chat_messages_kind"),
        sa.CheckConstraint(
            "refusal_class IN ('not_measured', 'other_swings', 'pain', 'competition', 'off_topic')",
            name="ck_chat_messages_refusal_class",
        ),
        sa.CheckConstraint("source IN ('llm', 'mock', 'refusal')", name="ck_chat_messages_source"),
    )
    op.create_index("ix_chat_messages_analysis_id_created_at", "chat_messages", ["analysis_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_chat_messages_analysis_id_created_at", table_name="chat_messages")
    op.drop_table("chat_messages")
