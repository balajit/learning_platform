"""Repository for durable document processing runs and publication pointers."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import func, select, update

from learning_platform.infrastructure.persistence.models.book import BookRow
from learning_platform.infrastructure.persistence.models.book_readiness_assessment import (
    BookReadinessAssessmentRow,
)
from learning_platform.infrastructure.persistence.models.book_revision import BookRevisionRow
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    CanonicalSourceSnapshotRow,
    DocumentCurrentRunRow,
    DocumentProcessingRunArtifactRow,
    DocumentProcessingRunRow,
    DocumentProcessingRunUnitRow,
)
from learning_platform.infrastructure.persistence.models.sequence import StudyPlanRow

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class ProcessingRunRepository:
    """Persist run history and atomically publish a document's current run.

    Methods flush changes but never commit; the caller owns transaction scope.
    Queue attempts intentionally have no identity in this repository: each call
    to :meth:`create_run` allocates an independent durable processing-run ID.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_run(
        self,
        document_id: UUID,
        *,
        input_digest: str | None = None,
        source_digest: str | None = None,
        source_archive_id: str | None = None,
        provenance_json: dict[str, object] | None = None,
        detail_json: dict[str, object] | None = None,
    ) -> DocumentProcessingRunRow:
        """Create a queued run with a locked, per-document sequence allocation."""
        await self._lock_document(document_id)
        current = await self._current_pointer(document_id)
        max_sequence = await self._session.scalar(
            select(func.max(DocumentProcessingRunRow.run_sequence)).where(
                DocumentProcessingRunRow.document_id == document_id
            )
        )
        row = DocumentProcessingRunRow(
            id=uuid4(),
            document_id=document_id,
            run_sequence=(max_sequence or 0) + 1,
            status="queued",
            expected_current_run_id=current.processing_run_id if current is not None else None,
            input_digest=input_digest,
            source_digest=source_digest,
            source_archive_id=source_archive_id,
            provenance_json=provenance_json or {},
            detail_json=detail_json or {},
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def find_run(self, processing_run_id: UUID) -> DocumentProcessingRunRow | None:
        """Find a durable run by its independent processing-run ID."""
        return await self._session.get(DocumentProcessingRunRow, processing_run_id)

    async def find_current_pointer(self, document_id: UUID) -> DocumentCurrentRunRow | None:
        """Return the published pointer row for a document, if any."""
        return await self._current_pointer(document_id)

    async def find_current_run(self, document_id: UUID) -> DocumentProcessingRunRow | None:
        """Return the run selected by the document's current-run pointer."""
        pointer = await self._current_pointer(document_id)
        if pointer is None:
            return None
        return await self._session.get(DocumentProcessingRunRow, pointer.processing_run_id)

    async def transition_run(
        self, processing_run_id: UUID, target_status: str
    ) -> DocumentProcessingRunRow:
        """Move a queued run to running or a running run to completed."""
        row = await self._require_run(processing_run_id)
        if target_status == "completed":
            await self._lock_document(row.document_id)
            row = await self._require_run(processing_run_id)
        if target_status == row.status:
            return row
        now = datetime.now(UTC)
        if target_status == "running" and row.status == "queued":
            row.status = "running"
            row.started_at = now
        elif target_status == "completed" and row.status == "running":
            row.status = "completed"
            row.completed_at = now
        else:
            raise ValueError(f"Invalid processing-run transition: {row.status} -> {target_status}")
        await self._session.flush()
        return row

    async def fail_run(self, processing_run_id: UUID) -> DocumentProcessingRunRow:
        """Fail a queued or running run without touching the current pointer."""
        row = await self._require_run(processing_run_id)
        await self._lock_document(row.document_id)
        row = await self._require_run(processing_run_id)
        if row.status == "failed":
            return row
        if row.status not in {"queued", "running"}:
            raise ValueError(f"Cannot fail processing run in state {row.status}")
        row.status = "failed"
        row.completed_at = datetime.now(UTC)
        await self._session.flush()
        return row

    async def supersede_run(self, processing_run_id: UUID) -> DocumentProcessingRunRow:
        """Mark a completed, unpublished candidate as superseded."""
        row = await self._require_run(processing_run_id)
        await self._lock_document(row.document_id)
        row = await self._require_run(processing_run_id)
        if row.status == "superseded":
            return row
        if row.status != "completed":
            raise ValueError(f"Cannot supersede processing run in state {row.status}")
        current = await self._current_pointer(row.document_id)
        if current is not None and current.processing_run_id == row.id:
            raise ValueError("Cannot supersede the document's current processing run")
        row.status = "superseded"
        row.completed_at = row.completed_at or datetime.now(UTC)
        await self._session.flush()
        return row

    async def add_unit_selection(
        self,
        processing_run_id: UUID,
        identity_id: UUID,
        learning_unit_version_id: UUID,
    ) -> DocumentProcessingRunUnitRow:
        """Record an exact logical-unit/version selection for a run."""
        await self._require_run(processing_run_id)
        row = DocumentProcessingRunUnitRow(
            processing_run_id=processing_run_id,
            identity_id=identity_id,
            learning_unit_version_id=learning_unit_version_id,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def create_source_snapshot(
        self,
        processing_run_id: UUID,
        *,
        source: str,
        title: str,
        source_digest: str,
        source_type: str | None = None,
        metadata_json: dict[str, object] | None = None,
        nodes_json: dict[str, object] | None = None,
        source_archive_id: str | None = None,
    ) -> CanonicalSourceSnapshotRow:
        """Persist the immutable canonical source captured for a run."""
        run = await self._require_run(processing_run_id)
        row = CanonicalSourceSnapshotRow(
            id=uuid4(),
            document_id=run.document_id,
            processing_run_id=run.id,
            source=source,
            source_type=source_type,
            title=title,
            metadata_json=metadata_json,
            nodes_json=nodes_json,
            source_digest=source_digest,
            source_archive_id=source_archive_id,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def select_artifact(
        self,
        processing_run_id: UUID,
        canonical_source_snapshot_id: UUID,
        *,
        book_id: UUID | None = None,
        book_revision_id: UUID | None = None,
        study_plan_version_id: UUID | None = None,
    ) -> DocumentProcessingRunArtifactRow:
        """Upsert the run's candidate artifact selection until it is frozen.

        Repeated calls update the same per-run row, allowing source-only, plan,
        and final Book revision selections to be staged while the run is active.
        Assessment references and run completion freeze the tuple; an unchanged
        selection remains idempotent after that point.
        """
        run = await self._require_run(processing_run_id)
        await self._lock_document(run.document_id)
        run = await self._require_run(processing_run_id)
        snapshot = await self._session.get(CanonicalSourceSnapshotRow, canonical_source_snapshot_id)
        if (
            snapshot is None
            or snapshot.processing_run_id != run.id
            or snapshot.document_id != run.document_id
        ):
            raise ValueError("Source snapshot does not belong to this processing run")
        if (book_id is None) != (book_revision_id is None):
            raise ValueError("book_id and book_revision_id must be selected together")

        existing = await self._session.scalar(
            select(DocumentProcessingRunArtifactRow)
            .where(DocumentProcessingRunArtifactRow.processing_run_id == run.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        selected_book_id = book_id if book_id is not None else (
            existing.book_id if existing is not None else None
        )
        selected_revision_id = book_revision_id if book_revision_id is not None else (
            existing.book_revision_id if existing is not None else None
        )
        selected_plan_id = study_plan_version_id if study_plan_version_id is not None else (
            existing.study_plan_version_id if existing is not None else None
        )

        if selected_book_id is not None:
            owns_book = await self._session.scalar(
                select(BookRow.id).where(
                    BookRow.id == selected_book_id,
                    BookRow.document_id == run.document_id,
                )
            )
            owns_revision = await self._session.scalar(
                select(BookRevisionRow.id).where(
                    BookRevisionRow.id == selected_revision_id,
                    BookRevisionRow.book_id == selected_book_id,
                )
            )
            if owns_book is None or owns_revision is None:
                raise ValueError("Selected book revision does not belong to this document and book")
        if selected_plan_id is not None:
            owns_plan = await self._session.scalar(
                select(StudyPlanRow.id).where(
                    StudyPlanRow.id == selected_plan_id,
                    StudyPlanRow.document_id == run.document_id,
                )
            )
            if owns_plan is None:
                raise ValueError("Selected study plan does not belong to this document")

        if (
            existing is not None
            and existing.canonical_source_snapshot_id == snapshot.id
            and existing.book_id == selected_book_id
            and existing.book_revision_id == selected_revision_id
            and existing.study_plan_version_id == selected_plan_id
        ):
            return existing

        has_assessment = await self._session.scalar(
            select(BookReadinessAssessmentRow.id)
            .where(BookReadinessAssessmentRow.processing_run_id == run.id)
            .limit(1)
        )
        if run.status == "completed" or has_assessment is not None:
            raise ValueError("Processing run artifact selection is frozen")
        if run.status not in {"queued", "running"}:
            raise ValueError(f"Cannot change artifacts for processing run in state {run.status}")

        if existing is None:
            existing = DocumentProcessingRunArtifactRow(
                id=uuid4(),
                document_id=run.document_id,
                processing_run_id=run.id,
                canonical_source_snapshot_id=snapshot.id,
                book_id=selected_book_id,
                book_revision_id=selected_revision_id,
                study_plan_version_id=selected_plan_id,
            )
            self._session.add(existing)
        else:
            existing.canonical_source_snapshot_id = snapshot.id
            existing.book_id = selected_book_id
            existing.book_revision_id = selected_revision_id
            existing.study_plan_version_id = selected_plan_id
            existing.selected_at = datetime.now(UTC)
        await self._session.flush()
        return existing

    async def publish_run(
        self, document_id: UUID, processing_run_id: UUID, *, sync_book_markers: bool = True
    ) -> bool:
        """Publish a completed candidate, returning false if its predecessor is stale.

        The document row lock serializes publishers on databases that support row
        locks. The conditional pointer update is the compare-and-swap guard. Both
        pointer, status, and retained current-marker mutations remain in the caller's
        single transaction.
        """
        await self._lock_document(document_id)
        run = await self._require_run(processing_run_id)
        if run.document_id != document_id:
            raise ValueError("Processing run belongs to a different document")

        current = await self._current_pointer(document_id)
        if current is not None and current.processing_run_id == run.id:
            if run.status == "published":
                return True
            raise ValueError("Current pointer refers to a run that is not published")
        if run.status != "completed":
            raise ValueError(f"Only completed processing runs can be published; found {run.status}")
        current_run_id = current.processing_run_id if current is not None else None
        if current_run_id != run.expected_current_run_id:
            await self._supersede_completed_row(run)
            return False

        artifact = await self._session.scalar(
            select(DocumentProcessingRunArtifactRow)
            .where(
                DocumentProcessingRunArtifactRow.processing_run_id == run.id
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if artifact is None:
            raise ValueError("Processing run must select an artifact before publication")

        now = datetime.now(UTC)
        if current is None:
            self._session.add(
                DocumentCurrentRunRow(
                    document_id=document_id,
                    processing_run_id=run.id,
                    published_at=now,
                )
            )
        else:
            result = await self._session.execute(
                update(DocumentCurrentRunRow)
                .where(
                    DocumentCurrentRunRow.document_id == document_id,
                    DocumentCurrentRunRow.processing_run_id == run.expected_current_run_id,
                )
                .values(processing_run_id=run.id, published_at=now)
            )
            if result.rowcount != 1:
                latest = await self._current_pointer(document_id)
                if latest is not None and latest.processing_run_id == run.id:
                    return True
                await self._supersede_completed_row(run)
                return False
        run.status = "published"
        await self._session.flush()

        from learning_platform.infrastructure.persistence.repositories.book import BookRepository
        from learning_platform.infrastructure.persistence.repositories.sequence import (
            StudyPlanRepository,
        )

        if sync_book_markers:
            await BookRepository(self._session).mark_current_revision_for_run(run.id)
        await StudyPlanRepository(self._session).mark_current_for_run(run.id)
        return True

    async def _lock_document(self, document_id: UUID) -> CanonicalDocumentRow:
        row = await self._session.scalar(
            select(CanonicalDocumentRow)
            .where(CanonicalDocumentRow.id == document_id)
            .with_for_update()
        )
        if row is None:
            raise ValueError(f"Document does not exist: {document_id}")
        return row

    async def _current_pointer(self, document_id: UUID) -> DocumentCurrentRunRow | None:
        return await self._session.scalar(
            select(DocumentCurrentRunRow)
            .where(DocumentCurrentRunRow.document_id == document_id)
            .execution_options(populate_existing=True)
        )

    async def _require_run(self, processing_run_id: UUID) -> DocumentProcessingRunRow:
        row = await self._session.scalar(
            select(DocumentProcessingRunRow)
            .where(DocumentProcessingRunRow.id == processing_run_id)
            .execution_options(populate_existing=True)
        )
        if row is None:
            raise ValueError(f"Processing run does not exist: {processing_run_id}")
        return row

    async def _supersede_completed_row(self, row: DocumentProcessingRunRow) -> None:
        row.status = "superseded"
        row.completed_at = row.completed_at or datetime.now(UTC)
        await self._session.flush()
