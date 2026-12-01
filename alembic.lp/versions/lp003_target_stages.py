"""Targeted reprocessing request columns on lp_document_process.

Revision ID: lp003
Revises: lp002
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

from learning_platform.infrastructure.persistence.models.base import JsonType  # noqa: TID251

revision: str = "lp003"
down_revision: str | Sequence[str] | None = "lp002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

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
    # SQLite batch mode recreates the table; drop the dependent view first.
    op.execute(sa.text("DROP VIEW IF EXISTS v_document_health"))
    with op.batch_alter_table("lp_document_process", schema=None) as batch_op:
        batch_op.add_column(sa.Column("target_stages", JsonType(), nullable=True))
        batch_op.add_column(sa.Column("cascade_downstream", sa.Boolean(), nullable=True))
    _create_view()


def downgrade() -> None:
    op.execute(sa.text("DROP VIEW IF EXISTS v_document_health"))
    with op.batch_alter_table("lp_document_process", schema=None) as batch_op:
        batch_op.drop_column("cascade_downstream")
        batch_op.drop_column("target_stages")
    _create_view()
