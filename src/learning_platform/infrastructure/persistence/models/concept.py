"""ORM model for concepts and concept relationships."""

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


class ConceptRow(Base):
    """A persisted concept."""

    __tablename__ = "lp_concepts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id", "processing_run_id"],
            ["lp_document_processing_run.document_id", "lp_document_processing_run.id"],
            name="fk_lp_concepts_processing_run_document",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "processing_run_id", name="uq_lp_concepts_storage_id_run"),
        Index(
            "uq_lp_concepts_legacy_semantic_id",
            "semantic_id",
            unique=True,
            postgresql_where=text("processing_run_id IS NULL"),
            sqlite_where=text("processing_run_id IS NULL"),
        ),
        Index(
            "uq_lp_concepts_run_semantic_id",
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
    name: Mapped[str] = mapped_column(String(256), index=True)
    category: Mapped[str] = mapped_column(String(64), index=True)
    importance: Mapped[float] = mapped_column(Float, default=0.0)
    mention_count: Mapped[int] = mapped_column(default=0)

    aliases_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="aliases", nullable=True
    )
    source_node_ids_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="source_node_ids", nullable=True
    )
    source_unit_ids_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="source_unit_ids", nullable=True
    )
    metadata_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="metadata", nullable=True
    )


class ConceptRelationshipRow(Base):
    """A persisted concept-to-concept relationship."""

    __tablename__ = "lp_concept_relationships"
    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id", "processing_run_id"],
            ["lp_document_processing_run.document_id", "lp_document_processing_run.id"],
            name="fk_lp_concept_relationships_processing_run_document",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["source_concept_id", "processing_run_id"],
            ["lp_concepts.id", "lp_concepts.processing_run_id"],
            name="fk_lp_concept_relationships_source_run_storage",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["target_concept_id", "processing_run_id"],
            ["lp_concepts.id", "lp_concepts.processing_run_id"],
            name="fk_lp_concept_relationships_target_run_storage",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "processing_run_id", name="uq_lp_concept_relationships_storage_id_run"),
        Index(
            "uq_lp_concept_relationships_legacy_semantic_id",
            "semantic_id",
            unique=True,
            postgresql_where=text("processing_run_id IS NULL"),
            sqlite_where=text("processing_run_id IS NULL"),
        ),
        Index(
            "uq_lp_concept_relationships_run_semantic_id",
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
    source_concept_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_concepts.id", ondelete="RESTRICT"),
        index=True,
    )
    target_concept_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_concepts.id", ondelete="RESTRICT"),
        index=True,
    )
    relation_type: Mapped[str] = mapped_column(String(64), index=True)
    weight: Mapped[float] = mapped_column(Float, default=1.0)

    metadata_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="metadata", nullable=True
    )
