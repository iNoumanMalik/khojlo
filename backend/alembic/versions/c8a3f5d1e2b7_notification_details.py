"""notification details: the case behind a moderation notice

Revision ID: c8a3f5d1e2b7
Revises: b4e7a1d9c3f2
Create Date: 2026-12-17
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c8a3f5d1e2b7"
down_revision: Union[str, Sequence[str], None] = "b4e7a1d9c3f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("notifications", sa.Column("details", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("notifications", "details")
