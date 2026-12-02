"""Add stable objectives and normalized concept associations.

Revision ID: lp012
Revises: lp011
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "lp012"
down_revision: str | Sequence[str] | None = "lp011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "lp_learning_objectives",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("revision_id", sa.Uuid(), nullable=False),
        sa.Column("statement", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("action_verb", sa.String(length=64), nullable=True),
        sa.Column("taxonomy_level", sa.String(length=32), nullable=True),
        sa.Column("success_criterion", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="draft"),
        sa.Column("origin", sa.String(length=24), nullable=False, server_default="pipeline"),
        sa.Column("source_node_id", sa.Uuid(), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(["revision_id"], ["lp_document_revisions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_lp_learning_objectives_revision_id", "lp_learning_objectives", ["revision_id"])
    op.create_table(
        "lp_learning_unit_objectives",
        sa.Column("unit_id", sa.Uuid(), nullable=False),
        sa.Column("objective_id", sa.Uuid(), nullable=False),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("association_role", sa.String(length=32), nullable=False, server_default="primary"),
        sa.ForeignKeyConstraint(["unit_id"], ["lp_learning_units.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["objective_id"], ["lp_learning_objectives.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("unit_id", "objective_id"),
        sa.UniqueConstraint("unit_id", "display_order", name="uq_lp_unit_objective_order"),
    )
    op.create_table(
        "lp_concept_nodes",
        sa.Column("concept_id", sa.Uuid(), nullable=False),
        sa.Column("revision_id", sa.Uuid(), nullable=False),
        sa.Column("node_id", sa.Uuid(), nullable=False),
        sa.Column("association_role", sa.String(length=32), nullable=False, server_default="mention"),
        sa.ForeignKeyConstraint(["concept_id"], ["lp_concepts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("concept_id", "revision_id", "node_id", "association_role"),
    )
    op.create_table(
        "lp_learning_unit_concepts",
        sa.Column("unit_id", sa.Uuid(), nullable=False),
        sa.Column("concept_id", sa.Uuid(), nullable=False),
        sa.Column("relevance", sa.Float(), nullable=True),
        sa.Column("display_order", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["unit_id"], ["lp_learning_units.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["concept_id"], ["lp_concepts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("unit_id", "concept_id"),
    )
    op.add_column("lp_concepts", sa.Column("revision_id", sa.Uuid(), nullable=True))
    op.create_index("ix_lp_concepts_revision_id", "lp_concepts", ["revision_id"])
    op.add_column("lp_concept_relationships", sa.Column("revision_id", sa.Uuid(), nullable=True))
    op.create_index("ix_lp_concept_relationships_revision_id", "lp_concept_relationships", ["revision_id"])


def downgrade() -> None:
    op.drop_index("ix_lp_concept_relationships_revision_id", table_name="lp_concept_relationships")
    op.drop_column("lp_concept_relationships", "revision_id")
    op.drop_index("ix_lp_concepts_revision_id", table_name="lp_concepts")
    op.drop_column("lp_concepts", "revision_id")
    op.drop_table("lp_learning_unit_concepts")
    op.drop_table("lp_concept_nodes")
    op.drop_table("lp_learning_unit_objectives")
    op.drop_index("ix_lp_learning_objectives_revision_id", table_name="lp_learning_objectives")
    op.drop_table("lp_learning_objectives")
