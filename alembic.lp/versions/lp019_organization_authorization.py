"""Add organization-scoped principals, membership, groups, roles and resource scope.

Revision ID: lp019
Revises: lp018

Development-phase schema foundation. Existing Course and Learning Resource rows
remain organization_id=NULL; no ownership inference or data backfill is performed.
"""
from __future__ import annotations

from collections.abc import Sequence
from uuid import uuid4

import sqlalchemy as sa
from alembic import op

revision: str = "lp019"
down_revision: str | Sequence[str] | None = "lp018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


PERMISSIONS = (
    ("organization.manage_members", "Manage organization membership"),
    ("organization.manage_groups", "Manage organization groups"),
    ("organization.manage_roles", "Assign platform-defined roles"),
    ("course.create", "Create Courses in an organization"),
    ("course.view", "View Courses in an organization"),
    ("course.update", "Update Courses in an organization"),
    ("course.manage_resources", "Manage Course resource associations"),
    ("learning_resource.create", "Create Learning Resources"),
    ("learning_resource.view", "View Learning Resources"),
    ("learning_resource.update", "Update Learning Resources"),
    ("learning_resource.attach_to_course", "Attach a Learning Resource to a Course"),
    ("document.upload", "Upload a source document"),
    ("document.process", "Start initial document processing"),
    ("document.reprocess", "Reprocess an existing source document"),
    ("learning_resource.publish", "Publish a Learning Resource revision"),
)


def upgrade() -> None:
    op.create_table(
        "lp_principal",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        "lp_external_identity",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("principal_id", sa.Uuid(), sa.ForeignKey("lp_principal.id", ondelete="CASCADE"), nullable=False),
        sa.Column("issuer", sa.String(512), nullable=False),
        sa.Column("subject", sa.String(255), nullable=False),
        sa.Column("email", sa.String(320), nullable=True),
        sa.Column("display_name", sa.String(512), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("issuer", "subject", name="uq_lp_external_identity_issuer_subject"),
    )
    op.create_index("ix_lp_external_identity_principal", "lp_external_identity", ["principal_id"])

    op.create_table(
        "lp_organization",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("slug", sa.String(100), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("status", sa.String(16), server_default="active", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("slug", name="uq_lp_organization_slug"),
        sa.UniqueConstraint("id", "slug", name="uq_lp_organization_id_slug"),
        sa.CheckConstraint("status IN ('active','inactive')", name="ck_lp_organization_status"),
    )
    op.create_table(
        "lp_organization_membership",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("organization_id", sa.Uuid(), sa.ForeignKey("lp_organization.id", ondelete="CASCADE"), nullable=False),
        sa.Column("principal_id", sa.Uuid(), sa.ForeignKey("lp_principal.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(16), server_default="active", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("organization_id", "principal_id", name="uq_lp_org_membership_org_principal"),
        sa.UniqueConstraint("id", "organization_id", name="uq_lp_org_membership_id_org"),
        sa.CheckConstraint("status IN ('active','inactive')", name="ck_lp_org_membership_status"),
    )
    op.create_index("ix_lp_org_membership_principal_status", "lp_organization_membership", ["principal_id", "status"])

    op.create_table(
        "lp_organization_group",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("organization_id", sa.Uuid(), sa.ForeignKey("lp_organization.id", ondelete="CASCADE"), nullable=False),
        sa.Column("slug", sa.String(100), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("is_system", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("organization_id", "slug", name="uq_lp_org_group_org_slug"),
        sa.UniqueConstraint("id", "organization_id", name="uq_lp_org_group_id_org"),
    )
    op.create_table(
        "lp_organization_group_membership",
        sa.Column("group_id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("membership_id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["group_id", "organization_id"],
            ["lp_organization_group.id", "lp_organization_group.organization_id"],
            name="fk_lp_org_group_membership_group_org", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["membership_id", "organization_id"],
            ["lp_organization_membership.id", "lp_organization_membership.organization_id"],
            name="fk_lp_org_group_membership_member_org", ondelete="CASCADE",
        ),
    )
    op.create_index("ix_lp_org_group_membership_member", "lp_organization_group_membership", ["membership_id"])

    op.create_table(
        "lp_authorization_role",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("key", sa.String(100), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.String(1000), nullable=True),
        sa.Column("is_system", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.UniqueConstraint("key", name="uq_lp_authorization_role_key"),
    )
    op.create_table(
        "lp_authorization_permission",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("key", sa.String(120), nullable=False),
        sa.Column("description", sa.String(1000), nullable=True),
        sa.UniqueConstraint("key", name="uq_lp_authorization_permission_key"),
    )
    op.create_table(
        "lp_role_permission",
        sa.Column("role_id", sa.Uuid(), sa.ForeignKey("lp_authorization_role.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("permission_id", sa.Uuid(), sa.ForeignKey("lp_authorization_permission.id", ondelete="CASCADE"), primary_key=True),
    )
    op.create_table(
        "lp_group_role_assignment",
        sa.Column("group_id", sa.Uuid(), sa.ForeignKey("lp_organization_group.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("role_id", sa.Uuid(), sa.ForeignKey("lp_authorization_role.id", ondelete="RESTRICT"), primary_key=True),
    )
    op.create_index("ix_lp_group_role_assignment_role", "lp_group_role_assignment", ["role_id"])
    op.create_table(
        "lp_member_role_assignment",
        sa.Column("membership_id", sa.Uuid(), sa.ForeignKey("lp_organization_membership.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("role_id", sa.Uuid(), sa.ForeignKey("lp_authorization_role.id", ondelete="RESTRICT"), primary_key=True),
    )
    op.create_index("ix_lp_member_role_assignment_role", "lp_member_role_assignment", ["role_id"])

    role_ids = {
        "organization_admin": uuid4(),
        "instructor": uuid4(),
    }
    permission_ids = {key: uuid4() for key, _description in PERMISSIONS}
    op.bulk_insert(
        sa.table(
            "lp_authorization_role",
            sa.column("id", sa.Uuid()), sa.column("key", sa.String()),
            sa.column("name", sa.String()), sa.column("description", sa.String()),
            sa.column("is_system", sa.Boolean()),
        ),
        [
            {"id": role_ids["organization_admin"], "key": "organization_admin",
             "name": "Organization Administrator", "description": "Full organization administration", "is_system": True},
            {"id": role_ids["instructor"], "key": "instructor",
             "name": "Instructor", "description": "Instructional content and Course operations", "is_system": True},
        ],
    )
    op.bulk_insert(
        sa.table(
            "lp_authorization_permission",
            sa.column("id", sa.Uuid()), sa.column("key", sa.String()),
            sa.column("description", sa.String()),
        ),
        [
            {"id": permission_ids[key], "key": key, "description": description}
            for key, description in PERMISSIONS
        ],
    )
    op.bulk_insert(
        sa.table(
            "lp_role_permission",
            sa.column("role_id", sa.Uuid()), sa.column("permission_id", sa.Uuid()),
        ),
        [
            {"role_id": role_ids["organization_admin"], "permission_id": permission_ids[key]}
            for key, _description in PERMISSIONS
        ] + [
            {"role_id": role_ids["instructor"], "permission_id": permission_ids[key]}
            for key in (
                "course.view", "course.manage_resources",
                "learning_resource.create", "learning_resource.view",
                "learning_resource.update", "learning_resource.attach_to_course",
                "document.upload", "document.process", "document.reprocess",
            )
        ],
    )

    with op.batch_alter_table("lp_courses") as batch:
        batch.add_column(sa.Column("organization_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("created_by_principal_id", sa.Uuid(), nullable=True))
        batch.create_unique_constraint("uq_lp_courses_id_organization", ["id", "organization_id"])
        batch.create_foreign_key("fk_lp_courses_organization", "lp_organization", ["organization_id"], ["id"], ondelete="RESTRICT")
        batch.create_foreign_key("fk_lp_courses_creator_principal", "lp_principal", ["created_by_principal_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_lp_courses_organization", "lp_courses", ["organization_id"])

    with op.batch_alter_table("lp_learning_resource") as batch:
        batch.add_column(sa.Column("organization_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("created_by_principal_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("updated_by_principal_id", sa.Uuid(), nullable=True))
        batch.create_unique_constraint("uq_lp_learning_resource_id_organization", ["id", "organization_id"])
        batch.create_foreign_key("fk_lp_learning_resource_organization", "lp_organization", ["organization_id"], ["id"], ondelete="RESTRICT")
        batch.create_foreign_key("fk_lp_learning_resource_creator_principal", "lp_principal", ["created_by_principal_id"], ["id"], ondelete="SET NULL")
        batch.create_foreign_key("fk_lp_learning_resource_updater_principal", "lp_principal", ["updated_by_principal_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_lp_learning_resource_organization_updated", "lp_learning_resource", ["organization_id", "updated_at"])

    with op.batch_alter_table("lp_resource_revision") as batch:
        batch.add_column(sa.Column("created_by_principal_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key("fk_lp_resource_revision_creator_principal", "lp_principal", ["created_by_principal_id"], ["id"], ondelete="SET NULL")

    with op.batch_alter_table("lp_course_learning_resource") as batch:
        batch.add_column(sa.Column("organization_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("created_by_principal_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("updated_by_principal_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key(
            "fk_lp_course_resource_course_org", "lp_courses",
            ["course_id", "organization_id"], ["id", "organization_id"], ondelete="CASCADE",
        )
        batch.create_foreign_key(
            "fk_lp_course_resource_resource_org", "lp_learning_resource",
            ["learning_resource_id", "organization_id"], ["id", "organization_id"], ondelete="RESTRICT",
        )
        batch.create_foreign_key("fk_lp_course_resource_creator_principal", "lp_principal", ["created_by_principal_id"], ["id"], ondelete="SET NULL")
        batch.create_foreign_key("fk_lp_course_resource_updater_principal", "lp_principal", ["updated_by_principal_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_lp_course_learning_resource_organization", "lp_course_learning_resource", ["organization_id"])

def downgrade() -> None:
    op.drop_index("ix_lp_course_learning_resource_organization", table_name="lp_course_learning_resource")
    with op.batch_alter_table("lp_course_learning_resource") as batch:
        batch.drop_constraint("fk_lp_course_resource_updater_principal", type_="foreignkey")
        batch.drop_constraint("fk_lp_course_resource_creator_principal", type_="foreignkey")
        batch.drop_constraint("fk_lp_course_resource_resource_org", type_="foreignkey")
        batch.drop_constraint("fk_lp_course_resource_course_org", type_="foreignkey")
        batch.drop_column("updated_by_principal_id")
        batch.drop_column("updated_by_principal_id")
        batch.drop_column("created_by_principal_id")
        batch.drop_column("organization_id")
    with op.batch_alter_table("lp_resource_revision") as batch:
        batch.drop_constraint("fk_lp_resource_revision_creator_principal", type_="foreignkey")
        batch.drop_column("created_by_principal_id")
    op.drop_index("ix_lp_learning_resource_organization_updated", table_name="lp_learning_resource")
    with op.batch_alter_table("lp_learning_resource") as batch:
        batch.drop_constraint("fk_lp_learning_resource_updater_principal", type_="foreignkey")
        batch.drop_constraint("fk_lp_learning_resource_creator_principal", type_="foreignkey")
        batch.drop_constraint("fk_lp_learning_resource_organization", type_="foreignkey")
        batch.drop_constraint("uq_lp_learning_resource_id_organization", type_="unique")
        batch.drop_column("updated_by_principal_id")
        batch.drop_column("created_by_principal_id")
        batch.drop_column("organization_id")
    op.drop_index("ix_lp_courses_organization", table_name="lp_courses")
    with op.batch_alter_table("lp_courses") as batch:
        batch.drop_constraint("fk_lp_courses_creator_principal", type_="foreignkey")
        batch.drop_constraint("fk_lp_courses_organization", type_="foreignkey")
        batch.drop_constraint("uq_lp_courses_id_organization", type_="unique")
        batch.drop_column("created_by_principal_id")
        batch.drop_column("organization_id")

    op.drop_index("ix_lp_member_role_assignment_role", table_name="lp_member_role_assignment")
    op.drop_table("lp_member_role_assignment")
    op.drop_index("ix_lp_group_role_assignment_role", table_name="lp_group_role_assignment")
    op.drop_table("lp_group_role_assignment")
    op.drop_table("lp_role_permission")
    op.drop_table("lp_authorization_permission")
    op.drop_table("lp_authorization_role")
    op.drop_index("ix_lp_org_group_membership_member", table_name="lp_organization_group_membership")
    op.drop_table("lp_organization_group_membership")
    op.drop_table("lp_organization_group")
    op.drop_index("ix_lp_org_membership_principal_status", table_name="lp_organization_membership")
    op.drop_table("lp_organization_membership")
    op.drop_table("lp_organization")
    op.drop_index("ix_lp_external_identity_principal", table_name="lp_external_identity")
    op.drop_table("lp_external_identity")
    op.drop_table("lp_principal")
