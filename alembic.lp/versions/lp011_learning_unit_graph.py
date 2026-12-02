"""Normalize LearningUnit graph and revision-scoped source references.

Revision ID: lp011
Revises: lp010
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "lp011"
down_revision: str | Sequence[str] | None = "lp010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "lp_learning_unit_children",
        sa.Column("parent_unit_id", sa.Uuid(), nullable=False),
        sa.Column("child_unit_id", sa.Uuid(), nullable=False),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.ForeignKeyConstraint(["parent_unit_id"], ["lp_learning_units.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["child_unit_id"], ["lp_learning_units.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("parent_unit_id", "child_unit_id"),
        sa.UniqueConstraint("parent_unit_id", "display_order", name="uq_lp_unit_child_order"),
    )
    op.create_table(
        "lp_learning_unit_nodes",
        sa.Column("unit_id", sa.Uuid(), nullable=False),
        sa.Column("revision_id", sa.Uuid(), nullable=False),
        sa.Column("node_id", sa.Uuid(), nullable=False),
        sa.Column("reference_role", sa.String(length=32), nullable=False, server_default="primary"),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.ForeignKeyConstraint(["unit_id"], ["lp_learning_units.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["revision_id"], ["lp_document_revisions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["revision_id", "node_id"],
            ["lp_document_nodes.revision_id", "lp_document_nodes.node_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("unit_id", "revision_id", "node_id", "reference_role"),
    )
    op.create_table(
        "lp_learning_unit_prerequisites",
        sa.Column("unit_id", sa.Uuid(), nullable=False),
        sa.Column("prerequisite_unit_id", sa.Uuid(), nullable=False),
        sa.Column("relationship_type", sa.String(length=32), nullable=False, server_default="required"),
        sa.Column("weight", sa.Float(), nullable=False, server_default="1.0"),
        sa.ForeignKeyConstraint(["unit_id"], ["lp_learning_units.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["prerequisite_unit_id"], ["lp_learning_units.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("unit_id", "prerequisite_unit_id"),
    )
    op.add_column("lp_learning_units", sa.Column("revision_id", sa.Uuid(), nullable=True))
    op.create_index("ix_lp_learning_units_revision_id", "lp_learning_units", ["revision_id"])
    if op.get_bind().dialect.name != "sqlite":
        op.create_foreign_key(
            "fk_lp_learning_units_revision",
            "lp_learning_units",
            "lp_document_revisions",
            ["revision_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    if op.get_bind().dialect.name != "sqlite":
        op.drop_constraint("fk_lp_learning_units_revision", "lp_learning_units", type_="foreignkey")
    op.drop_index("ix_lp_learning_units_revision_id", table_name="lp_learning_units")
    op.drop_column("lp_learning_units", "revision_id")
    op.drop_table("lp_learning_unit_prerequisites")
    op.drop_table("lp_learning_unit_nodes")
    op.drop_table("lp_learning_unit_children")
