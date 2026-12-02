"""Add immutable document revisions and revision-scoped node indexes.

Revision ID: lp010
Revises: lp009
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "lp010"
down_revision: str | Sequence[str] | None = "lp009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "lp_document_revisions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("revision_no", sa.Integer(), nullable=False),
        sa.Column("process_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="staged"),
        sa.Column("source_checksum", sa.String(length=128), nullable=True),
        sa.Column("content_checksum", sa.String(length=128), nullable=True),
        sa.Column("pipeline_version", sa.String(length=64), nullable=True),
        sa.Column("canonical_document", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["document_id"], ["lp_documents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("document_id", "revision_no", name="uq_lp_document_revision_no"),
    )
    op.create_index("ix_lp_document_revisions_document_id", "lp_document_revisions", ["document_id"])

    op.create_table(
        "lp_document_nodes",
        sa.Column("revision_id", sa.Uuid(), nullable=False),
        sa.Column("node_id", sa.Uuid(), nullable=False),
        sa.Column("parent_node_id", sa.Uuid(), nullable=True),
        sa.Column("node_type", sa.String(length=64), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("page_no", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("source_location", sa.JSON(), nullable=True),
        sa.Column("bbox", sa.JSON(), nullable=True),
        sa.Column("style", sa.JSON(), nullable=True),
        sa.Column("content", sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(["revision_id"], ["lp_document_revisions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["revision_id", "parent_node_id"],
            ["lp_document_nodes.revision_id", "lp_document_nodes.node_id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("revision_id", "node_id"),
    )
    op.create_index("ix_lp_document_nodes_revision_page", "lp_document_nodes", ["revision_id", "page_no"])
    op.create_index("ix_lp_document_nodes_revision_type", "lp_document_nodes", ["revision_id", "node_type"])

    # SQLite cannot batch-rebuild lp_documents while the baseline health view
    # references it. Add the nullable column directly; PostgreSQL additionally
    # receives the same FK that the ORM declares.
    op.add_column("lp_documents", sa.Column("active_revision_id", sa.Uuid(), nullable=True))
    op.create_index("ix_lp_documents_active_revision_id", "lp_documents", ["active_revision_id"])
    if op.get_bind().dialect.name != "sqlite":
        op.create_foreign_key(
            "fk_lp_documents_active_revision",
            "lp_documents",
            "lp_document_revisions",
            ["active_revision_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    if op.get_bind().dialect.name != "sqlite":
        op.drop_constraint("fk_lp_documents_active_revision", "lp_documents", type_="foreignkey")
    op.drop_index("ix_lp_documents_active_revision_id", table_name="lp_documents")
    op.drop_column("lp_documents", "active_revision_id")
    op.drop_index("ix_lp_document_nodes_revision_type", table_name="lp_document_nodes")
    op.drop_index("ix_lp_document_nodes_revision_page", table_name="lp_document_nodes")
    op.drop_table("lp_document_nodes")
    op.drop_index("ix_lp_document_revisions_document_id", table_name="lp_document_revisions")
    op.drop_table("lp_document_revisions")
