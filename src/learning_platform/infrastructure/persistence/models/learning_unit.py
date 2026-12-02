"""ORM model for learning units."""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, ForeignKeyConstraint, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from learning_platform.infrastructure.persistence.models.base import Base, JsonType


class LearningUnitRow(Base):
    """A persisted learning unit."""

    __tablename__ = "lp_learning_units"
    __table_args__ = (
        UniqueConstraint("identity_id", "id", name="uq_lp_learning_units_identity_version"),
        UniqueConstraint("id", "processing_run_id", name="uq_lp_learning_units_id_run"),
        ForeignKeyConstraint(
            ["document_id", "processing_run_id"],
            ["lp_document_processing_run.document_id", "lp_document_processing_run.id"],
            name="fk_lp_learning_units_run_document",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["parent_id", "processing_run_id"],
            ["lp_learning_units.id", "lp_learning_units.processing_run_id"],
            name="fk_lp_learning_units_parent_version_run",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_documents.id", ondelete="RESTRICT"), index=True
    )
    identity_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_learning_unit_identity.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    processing_run_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    unit_type: Mapped[str] = mapped_column(String(32))
    title: Mapped[str] = mapped_column(String(512), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    difficulty: Mapped[str] = mapped_column(String(32), default="basic")
    estimated_study_time_minutes: Mapped[int] = mapped_column(default=0)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lp_learning_units.id", ondelete="RESTRICT"), nullable=True, index=True
    )

    learning_objectives_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="learning_objectives", nullable=True
    )
    content_references_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="content_references", nullable=True
    )
    definitions_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="definitions", nullable=True
    )
    examples_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="examples", nullable=True
    )
    figures_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="figures", nullable=True
    )
    tables_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="tables", nullable=True
    )
    equations_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="equations", nullable=True
    )
    exercises_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="exercises", nullable=True
    )
    source_node_ids_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="source_node_ids", nullable=True
    )
    children_ids_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="children_ids", nullable=True
    )
    prerequisite_ids_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="prerequisite_ids", nullable=True
    )
    metadata_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="metadata", nullable=True
    )
