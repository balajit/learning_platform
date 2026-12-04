"""Add organization-scoped group and direct member role assignments.

Revision ID: lp023
Revises: lp022
"""
from __future__ import annotations

from collections.abc import Sequence
from uuid import uuid4

import sqlalchemy as sa
from alembic import op

revision: str = "lp023"
down_revision: str | Sequence[str] | None = "lp022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "lp_group_role_assignment",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("group_id", sa.Uuid(), nullable=False),
        sa.Column("role_key", sa.String(length=128), nullable=False),
        sa.Column("assigned_by_principal_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["group_id", "organization_id"],
            ["lp_group.id", "lp_group.organization_id"],
            name="fk_lp_group_role_assignment_group_org", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["role_key"], ["lp_role.key"],
            name="fk_lp_group_role_assignment_role", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["assigned_by_principal_id"], ["lp_principal.id"],
            name="fk_lp_group_role_assignment_assigned_by", ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("group_id", "role_key", name="uq_lp_group_role_assignment_group_role"),
    )
    op.create_index(
        "ix_lp_group_role_assignment_org_role",
        "lp_group_role_assignment",
        ["organization_id", "role_key"],
    )

    op.create_table(
        "lp_member_role_assignment",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("membership_id", sa.Uuid(), nullable=False),
        sa.Column("role_key", sa.String(length=128), nullable=False),
        sa.Column("assigned_by_principal_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["membership_id", "organization_id"],
            ["lp_organization_membership.id", "lp_organization_membership.organization_id"],
            name="fk_lp_member_role_assignment_member_org", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["role_key"], ["lp_role.key"],
            name="fk_lp_member_role_assignment_role", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["assigned_by_principal_id"], ["lp_principal.id"],
            name="fk_lp_member_role_assignment_assigned_by", ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("membership_id", "role_key", name="uq_lp_member_role_assignment_member_role"),
    )
    op.create_index(
        "ix_lp_member_role_assignment_org_role",
        "lp_member_role_assignment",
        ["organization_id", "role_key"],
    )

    connection = op.get_bind()
    groups = connection.execute(
        sa.text("SELECT id, organization_id, system_key FROM lp_group WHERE system_key IS NOT NULL")
    ).all()
    role_by_group = {"admins": "organization_administrator", "instructors": "instructor"}
    table = sa.table(
        "lp_group_role_assignment",
        sa.column("id", sa.Uuid()),
        sa.column("organization_id", sa.Uuid()),
        sa.column("group_id", sa.Uuid()),
        sa.column("role_key", sa.String),
    )
    connection.execute(
        table.insert(),
        [
            {
                "id": uuid4(),
                "organization_id": organization_id,
                "group_id": group_id,
                "role_key": role_by_group[system_key],
            }
            for group_id, organization_id, system_key in groups
        ],
    )


def downgrade() -> None:
    op.drop_index("ix_lp_member_role_assignment_org_role", table_name="lp_member_role_assignment")
    op.drop_table("lp_member_role_assignment")
    op.drop_index("ix_lp_group_role_assignment_org_role", table_name="lp_group_role_assignment")
    op.drop_table("lp_group_role_assignment")
