"""Enforce same-organization Course–Resource associations.

Revision ID: lp028
Revises: lp027
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "lp028"
down_revision: str | Sequence[str] | None = "lp027"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("lp_course_learning_resource") as batch_op:
        batch_op.add_column(sa.Column("organization_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("created_by_principal_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("updated_by_principal_id", sa.Uuid(), nullable=True))
        batch_op.create_foreign_key(
            "fk_lp_course_learning_resource_course_organization",
            "lp_courses", ["course_id", "organization_id"], ["id", "organization_id"],
            ondelete="CASCADE",
        )
        batch_op.create_foreign_key(
            "fk_lp_course_learning_resource_resource_organization",
            "lp_learning_resource", ["learning_resource_id", "organization_id"],
            ["id", "organization_id"], ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_lp_course_learning_resource_created_by",
            "lp_principal", ["created_by_principal_id"], ["id"], ondelete="SET NULL",
        )
        batch_op.create_foreign_key(
            "fk_lp_course_learning_resource_updated_by",
            "lp_principal", ["updated_by_principal_id"], ["id"], ondelete="SET NULL",
        )
    op.create_index(
        "ix_lp_course_learning_resource_organization",
        "lp_course_learning_resource", ["organization_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_lp_course_learning_resource_organization",
        table_name="lp_course_learning_resource",
    )
    with op.batch_alter_table("lp_course_learning_resource") as batch_op:
        batch_op.drop_constraint(
            "fk_lp_course_learning_resource_updated_by", type_="foreignkey"
        )
        batch_op.drop_constraint(
            "fk_lp_course_learning_resource_created_by", type_="foreignkey"
        )
        batch_op.drop_constraint(
            "fk_lp_course_learning_resource_resource_organization", type_="foreignkey"
        )
        batch_op.drop_constraint(
            "fk_lp_course_learning_resource_course_organization", type_="foreignkey"
        )
        batch_op.drop_column("updated_by_principal_id")
        batch_op.drop_column("created_by_principal_id")
        batch_op.drop_column("organization_id")
