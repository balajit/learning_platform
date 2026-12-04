"""Persistence mappings for Learning Resources and Course associations."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from learning_platform.infrastructure.persistence.models.base import Base, JsonType


class LearningResourceRow(Base):
    __tablename__ = "lp_learning_resource"
    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id", "owner_sub"], ["lp_documents.id", "lp_documents.owner_sub"],
            name="fk_lp_learning_resource_document_owner", ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id"], ["lp_organization.id"],
            name="fk_lp_learning_resource_organization", ondelete="RESTRICT",
        ),
        UniqueConstraint("document_id", name="uq_lp_learning_resource_document"),
        UniqueConstraint("id", "organization_id", name="uq_lp_learning_resource_id_organization"),
        UniqueConstraint("id", "document_id", name="uq_lp_learning_resource_id_document"),
        CheckConstraint("length(trim(title)) > 0", name="ck_lp_learning_resource_title_nonempty"),
        Index("ix_lp_learning_resource_owner_updated", "owner_sub", "updated_at"),
        Index("ix_lp_learning_resource_organization", "organization_id"),
        Index("ix_lp_learning_resource_subject", "subject"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_sub: Mapped[str] = mapped_column(String(255), nullable=False)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    created_by_principal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_principal.id", name="fk_lp_learning_resource_created_by_principal", ondelete="SET NULL"), nullable=True
    )
    document_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    subject: Mapped[str | None] = mapped_column(String(128), nullable=True)
    intended_level: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tags: Mapped[list[str]] = mapped_column(
        JsonType, nullable=False, default=list, server_default=text("'[]'")
    )
    owner_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class ResourceRevisionRow(Base):
    __tablename__ = "lp_resource_revision"
    __table_args__ = (
        ForeignKeyConstraint(
            ["resource_id", "document_id"],
            ["lp_learning_resource.id", "lp_learning_resource.document_id"],
            name="fk_lp_resource_revision_resource_document", ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["document_id", "processing_run_id"],
            ["lp_document_processing_run.document_id", "lp_document_processing_run.id"],
            name="fk_lp_resource_revision_run_document", ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["processing_run_id", "canonical_source_snapshot_id"],
            ["lp_canonical_source_snapshot.processing_run_id", "lp_canonical_source_snapshot.id"],
            name="fk_lp_resource_revision_snapshot_run", ondelete="RESTRICT",
        ),
        CheckConstraint("revision_number > 0", name="ck_lp_resource_revision_number_positive"),
        UniqueConstraint("resource_id", "revision_number", name="uq_lp_resource_revision_number"),
        UniqueConstraint("id", "resource_id", name="uq_lp_resource_revision_id_resource"),
        UniqueConstraint("resource_id", "processing_run_id", name="uq_lp_resource_revision_run"),
        UniqueConstraint(
            "resource_id", "canonical_source_snapshot_id",
            name="uq_lp_resource_revision_exact_snapshot",
        ),
        UniqueConstraint("id", "processing_run_id", name="uq_lp_resource_revision_id_run"),
        UniqueConstraint(
            "id", "document_id", "processing_run_id",
            name="uq_lp_resource_revision_id_document_run",
        ),
        Index("ix_lp_resource_revision_resource_created", "resource_id", "revision_number"),
        Index("ix_lp_resource_revision_document_run", "document_id", "processing_run_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    resource_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    document_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    processing_run_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    canonical_source_snapshot_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    created_by_sub: Mapped[str] = mapped_column(String(255), nullable=False)
    created_by_principal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey(
            "lp_principal.id",
            name="fk_lp_resource_revision_created_by_principal",
            ondelete="RESTRICT",
        ),
        nullable=True,
    )


class ResourceSourceUploadRow(Base):
    """Immutable receipt for the single accepted source upload of a Resource."""

    __tablename__ = "lp_resource_source_upload"
    __table_args__ = (
        ForeignKeyConstraint(
            ["resource_id", "organization_id"],
            ["lp_learning_resource.id", "lp_learning_resource.organization_id"],
            name="fk_lp_resource_source_upload_resource_organization",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["resource_id", "document_id"],
            ["lp_learning_resource.id", "lp_learning_resource.document_id"],
            name="fk_lp_resource_source_upload_resource_document",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("resource_id", name="uq_lp_resource_source_upload_resource"),
        UniqueConstraint("upload_id", name="uq_lp_resource_source_upload_upload_id"),
        CheckConstraint(
            "length(idempotency_key_sha256) = 64",
            name="ck_lp_resource_source_upload_key_digest",
        ),
        CheckConstraint(
            "length(content_sha256) = 64",
            name="ck_lp_resource_source_upload_content_digest",
        ),
        CheckConstraint(
            "media_type = 'application/pdf'",
            name="ck_lp_resource_source_upload_pdf_media_type",
        ),
        CheckConstraint(
            "length(trim(filename)) BETWEEN 1 AND 512",
            name="ck_lp_resource_source_upload_filename",
        ),
        Index("ix_lp_resource_source_upload_organization", "organization_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    resource_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    organization_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    document_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    upload_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    idempotency_key_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    media_type: Mapped[str] = mapped_column(String(64), nullable=False)
    created_by_principal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(
            "lp_principal.id",
            name="fk_lp_resource_source_upload_created_by_principal",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class CourseLearningResourceRow(Base):
    __tablename__ = "lp_course_learning_resource"
    __table_args__ = (
        ForeignKeyConstraint(
            ["course_id", "organization_id"], ["lp_courses.id", "lp_courses.organization_id"],
            name="fk_lp_course_learning_resource_course_organization", ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["learning_resource_id", "organization_id"],
            ["lp_learning_resource.id", "lp_learning_resource.organization_id"],
            name="fk_lp_course_learning_resource_resource_organization", ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["course_id"], ["lp_courses.id"],
            name="fk_lp_course_learning_resource_course", ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["learning_resource_id"], ["lp_learning_resource.id"],
            name="fk_lp_course_learning_resource_resource", ondelete="RESTRICT",
        ),
        CheckConstraint(
            "source_role IN ('PRIMARY_TEXTBOOK','REFERENCE_MATERIAL','INSTRUCTOR_NOTES',"
            "'COURSE_SYLLABUS','LECTURE_MATERIAL','STUDY_GUIDE',"
            "'ASSESSMENT_EXAMINATION','SUPPLEMENTAL_READING','OTHER')",
            name="ck_lp_course_learning_resource_role",
        ),
        CheckConstraint(
            "position IS NULL OR position >= 0", name="ck_lp_course_learning_resource_position"
        ),
        Index("ix_lp_course_learning_resource_resource", "learning_resource_id"),
        Index("ix_lp_course_learning_resource_organization", "organization_id"),
        Index("ix_lp_course_learning_resource_course_position", "course_id", "position"),
    )

    course_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    learning_resource_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    created_by_principal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_principal.id", name="fk_lp_course_learning_resource_created_by", ondelete="SET NULL"),
        nullable=True,
    )
    source_role: Mapped[str] = mapped_column(String(32), nullable=False)
    position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_sub: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_by_sub: Mapped[str | None] = mapped_column(String(255), nullable=True)
    updated_by_principal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_principal.id", name="fk_lp_course_learning_resource_updated_by", ondelete="SET NULL"),
        nullable=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
