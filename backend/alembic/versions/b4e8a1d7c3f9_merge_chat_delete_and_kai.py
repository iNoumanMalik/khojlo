"""merge chat delete-message and Kai migrations

Revision ID: b4e8a1d7c3f9
Revises: a7d2c4e9f1b6, a1d6f3c8e5b2
Create Date: 2026-12-06
"""
from typing import Sequence, Union

revision: str = "b4e8a1d7c3f9"
down_revision: Union[str, Sequence[str], None] = ("a7d2c4e9f1b6", "a1d6f3c8e5b2")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
