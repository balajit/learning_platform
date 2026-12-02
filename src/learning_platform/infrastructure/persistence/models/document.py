"""ORM model for canonical documents."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from learning_platform.infrastructure.persistence.models.base import Base, JsonType


class CanonicalDocumentRow(Base):
    """A persisted canonical document (from the processing pipeline)."""

    __tablename__ = "lp_documents"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    source: Mapped[str] = mapped_column(default="")
    source_type: Mapped[str | None] = mapped_column(String(16), nullable=True, default=None)
    title: Mapped[str] = mapped_column(default="")
    owner_sub: Mapped[str | None] = mapped_column(nullable=True, index=True)
    metadata_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="metadata", nullable=True
    )
    nodes_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="nodes", nullable=True
    )
    active_revision_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_document_revisions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Wave 5 — denormalized health (additive, nullable, no FK — denorm cache only)
    last_pipeline_status: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_pipeline_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_process_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    downstream_counts: Mapped[dict[str, object] | None] = mapped_column(JsonType, nullable=True)


class DocumentRevisionRow(Base):
    """Immutable canonical output produced for one source-document run."""

    __tablename__ = "lp_document_revisions"
    __table_args__ = (UniqueConstraint("document_id", "revision_no", name="uq_lp_document_revision_no"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_documents.id", ondelete="CASCADE"), index=True
    )
    revision_no: Mapped[int] = mapped_column(Integer, nullable=False)
    process_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="staged")
    source_checksum: Mapped[str | None] = mapped_column(String(128), nullable=True)
    content_checksum: Mapped[str | None] = mapped_column(String(128), nullable=True)
    pipeline_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    canonical_document_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="canonical_document", nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DocumentNodeRow(Base):
    """Revision-scoped relational node index for enforceable references."""

    __tablename__ = "lp_document_nodes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["revision_id", "parent_node_id"],
            ["lp_document_nodes.revision_id", "lp_document_nodes.node_id"],
            ondelete="SET NULL",
        ),
    )

    revision_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_document_revisions.id", ondelete="CASCADE"), primary_key=True
    )
    node_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    parent_node_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    node_type: Mapped[str] = mapped_column(String(64), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    page_no: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    source_location_json: Mapped[dict[str, object] | None] = mapped_column(JsonType, nullable=True)
    bbox_json: Mapped[dict[str, object] | None] = mapped_column(JsonType, nullable=True)
    style_json: Mapped[dict[str, object] | None] = mapped_column(JsonType, nullable=True)
    content_json: Mapped[dict[str, object] | None] = mapped_column(JsonType, nullable=True)
