"""Pipeline2 unit/page tracking tables.

Revision ID: lp004
Revises: lp003
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

from learning_platform.infrastructure.persistence.models.base import JsonType  # noqa: TID251

revision: str = "lp004"
down_revision: str | Sequence[str] | None = "lp003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "lp_document_units",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("process_id", sa.Uuid(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("kind", sa.String(length=16), nullable=False, server_default="unit"),
        sa.Column("title", sa.String(length=512), nullable=False, server_default=""),
        sa.Column("page_start", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("page_end", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="pending"),
        sa.Column("content_version", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("content_partial", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["process_id"], ["lp_document_process.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("lp_document_units", schema=None) as batch_op:
        batch_op.create_index("ix_lp_document_units_process_id", ["process_id"], unique=False)

    op.create_table(
        "lp_document_pages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("process_id", sa.Uuid(), nullable=False),
        sa.Column("unit_id", sa.Uuid(), nullable=True),
        sa.Column("document_id", sa.Uuid(), nullable=True),
        sa.Column("page_no", sa.Integer(), nullable=False),
        sa.Column("depth", sa.String(length=16), nullable=False, server_default="scanned"),
        sa.Column("text_chars", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("image_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("has_vector_drawings", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("likely_table", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("likely_formula", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("needs_ocr", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("nodes_json", JsonType(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["process_id"], ["lp_document_process.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["unit_id"], ["lp_document_units.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("process_id", "page_no", name="uq_lp_document_pages_process_page"),
    )
    with op.batch_alter_table("lp_document_pages", schema=None) as batch_op:
        batch_op.create_index("ix_lp_document_pages_process_id", ["process_id"], unique=False)
        batch_op.create_index(
            "ix_lp_document_pages_unit_depth", ["unit_id", "depth"], unique=False
        )

    op.create_table(
        "lp_unit_stage_status",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("unit_id", sa.Uuid(), nullable=False),
        sa.Column("stage", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="pending"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_code", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["unit_id"], ["lp_document_units.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("unit_id", "stage", name="uq_lp_unit_stage_status_unit_stage"),
    )
    with op.batch_alter_table("lp_unit_stage_status", schema=None) as batch_op:
        batch_op.create_index("ix_lp_unit_stage_status_unit_id", ["unit_id"], unique=False)
        batch_op.create_index(
            "ix_lp_unit_stage_status_stage_status", ["stage", "status"], unique=False
        )


def downgrade() -> None:
    op.drop_table("lp_unit_stage_status")
    op.drop_table("lp_document_pages")
    op.drop_table("lp_document_units")
