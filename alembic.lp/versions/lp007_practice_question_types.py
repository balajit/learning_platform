"""Practice questions: 4 types (MCQ, fill-in-blank, short answer, essay).

Revision ID: lp007
Revises: lp006
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "lp007"
down_revision: str | Sequence[str] | None = "lp006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("lp_practice_questions", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "question_type",
                sa.String(length=32),
                nullable=False,
                server_default="multiple_choice",
            )
        )
        batch_op.add_column(sa.Column("blanks", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("reference_answer", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("expected_word_range", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("expected_word_count", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("rubric", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("points", sa.Float(), nullable=True, server_default="1.0"))
        batch_op.add_column(sa.Column("difficulty", sa.String(length=16), nullable=True))
        batch_op.add_column(sa.Column("metadata_json", sa.Text(), nullable=True))
        # Make choices/correct_index nullable for non-MCQ types
        batch_op.alter_column("choices", existing_type=sa.Text(), nullable=True)
        batch_op.alter_column("correct_index", existing_type=sa.Integer(), nullable=True)


def downgrade() -> None:
    with op.batch_alter_table("lp_practice_questions", schema=None) as batch_op:
        batch_op.alter_column("correct_index", existing_type=sa.Integer(), nullable=False)
        batch_op.alter_column("choices", existing_type=sa.Text(), nullable=False)
        batch_op.drop_column("metadata_json")
        batch_op.drop_column("difficulty")
        batch_op.drop_column("points")
        batch_op.drop_column("rubric")
        batch_op.drop_column("expected_word_count")
        batch_op.drop_column("expected_word_range")
        batch_op.drop_column("reference_answer")
        batch_op.drop_column("blanks")
        batch_op.drop_column("question_type")
