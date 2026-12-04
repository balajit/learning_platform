"""Add revocation state and actor provenance to role assignments.

Revision ID: lp025
Revises: lp024
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "lp025"
down_revision: str | Sequence[str] | None = "lp024"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _upgrade_assignment_table(table_name: str, prefix: str) -> None:
    with op.batch_alter_table(table_name) as batch_op:
        batch_op.add_column(
            sa.Column("status", sa.String(length=16), nullable=False, server_default="active")
        )
        batch_op.add_column(sa.Column("revoked_by_principal_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_check_constraint(
            f"ck_{prefix}_status", "status IN ('active', 'revoked')"
        )
        batch_op.create_foreign_key(
            f"fk_{prefix}_revoked_by_principal",
            "lp_principal",
            ["revoked_by_principal_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index(f"ix_{prefix}_org_status", ["organization_id", "status"])


def _downgrade_assignment_table(table_name: str, prefix: str) -> None:
    with op.batch_alter_table(table_name) as batch_op:
        batch_op.drop_index(f"ix_{prefix}_org_status")
        batch_op.drop_constraint(f"fk_{prefix}_revoked_by_principal", type_="foreignkey")
        batch_op.drop_constraint(f"ck_{prefix}_status", type_="check")
        batch_op.drop_column("revoked_at")
        batch_op.drop_column("revoked_by_principal_id")
        batch_op.drop_column("status")


def upgrade() -> None:
    _upgrade_assignment_table("lp_group_role_assignment", "lp_group_role_assignment")
    _upgrade_assignment_table("lp_member_role_assignment", "lp_member_role_assignment")


def downgrade() -> None:
    _downgrade_assignment_table("lp_member_role_assignment", "lp_member_role_assignment")
    _downgrade_assignment_table("lp_group_role_assignment", "lp_group_role_assignment")
