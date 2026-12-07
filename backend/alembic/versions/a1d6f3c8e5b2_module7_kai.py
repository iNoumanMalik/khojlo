"""module 7: Kai conversations and messages

Adds `kai_conversations` and `kai_messages`. Additive only: builds from before this
revision keep working against the same database.

Revision ID: a1d6f3c8e5b2
Revises: e3b7c9a1f2d4
Create Date: 2026-12-06 12:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a1d6f3c8e5b2"
down_revision: Union[str, None] = "e3b7c9a1f2d4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "kai_conversations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("business_id", sa.Integer(),
                  sa.ForeignKey("businesses.id", ondelete="CASCADE"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_kai_conversations_user_id", "kai_conversations", ["user_id"])
    op.create_index("ix_kai_conversations_updated_at", "kai_conversations", ["updated_at"])

    op.create_table(
        "kai_messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conversation_id", sa.Integer(),
                  sa.ForeignKey("kai_conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("role", sa.String(length=12), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("cited_ids", sa.JSON(), nullable=False),
        sa.Column("provider", sa.String(length=24), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("output_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("is_fallback", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("feedback", sa.SmallInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_kai_messages_conversation_id", "kai_messages", ["conversation_id"])
    op.create_index("ix_kai_messages_user_id", "kai_messages", ["user_id"])
    op.create_index("ix_kai_messages_created_at", "kai_messages", ["created_at"])


def downgrade() -> None:
    op.drop_table("kai_messages")
    op.drop_table("kai_conversations")
