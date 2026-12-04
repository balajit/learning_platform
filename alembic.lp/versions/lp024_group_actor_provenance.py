"""Add actor provenance to organization group lifecycle operations.

Revision ID: lp024
Revises: lp023
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "lp024"
down_revision: str | Sequence[str] | None = "lp023"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("lp_group") as batch_op:
        batch_op.add_column(
            sa.Column("created_by_principal_id", sa.Uuid(), nullable=True)
        )
        batch_op.create_foreign_key(
            "fk_lp_group_created_by_principal",
            "lp_principal",
            ["created_by_principal_id"],
            ["id"],
            ondelete="SET NULL",
        )
    with op.batch_alter_table("lp_group_membership") as batch_op:
        batch_op.add_column(
            sa.Column("created_by_principal_id", sa.Uuid(), nullable=True)
        )
        batch_op.add_column(
            sa.Column("updated_by_principal_id", sa.Uuid(), nullable=True)
        )
        batch_op.create_foreign_key(
            "fk_lp_group_membership_created_by_principal",
            "lp_principal",
            ["created_by_principal_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_foreign_key(
            "fk_lp_group_membership_updated_by_principal",
            "lp_principal",
            ["updated_by_principal_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    with op.batch_alter_table("lp_group_membership") as batch_op:
        batch_op.drop_constraint(
            "fk_lp_group_membership_updated_by_principal",
            type_="foreignkey",
        )
        batch_op.drop_constraint(
            "fk_lp_group_membership_created_by_principal",
            type_="foreignkey",
        )
        batch_op.drop_column("updated_by_principal_id")
        batch_op.drop_column("created_by_principal_id")
    with op.batch_alter_table("lp_group") as batch_op:
        batch_op.drop_constraint(
            "fk_lp_group_created_by_principal",
            type_="foreignkey",
        )
        batch_op.drop_column("created_by_principal_id")
