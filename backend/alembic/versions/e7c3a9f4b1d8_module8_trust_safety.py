"""module 8: trust and safety (holds, hides, the new-business push, page alerts)

Revision ID: e7c3a9f4b1d8
Revises: d2b8f4a6c1e9
Create Date: 2026-12-10
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "e7c3a9f4b1d8"
down_revision: Union[str, Sequence[str], None] = "d2b8f4a6c1e9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("businesses", sa.Column("held_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("businesses", sa.Column("held_reason", sa.String(length=300), nullable=False,
                                          server_default=""))
    op.add_column("businesses",
                  sa.Column("announced_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("businesses",
                  sa.Column("alert_until", sa.DateTime(timezone=True), nullable=True))
    op.add_column("reviews", sa.Column("held_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("reviews",
                  sa.Column("reply_held_at", sa.DateTime(timezone=True), nullable=True))
    # Businesses already on Khojlo were announced when they were created.
    op.execute("UPDATE businesses SET announced_at = created_at")


def downgrade() -> None:
    op.drop_column("reviews", "reply_held_at")
    op.drop_column("reviews", "held_at")
    op.drop_column("businesses", "alert_until")
    op.drop_column("businesses", "announced_at")
    op.drop_column("businesses", "held_reason")
    op.drop_column("businesses", "held_at")
