"""Add immutable Resource source-upload receipts and idempotency state.

Revision ID: lp031
Revises: lp030
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "lp031"
down_revision: str | Sequence[str] | None = "lp030"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "lp_resource_source_upload",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("resource_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("upload_id", sa.Uuid(), nullable=False),
        sa.Column("idempotency_key_sha256", sa.String(length=64), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("filename", sa.String(length=512), nullable=False),
        sa.Column("media_type", sa.String(length=64), nullable=False),
        sa.Column("created_by_principal_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["resource_id", "organization_id"],
            ["lp_learning_resource.id", "lp_learning_resource.organization_id"],
            name="fk_lp_resource_source_upload_resource_organization",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["resource_id", "document_id"],
            ["lp_learning_resource.id", "lp_learning_resource.document_id"],
            name="fk_lp_resource_source_upload_resource_document",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_principal_id"],
            ["lp_principal.id"],
            name="fk_lp_resource_source_upload_created_by_principal",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_lp_resource_source_upload"),
        sa.UniqueConstraint(
            "resource_id", name="uq_lp_resource_source_upload_resource"
        ),
        sa.UniqueConstraint(
            "upload_id", name="uq_lp_resource_source_upload_upload_id"
        ),
        sa.CheckConstraint(
            "length(idempotency_key_sha256) = 64",
            name="ck_lp_resource_source_upload_key_digest",
        ),
        sa.CheckConstraint(
            "length(content_sha256) = 64",
            name="ck_lp_resource_source_upload_content_digest",
        ),
        sa.CheckConstraint(
            "media_type = 'application/pdf'",
            name="ck_lp_resource_source_upload_pdf_media_type",
        ),
        sa.CheckConstraint(
            "length(trim(filename)) BETWEEN 1 AND 512",
            name="ck_lp_resource_source_upload_filename",
        ),
    )
    op.create_index(
        "ix_lp_resource_source_upload_organization",
        "lp_resource_source_upload",
        ["organization_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_lp_resource_source_upload_organization",
        table_name="lp_resource_source_upload",
    )
    op.drop_table("lp_resource_source_upload")
