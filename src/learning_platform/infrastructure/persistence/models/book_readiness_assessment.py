"""Immutable readiness assessments over Book and StudyPlan versions."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from learning_platform.infrastructure.persistence.models.base import Base, JsonType


class BookReadinessAssessmentRow(Base):
    """Immutable assessment keyed by exact Book/StudyPlan/readiness inputs."""

    __tablename__ = "lp_book_readiness_assessment"
    __table_args__ = (
        UniqueConstraint(
            "book_revision_id",
            "study_plan_version_id",
            "id",
            name="uq_lp_book_readiness_assessment_job_reference",
        ),
        UniqueConstraint(
            "processing_run_id",
            "book_revision_id",
            "study_plan_version_id",
            "id",
            name="uq_lp_assessment_run_revision_plan_id",
        ),
        ForeignKeyConstraint(
            ["processing_run_id", "book_revision_id", "study_plan_version_id"],
            [
                "lp_document_processing_run_artifact.processing_run_id",
                "lp_document_processing_run_artifact.book_revision_id",
                "lp_document_processing_run_artifact.study_plan_version_id",
            ],
            name="fk_lp_assessment_run_revision_plan",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["processing_run_id", "book_revision_id"],
            [
                "lp_document_processing_run_artifact.processing_run_id",
                "lp_document_processing_run_artifact.book_revision_id",
            ],
            name="fk_lp_assessment_run_revision_without_plan",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "length(unit_set_digest) = 64",
            name="ck_lp_book_readiness_assessment_unit_digest_length",
        ),
        Index(
            "uq_lp_book_readiness_assessment_legacy_plan_key",
            "book_revision_id",
            "study_plan_version_id",
            "unit_set_digest",
            "rules_version",
            unique=True,
            postgresql_where=text(
                "processing_run_id IS NULL AND study_plan_version_id IS NOT NULL"
            ),
            sqlite_where=text("processing_run_id IS NULL AND study_plan_version_id IS NOT NULL"),
        ),
        Index(
            "uq_lp_book_readiness_assessment_legacy_missing_plan_key",
            "book_revision_id",
            "unit_set_digest",
            "rules_version",
            unique=True,
            postgresql_where=text("processing_run_id IS NULL AND study_plan_version_id IS NULL"),
            sqlite_where=text("processing_run_id IS NULL AND study_plan_version_id IS NULL"),
        ),
        Index(
            "uq_lp_book_readiness_assessment_run_plan_key",
            "processing_run_id",
            "book_revision_id",
            "study_plan_version_id",
            "unit_set_digest",
            "rules_version",
            unique=True,
            postgresql_where=text(
                "processing_run_id IS NOT NULL AND study_plan_version_id IS NOT NULL"
            ),
            sqlite_where=text(
                "processing_run_id IS NOT NULL AND study_plan_version_id IS NOT NULL"
            ),
        ),
        Index(
            "uq_lp_book_readiness_assessment_run_missing_plan_key",
            "processing_run_id",
            "book_revision_id",
            "unit_set_digest",
            "rules_version",
            unique=True,
            postgresql_where=text(
                "processing_run_id IS NOT NULL AND study_plan_version_id IS NULL"
            ),
            sqlite_where=text("processing_run_id IS NOT NULL AND study_plan_version_id IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    book_revision_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_book_revision.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    study_plan_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_study_plans.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    processing_run_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    unit_set_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    rules_version: Mapped[str] = mapped_column(String(128), nullable=False)
    assembly_status: Mapped[str] = mapped_column(String(16), nullable=False)
    structural_status: Mapped[str] = mapped_column(String(16), nullable=False)
    source_fidelity_status: Mapped[str] = mapped_column(String(16), nullable=False)
    learning_readiness: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    publication_status: Mapped[str] = mapped_column(String(16), nullable=False)
    validation_report_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    validation_report_json: Mapped[dict[str, object]] = mapped_column(
        JsonType, name="validation_report", nullable=False
    )
    readiness_diagnostics_json: Mapped[list[dict[str, object]]] = mapped_column(
        JsonType, nullable=False, default=list
    )
    assessed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
