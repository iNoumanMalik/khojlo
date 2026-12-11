"""module 8 R2: closing loopholes in stages 1 and 2

Revision ID: b4e7a1d9c3f2
Revises: a2d5f8c1e6b4
Create Date: 2026-12-11
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b4e7a1d9c3f2"
down_revision: Union[str, Sequence[str], None] = "a2d5f8c1e6b4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _inbox_key(email: str) -> str:
    # A copy of app.core.inbox as it was, so a later change doesn't alter this migration.
    local, _, domain = email.strip().lower().rpartition("@")
    local = local.split("+", 1)[0] or local
    if domain in ("gmail.com", "googlemail.com"):
        local, domain = local.replace(".", ""), "gmail.com"
    return f"{local}@{domain}"


def upgrade() -> None:
    op.add_column("tombstones", sa.Column("reports", sa.Integer(), nullable=False,
                                          server_default=sa.text("0")))
    op.add_column("tombstones", sa.Column("report_reason", sa.String(16), nullable=False,
                                          server_default=sa.text("''")))
    op.add_column("tombstones", sa.Column("owner_id", sa.Integer(), nullable=True))
    op.create_foreign_key("fk_tombstones_owner", "tombstones", "users", ["owner_id"], ["id"],
                          ondelete="SET NULL")
    op.create_index("ix_tombstones_owner_id", "tombstones", ["owner_id"])
    # A listing that's suspended now still knows its owner.
    op.execute("UPDATE tombstones SET owner_id = b.owner_id FROM businesses b "
               "WHERE b.id = tombstones.business_id")

    op.add_column("businesses", sa.Column("visits_latitude", sa.Float(), nullable=True))
    op.add_column("businesses", sa.Column("visits_longitude", sa.Float(), nullable=True))

    op.add_column("users", sa.Column("inbox", sa.String(255), nullable=True))
    op.create_index("ix_users_inbox", "users", ["inbox"])
    db = op.get_bind()
    users = sa.table("users", sa.column("id", sa.Integer), sa.column("email", sa.String),
                     sa.column("inbox", sa.String))
    rows = [{"user_id": id_, "key": _inbox_key(email)}
            for id_, email in db.execute(sa.select(users.c.id, users.c.email))]
    if rows:
        db.execute(sa.update(users).where(users.c.id == sa.bindparam("user_id"))
                   .values(inbox=sa.bindparam("key")), rows)


def downgrade() -> None:
    op.drop_index("ix_users_inbox", table_name="users")
    op.drop_column("users", "inbox")
    op.drop_column("businesses", "visits_longitude")
    op.drop_column("businesses", "visits_latitude")
    op.drop_index("ix_tombstones_owner_id", table_name="tombstones")
    op.drop_constraint("fk_tombstones_owner", "tombstones", type_="foreignkey")
    op.drop_column("tombstones", "owner_id")
    op.drop_column("tombstones", "report_reason")
    op.drop_column("tombstones", "reports")
