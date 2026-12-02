"""ORM model for knowledge graphs, graph nodes, and graph edges."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from learning_platform.infrastructure.persistence.models.base import Base, JsonType


class KnowledgeGraphRow(Base):
    """A persisted knowledge graph container."""

    __tablename__ = "lp_knowledge_graphs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id", "processing_run_id"],
            ["lp_document_processing_run.document_id", "lp_document_processing_run.id"],
            name="fk_lp_knowledge_graphs_processing_run_document",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "processing_run_id", name="uq_lp_knowledge_graphs_storage_id_run"),
        Index(
            "uq_lp_knowledge_graphs_legacy_semantic_id",
            "semantic_id",
            unique=True,
            postgresql_where=text("processing_run_id IS NULL"),
            sqlite_where=text("processing_run_id IS NULL"),
        ),
        Index(
            "uq_lp_knowledge_graphs_run_semantic_id",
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
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    metadata_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="metadata", nullable=True
    )


class GraphNodeRow(Base):
    """A persisted knowledge graph node."""

    __tablename__ = "lp_graph_nodes"
    __table_args__ = (
        UniqueConstraint("id", "processing_run_id", name="uq_lp_graph_nodes_storage_id_run"),
        UniqueConstraint(
            "graph_id", "id", "processing_run_id", name="uq_lp_graph_nodes_graph_storage_id_run"
        ),
        ForeignKeyConstraint(
            ["graph_id", "processing_run_id"],
            ["lp_knowledge_graphs.id", "lp_knowledge_graphs.processing_run_id"],
            name="fk_lp_graph_nodes_graph_run_storage",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["processing_run_id", "unit_id"],
            [
                "lp_document_processing_run_unit.processing_run_id",
                "lp_document_processing_run_unit.identity_id",
            ],
            name="fk_lp_graph_nodes_run_unit_identity",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["concept_id", "processing_run_id"],
            ["lp_concepts.id", "lp_concepts.processing_run_id"],
            name="fk_lp_graph_nodes_concept_run_storage",
            ondelete="RESTRICT",
        ),
        Index(
            "uq_lp_graph_nodes_legacy_semantic_id",
            "semantic_id",
            unique=True,
            postgresql_where=text("processing_run_id IS NULL"),
            sqlite_where=text("processing_run_id IS NULL"),
        ),
        Index(
            "uq_lp_graph_nodes_run_semantic_id",
            "processing_run_id",
            "semantic_id",
            unique=True,
            postgresql_where=text("processing_run_id IS NOT NULL"),
            sqlite_where=text("processing_run_id IS NOT NULL"),
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    semantic_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    graph_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_knowledge_graphs.id", ondelete="RESTRICT"), index=True
    )
    processing_run_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_document_processing_run.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    node_type: Mapped[str] = mapped_column(String(32), index=True)
    label: Mapped[str] = mapped_column(String(512), default="")
    unit_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_learning_unit_identity.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    concept_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_concepts.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    metadata_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="metadata", nullable=True
    )


class GraphEdgeRow(Base):
    """A persisted knowledge graph edge."""

    __tablename__ = "lp_graph_edges"
    __table_args__ = (
        UniqueConstraint("id", "processing_run_id", name="uq_lp_graph_edges_storage_id_run"),
        ForeignKeyConstraint(
            ["graph_id", "processing_run_id"],
            ["lp_knowledge_graphs.id", "lp_knowledge_graphs.processing_run_id"],
            name="fk_lp_graph_edges_graph_run_storage",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["graph_id", "source_node_id", "processing_run_id"],
            ["lp_graph_nodes.graph_id", "lp_graph_nodes.id", "lp_graph_nodes.processing_run_id"],
            name="fk_lp_graph_edges_source_node_run_storage",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["graph_id", "target_node_id", "processing_run_id"],
            ["lp_graph_nodes.graph_id", "lp_graph_nodes.id", "lp_graph_nodes.processing_run_id"],
            name="fk_lp_graph_edges_target_node_run_storage",
            ondelete="RESTRICT",
        ),
        Index(
            "uq_lp_graph_edges_legacy_semantic_id",
            "semantic_id",
            unique=True,
            postgresql_where=text("processing_run_id IS NULL"),
            sqlite_where=text("processing_run_id IS NULL"),
        ),
        Index(
            "uq_lp_graph_edges_run_semantic_id",
            "processing_run_id",
            "semantic_id",
            unique=True,
            postgresql_where=text("processing_run_id IS NOT NULL"),
            sqlite_where=text("processing_run_id IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    semantic_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    graph_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_knowledge_graphs.id", ondelete="RESTRICT"), index=True
    )
    processing_run_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_document_processing_run.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    source_node_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_graph_nodes.id", ondelete="RESTRICT"),
        index=True,
    )
    target_node_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_graph_nodes.id", ondelete="RESTRICT"),
        index=True,
    )
    edge_type: Mapped[str] = mapped_column(String(64), index=True)
    weight: Mapped[float] = mapped_column(Float, default=1.0)

    metadata_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="metadata", nullable=True
    )
