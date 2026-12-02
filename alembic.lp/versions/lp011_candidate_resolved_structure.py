"""Persist an optional resolved structure key on Book candidates.

Revision ID: lp011
Revises: lp010

Candidate rows are preserved without backfill. The nullable key references a
structure node in the same revision when resolution evidence is available.
This migration is forward-only.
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
    with op.batch_alter_table("lp_book_structural_candidate", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("resolved_structure_key", sa.String(length=512), nullable=True)
        )
        batch_op.create_foreign_key(
            "fk_lp_book_candidate_resolved_structure_revision",
            "lp_book_structure_node",
            ["book_revision_id", "resolved_structure_key"],
            ["book_revision_id", "stable_key"],
        )
        batch_op.create_index(
            "ix_lp_book_candidate_resolved_structure",
            ["book_revision_id", "resolved_structure_key"],
        )


def downgrade() -> None:
    raise RuntimeError("lp011 is forward-only; candidate resolutions are not downgraded.")
