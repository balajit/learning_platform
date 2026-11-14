"""Pipeline2 unit/page tracking rows.

``lp_document_units`` holds the prescan division plan (one row per
unit/chapter/lesson).  ``lp_document_pages`` holds per-page scan output plus
the needs-catalog flags that drive per-batch Docling settings.
``lp_unit_stage_status`` records per-unit, per-stage outcomes including
``degraded`` (capability missing, downstream released) for later backfill.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from learning_platform.infrastructure.persistence.models.base import Base, JsonType

# ── Unit statuses ──────────────────────────────────────────────────────────
UNIT_PENDING = "pending"  # plan created, pages not yet scanned
UNIT_SCANNING = "scanning"  # page scan in progress
UNIT_ENRICHED = "enriched"  # all pages enriched (text level complete)
UNIT_FULL = "full"  # all pages deep-captured (images/formulas/tables)
UNIT_COMPLETE = "complete"  # attached to book
UNIT_FAILED = "failed"

# ── Page depths ────────────────────────────────────────────────────────────
PAGE_SCANNED = "scanned"  # PyMuPDF text captured
PAGE_ENRICHED = "enriched"  # normalizer + enricher applied
PAGE_FULL = "full"  # deep capture merged (images/formulas/tables)

# ── Stage names (pipeline2 vocabulary) ─────────────────────────────────────
STAGE_PRESCAN = "prescan"
STAGE_SCAN = "scan"
STAGE_ENRICH = "enrich"
STAGE_DEEP_CAPTURE = "deep_capture"
STAGE_CONCEPTS = "concepts"
STAGE_BOOK_ATTACH = "book_attach"

# ── Stage statuses ─────────────────────────────────────────────────────────
STAGE_PENDING = "pending"
STAGE_PROCESSING = "processing"
STAGE_COMPLETE = "complete"
STAGE_DEGRADED = "degraded"  # capability missing; downstream released
STAGE_FAILED = "failed"


class DocumentUnitRow(Base):
    """One division-plan entry for a pipeline2 (pagewise) run."""

    __tablename__ = "lp_document_units"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    process_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_document_process.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    kind: Mapped[str] = mapped_column(String(16), nullable=False, default="unit")
    title: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    page_start: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    page_end: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default=UNIT_PENDING)
    content_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    content_partial: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    concepts_json: Mapped[dict[str, object] | None] = mapped_column(JsonType, nullable=True)
    annotations_json: Mapped[list[object] | None] = mapped_column(JsonType, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class DocumentPageRow(Base):
    """Per-page scan output + needs-catalog flags for a pipeline2 run."""

    __tablename__ = "lp_document_pages"
    __table_args__ = (
        UniqueConstraint("process_id", "page_no", name="uq_lp_document_pages_process_page"),
        Index("ix_lp_document_pages_unit_depth", "unit_id", "depth"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    process_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_document_process.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    unit_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_document_units.id", ondelete="SET NULL"), nullable=True
    )
    document_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    page_no: Mapped[int] = mapped_column(Integer, nullable=False)
    depth: Mapped[str] = mapped_column(String(16), nullable=False, default=PAGE_SCANNED)
    # Needs catalog (prescan) — drives per-batch Docling settings.
    text_chars: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    image_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    has_vector_drawings: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    likely_table: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    likely_formula: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    needs_ocr: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    nodes_json: Mapped[dict[str, object] | list[object] | None] = mapped_column(
        JsonType, nullable=True
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class UnitStageStatusRow(Base):
    """Per-unit, per-stage outcome for pipeline2 runs (incl. degraded)."""

    __tablename__ = "lp_unit_stage_status"
    __table_args__ = (
        UniqueConstraint("unit_id", "stage", name="uq_lp_unit_stage_status_unit_stage"),
        Index("ix_lp_unit_stage_status_stage_status", "stage", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_document_units.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stage: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default=STAGE_PENDING)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
