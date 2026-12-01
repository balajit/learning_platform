"""Enforce one current Study Plan per document.

Revision ID: lp008
Revises: lp007
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "lp008"
down_revision: str | Sequence[str] | None = "lp007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("lp_study_plans", schema=None) as batch_op:
        batch_op.create_unique_constraint(
            "uq_lp_study_plans_document_id",
            ["document_id"],
        )


def downgrade() -> None:
    with op.batch_alter_table("lp_study_plans", schema=None) as batch_op:
        batch_op.drop_constraint(
            "uq_lp_study_plans_document_id",
            type_="unique",
        )
