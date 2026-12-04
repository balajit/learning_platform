"""Create LP organizations and organization memberships.

Revision ID: lp020
Revises: lp019

No organization or membership is inferred from legacy owner fields.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "lp020"
down_revision: str | Sequence[str] | None = "lp019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "lp_organization",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.String(length=128), nullable=False),
        sa.Column("name", sa.String(length=256), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_by_principal_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "status IN ('active', 'suspended', 'disabled')",
            name="ck_lp_organization_status",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_principal_id"], ["lp_principal.id"],
            name="fk_lp_organization_created_by_principal", ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug", name="uq_lp_organization_slug"),
    )
    op.create_index("ix_lp_organization_status", "lp_organization", ["status"])

    op.create_table(
        "lp_organization_membership",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("principal_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_by_principal_id", sa.Uuid(), nullable=True),
        sa.Column("updated_by_principal_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "status IN ('active', 'suspended', 'removed')",
            name="ck_lp_organization_membership_status",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["lp_organization.id"],
            name="fk_lp_organization_membership_organization", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["principal_id"], ["lp_principal.id"],
            name="fk_lp_organization_membership_principal", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_principal_id"], ["lp_principal.id"],
            name="fk_lp_organization_membership_created_by", ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_principal_id"], ["lp_principal.id"],
            name="fk_lp_organization_membership_updated_by", ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id", "principal_id",
            name="uq_lp_organization_membership_org_principal",
        ),
        sa.UniqueConstraint(
            "id", "organization_id",
            name="uq_lp_organization_membership_id_org",
        ),
    )
    op.create_index(
        "ix_lp_organization_membership_principal_status",
        "lp_organization_membership",
        ["principal_id", "status"],
    )
    op.create_index(
        "ix_lp_organization_membership_org_status",
        "lp_organization_membership",
        ["organization_id", "status"],
    )


def downgrade() -> None:
    op.drop_index("ix_lp_organization_membership_org_status", table_name="lp_organization_membership")
    op.drop_index("ix_lp_organization_membership_principal_status", table_name="lp_organization_membership")
    op.drop_table("lp_organization_membership")
    op.drop_index("ix_lp_organization_status", table_name="lp_organization")
    op.drop_table("lp_organization")
