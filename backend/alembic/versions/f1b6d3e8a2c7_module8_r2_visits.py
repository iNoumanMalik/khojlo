"""module 8 R2, stage 1: check-ins, visited reviews and the review pledge

Revision ID: f1b6d3e8a2c7
Revises: e7c3a9f4b1d8
Create Date: 2026-12-11
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f1b6d3e8a2c7"
down_revision: Union[str, Sequence[str], None] = "e7c3a9f4b1d8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "check_ins",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("business_id", sa.Integer(),
                  sa.ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("hours_ok", sa.Boolean(), nullable=True),
        sa.Column("prices_ok", sa.Boolean(), nullable=True),
        sa.Column("location_ok", sa.Boolean(), nullable=True),
        sa.Column("closed", sa.Boolean(), nullable=True),
        sa.UniqueConstraint("user_id", "business_id", "day", name="uq_check_in_day"),
    )
    op.create_index("ix_check_ins_business_created", "check_ins", ["business_id", "created_at"])
    op.create_index("ix_check_ins_user_created", "check_ins", ["user_id", "created_at"])
    # Server defaults, so builds from before this keep working on the same database.
    op.add_column("reviews", sa.Column("visited", sa.Boolean(), nullable=False,
                                       server_default=sa.text("false")))
    op.add_column("reviews",
                  sa.Column("pledged_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("reviews", "pledged_at")
    op.drop_column("reviews", "visited")
    op.drop_table("check_ins")
