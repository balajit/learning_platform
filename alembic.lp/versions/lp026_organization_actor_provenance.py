"""Persist the actor responsible for organization status changes.

Revision ID: lp026
Revises: lp025
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "lp026"
down_revision: str | Sequence[str] | None = "lp025"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("lp_organization") as batch_op:
        batch_op.add_column(
            sa.Column("updated_by_principal_id", sa.Uuid(), nullable=True)
        )
        batch_op.create_foreign_key(
            "fk_lp_organization_updated_by_principal",
            "lp_principal",
            ["updated_by_principal_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    with op.batch_alter_table("lp_organization") as batch_op:
        batch_op.drop_constraint(
            "fk_lp_organization_updated_by_principal",
            type_="foreignkey",
        )
        batch_op.drop_column("updated_by_principal_id")
