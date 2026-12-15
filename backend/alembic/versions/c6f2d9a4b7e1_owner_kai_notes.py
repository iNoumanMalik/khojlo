"""module 7: owner Kai notes (businesses.kai_notes)

Revision ID: c6f2d9a4b7e1
Revises: b4e8a1d7c3f9
Create Date: 2026-12-06
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c6f2d9a4b7e1"
down_revision: Union[str, Sequence[str], None] = "b4e8a1d7c3f9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "businesses",
        sa.Column("kai_notes", sa.String(length=500), nullable=False, server_default=""),
    )


def downgrade() -> None:
    op.drop_column("businesses", "kai_notes")
