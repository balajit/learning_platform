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
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from learning_platform.infrastructure.persistence.models.base import Base


class AgentProcessRow(Base):
    """Job queue row for the agent pipeline.

    Created by BookPipeline when book assembly succeeds.
    Consumed by AgentProcessPoller.
    """

    __tablename__ = "lp_agent_process"
    __table_args__ = (
        UniqueConstraint("id", "book_revision_id", name="uq_lp_agent_process_revision"),
        UniqueConstraint(
            "id",
            "processing_run_id",
            "book_revision_id",
            name="uq_lp_agent_process_id_run_revision",
        ),
        UniqueConstraint("id", "processing_run_id", name="uq_lp_agent_process_id_run"),
        UniqueConstraint(
            "book_revision_id",
            "study_plan_version_id",
            "readiness_assessment_id",
            name="uq_lp_agent_process_readiness_tuple",
        ),
        CheckConstraint(
            "(status = 'processing' AND lease_owner_id IS NOT NULL "
            "AND lease_token IS NOT NULL AND lease_expires_at IS NOT NULL) OR "
            "(status <> 'processing' AND lease_owner_id IS NULL "
            "AND lease_token IS NULL AND lease_expires_at IS NULL)",
            name="ck_lp_agent_process_lease_state",
        ),
        Index(
            "uq_lp_agent_process_active_revision",
            "book_revision_id",
            unique=True,
            postgresql_where=text("status IN ('pending', 'processing')"),
            sqlite_where=text("status IN ('pending', 'processing')"),
        ),
        Index(
            "ix_lp_agent_process_processing_lease_expiry",
            "lease_expires_at",
            postgresql_where=text("status = 'processing'"),
            sqlite_where=text("status = 'processing'"),
        ),
        ForeignKeyConstraint(
            ["book_revision_id", "study_plan_version_id", "readiness_assessment_id"],
            [
                "lp_book_readiness_assessment.book_revision_id",
                "lp_book_readiness_assessment.study_plan_version_id",
                "lp_book_readiness_assessment.id",
            ],
            name="fk_lp_agent_process_readiness_assessment_tuple",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            [
                "processing_run_id",
                "book_revision_id",
                "study_plan_version_id",
                "readiness_assessment_id",
            ],
            [
                "lp_book_readiness_assessment.processing_run_id",
                "lp_book_readiness_assessment.book_revision_id",
                "lp_book_readiness_assessment.study_plan_version_id",
                "lp_book_readiness_assessment.id",
            ],
            name="fk_lp_agent_process_run_readiness_tuple",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["document_id", "processing_run_id"],
            ["lp_document_processing_run.document_id", "lp_document_processing_run.id"],
            name="fk_lp_agent_process_run_document",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    document_process_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    book_revision_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_book_revision.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    study_plan_version_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    readiness_assessment_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    processing_run_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    lease_owner_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    lease_token: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
