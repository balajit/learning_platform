"""Normalized ORM rows for immutable canonical Book revisions."""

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
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from learning_platform.infrastructure.persistence.models.base import Base, JsonType


class BookRevisionRow(Base):
    """Immutable assembly result with explicit provenance and readiness state."""

    __tablename__ = "lp_book_revision"
    __table_args__ = (
        UniqueConstraint("book_id", "revision_number", name="uq_lp_book_revision_number"),
        UniqueConstraint(
            "book_id", "revision_fingerprint", name="uq_lp_book_revision_fingerprint"
        ),
        UniqueConstraint("id", "book_id", name="uq_lp_book_revision_id_book"),
        Index(
            "uq_lp_book_revision_current_per_book",
            "book_id",
            unique=True,
            postgresql_where=text("is_current IS TRUE"),
            sqlite_where=text("is_current = 1"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    book_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_books.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    revision_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    source_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    source_archive_id: Mapped[str] = mapped_column(String(512), nullable=False)
    domain_schema_version: Mapped[str] = mapped_column(String(128), nullable=False)
    structural_analyzer_version: Mapped[str] = mapped_column(String(128), nullable=False)
    assembler_version: Mapped[str] = mapped_column(String(128), nullable=False)
    mapping_version: Mapped[str] = mapped_column(String(128), nullable=False)
    normalization_version: Mapped[str] = mapped_column(String(128), nullable=False)
    content_transformation_version: Mapped[str] = mapped_column(String(128), nullable=False)
    configuration_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    eligible_learning_unit_ids_json: Mapped[list[str]] = mapped_column(
        JsonType, name="eligible_learning_unit_ids", nullable=False
    )
    learning_unit_mapping_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    canonical_source_node_ids_json: Mapped[list[str]] = mapped_column(
        JsonType, name="canonical_source_node_ids", nullable=False
    )
    validation_report_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    validation_report_json: Mapped[dict[str, object]] = mapped_column(
        JsonType, name="validation_report", nullable=False
    )
    # Legacy Book revisions do not have the exact ProcessingRun/snapshot
    # provenance required by the version-1 matrix. Persist them explicitly as
    # provenance version 0 rather than relying on the migration's version-1
    # default with NULL provenance columns.
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    processing_run_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    source_snapshot_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    source_snapshot_digest: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source_provenance_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    assembly_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    structural_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="not_validated"
    )
    source_fidelity_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="not_evaluated"
    )
    learning_readiness: Mapped[str] = mapped_column(
        String(16), nullable=False, default="not_evaluated"
    )
    publication_status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft")
    readiness_diagnostics_json: Mapped[list[dict[str, object]]] = mapped_column(
        JsonType, nullable=False, default=list
    )
    is_current: Mapped[bool] = mapped_column(nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class BookStructureNodeRow(Base):
    """Typed ordered hierarchy node owned by one exact Book revision."""

    __tablename__ = "lp_book_structure_node"
    __table_args__ = (
        UniqueConstraint("book_revision_id", "id", name="uq_lp_book_structure_node_revision_id"),
        UniqueConstraint(
            "book_revision_id", "stable_key", name="uq_lp_book_structure_node_stable_key"
        ),
        ForeignKeyConstraint(
            ["book_revision_id", "parent_id"],
            ["lp_book_structure_node.book_revision_id", "lp_book_structure_node.id"],
            name="fk_lp_book_structure_node_parent_revision",
            ondelete="RESTRICT",
        ),
        Index(
            "uq_lp_book_structure_node_root_per_revision",
            "book_revision_id",
            unique=True,
            postgresql_where=text("parent_id IS NULL"),
            sqlite_where=text("parent_id IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    book_revision_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_book_revision.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    parent_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    stable_key: Mapped[str] = mapped_column(String(512), nullable=False)
    node_type: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    source_node_ids_json: Mapped[list[str]] = mapped_column(
        JsonType, name="source_node_ids", nullable=False, default=list
    )
    metadata_json: Mapped[dict[str, object]] = mapped_column(
        JsonType, name="metadata", nullable=False, default=dict
    )


class BookContentBlockRow(Base):
    """Typed semantic payload with stable logical identity within a revision."""

    __tablename__ = "lp_book_content_block"
    __table_args__ = (
        UniqueConstraint("book_revision_id", "id", name="uq_lp_book_content_block_revision_id"),
        UniqueConstraint(
            "book_revision_id", "stable_key", name="uq_lp_book_content_block_stable_key"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    book_revision_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_book_revision.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    stable_key: Mapped[str] = mapped_column(String(512), nullable=False)
    content_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[dict[str, object]] = mapped_column(
        JsonType, name="payload", nullable=False
    )
    metadata_json: Mapped[dict[str, object]] = mapped_column(
        JsonType, name="metadata", nullable=False, default=dict
    )


class BookContentReferenceRow(Base):
    """Ordered reference from a revision-owned structure node to content."""

    __tablename__ = "lp_book_content_reference"
    __table_args__ = (
        ForeignKeyConstraint(
            ["book_revision_id", "structure_node_id"],
            ["lp_book_structure_node.book_revision_id", "lp_book_structure_node.id"],
            name="fk_lp_book_content_reference_node_revision",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["book_revision_id", "content_block_id"],
            ["lp_book_content_block.book_revision_id", "lp_book_content_block.id"],
            name="fk_lp_book_content_reference_block_revision",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "book_revision_id",
            "structure_node_id",
            "order",
            name="uq_lp_book_content_reference_order",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    book_revision_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    structure_node_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    content_block_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    order: Mapped[int] = mapped_column(Integer, nullable=False)
    shared_content_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)


class BookContentSourceLineageRow(Base):
    """Ordered source-node lineage and source-location evidence for content."""

    __tablename__ = "lp_book_content_source_lineage"
    __table_args__ = (
        ForeignKeyConstraint(
            ["book_revision_id", "content_block_id"],
            ["lp_book_content_block.book_revision_id", "lp_book_content_block.id"],
            name="fk_lp_book_content_lineage_block_revision",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "book_revision_id",
            "content_block_id",
            "source_node_id",
            name="uq_lp_book_content_lineage_source",
        ),
        UniqueConstraint(
            "book_revision_id",
            "content_block_id",
            "source_order",
            name="uq_lp_book_content_lineage_order",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    book_revision_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    content_block_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    source_node_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    source_order: Mapped[int] = mapped_column(Integer, nullable=False)
    source_location_json: Mapped[dict[str, object] | None] = mapped_column(JsonType, nullable=True)
    transformation_lineage_json: Mapped[list[str]] = mapped_column(
        JsonType, nullable=False, default=list
    )


class BookStructuralCandidateRow(Base):
    """Evidence-backed structural candidate and its current resolution decision."""

    __tablename__ = "lp_book_structural_candidate"
    __table_args__ = (
        UniqueConstraint("book_revision_id", "candidate_key", name="uq_lp_book_candidate_key"),
        ForeignKeyConstraint(
            ["book_revision_id", "resolved_structure_key"],
            ["lp_book_structure_node.book_revision_id", "lp_book_structure_node.stable_key"],
            name="fk_lp_book_candidate_resolved_structure_revision",
        ),
        Index(
            "ix_lp_book_candidate_resolved_structure",
            "book_revision_id",
            "resolved_structure_key",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    book_revision_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_book_revision.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    resolved_structure_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    candidate_key: Mapped[str] = mapped_column(String(512), nullable=False)
    proposed_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_node_ids_json: Mapped[list[str]] = mapped_column(
        JsonType, name="source_node_ids", nullable=False
    )
    heading_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    numbering_evidence_json: Mapped[list[dict[str, object]]] = mapped_column(
        JsonType, nullable=False, default=list
    )
    toc_evidence_json: Mapped[list[dict[str, object]]] = mapped_column(
        JsonType, nullable=False, default=list
    )
    layout_evidence_json: Mapped[list[dict[str, object]]] = mapped_column(
        JsonType, nullable=False, default=list
    )
    neighboring_hierarchy_json: Mapped[list[str]] = mapped_column(
        JsonType, nullable=False, default=list
    )
    confidence: Mapped[float | None] = mapped_column(nullable=True)
    conflicts_json: Mapped[list[str]] = mapped_column(JsonType, nullable=False, default=list)
    decision: Mapped[str] = mapped_column(String(16), nullable=False, default="unresolved")
    findings_json: Mapped[list[dict[str, object]]] = mapped_column(
        JsonType, nullable=False, default=list
    )


class BookSourceDispositionRow(Base):
    """Exactly one primary disposition for a canonical source node per revision."""

    __tablename__ = "lp_book_source_disposition"
    __table_args__ = (
        UniqueConstraint(
            "book_revision_id", "source_node_id", name="uq_lp_book_source_disposition_node"
        ),
        UniqueConstraint(
            "book_revision_id", "id", name="uq_lp_book_source_disposition_revision_id"
        ),
        CheckConstraint(
            "disposition != 'intentionally_excluded' OR "
            "(reason IS NOT NULL AND length(trim(reason)) > 0)",
            name="ck_lp_book_source_disposition_exclusion_reason",
        ),
        CheckConstraint(
            "disposition != 'duplicate_or_alias' OR "
            "(alias_target_source_node_id IS NOT NULL AND "
            "alias_target_source_node_id != source_node_id)",
            name="ck_lp_book_source_disposition_alias_target",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    book_revision_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_book_revision.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    source_node_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    disposition: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    alias_target_source_node_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    shared_content_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    findings_json: Mapped[list[dict[str, object]]] = mapped_column(
        JsonType, nullable=False, default=list
    )


class BookSourceDispositionOwnerRow(Base):
    """Revision-scoped structural owners for one source disposition."""

    __tablename__ = "lp_book_source_disposition_owner"
    __table_args__ = (
        ForeignKeyConstraint(
            ["book_revision_id", "source_disposition_id"],
            ["lp_book_source_disposition.book_revision_id", "lp_book_source_disposition.id"],
            name="fk_lp_book_disposition_owner_disposition_revision",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["book_revision_id", "structure_node_id"],
            ["lp_book_structure_node.book_revision_id", "lp_book_structure_node.id"],
            name="fk_lp_book_disposition_owner_node_revision",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "book_revision_id",
            "source_disposition_id",
            "structure_node_id",
            name="uq_lp_book_disposition_owner_node",
        ),
    )

    book_revision_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    source_disposition_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    structure_node_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class BookLearningUnitMappingRow(Base):
    """Explicit many-to-many mapping from a Book target to a learning unit."""

    __tablename__ = "lp_book_learning_unit_mapping"
    __table_args__ = (
        ForeignKeyConstraint(
            ["book_revision_id", "structure_node_id"],
            ["lp_book_structure_node.book_revision_id", "lp_book_structure_node.id"],
            name="fk_lp_book_unit_mapping_node_revision",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["book_revision_id", "content_block_id"],
            ["lp_book_content_block.book_revision_id", "lp_book_content_block.id"],
            name="fk_lp_book_unit_mapping_block_revision",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "(structure_node_id IS NOT NULL AND content_block_id IS NULL) OR "
            "(structure_node_id IS NULL AND content_block_id IS NOT NULL)",
            name="ck_lp_book_unit_mapping_one_target",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    book_revision_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_book_revision.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    learning_unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_learning_unit_identity.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    structure_node_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    content_block_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    method: Mapped[str] = mapped_column(String(32), nullable=False)
    evidence_json: Mapped[list[dict[str, object]]] = mapped_column(
        JsonType, nullable=False, default=list
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    confidence: Mapped[float | None] = mapped_column(nullable=True)
    candidate_alternatives_json: Mapped[list[str]] = mapped_column(
        JsonType, nullable=False, default=list
    )
    findings_json: Mapped[list[dict[str, object]]] = mapped_column(
        JsonType, nullable=False, default=list
    )
