"""Add canonical LP principal provenance to ResourceRevision.

Revision ID: lp030
Revises: lp029
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "lp030"
down_revision: str | Sequence[str] | None = "lp029"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("lp_resource_revision") as batch_op:
        batch_op.add_column(
            sa.Column("created_by_principal_id", sa.Uuid(), nullable=True)
        )
        batch_op.create_foreign_key(
            "fk_lp_resource_revision_created_by_principal",
            "lp_principal",
            ["created_by_principal_id"],
            ["id"],
            ondelete="RESTRICT",
        )


def downgrade() -> None:
    with op.batch_alter_table("lp_resource_revision") as batch_op:
        batch_op.drop_constraint(
            "fk_lp_resource_revision_created_by_principal",
            type_="foreignkey",
        )
        batch_op.drop_column("created_by_principal_id")
