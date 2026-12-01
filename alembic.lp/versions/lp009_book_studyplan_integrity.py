"""Persist Book/Study Plan integrity and readiness results.

Revision ID: lp009
Revises: lp008
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "lp009"
down_revision: str | Sequence[str] | None = "lp008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "lp_book_studyplan_integrity",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("document_id", sa.UUID(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="unavailable"),
        sa.Column("valid", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("degraded_module_only", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("eligible_unit_ids_json", sa.JSON(), nullable=True),
        sa.Column("book_unit_ids_json", sa.JSON(), nullable=True),
        sa.Column("plan_unit_ids_json", sa.JSON(), nullable=True),
        sa.Column("issues_json", sa.JSON(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["document_id"], ["lp_documents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("document_id", name="uq_lp_book_studyplan_integrity_document_id"),
    )
    op.create_index(
        "ix_lp_book_studyplan_integrity_document_id",
        "lp_book_studyplan_integrity",
        ["document_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_lp_book_studyplan_integrity_document_id",
        table_name="lp_book_studyplan_integrity",
    )
    op.drop_table("lp_book_studyplan_integrity")
