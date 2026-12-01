"""Durable Book/Study Plan integrity and readiness records."""

from __future__ import annotations

import uuid
from datetime import datetime  # noqa: TC003

from sqlalchemy import Boolean, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from learning_platform.infrastructure.persistence.models.base import Base, JsonType


class BookStudyPlanIntegrityRow(Base):
    """Latest integrity result for one document's Book and Study Plan."""

    __tablename__ = "lp_book_studyplan_integrity"
    __table_args__ = (
        UniqueConstraint("document_id", name="uq_lp_book_studyplan_integrity_document_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_documents.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[str] = mapped_column(String(16), default="unavailable")
    valid: Mapped[bool] = mapped_column(Boolean, default=False)
    degraded_module_only: Mapped[bool] = mapped_column(Boolean, default=False)
    eligible_unit_ids_json: Mapped[list[str] | None] = mapped_column(JsonType, nullable=True)
    book_unit_ids_json: Mapped[list[str] | None] = mapped_column(JsonType, nullable=True)
    plan_unit_ids_json: Mapped[list[str] | None] = mapped_column(JsonType, nullable=True)
    issues_json: Mapped[list[dict[str, object]] | None] = mapped_column(JsonType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), onupdate=func.now(), nullable=True
    )
