"""module 8 R2, stage 2: honest "New" and records of removed listings

Revision ID: a2d5f8c1e6b4
Revises: f1b6d3e8a2c7
Create Date: 2026-12-11
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a2d5f8c1e6b4"
down_revision: Union[str, Sequence[str], None] = "f1b6d3e8a2c7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("businesses", sa.Column("opened_on", sa.Date(), nullable=True))
    # A server default, so builds from before this keep working on the same database.
    op.add_column("businesses", sa.Column("is_branch", sa.Boolean(), nullable=False,
                                          server_default=sa.text("false")))
    op.add_column("businesses",
                  sa.Column("new_revoked_at", sa.DateTime(timezone=True), nullable=True))
    op.create_table(
        "tombstones",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("business_id", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(16), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("phone_hash", sa.String(64), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("rating", sa.Float(), nullable=False, server_default=sa.text("0")),
        sa.Column("review_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_tombstones_business_id", "tombstones", ["business_id"], unique=True)
    op.create_index("ix_tombstones_expires_at", "tombstones", ["expires_at"])


def downgrade() -> None:
    op.drop_table("tombstones")
    op.drop_column("businesses", "new_revoked_at")
    op.drop_column("businesses", "is_branch")
    op.drop_column("businesses", "opened_on")
