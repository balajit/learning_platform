from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from learning_platform.infrastructure.persistence.models.agent_process import AgentProcessRow
from learning_platform.infrastructure.persistence.repositories.base import BaseRepository
from learning_platform.infrastructure.persistence.repositories.book import BookRepository
from learning_platform.infrastructure.persistence.repositories.book_readiness_assessment import (
    BookReadinessAssessmentRepository,
)
from learning_platform.infrastructure.persistence.repositories.sequence import StudyPlanRepository
from learning_platform.models.book import (
    BookReadinessAssessment,
    BookRevision,
    LearningReadinessStatus,
)
from learning_platform.services.book_revision_readiness import (
    BOOK_READINESS_RULES_VERSION,
    study_plan_unit_set_digest,
    validate_book_revision_readiness,
)

_LOG = logging.getLogger(__name__)

MAX_RETRIES: int = 3
AGENT_PROCESS_LEASE_TTL = timedelta(minutes=5)
AGENT_PROCESS_LEASE_RENEW_INTERVAL = timedelta(seconds=30)


class AgentRevisionNotEligibleError(ValueError):
    """An agent job cannot consume a missing, stale, or non-ready tuple."""


class AgentProcessLeaseLostError(RuntimeError):
    """The worker no longer owns the persisted agent-job lease."""


class AgentProcessActiveConflictError(RuntimeError):
    """A different active job already owns the Book revision."""


class AgentProcessRepository(BaseRepository[AgentProcessRow]):
    model_class = AgentProcessRow

    async def database_now(self) -> datetime:
        """Return the database server's UTC lease clock.

        Lease decisions must not depend on the wall clock of whichever worker
        happens to execute a transition.  SQLite and PostgreSQL both expose
        ``CURRENT_TIMESTAMP`` as a UTC timestamp; SQLAlchemy normalizes the
        result to the model's timezone-naive UTC representation.
        """
        dialect = self._session.bind.dialect.name if self._session.bind is not None else ""
        clock = (
            func.strftime("%Y-%m-%d %H:%M:%f", "now")
            if dialect == "sqlite"
            else func.current_timestamp()
        )
        value = (await self._session.execute(select(clock))).scalar_one()
        if isinstance(value, str):
            value = datetime.fromisoformat(value)
        if value.tzinfo is not None:
            value = value.astimezone(timezone.utc).replace(tzinfo=None)
        return value

    async def require_ready_current_assessment(
        self,
        document_id: UUID,
        book_revision_id: UUID | None,
        study_plan_version_id: UUID | None,
        readiness_assessment_id: UUID | None,
        processing_run_id: UUID | None = None,
    ) -> tuple[BookRevision, BookReadinessAssessment]:
        """Validate the exact current run/revision/plan/assessment tuple."""
        if (
            book_revision_id is None
            or study_plan_version_id is None
            or readiness_assessment_id is None
        ):
            raise AgentRevisionNotEligibleError(
                "Agent jobs require Book revision, StudyPlan version, and readiness assessment IDs"
            )

        assessment_repository = BookReadinessAssessmentRepository(self._session)
        assessment = await assessment_repository.find_by_id(readiness_assessment_id)
        if assessment is None:
            raise AgentRevisionNotEligibleError(
                f"Readiness assessment {readiness_assessment_id} does not exist"
            )
        resolved_run_id = processing_run_id or assessment.processing_run_id
        if resolved_run_id is None or assessment.processing_run_id != resolved_run_id:
            raise AgentRevisionNotEligibleError(
                "A READY readiness assessment must reference its ProcessingRun"
            )

        current_artifact = await assessment_repository.find_current_run_artifact(document_id)
        if (
            current_artifact is None
            or current_artifact.processing_run_id != resolved_run_id
            or current_artifact.book_revision_id != book_revision_id
            or current_artifact.study_plan_version_id != study_plan_version_id
        ):
            raise AgentRevisionNotEligibleError(
                "Pinned ProcessingRun/revision/StudyPlan tuple is not the current run artifact"
            )

        book_repo = BookRepository(self._session)
        revision = await book_repo.find_revision_by_id(book_revision_id)
        if revision is None:
            raise AgentRevisionNotEligibleError(f"Book revision {book_revision_id} does not exist")
        if revision.manifest.source_document_id != document_id:
            raise AgentRevisionNotEligibleError(
                f"Book revision {book_revision_id} does not belong to document {document_id}"
            )

        current = await book_repo.find_current_revision_by_document(document_id)
        if current is None or current.id != book_revision_id or not revision.is_current:
            raise AgentRevisionNotEligibleError(
                f"Book revision {book_revision_id} is not the current revision for document "
                f"{document_id}"
            )

        plan = await StudyPlanRepository(self._session).find_by_version(study_plan_version_id)
        if plan is None or plan.id != study_plan_version_id:
            raise AgentRevisionNotEligibleError(
                f"StudyPlan version {study_plan_version_id} does not exist for the current run"
            )

        plan_unit_ids = [lesson.unit_id for lesson in plan.lessons]
        unit_set_digest = study_plan_unit_set_digest(plan.id, plan_unit_ids)
        if (
            assessment.book_revision_id != book_revision_id
            or assessment.processing_run_id != resolved_run_id
            or assessment.study_plan_version_id != study_plan_version_id
            or assessment.unit_set_digest != unit_set_digest
        ):
            raise AgentRevisionNotEligibleError(
                "Readiness assessment does not match the pinned Book revision and StudyPlan version"
            )
        if assessment.rules_version != BOOK_READINESS_RULES_VERSION:
            raise AgentRevisionNotEligibleError(
                f"Readiness assessment uses unsupported rules version {assessment.rules_version}"
            )
        current_assessment = await assessment_repository.find_by_key(
            resolved_run_id,
            book_revision_id,
            study_plan_version_id,
            unit_set_digest,
            BOOK_READINESS_RULES_VERSION,
        )
        if current_assessment is None or current_assessment.id != readiness_assessment_id:
            raise AgentRevisionNotEligibleError(
                f"Readiness assessment {readiness_assessment_id} is not the current exact assessment"
            )
        if assessment.readiness.learning_readiness != LearningReadinessStatus.READY:
            raise AgentRevisionNotEligibleError(
                f"Readiness assessment {readiness_assessment_id} has status "
                f"{assessment.readiness.learning_readiness.value}, not READY"
            )

        verified = validate_book_revision_readiness(
            revision,
            processing_run_id=resolved_run_id,
            study_plan_version_id=study_plan_version_id,
            study_plan_unit_ids=plan_unit_ids,
            eligible_learning_unit_ids=revision.manifest.eligible_learning_unit_ids,
            assembly_status=assessment.readiness.assembly_status,
            rules_version=assessment.rules_version,
        )
        if (
            verified.readiness.learning_readiness != LearningReadinessStatus.READY
            or verified.id != assessment.id
            or verified.processing_run_id != assessment.processing_run_id
            or verified.unit_set_digest != assessment.unit_set_digest
            or verified.rules_version != assessment.rules_version
            or verified.readiness != assessment.readiness
            or verified.validation_report != assessment.validation_report
        ):
            raise AgentRevisionNotEligibleError(
                f"Pinned readiness assessment {readiness_assessment_id} no longer validates"
            )
        return revision, assessment

    async def find_by_readiness_tuple(
        self,
        processing_run_id: UUID,
        book_revision_id: UUID,
        study_plan_version_id: UUID,
        readiness_assessment_id: UUID,
    ) -> AgentProcessRow | None:
        statement = select(AgentProcessRow).where(
            AgentProcessRow.processing_run_id == processing_run_id,
            AgentProcessRow.book_revision_id == book_revision_id,
            AgentProcessRow.study_plan_version_id == study_plan_version_id,
            AgentProcessRow.readiness_assessment_id == readiness_assessment_id,
        )
        return (await self._session.execute(statement)).scalars().first()

    async def find_active_by_revision(self, book_revision_id: UUID) -> AgentProcessRow | None:
        statement = (
            select(AgentProcessRow)
            .where(
                AgentProcessRow.book_revision_id == book_revision_id,
                AgentProcessRow.status.in_(("pending", "processing")),
            )
            .order_by(AgentProcessRow.created_at.asc(), AgentProcessRow.id.asc())
            .limit(1)
        )
        return (await self._session.execute(statement)).scalars().first()

    async def find_by_document_id(self, document_id: UUID) -> AgentProcessRow | None:
        stmt = select(AgentProcessRow).where(AgentProcessRow.document_id == document_id)
        return (await self._session.execute(stmt)).scalars().first()

    async def find_pending(self, limit: int = 10) -> list[AgentProcessRow]:
        stmt = (
            select(AgentProcessRow)
            .where(AgentProcessRow.status == "pending")
            .order_by(AgentProcessRow.created_at.asc(), AgentProcessRow.id.asc())
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def create_entry(
        self,
        document_id: UUID,
        book_revision_id: UUID | None = None,
        study_plan_version_id: UUID | None = None,
        readiness_assessment_id: UUID | None = None,
        processing_run_id: UUID | None = None,
        document_process_id: UUID | None = None,
    ) -> AgentProcessRow:
        """Create or reuse one job pinned to a validated exact readiness tuple.

        Nullable parameters preserve a clear domain error for legacy callers;
        persisted tuple columns are all non-nullable.
        """
        revision, assessment = await self.require_ready_current_assessment(
            document_id,
            book_revision_id,
            study_plan_version_id,
            readiness_assessment_id,
            processing_run_id,
        )
        if assessment.processing_run_id is None:
            raise AgentRevisionNotEligibleError(
                "Agent jobs require a run-scoped readiness assessment"
            )
        pinned_plan_version_id = assessment.study_plan_version_id
        if pinned_plan_version_id is None:
            raise AgentRevisionNotEligibleError(
                "A READY readiness assessment must pin a StudyPlan version"
            )
        existing = await self.find_by_readiness_tuple(
            assessment.processing_run_id,
            revision.id,
            pinned_plan_version_id,
            assessment.id,
        )
        if existing is not None:
            return existing
        active = await self.find_active_by_revision(revision.id)
        if active is not None:
            raise AgentProcessActiveConflictError(
                f"Book revision {revision.id} already has active agent process {active.id} "
                f"for readiness tuple ({active.processing_run_id}, {active.study_plan_version_id}, "
                f"{active.readiness_assessment_id})"
            )
        row = AgentProcessRow(
            document_id=document_id,
            document_process_id=document_process_id,
            processing_run_id=assessment.processing_run_id,
            book_revision_id=revision.id,
            study_plan_version_id=pinned_plan_version_id,
            readiness_assessment_id=assessment.id,
            status="pending",
            retry_count=0,
            max_retries=MAX_RETRIES,
        )
        try:
            async with self._session.begin_nested():
                self._session.add(row)
                await self._session.flush()
        except IntegrityError as exc:
            existing = await self.find_by_readiness_tuple(
                assessment.processing_run_id,
                revision.id,
                pinned_plan_version_id,
                assessment.id,
            )
            if existing is None:
                active = await self.find_active_by_revision(revision.id)
                if active is not None:
                    raise AgentProcessActiveConflictError(
                        f"Book revision {revision.id} already has active agent process {active.id} "
                        f"for readiness tuple ({active.processing_run_id}, "
                        f"{active.study_plan_version_id}, {active.readiness_assessment_id})"
                    ) from exc
                raise
            return existing
        _LOG.info(
            "Created agent_process entry: document_id=%s book_revision_id=%s "
            "study_plan_version_id=%s readiness_assessment_id=%s document_process_id=%s id=%s",
            document_id,
            revision.id,
            assessment.study_plan_version_id,
            assessment.id,
            document_process_id,
            row.id,
        )
        return row

    async def reset_entry(
        self, row: AgentProcessRow, document_process_id: UUID | None = None
    ) -> None:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        values: dict[str, object] = {
            "status": "pending",
            "retry_count": 0,
            "error_message": None,
            "lease_owner_id": None,
            "lease_token": None,
            "lease_expires_at": None,
            "updated_at": now,
        }
        if document_process_id is not None:
            values["document_process_id"] = document_process_id
        result = await self._session.execute(
            update(AgentProcessRow)
            .where(
                AgentProcessRow.id == row.id,
                AgentProcessRow.status.in_(("pending", "failed", "cancelled")),
            )
            .values(**values)
        )
        if result.rowcount != 1:
            raise AgentProcessLeaseLostError(
                f"Cannot reset active or missing agent process {row.id}"
            )
        row.status = "pending"
        row.retry_count = 0
        row.error_message = None
        row.lease_owner_id = None
        row.lease_token = None
        row.lease_expires_at = None
        row.updated_at = now
        if document_process_id is not None:
            row.document_process_id = document_process_id
        await self._session.flush()
        _LOG.info(
            "Reset agent_process entry: document_id=%s document_process_id=%s id=%s",
            row.document_id,
            row.document_process_id,
        )

    async def claim_pending(
        self,
        row: AgentProcessRow,
        lease_owner_id: UUID,
        lease_token: UUID,
        lease_expires_at: datetime,
        now: datetime | None = None,
    ) -> bool:
        """Atomically claim one pending job with a new fenced lease."""
        now = now or await self.database_now()
        result = await self._session.execute(
            update(AgentProcessRow)
            .where(
                AgentProcessRow.id == row.id,
                AgentProcessRow.status == "pending",
                AgentProcessRow.lease_owner_id.is_(None),
                AgentProcessRow.lease_token.is_(None),
                AgentProcessRow.lease_expires_at.is_(None),
            )
            .values(
                status="processing",
                lease_owner_id=lease_owner_id,
                lease_token=lease_token,
                lease_expires_at=lease_expires_at,
                updated_at=now,
            )
        )
        if result.rowcount != 1:
            return False
        row.status = "processing"
        row.lease_owner_id = lease_owner_id
        row.lease_token = lease_token
        row.lease_expires_at = lease_expires_at
        row.updated_at = now
        await self._session.flush()
        return True

    async def renew_claim(
        self,
        process_id: UUID,
        lease_owner_id: UUID,
        lease_token: UUID,
        lease_expires_at: datetime,
        now: datetime | None = None,
    ) -> bool:
        """Extend a still-live lease only for its exact owner and token."""
        now = now or await self.database_now()
        result = await self._session.execute(
            update(AgentProcessRow)
            .where(
                AgentProcessRow.id == process_id,
                AgentProcessRow.status == "processing",
                AgentProcessRow.lease_owner_id == lease_owner_id,
                AgentProcessRow.lease_token == lease_token,
                AgentProcessRow.lease_expires_at > now,
            )
            .values(lease_expires_at=lease_expires_at, updated_at=now)
        )
        return result.rowcount == 1

    async def mark_failed(self, row: AgentProcessRow, error_message: str) -> None:
        """Fail a pending job before claim; processing jobs require a lease token."""
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        result = await self._session.execute(
            update(AgentProcessRow)
            .where(AgentProcessRow.id == row.id, AgentProcessRow.status == "pending")
            .values(status="failed", error_message=error_message, updated_at=now)
        )
        if result.rowcount == 1:
            row.status = "failed"
            row.error_message = error_message
            row.updated_at = now
            await self._session.flush()

    async def mark_completed_claim(
        self,
        process_id: UUID,
        lease_owner_id: UUID,
        lease_token: UUID,
        now: datetime | None = None,
    ) -> bool:
        """Complete only the current, unexpired lease; safe to share output transaction."""
        now = now or await self.database_now()
        result = await self._session.execute(
            update(AgentProcessRow)
            .where(
                AgentProcessRow.id == process_id,
                AgentProcessRow.status == "processing",
                AgentProcessRow.lease_owner_id == lease_owner_id,
                AgentProcessRow.lease_token == lease_token,
                AgentProcessRow.lease_expires_at > now,
            )
            .values(
                status="completed",
                lease_owner_id=None,
                lease_token=None,
                lease_expires_at=None,
                updated_at=now,
            )
        )
        return result.rowcount == 1

    async def mark_failed_claim(
        self,
        process_id: UUID,
        lease_owner_id: UUID,
        lease_token: UUID,
        error_message: str,
        now: datetime | None = None,
    ) -> bool:
        """Fail only the current, unexpired lease."""
        now = now or await self.database_now()
        result = await self._session.execute(
            update(AgentProcessRow)
            .where(
                AgentProcessRow.id == process_id,
                AgentProcessRow.status == "processing",
                AgentProcessRow.lease_owner_id == lease_owner_id,
                AgentProcessRow.lease_token == lease_token,
                AgentProcessRow.lease_expires_at > now,
            )
            .values(
                status="failed",
                error_message=error_message,
                lease_owner_id=None,
                lease_token=None,
                lease_expires_at=None,
                updated_at=now,
            )
        )
        return result.rowcount == 1

    async def mark_retry_claim(
        self,
        process_id: UUID,
        lease_owner_id: UUID,
        lease_token: UUID,
        error_message: str,
        now: datetime | None = None,
    ) -> bool:
        """Return a current lease to pending and release ownership atomically."""
        now = now or await self.database_now()
        result = await self._session.execute(
            update(AgentProcessRow)
            .where(
                AgentProcessRow.id == process_id,
                AgentProcessRow.status == "processing",
                AgentProcessRow.lease_owner_id == lease_owner_id,
                AgentProcessRow.lease_token == lease_token,
                AgentProcessRow.lease_expires_at > now,
            )
            .values(
                status="pending",
                retry_count=AgentProcessRow.retry_count + 1,
                error_message=error_message,
                lease_owner_id=None,
                lease_token=None,
                lease_expires_at=None,
                updated_at=now,
            )
        )
        return result.rowcount == 1

    async def find_expired_processing(
        self, now: datetime | None = None, limit: int = 100
    ) -> list[AgentProcessRow]:
        now = now or await self.database_now()
        stmt = (
            select(AgentProcessRow)
            .where(
                AgentProcessRow.status == "processing",
                AgentProcessRow.lease_expires_at <= now,
            )
            .order_by(AgentProcessRow.created_at.asc(), AgentProcessRow.id.asc())
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def reclaim_expired_processing(
        self,
        row: AgentProcessRow,
        message: str,
        now: datetime | None = None,
    ) -> bool:
        """Reclaim only the exact persisted lease after its expiry."""
        now = now or await self.database_now()
        if row.lease_owner_id is None or row.lease_token is None:
            raise AgentProcessLeaseLostError(
                f"Processing agent process {row.id} has no lease identity"
            )
        failed = row.retry_count + 1 >= row.max_retries
        values: dict[str, object] = {
            "status": "failed" if failed else "pending",
            "error_message": message,
            "lease_owner_id": None,
            "lease_token": None,
            "lease_expires_at": None,
            "updated_at": now,
        }
        if not failed:
            values["retry_count"] = AgentProcessRow.retry_count + 1
        result = await self._session.execute(
            update(AgentProcessRow)
            .where(
                AgentProcessRow.id == row.id,
                AgentProcessRow.status == "processing",
                AgentProcessRow.lease_owner_id == row.lease_owner_id,
                AgentProcessRow.lease_token == row.lease_token,
                AgentProcessRow.lease_expires_at <= now,
            )
            .values(**values)
        )
        return result.rowcount == 1

    async def mark_cancelled(self, row: AgentProcessRow, reason: str) -> None:
        """Mark a row as cancelled (superseded by a newer run for the same document)."""
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        result = await self._session.execute(
            update(AgentProcessRow)
            .where(AgentProcessRow.id == row.id, AgentProcessRow.status == "pending")
            .values(status="cancelled", error_message=reason, updated_at=now)
        )
        if result.rowcount == 1:
            row.status = "cancelled"
            row.error_message = reason
            row.updated_at = now
            await self._session.flush()

    async def find_latest_id_by_document_id(self, document_id: UUID) -> UUID | None:
        """Return the most recently enqueued run ID for a document."""
        stmt = (
            select(AgentProcessRow.id)
            .where(AgentProcessRow.document_id == document_id)
            .order_by(AgentProcessRow.created_at.desc(), AgentProcessRow.id.desc())
            .limit(1)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def cancel_superseded(self, document_id: UUID, keep_id: UUID) -> int:
        """Cancel all pending rows for document_id except ``keep_id``.

        Returns the number of rows cancelled.
        """
        stmt = (
            update(AgentProcessRow)
            .where(
                AgentProcessRow.document_id == document_id,
                AgentProcessRow.id != keep_id,
                AgentProcessRow.status == "pending",
            )
            .values(
                status="cancelled",
                error_message="Superseded by a newer run for the same document",
                updated_at=datetime.now(timezone.utc).replace(tzinfo=None),
            )
        )
        result = await self._session.execute(stmt)
        await self._session.flush()
        count: int = result.rowcount  # type: ignore[assignment]
        if count:
            _LOG.info(
                "Cancelled %d superseded agent_process row(s) for document %s",
                count,
                document_id,
            )
        return count
