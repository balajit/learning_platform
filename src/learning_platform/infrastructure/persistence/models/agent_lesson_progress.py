from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from learning_platform.infrastructure.persistence.models.base import Base


class AgentLessonProgressRow(Base):
    """Orchestrator progress for one agent run and revision-scoped Book node.

    Each row identifies the exact revision and stable structural-node key.
    """

    __tablename__ = "lp_agent_lesson_progress"
    __table_args__ = (
        UniqueConstraint(
            "agent_process_id",
            "book_revision_id",
            "book_structure_node_key",
            name="uq_agent_progress_revision_node",
        ),
        Index(
            "ix_lp_agent_lesson_progress_revision_node",
            "agent_process_id",
            "book_revision_id",
            "book_structure_node_key",
        ),
        ForeignKeyConstraint(
            ["agent_process_id", "book_revision_id"],
            ["lp_agent_process.id", "lp_agent_process.book_revision_id"],
            name="fk_agent_progress_process_revision",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["book_revision_id", "book_structure_node_key"],
            ["lp_book_structure_node.book_revision_id", "lp_book_structure_node.stable_key"],
            name="fk_agent_progress_revision_node",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["processing_run_id"],
            ["lp_document_processing_run.id"],
            name="fk_lp_agent_lesson_progress_run",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["agent_process_id", "processing_run_id", "book_revision_id"],
            [
                "lp_agent_process.id",
                "lp_agent_process.processing_run_id",
                "lp_agent_process.book_revision_id",
            ],
            name="fk_lp_agent_lesson_progress_process_run_revision",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    agent_process_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    processing_run_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    document_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    book_revision_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    book_structure_node_key: Mapped[str] = mapped_column(String(512), nullable=False)
    # pending | completed | failed
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    missing_agents: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON list
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
