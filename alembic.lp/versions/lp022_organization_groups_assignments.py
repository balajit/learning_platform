"""Add organization groups, group memberships, and direct/group role assignments.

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
        sa.Column("key", sa.String(80), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("status", sa.String(16), server_default=sa.text("'active'"), nullable=False),
        sa.Column("is_system", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("created_by_principal_id", sa.Uuid(), nullable=True),
        sa.Column("updated_by_principal_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("status IN ('active','suspended','disabled')", name="ck_lp_group_status"),
        sa.CheckConstraint("length(trim(key)) > 0", name="ck_lp_group_key_nonempty"),
        sa.CheckConstraint("length(trim(name)) > 0", name="ck_lp_group_name_nonempty"),
        sa.ForeignKeyConstraint(["organization_id"], ["lp_organization.id"], name="fk_lp_group_organization", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_principal_id"], ["lp_principal.id"], name="fk_lp_group_created_by", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_principal_id"], ["lp_principal.id"], name="fk_lp_group_updated_by", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "key", name="uq_lp_group_org_key"),
        sa.UniqueConstraint("id", "organization_id", name="uq_lp_group_id_org"),
    )
    op.create_index("ix_lp_group_org_status", "lp_group", ["organization_id", "status"])

    op.create_table(
        "lp_group_membership",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("group_id", sa.Uuid(), nullable=False),
        sa.Column("membership_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_principal_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["group_id", "organization_id"], ["lp_group.id", "lp_group.organization_id"], name="fk_lp_group_membership_group_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["membership_id", "organization_id"], ["lp_organization_membership.id", "lp_organization_membership.organization_id"], name="fk_lp_group_membership_member_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_principal_id"], ["lp_principal.id"], name="fk_lp_group_membership_created_by", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("group_id", "membership_id", name="uq_lp_group_membership"),
    )
    op.create_index("ix_lp_group_membership_membership", "lp_group_membership", ["membership_id"])

    op.create_table(
        "lp_group_role_assignment",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("group_id", sa.Uuid(), nullable=False),
        sa.Column("role_key", sa.String(128), nullable=False),
        sa.Column("created_by_principal_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["group_id", "organization_id"], ["lp_group.id", "lp_group.organization_id"], name="fk_lp_group_role_group_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["role_key"], ["lp_role.key"], name="fk_lp_group_role_role", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by_principal_id"], ["lp_principal.id"], name="fk_lp_group_role_created_by", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("group_id", "role_key", name="uq_lp_group_role_assignment"),
    )
    op.create_index("ix_lp_group_role_org", "lp_group_role_assignment", ["organization_id"])

    op.create_table(
        "lp_member_role_assignment",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("membership_id", sa.Uuid(), nullable=False),
        sa.Column("role_key", sa.String(128), nullable=False),
        sa.Column("created_by_principal_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["membership_id", "organization_id"], ["lp_organization_membership.id", "lp_organization_membership.organization_id"], name="fk_lp_member_role_membership_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["role_key"], ["lp_role.key"], name="fk_lp_member_role_role", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by_principal_id"], ["lp_principal.id"], name="fk_lp_member_role_created_by", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("membership_id", "role_key", name="uq_lp_member_role_assignment"),
    )
    op.create_index("ix_lp_member_role_org", "lp_member_role_assignment", ["organization_id"])


def downgrade() -> None:
    op.drop_index("ix_lp_member_role_org", table_name="lp_member_role_assignment")
    op.drop_table("lp_member_role_assignment")
    op.drop_index("ix_lp_group_role_org", table_name="lp_group_role_assignment")
    op.drop_table("lp_group_role_assignment")
    op.drop_index("ix_lp_group_membership_membership", table_name="lp_group_membership")
    op.drop_table("lp_group_membership")
    op.drop_index("ix_lp_group_org_status", table_name="lp_group")
    op.drop_table("lp_group")
