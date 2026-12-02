"""ORM model for persisted document node images."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    LargeBinary,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from learning_platform.infrastructure.persistence.models.base import Base


class DocumentImageRow(Base):
    """Binary image data for a single Figure node in a canonical document.

    Legacy image rows have no run/snapshot provenance; new image versions are
    keyed to an immutable canonical source snapshot.

    ``node_id`` is the UUID of the ``DocumentNode`` whose content is a
    ``Figure``.  It is not a FK because document nodes are stored as JSON
    inside ``lp_documents.nodes``, not as a relational table.
    """

    __tablename__ = "lp_document_images"
    __table_args__ = (
        CheckConstraint(
            "(processing_run_id IS NULL AND source_snapshot_id IS NULL) OR "
            "(processing_run_id IS NOT NULL AND source_snapshot_id IS NOT NULL)",
            name="ck_lp_document_images_run_snapshot_pair",
        ),
        ForeignKeyConstraint(
            ["document_id"],
            ["lp_documents.id"],
            name="fk_lp_document_images_document",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["document_id", "processing_run_id"],
            ["lp_document_processing_run.document_id", "lp_document_processing_run.id"],
            name="fk_lp_document_images_run",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["source_snapshot_id", "processing_run_id", "document_id"],
            [
                "lp_canonical_source_snapshot.id",
                "lp_canonical_source_snapshot.processing_run_id",
                "lp_canonical_source_snapshot.document_id",
            ],
            name="fk_lp_document_images_snapshot",
            ondelete="RESTRICT",
        ),
        Index("ix_lp_document_images_document_id", "document_id"),
        Index("ix_lp_document_images_node_id", "node_id"),
        Index(
            "uq_lp_document_images_snapshot_node",
            "source_snapshot_id",
            "node_id",
            unique=True,
            postgresql_where=text("source_snapshot_id IS NOT NULL"),
            sqlite_where=text("source_snapshot_id IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    processing_run_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    source_snapshot_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    node_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    image_format: Mapped[str] = mapped_column(String(16), nullable=False, default="PNG")
    image_data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
