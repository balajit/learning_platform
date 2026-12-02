"""ORM metadata for durable append-only document processing history."""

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
)
from sqlalchemy.orm import Mapped, mapped_column

from learning_platform.infrastructure.persistence.models.base import Base, JsonType


class DocumentProcessingRunRow(Base):
    """Durable reprocessing identity, independent of queue and retry rows."""

    __tablename__ = "lp_document_processing_run"
    __table_args__ = (
        CheckConstraint("run_sequence > 0", name="ck_lp_processing_run_sequence_positive"),
        CheckConstraint(
            "status IN ('queued','running','completed','failed','published','superseded','legacy_snapshot')",
            name="ck_lp_processing_run_state",
        ),
        CheckConstraint(
            "status != 'superseded' OR completed_at IS NOT NULL",
            name="ck_lp_processing_run_superseded_completed",
        ),
        ForeignKeyConstraint(
            ["document_id", "expected_current_run_id"],
            ["lp_document_processing_run.document_id", "lp_document_processing_run.id"],
            name="fk_lp_processing_run_expected_predecessor",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "document_id", "run_sequence", name="uq_lp_processing_run_document_sequence"
        ),
        UniqueConstraint("document_id", "id", name="uq_lp_processing_run_document_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_documents.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    run_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    expected_current_run_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    input_digest: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source_digest: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source_archive_id: Mapped[str | None] = mapped_column(String(512), nullable=True)
    provenance_json: Mapped[dict[str, object]] = mapped_column(JsonType, nullable=False)
    detail_json: Mapped[dict[str, object]] = mapped_column(JsonType, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class DocumentCurrentRunRow(Base):
    """Authoritative published pointer, separate from document identity."""

    __tablename__ = "lp_document_current_run"
    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id", "processing_run_id"],
            ["lp_document_processing_run.document_id", "lp_document_processing_run.id"],
            name="fk_lp_document_current_run_same_document",
            ondelete="RESTRICT",
        ),
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_documents.id", ondelete="RESTRICT"), primary_key=True
    )
    processing_run_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class CanonicalSourceSnapshotRow(Base):
    """Immutable canonical source payload captured for one processing run."""

    __tablename__ = "lp_canonical_source_snapshot"
    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id", "processing_run_id"],
            ["lp_document_processing_run.document_id", "lp_document_processing_run.id"],
            name="fk_lp_source_snapshot_run_document",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("processing_run_id", "id", name="uq_lp_source_snapshot_run_id"),
        UniqueConstraint(
            "processing_run_id",
            "document_id",
            "id",
            name="uq_lp_source_snapshot_run_document_id",
        ),
        UniqueConstraint(
            "id",
            "processing_run_id",
            "document_id",
            name="uq_lp_source_snapshot_id_run_document",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    processing_run_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    source_type: Mapped[str | None] = mapped_column(String(16), nullable=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="metadata", nullable=True
    )
    nodes_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="nodes", nullable=True
    )
    source_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    source_archive_id: Mapped[str | None] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class LearningUnitIdentityRow(Base):
    """Stable logical LearningUnit identity independent of content versions."""

    __tablename__ = "lp_learning_unit_identity"
    __table_args__ = (
        UniqueConstraint("document_id", "id", name="uq_lp_learning_unit_identity_document_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_documents.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class LearningUnitLineageRow(Base):
    """Evidence-backed directed relation between unit identities/versions."""

    __tablename__ = "lp_learning_unit_lineage"
    __table_args__ = (
        CheckConstraint(
            "relation_type IN ('UNCHANGED','REPLACED','SPLIT','MERGED','REMOVED','CREATED','UNRESOLVED')",
            name="ck_lp_unit_lineage_relation",
        ),
        CheckConstraint(
            "predecessor_identity_id IS NOT NULL OR successor_identity_id IS NOT NULL",
            name="ck_lp_unit_lineage_endpoint",
        ),
        ForeignKeyConstraint(
            ["processing_run_id"],
            ["lp_document_processing_run.id"],
            name="fk_lp_unit_lineage_run",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["predecessor_identity_id"],
            ["lp_learning_unit_identity.id"],
            name="fk_lp_unit_lineage_predecessor_identity",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["successor_identity_id"],
            ["lp_learning_unit_identity.id"],
            name="fk_lp_unit_lineage_successor_identity",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["predecessor_identity_id", "predecessor_unit_version_id"],
            ["lp_learning_units.identity_id", "lp_learning_units.id"],
            name="fk_lp_unit_lineage_predecessor_version_identity",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["successor_identity_id", "successor_unit_version_id"],
            ["lp_learning_units.identity_id", "lp_learning_units.id"],
            name="fk_lp_unit_lineage_successor_version_identity",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    processing_run_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    relation_type: Mapped[str] = mapped_column(String(16), nullable=False)
    predecessor_identity_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    predecessor_unit_version_id: Mapped[uuid.UUID | None] = mapped_column(
        nullable=True, index=True
    )
    successor_identity_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    successor_unit_version_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    evidence_json: Mapped[dict[str, object]] = mapped_column(JsonType, nullable=False)
    decision_provenance_json: Mapped[dict[str, object]] = mapped_column(JsonType, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class DocumentProcessingRunUnitRow(Base):
    """Exact LearningUnit version selected by a run for one logical identity."""

    __tablename__ = "lp_document_processing_run_unit"
    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id", "processing_run_id"],
            ["lp_document_processing_run.document_id", "lp_document_processing_run.id"],
            name="fk_lp_run_unit_run_document",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["document_id", "identity_id"],
            ["lp_learning_unit_identity.document_id", "lp_learning_unit_identity.id"],
            name="fk_lp_run_unit_identity_document",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["identity_id", "learning_unit_version_id"],
            ["lp_learning_units.identity_id", "lp_learning_units.id"],
            name="fk_lp_run_unit_identity_version",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["learning_unit_version_id", "processing_run_id"],
            ["lp_learning_units.id", "lp_learning_units.processing_run_id"],
            name="fk_lp_run_unit_version_produced_by_run",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "processing_run_id",
            "identity_id",
            "learning_unit_version_id",
            name="uq_lp_run_unit_exact_version",
        ),
        Index("ix_lp_run_unit_identity", "identity_id"),
        Index("ix_lp_document_processing_run_unit_document_id", "document_id"),
    )

    document_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    processing_run_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    identity_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    learning_unit_version_id: Mapped[uuid.UUID] = mapped_column(nullable=False)


class DocumentProcessingRunArtifactRow(Base):
    """Exact canonical and derived artifact selection for one run."""

    __tablename__ = "lp_document_processing_run_artifact"
    __table_args__ = (
        CheckConstraint(
            "(book_id IS NULL AND book_revision_id IS NULL) OR "
            "(book_id IS NOT NULL AND book_revision_id IS NOT NULL)",
            name="ck_lp_run_artifact_book_pair",
        ),
        ForeignKeyConstraint(
            ["document_id", "processing_run_id"],
            ["lp_document_processing_run.document_id", "lp_document_processing_run.id"],
            name="fk_lp_run_artifact_run_document",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["processing_run_id", "canonical_source_snapshot_id"],
            ["lp_canonical_source_snapshot.processing_run_id", "lp_canonical_source_snapshot.id"],
            name="fk_lp_run_artifact_snapshot",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["document_id", "book_id"],
            ["lp_books.document_id", "lp_books.id"],
            name="fk_lp_run_artifact_book_document",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["book_revision_id", "book_id"],
            ["lp_book_revision.id", "lp_book_revision.book_id"],
            name="fk_lp_run_artifact_revision_book",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["document_id", "study_plan_version_id"],
            ["lp_study_plans.document_id", "lp_study_plans.id"],
            name="fk_lp_run_artifact_plan_document",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("processing_run_id", name="uq_lp_run_artifact_run"),
        UniqueConstraint(
            "processing_run_id",
            "book_revision_id",
            "study_plan_version_id",
            name="uq_lp_run_artifact_revision_plan",
        ),
        UniqueConstraint(
            "processing_run_id", "book_revision_id", name="uq_lp_run_artifact_revision"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    processing_run_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    canonical_source_snapshot_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    book_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    book_revision_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    study_plan_version_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    selected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
