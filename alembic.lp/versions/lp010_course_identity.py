"""Add explicit LP course ownership and external identity metadata.

Revision ID: lp010
Revises: lp009
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "lp010"
down_revision: str | Sequence[str] | None = "lp009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("lp_courses", schema=None) as batch_op:
        batch_op.add_column(sa.Column("owner_sub", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("external_system", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("external_course_id", sa.String(length=128), nullable=True))
        batch_op.create_index("ix_lp_courses_owner_sub", ["owner_sub"], unique=False)
        batch_op.create_unique_constraint(
            "uq_lp_courses_external_ref",
            ["external_system", "external_course_id"],
        )


def downgrade() -> None:
    with op.batch_alter_table("lp_courses", schema=None) as batch_op:
        batch_op.drop_constraint("uq_lp_courses_external_ref", type_="unique")
        batch_op.drop_index("ix_lp_courses_owner_sub")
        batch_op.drop_column("external_course_id")
        batch_op.drop_column("external_system")
        batch_op.drop_column("owner_sub")
