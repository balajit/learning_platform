"""Add organization-local groups and memberships.

Revision ID: lp022
Revises: lp021
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "lp022"
down_revision: str | Sequence[str] | None = "lp021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "lp_group",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.String(length=128), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("system_key", sa.String(length=32), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["lp_organization.id"],
            name="fk_lp_group_organization", ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "system_key IS NULL OR system_key IN ('admins', 'instructors')",
            name="ck_lp_group_system_key",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "slug", name="uq_lp_group_org_slug"),
        sa.UniqueConstraint("id", "organization_id", name="uq_lp_group_id_org"),
        sa.UniqueConstraint("organization_id", "system_key", name="uq_lp_group_org_system_key"),
    )
    op.create_index("ix_lp_group_org", "lp_group", ["organization_id"])

    op.create_table(
        "lp_group_membership",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("group_id", sa.Uuid(), nullable=False),
        sa.Column("membership_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "status IN ('active', 'removed')",
            name="ck_lp_group_membership_status",
        ),
        sa.ForeignKeyConstraint(
            ["group_id", "organization_id"],
            ["lp_group.id", "lp_group.organization_id"],
            name="fk_lp_group_membership_group_org", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["membership_id", "organization_id"],
            ["lp_organization_membership.id", "lp_organization_membership.organization_id"],
            name="fk_lp_group_membership_member_org", ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("group_id", "membership_id", name="uq_lp_group_membership_group_member"),
    )
    op.create_index(
        "ix_lp_group_membership_org_member",
        "lp_group_membership",
        ["organization_id", "membership_id"],
    )
    op.create_index(
        "ix_lp_group_membership_group_status",
        "lp_group_membership",
        ["group_id", "status"],
    )

    # Existing organizations receive the two platform-defined groups.
    groups = sa.table(
        "lp_group",
        sa.column("id", sa.Uuid()),
        sa.column("organization_id", sa.Uuid()),
        sa.column("slug", sa.String),
        sa.column("name", sa.String),
        sa.column("system_key", sa.String),
    )
    connection = op.get_bind()
    for organization_id, in connection.execute(
        sa.text("SELECT id FROM lp_organization")
    ):
        connection.execute(
            groups.insert(),
            [
                {
                    "id": __import__("uuid").uuid4(),
                    "organization_id": organization_id,
                    "slug": "admins",
                    "name": "Admins",
                    "system_key": "admins",
                },
                {
                    "id": __import__("uuid").uuid4(),
                    "organization_id": organization_id,
                    "slug": "instructors",
                    "name": "Instructors",
                    "system_key": "instructors",
                },
            ],
        )


def downgrade() -> None:
    op.drop_index("ix_lp_group_membership_group_status", table_name="lp_group_membership")
    op.drop_index("ix_lp_group_membership_org_member", table_name="lp_group_membership")
    op.drop_table("lp_group_membership")
    op.drop_index("ix_lp_group_org", table_name="lp_group")
    op.drop_table("lp_group")
