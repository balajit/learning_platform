"""Seed the LP-defined role and permission catalog.

Revision ID: lp021
Revises: lp020

Organization-specific role assignments are added in a later migration.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "lp021"
down_revision: str | Sequence[str] | None = "lp020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


PERMISSIONS = (
    ("organization.manage_members", "Manage organization membership lifecycle."),
    ("organization.manage_groups", "Create and manage organization groups and membership."),
    ("organization.manage_roles", "Assign platform-defined roles to members and groups."),
    ("course.create", "Create an organization-owned Course."),
    ("course.view", "View Courses owned by the organization."),
    ("course.update", "Update organization-owned Course metadata."),
    ("course.manage_resources", "Manage Learning Resource associations on Courses."),
    ("learning_resource.create", "Create an organization-owned Learning Resource."),
    ("learning_resource.view", "View organization-owned Learning Resources."),
    ("learning_resource.update", "Update organization-owned Learning Resources."),
    ("learning_resource.attach_to_course", "Attach an organization Resource to an organization Course."),
    ("document.upload", "Upload source documents to Learning Resources."),
    ("document.process", "Initiate initial document processing."),
    ("document.reprocess", "Reprocess an existing document source."),
    ("learning_resource.publish", "Publish a Learning Resource revision."),
)

ADMIN_ROLE = "organization_administrator"
INSTRUCTOR_ROLE = "instructor"

INSTRUCTOR_PERMISSIONS = (
    "course.view",
    "course.create",
    "course.update",
    "course.manage_resources",
    "learning_resource.create",
    "learning_resource.view",
    "learning_resource.update",
    "learning_resource.attach_to_course",
    "document.upload",
    "document.process",
    "document.reprocess",
    "learning_resource.publish",
)


def upgrade() -> None:
    op.create_table(
        "lp_permission",
        sa.Column("key", sa.String(length=128), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("key"),
    )
    op.create_table(
        "lp_role",
        sa.Column("key", sa.String(length=128), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("key"),
    )
    op.create_table(
        "lp_role_permission",
        sa.Column("role_key", sa.String(length=128), nullable=False),
        sa.Column("permission_key", sa.String(length=128), nullable=False),
        sa.ForeignKeyConstraint(
            ["role_key"], ["lp_role.key"],
            name="fk_lp_role_permission_role", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["permission_key"], ["lp_permission.key"],
            name="fk_lp_role_permission_permission", ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("role_key", "permission_key"),
    )

    permission_table = sa.table(
        "lp_permission",
        sa.column("key", sa.String),
        sa.column("description", sa.Text),
    )
    role_table = sa.table(
        "lp_role",
        sa.column("key", sa.String),
        sa.column("name", sa.String),
        sa.column("description", sa.Text),
    )
    mapping_table = sa.table(
        "lp_role_permission",
        sa.column("role_key", sa.String),
        sa.column("permission_key", sa.String),
    )
    op.bulk_insert(
        permission_table,
        [{"key": key, "description": description} for key, description in PERMISSIONS],
    )
    op.bulk_insert(
        role_table,
        [
            {
                "key": ADMIN_ROLE,
                "name": "Organization Administrator",
                "description": "Administers an organization and its Learning Platform content.",
            },
            {
                "key": INSTRUCTOR_ROLE,
                "name": "Instructor",
                "description": "Creates and manages Courses and Learning Resources.",
            },
        ],
    )
    op.bulk_insert(
        mapping_table,
        [{"role_key": ADMIN_ROLE, "permission_key": key} for key, _ in PERMISSIONS]
        + [
            {"role_key": INSTRUCTOR_ROLE, "permission_key": key}
            for key in INSTRUCTOR_PERMISSIONS
        ],
    )


def downgrade() -> None:
    op.drop_table("lp_role_permission")
    op.drop_table("lp_role")
    op.drop_table("lp_permission")
