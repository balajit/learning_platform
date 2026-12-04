"""Add nullable organization ownership to Courses and Learning Resources.

Revision ID: lp027
Revises: lp026
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "lp027"
down_revision: str | Sequence[str] | None = "lp026"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("lp_courses") as batch_op:
        batch_op.add_column(sa.Column("organization_id", sa.Uuid(), nullable=True))
        batch_op.create_foreign_key("fk_lp_courses_organization", "lp_organization", ["organization_id"], ["id"], ondelete="RESTRICT")
        batch_op.create_unique_constraint("uq_lp_courses_id_organization", ["id", "organization_id"])
    with op.batch_alter_table("lp_learning_resource") as batch_op:
        batch_op.add_column(sa.Column("organization_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("created_by_principal_id", sa.Uuid(), nullable=True))
        batch_op.create_foreign_key("fk_lp_learning_resource_organization", "lp_organization", ["organization_id"], ["id"], ondelete="RESTRICT")
        batch_op.create_foreign_key("fk_lp_learning_resource_created_by_principal", "lp_principal", ["created_by_principal_id"], ["id"], ondelete="SET NULL")
        batch_op.create_unique_constraint("uq_lp_learning_resource_id_organization", ["id", "organization_id"])
    op.create_index("ix_lp_courses_organization", "lp_courses", ["organization_id"])
    op.create_index("ix_lp_learning_resource_organization", "lp_learning_resource", ["organization_id"])


def downgrade() -> None:
    op.drop_index("ix_lp_learning_resource_organization", table_name="lp_learning_resource")
    op.drop_index("ix_lp_courses_organization", table_name="lp_courses")
    with op.batch_alter_table("lp_learning_resource") as batch_op:
        batch_op.drop_constraint("uq_lp_learning_resource_id_organization", type_="unique")
        batch_op.drop_constraint("fk_lp_learning_resource_created_by_principal", type_="foreignkey")
        batch_op.drop_constraint("fk_lp_learning_resource_organization", type_="foreignkey")
        batch_op.drop_column("created_by_principal_id")
        batch_op.drop_column("organization_id")
    with op.batch_alter_table("lp_courses") as batch_op:
        batch_op.drop_constraint("uq_lp_courses_id_organization", type_="unique")
        batch_op.drop_constraint("fk_lp_courses_organization", type_="foreignkey")
        batch_op.drop_column("organization_id")
