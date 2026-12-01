"""Database models for core task job tracking, batches, items, and LLM extensions."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from learning_platform.infrastructure.persistence.models.base import Base


class JobRow(Base):
    """Core job tracking row for any asynchronous background processing task."""

    __tablename__ = "lp_jobs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    study_plan_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)

    job_type: Mapped[str] = mapped_column(
        String(64), nullable=False
    )  # e.g., CONCEPT_EXTRACTION, OCR_PROCESS
    # pending | submitting | in_progress | completed | partial_success | failed | cancelled
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    current_attempt: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    max_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=3)

    total_items: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    succeeded_items: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_items: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    metadata_payload: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )  # Generic JSON metadata

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    batches: Mapped[list[JobBatchRow]] = relationship(
        "JobBatchRow", back_populates="job", cascade="all, delete-orphan"
    )
    items: Mapped[list[JobItemRow]] = relationship(
        "JobItemRow", back_populates="job", cascade="all, delete-orphan"
    )
    llm_details: Mapped[LLMJobRow | None] = relationship(
        "LLMJobRow", back_populates="job", uselist=False, cascade="all, delete-orphan"
    )


class JobBatchRow(Base):
    """Tracks execution batch metadata for external APIs or chunked worker runs."""

    __tablename__ = "lp_job_batches"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_jobs.id", ondelete="CASCADE"), nullable=False
    )
    batch_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    external_batch_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    provider: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(64), nullable=False, default="pending")
    item_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    job: Mapped[JobRow] = relationship("JobRow", back_populates="batches")
    items: Mapped[list[JobItemRow]] = relationship("JobItemRow", back_populates="batch")


class JobItemRow(Base):
    """Granular work unit inside a general job."""

    __tablename__ = "lp_job_items"
    __table_args__ = (Index("idx_job_items_job_status", "job_id", "status"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_jobs.id", ondelete="CASCADE"), nullable=False
    )
    batch_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_job_batches.id", ondelete="SET NULL"), nullable=True
    )

    node_id: Mapped[str] = mapped_column(String(255), nullable=False)
    custom_id: Mapped[str] = mapped_column(String(255), nullable=False)
    item_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    input_payload: Mapped[str] = mapped_column(Text, nullable=False)  # JSON text string
    # pending | processing | succeeded | failed
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    raw_response: Mapped[str | None] = mapped_column(Text, nullable=True)  # Output JSON string

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    job: Mapped[JobRow] = relationship("JobRow", back_populates="items")
    batch: Mapped[JobBatchRow | None] = relationship("JobBatchRow", back_populates="items")
    errors: Mapped[list[JobItemErrorRow]] = relationship(
        "JobItemErrorRow", back_populates="job_item", cascade="all, delete-orphan"
    )


class JobItemErrorRow(Base):
    """Error logging and attempt tracking for job items."""

    __tablename__ = "lp_job_item_errors"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    job_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_job_items.id", ondelete="CASCADE"), nullable=False
    )
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    error_message: Mapped[str] = mapped_column(Text, nullable=False)

    logged_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # Relationships
    job_item: Mapped[JobItemRow] = relationship("JobItemRow", back_populates="errors")


class LLMJobRow(Base):
    """1:1 Extension table storing LLM provider parameters and token usage for an LLM job."""

    __tablename__ = "lp_llm_jobs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_jobs.id", ondelete="CASCADE"), unique=True, nullable=False
    )

    provider: Mapped[str] = mapped_column(
        String(64), nullable=False
    )  # e.g., anthropic_batch, local_qwen
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    system_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    json_schema: Mapped[str | None] = mapped_column(Text, nullable=True)

    prompt_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Relationships
    job: Mapped[JobRow] = relationship("JobRow", back_populates="llm_details")
