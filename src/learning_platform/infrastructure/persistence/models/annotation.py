"""ORM model for annotations."""

from __future__ import annotations

import uuid

from sqlalchemy import (
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from learning_platform.infrastructure.persistence.models.base import Base, JsonType


class AnnotationRow(Base):
    """A persisted annotation."""

    __tablename__ = "lp_annotations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id", "processing_run_id"],
            ["lp_document_processing_run.document_id", "lp_document_processing_run.id"],
            name="fk_lp_annotations_processing_run_document",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "processing_run_id", name="uq_lp_annotations_storage_id_run"),
        Index(
            "uq_lp_annotations_legacy_semantic_id",
            "semantic_id",
            unique=True,
            postgresql_where=text("processing_run_id IS NULL"),
            sqlite_where=text("processing_run_id IS NULL"),
        ),
        Index(
            "uq_lp_annotations_run_semantic_id",
            "processing_run_id",
            "semantic_id",
            unique=True,
            postgresql_where=text("processing_run_id IS NOT NULL"),
            sqlite_where=text("processing_run_id IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    semantic_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_documents.id", ondelete="RESTRICT"), index=True
    )
    processing_run_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    type: Mapped[str] = mapped_column(String(64), index=True)
    node_id: Mapped[uuid.UUID] = mapped_column(index=True)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    detector: Mapped[str] = mapped_column(String(128), default="")

    payload: Mapped[dict[str, object] | None] = mapped_column(JsonType, nullable=True)
