"""Add query-path indexes on agent output tables; widen pipeline log output.

Revision ID: lp002
Revises: lp001
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "lp002"
down_revision: str | Sequence[str] | None = "lp001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_INDEXES: tuple[tuple[str, str, str], ...] = (
    ("lp_keywords", "document_id", "ix_lp_keywords_document_id"),
    ("lp_keywords", "lesson_id", "ix_lp_keywords_lesson_id"),
    ("lp_summaries", "document_id", "ix_lp_summaries_document_id"),
    ("lp_summaries", "lesson_id", "ix_lp_summaries_lesson_id"),
    ("lp_quiz_questions", "document_id", "ix_lp_quiz_questions_document_id"),
    ("lp_quiz_questions", "lesson_id", "ix_lp_quiz_questions_lesson_id"),
    ("lp_practice_questions", "document_id", "ix_lp_practice_questions_document_id"),
    ("lp_practice_questions", "lesson_id", "ix_lp_practice_questions_lesson_id"),
    ("lp_agent_flashcards", "document_id", "ix_lp_agent_flashcards_document_id"),
    ("lp_agent_flashcards", "lesson_id", "ix_lp_agent_flashcards_lesson_id"),
)

_VIEW_SQL = """
            CREATE VIEW v_document_health AS
            SELECT
                d.id AS document_id,
                d.source,
                d.title,
                d.last_pipeline_status,
                d.last_pipeline_at,
                d.last_process_id,
                dp.status AS process_status,
                dp.error_code AS process_error_code,
                dp.error_message AS process_error_message,
                (SELECT count(*) FROM lp_pipeline_logs pl
                 WHERE pl.document_process_id = dp.id
                   AND pl.result = 'failed') AS failed_stage_count,
                {books} AS book_count,
                {units} AS unit_count
            FROM lp_documents d
            LEFT JOIN lp_document_process dp ON dp.id = d.last_process_id
            """


def _create_view() -> None:
    _bind = op.get_bind()
    _dialect = _bind.dialect.name if _bind is not None else "postgresql"
    if _dialect == "sqlite":
        books = "CAST(json_extract(d.downstream_counts, '$.books') AS INTEGER)"
        units = "CAST(json_extract(d.downstream_counts, '$.units') AS INTEGER)"
    else:
        books = "(d.downstream_counts->>'books')::int"
        units = "(d.downstream_counts->>'units')::int"
    op.execute(sa.text(_VIEW_SQL.format(books=books, units=units)))


def upgrade() -> None:
    for table, column, name in _INDEXES:
        op.create_index(name, table, [column], unique=False)
    # SQLite batch_alter_table recreates the table; drop the dependent view first.
    op.execute(sa.text("DROP VIEW IF EXISTS v_document_health"))
    with op.batch_alter_table("lp_pipeline_logs", schema=None) as batch_op:
        batch_op.alter_column(
            "output",
            existing_type=sa.String(length=1024),
            type_=sa.Text(),
            existing_nullable=False,
        )
    _create_view()


def downgrade() -> None:
    op.execute(sa.text("DROP VIEW IF EXISTS v_document_health"))
    with op.batch_alter_table("lp_pipeline_logs", schema=None) as batch_op:
        batch_op.alter_column(
            "output",
            existing_type=sa.Text(),
            type_=sa.String(length=1024),
            existing_nullable=False,
        )
    _create_view()
    for _, _, name in reversed(_INDEXES):
        op.drop_index(name)
