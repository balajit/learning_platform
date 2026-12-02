"""ORM models for the stable Book aggregate and its shelf association."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from learning_platform.infrastructure.persistence.models.base import Base, JsonType


class BookRow(Base):
    """Top-level book record for a CanonicalBook."""

    __tablename__ = "lp_books"
    __table_args__ = (UniqueConstraint("document_id", "id", name="uq_lp_books_document_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_documents.id", ondelete="RESTRICT"), unique=True, index=True
    )
    book_shelf_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(512), default="")
    metadata_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="metadata", nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), onupdate=func.now(), nullable=True
    )


# ── Learning platform (lp_) domain ────────────────────────────────────────────


class BookShelfRow(Base):
    """A named shelf grouping of course content (lp_ domain).

    ``course_id`` is a FK to ``lp_courses.id`` so every shelf is anchored to
    an LP course. LP tables may reference each other; cross-domain references
    to non-lp tables remain plain UUIDs.
    """

    __tablename__ = "lp_book_shelf"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String, nullable=False)
    course_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), onupdate=func.now(), nullable=True
    )


class BookShelfDocumentRow(Base):
    """Many-to-many link between a book shelf and its documents (lp_ domain)."""

    __tablename__ = "lp_book_shelf_documents"

    book_shelf_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_book_shelf.id", ondelete="CASCADE"), primary_key=True
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_documents.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
