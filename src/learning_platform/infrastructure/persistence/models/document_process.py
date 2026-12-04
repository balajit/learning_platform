from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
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


class DocumentProcessRow(Base):
    __tablename__ = "lp_document_process"
    __table_args__ = (
        Index(
            "uq_lp_document_process_active_abs_path",
            "abs_path",
            unique=True,
            postgresql_where=text("status IN ('pending','processing')"),
            sqlite_where=text("status IN ('pending','processing')"),
        ),
        CheckConstraint(
            "(processing_run_id IS NULL AND document_id IS NULL) OR "
            "(processing_run_id IS NOT NULL AND document_id IS NOT NULL)",
            name="ck_lp_document_process_run_document_pair",
        ),
        ForeignKeyConstraint(
            ["document_id", "processing_run_id"],
            ["lp_document_processing_run.document_id", "lp_document_processing_run.id"],
            name="fk_lp_document_process_run_document",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["resource_id", "organization_id"],
            ["lp_learning_resource.id", "lp_learning_resource.organization_id"],
            name="fk_lp_document_process_resource_organization",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["resource_id", "document_id"],
            ["lp_learning_resource.id", "lp_learning_resource.document_id"],
            name="fk_lp_document_process_resource_document",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "resource_id", "idempotency_key_sha256",
            name="uq_lp_document_process_resource_idempotency",
        ),
        CheckConstraint(
            "(resource_id IS NULL AND organization_id IS NULL AND resource_operation IS NULL "
            "AND idempotency_key_sha256 IS NULL AND request_fingerprint_sha256 IS NULL) OR "
            "(resource_id IS NOT NULL AND organization_id IS NOT NULL AND document_id IS NOT NULL "
            "AND resource_operation IS NOT NULL AND idempotency_key_sha256 IS NOT NULL "
            "AND request_fingerprint_sha256 IS NOT NULL)",
            name="ck_lp_document_process_resource_fields",
        ),
        CheckConstraint(
            "resource_operation IS NULL OR resource_operation IN ('initial_process', 'reprocess')",
            name="ck_lp_document_process_resource_operation",
        ),
        CheckConstraint(
            "idempotency_key_sha256 IS NULL OR length(idempotency_key_sha256) = 64",
            name="ck_lp_document_process_resource_key_digest",
        ),
        CheckConstraint(
            "request_fingerprint_sha256 IS NULL OR length(request_fingerprint_sha256) = 64",
            name="ck_lp_document_process_resource_fingerprint_digest",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    processing_run_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    source: Mapped[str] = mapped_column(String(512), nullable=False)
    abs_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    source_type: Mapped[str | None] = mapped_column(String(16), nullable=True, default=None)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    run_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="default")
    run_agents: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    last_completed_stage: Mapped[str | None] = mapped_column(String(64), nullable=True)
    failed_stage: Mapped[str | None] = mapped_column(String(64), nullable=True)
    resume_state_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="resume_state", nullable=True
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Wave 4 — retry chain
    original_process_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_document_process.id", ondelete="SET NULL"), nullable=True
    )
    root_process_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_document_process.id", ondelete="SET NULL"), nullable=True
    )
    # Targeted reprocessing request (None = full run / legacy resume)
    target_stages: Mapped[list[str] | None] = mapped_column(JsonType, nullable=True)
    cascade_downstream: Mapped[bool | None] = mapped_column(nullable=True)
    resource_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    resource_operation: Mapped[str | None] = mapped_column(String(32), nullable=True)
    idempotency_key_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    request_fingerprint_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
