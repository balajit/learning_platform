"""Remove individual-user ownership from Courses.

Revision ID: lp029
Revises: lp028

The old nullable integer column represented the user who created a Course.
Course ownership is now exclusively organization-scoped. Downgrade restores
the legacy column shape but cannot recover values discarded by upgrade.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "lp029"
down_revision: str | Sequence[str] | None = "lp028"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_column("lp_courses", "owner_id")


def downgrade() -> None:
    op.add_column(
        "lp_courses",
        sa.Column("owner_id", sa.Integer(), nullable=True),
    )
