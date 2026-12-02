"""Create independent Learning Resource and Course association persistence.

Revision ID: lp015
Revises: lp013

Phase 1 only: no identity mapping, access policy, API routes, or Book integration.
No existing Learning Resource rows are inferred or backfilled.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "lp015"
down_revision: str | Sequence[str] | None = "lp013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("lp_courses", sa.Column("subject", sa.String(length=128), nullable=True))
    op.add_column("lp_courses", sa.Column("level", sa.String(length=64), nullable=True))

    # A unique index is portable across PostgreSQL and SQLite and is a valid
    # referenced candidate key for the composite owner/document foreign key.
    op.create_index(
        "uq_lp_documents_id_owner_sub", "lp_documents", ["id", "owner_sub"], unique=True
    )

    op.create_table(
        "lp_learning_resource",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_sub", sa.String(length=255), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("subject", sa.String(length=128), nullable=True),
        sa.Column("intended_level", sa.String(length=64), nullable=True),
        sa.Column("tags", sa.JSON(), server_default=sa.text("'[]'"), nullable=False),
        sa.Column("owner_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("length(trim(title)) > 0", name="ck_lp_learning_resource_title_nonempty"),
        sa.ForeignKeyConstraint(
            ["document_id", "owner_sub"], ["lp_documents.id", "lp_documents.owner_sub"],
            name="fk_lp_learning_resource_document_owner", ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("document_id", name="uq_lp_learning_resource_document"),
        sa.UniqueConstraint("id", "document_id", name="uq_lp_learning_resource_id_document"),
    )
    op.create_index(
        "ix_lp_learning_resource_owner_updated", "lp_learning_resource",
        ["owner_sub", "updated_at"],
    )
    op.create_index("ix_lp_learning_resource_subject", "lp_learning_resource", ["subject"])

    op.create_table(
        "lp_resource_revision",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("resource_id", sa.Uuid(), nullable=False),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("processing_run_id", sa.Uuid(), nullable=False),
        sa.Column("canonical_source_snapshot_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_by_sub", sa.String(length=255), nullable=False),
        sa.CheckConstraint("revision_number > 0", name="ck_lp_resource_revision_number_positive"),
        sa.ForeignKeyConstraint(
            ["resource_id", "document_id"],
            ["lp_learning_resource.id", "lp_learning_resource.document_id"],
            name="fk_lp_resource_revision_resource_document", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["document_id", "processing_run_id"],
            ["lp_document_processing_run.document_id", "lp_document_processing_run.id"],
            name="fk_lp_resource_revision_run_document", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["processing_run_id", "canonical_source_snapshot_id"],
            ["lp_canonical_source_snapshot.processing_run_id", "lp_canonical_source_snapshot.id"],
            name="fk_lp_resource_revision_snapshot_run", ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("resource_id", "revision_number", name="uq_lp_resource_revision_number"),
        sa.UniqueConstraint("id", "resource_id", name="uq_lp_resource_revision_id_resource"),
        sa.UniqueConstraint("resource_id", "processing_run_id", name="uq_lp_resource_revision_run"),
        sa.UniqueConstraint(
            "resource_id", "canonical_source_snapshot_id",
            name="uq_lp_resource_revision_exact_snapshot",
        ),
        sa.UniqueConstraint("id", "processing_run_id", name="uq_lp_resource_revision_id_run"),
        sa.UniqueConstraint(
            "id", "document_id", "processing_run_id",
            name="uq_lp_resource_revision_id_document_run",
        ),
    )
    op.create_index(
        "ix_lp_resource_revision_resource_created", "lp_resource_revision",
        ["resource_id", "revision_number"],
    )
    op.create_index(
        "ix_lp_resource_revision_document_run", "lp_resource_revision",
        ["document_id", "processing_run_id"],
    )

    op.create_table(
        "lp_course_learning_resource",
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("learning_resource_id", sa.Uuid(), nullable=False),
        sa.Column("source_role", sa.String(length=32), nullable=False),
        sa.Column("position", sa.Integer(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_sub", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_by_sub", sa.String(length=255), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "source_role IN ('PRIMARY_TEXTBOOK','REFERENCE_MATERIAL','INSTRUCTOR_NOTES',"
            "'COURSE_SYLLABUS','LECTURE_MATERIAL','STUDY_GUIDE',"
            "'ASSESSMENT_EXAMINATION','SUPPLEMENTAL_READING','OTHER')",
            name="ck_lp_course_learning_resource_role",
        ),
        sa.CheckConstraint(
            "position IS NULL OR position >= 0", name="ck_lp_course_learning_resource_position"
        ),
        sa.ForeignKeyConstraint(
            ["course_id"], ["lp_courses.id"],
            name="fk_lp_course_learning_resource_course", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["learning_resource_id"], ["lp_learning_resource.id"],
            name="fk_lp_course_learning_resource_resource", ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("course_id", "learning_resource_id"),
    )
    op.create_index(
        "ix_lp_course_learning_resource_resource",
        "lp_course_learning_resource", ["learning_resource_id"],
    )
    op.create_index(
        "ix_lp_course_learning_resource_course_position",
        "lp_course_learning_resource", ["course_id", "position"],
    )


def downgrade() -> None:
    op.drop_index("ix_lp_course_learning_resource_course_position", table_name="lp_course_learning_resource")
    op.drop_index("ix_lp_course_learning_resource_resource", table_name="lp_course_learning_resource")
    op.drop_table("lp_course_learning_resource")
    op.drop_index("ix_lp_resource_revision_document_run", table_name="lp_resource_revision")
    op.drop_index("ix_lp_resource_revision_resource_created", table_name="lp_resource_revision")
    op.drop_table("lp_resource_revision")
    op.drop_index("ix_lp_learning_resource_subject", table_name="lp_learning_resource")
    op.drop_index("ix_lp_learning_resource_owner_updated", table_name="lp_learning_resource")
    op.drop_table("lp_learning_resource")
    op.drop_index("uq_lp_documents_id_owner_sub", table_name="lp_documents")
    op.drop_column("lp_courses", "level")
    op.drop_column("lp_courses", "subject")
