"""Domain identity and lifecycle for one append-only processing run."""

from __future__ import annotations

from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class ProcessingRunStatus(StrEnum):
    """Lifecycle states of a durable processing run."""

    CREATED = "created"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    PUBLISHED = "published"
    SUPERSEDED = "superseded"


class ProcessingRun(BaseModel):
    """Immutable run identity with explicit, validated lifecycle transitions.

    Identity fields cannot be mutated. ``transition_to`` creates a new value,
    so status changes never rewrite the identity or sequence of a run.
    """

    model_config = ConfigDict(frozen=True)

    processing_run_id: UUID = Field(default_factory=uuid4)
    document_id: UUID
    run_sequence: int = Field(gt=0)
    expected_current_run_id: UUID | None = None
    status: ProcessingRunStatus = ProcessingRunStatus.CREATED

    def transition_to(self, status: ProcessingRunStatus) -> ProcessingRun:
        """Return this run in *status* if the lifecycle transition is valid."""
        allowed = {
            ProcessingRunStatus.CREATED: {ProcessingRunStatus.RUNNING, ProcessingRunStatus.FAILED},
            ProcessingRunStatus.RUNNING: {ProcessingRunStatus.COMPLETED, ProcessingRunStatus.FAILED},
            ProcessingRunStatus.COMPLETED: {
                ProcessingRunStatus.PUBLISHED,
                ProcessingRunStatus.SUPERSEDED,
            },
            ProcessingRunStatus.FAILED: set(),
            ProcessingRunStatus.PUBLISHED: set(),
            ProcessingRunStatus.SUPERSEDED: set(),
        }
        if status not in allowed[self.status]:
            raise ValueError(f"Invalid ProcessingRun transition: {self.status} -> {status}")
        return self.model_copy(update={"status": status})
