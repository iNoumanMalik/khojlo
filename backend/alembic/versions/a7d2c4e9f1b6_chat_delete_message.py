"""chat: delete a sent message for everyone

Adds `messages.deleted_at`. Additive only: builds from before this revision keep working
against the same database.

Revision ID: a7d2c4e9f1b6
Revises: e3b7c9a1f2d4
Create Date: 2026-12-06 12:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a7d2c4e9f1b6"
down_revision: Union[str, None] = "e3b7c9a1f2d4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("messages", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("messages", "deleted_at")
