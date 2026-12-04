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
    op.add_column(
        "lp_group",
        sa.Column("created_by_principal_id", sa.Uuid(), nullable=True),
    )
    op.create_foreign_key(
        "fk_lp_group_created_by_principal",
        "lp_group",
        "lp_principal",
        ["created_by_principal_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.add_column(
        "lp_group_membership",
        sa.Column("created_by_principal_id", sa.Uuid(), nullable=True),
    )
    op.add_column(
        "lp_group_membership",
        sa.Column("updated_by_principal_id", sa.Uuid(), nullable=True),
    )
    op.create_foreign_key(
        "fk_lp_group_membership_created_by_principal",
        "lp_group_membership",
        "lp_principal",
        ["created_by_principal_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_lp_group_membership_updated_by_principal",
        "lp_group_membership",
        "lp_principal",
        ["updated_by_principal_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_lp_group_membership_updated_by_principal",
        "lp_group_membership",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_lp_group_membership_created_by_principal",
        "lp_group_membership",
        type_="foreignkey",
    )
    op.drop_column("lp_group_membership", "updated_by_principal_id")
    op.drop_column("lp_group_membership", "created_by_principal_id")
    op.drop_constraint(
        "fk_lp_group_created_by_principal",
        "lp_group",
        type_="foreignkey",
    )
    op.drop_column("lp_group", "created_by_principal_id")
