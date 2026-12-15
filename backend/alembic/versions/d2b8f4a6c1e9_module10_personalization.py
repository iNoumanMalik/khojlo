"""module 10: personalization (user_events, users.personalized_feed)

Revision ID: d2b8f4a6c1e9
Revises: c6f2d9a4b7e1
Create Date: 2026-12-08
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d2b8f4a6c1e9"
down_revision: Union[str, Sequence[str], None] = "c6f2d9a4b7e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("personalized_feed", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_table(
        "user_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(),
                  sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("business_id", sa.Integer(),
                  sa.ForeignKey("businesses.id", ondelete="CASCADE"), nullable=True),
        sa.Column("category_slug", sa.String(length=64), nullable=True),
        sa.Column("kind", sa.Enum(
            "impression", "tap", "dwell", "call", "directions", "share", "hide",
            "less_category", name="user_event_kind", native_enum=False, length=16,
        ), nullable=False),
        sa.Column("surface", sa.String(length=24), nullable=False, server_default=""),
        sa.Column("position", sa.Integer(), nullable=True),
        sa.Column("value", sa.Integer(), nullable=True),
        sa.Column("feed_id", sa.String(length=16), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_user_events_user_created", "user_events", ["user_id", "created_at"])
    op.create_index("ix_user_events_business_kind", "user_events", ["business_id", "kind"])
    op.create_index("ix_user_events_created_at", "user_events", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_user_events_created_at", table_name="user_events")
    op.drop_index("ix_user_events_business_kind", table_name="user_events")
    op.drop_index("ix_user_events_user_created", table_name="user_events")
    op.drop_table("user_events")
    op.drop_column("users", "personalized_feed")
