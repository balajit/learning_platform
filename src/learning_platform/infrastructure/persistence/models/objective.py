"""ORM models for stable learning objectives and associations."""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from learning_platform.infrastructure.persistence.models.base import Base, JsonType


class LearningObjectiveRow(Base):
    """A stable, measurable learning objective."""

    __tablename__ = "lp_learning_objectives"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    revision_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_document_revisions.id", ondelete="CASCADE"), index=True
    )
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    action_verb: Mapped[str | None] = mapped_column(String(64), nullable=True)
    taxonomy_level: Mapped[str | None] = mapped_column(String(32), nullable=True)
    success_criterion_json: Mapped[dict[str, object] | None] = mapped_column(
        JsonType, name="success_criterion", nullable=True
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft")
    origin: Mapped[str] = mapped_column(String(24), nullable=False, default="pipeline")
    source_node_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    metadata_json: Mapped[dict[str, object] | None] = mapped_column(JsonType, name="metadata")


class LearningUnitObjectiveRow(Base):
    """Ordered association between a unit and a stable objective."""

    __tablename__ = "lp_learning_unit_objectives"
    __table_args__ = (UniqueConstraint("unit_id", "display_order", name="uq_lp_unit_objective_order"),)

    unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_learning_units.id", ondelete="CASCADE"), primary_key=True
    )
    objective_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lp_learning_objectives.id", ondelete="CASCADE"), primary_key=True
    )
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    association_role: Mapped[str] = mapped_column(String(32), nullable=False, default="primary")
