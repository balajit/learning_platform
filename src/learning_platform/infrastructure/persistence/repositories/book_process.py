from __future__ import annotations

import logging
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select

from learning_platform.infrastructure.persistence.models.book_process import BookProcessRow
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.document_process import DocumentProcessRow
from learning_platform.infrastructure.persistence.repositories.base import BaseRepository
from learning_platform.infrastructure.persistence.repositories.processing_run import (
    ProcessingRunRepository,
)

_LOG = logging.getLogger(__name__)

MAX_RETRIES: int = 3


class BookProcessRepository(BaseRepository[BookProcessRow]):
    model_class = BookProcessRow

    async def find_by_document_id(self, document_id: UUID) -> BookProcessRow | None:
        stmt = select(BookProcessRow).where(BookProcessRow.document_id == document_id)
        return (await self._session.execute(stmt)).scalars().first()

    async def find_by_document_and_run(
        self, document_id: UUID, processing_run_id: UUID | None
    ) -> BookProcessRow | None:
        stmt = select(BookProcessRow).where(BookProcessRow.document_id == document_id)
        if processing_run_id is None:
            stmt = stmt.where(BookProcessRow.processing_run_id.is_(None))
        else:
            stmt = stmt.where(BookProcessRow.processing_run_id == processing_run_id)
        return (await self._session.execute(stmt)).scalars().first()

    async def ensure_entries_for_documents(
        self,
        book_doc_ids: set[UUID] | list[UUID],
        primary_doc_id: UUID,
        document_process_id: UUID | None,
    ) -> None:
        """Enqueue a book job per document (primary + partitions).

        Only the primary document links back to the originating
        ``document_process`` and its durable run. Jobs for another run are
        retained independently rather than being reset or reassigned.
        Caller owns the transaction (no commit here).
        """
        primary_doc_id = self._as_uuid(primary_doc_id, "primary_doc_id")
        process_id = (
            self._as_uuid(document_process_id, "document_process_id")
            if document_process_id is not None
            else None
        )
        primary_run_id: UUID | None = None
        if process_id is not None:
            process = await self._session.get(DocumentProcessRow, process_id)
            if process is None:
                raise ValueError(f"Document process does not exist: {process_id}")
            if process.document_id != primary_doc_id:
                raise ValueError("Document process belongs to a different primary document")
            process = await self._ensure_process_run(process)
            primary_run_id = process.processing_run_id

        for book_doc_id in book_doc_ids:
            book_doc_id = self._as_uuid(book_doc_id, "book_doc_id")
            proc_id_for_book = process_id if book_doc_id == primary_doc_id else None
            run_id_for_book = primary_run_id if book_doc_id == primary_doc_id else None
            existing = await self.find_by_document_and_run(book_doc_id, run_id_for_book)
            if existing is not None:
                await self.reset_entry(
                    existing,
                    document_process_id=proc_id_for_book,
                    processing_run_id=run_id_for_book,
                )
            else:
                await self.create_entry(
                    book_doc_id,
                    document_process_id=proc_id_for_book,
                    processing_run_id=run_id_for_book,
                )

    @staticmethod
    def _as_uuid(value: UUID | str, field: str) -> UUID:
        try:
            return value if isinstance(value, UUID) else UUID(str(value))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{field} must be a UUID") from exc

    async def _ensure_process_run(self, process: DocumentProcessRow) -> DocumentProcessRow:
        from learning_platform.infrastructure.persistence.repositories.document_process import (
            DocumentProcessRepository,
        )

        process = await DocumentProcessRepository(self._session)._ensure_row_run(process)
        if process.document_id is None or process.processing_run_id is None:
            raise ValueError("Document process has no durable document/run association")
        return process

    async def _validate_candidate(
        self,
        document_id: UUID | str,
        document_process_id: UUID | str | None,
        processing_run_id: UUID | str | None,
    ) -> tuple[UUID, UUID | None, UUID | None]:
        document_id = self._as_uuid(document_id, "document_id")
        process_id = (
            self._as_uuid(document_process_id, "document_process_id")
            if document_process_id is not None
            else None
        )
        run_id = (
            self._as_uuid(processing_run_id, "processing_run_id")
            if processing_run_id is not None
            else None
        )
        document = await self._session.get(CanonicalDocumentRow, document_id)
        if document is None:
            raise ValueError(f"Canonical document does not exist: {document_id}")

        if process_id is not None:
            process = await self._session.get(DocumentProcessRow, process_id)
            if process is None:
                raise ValueError(f"Document process does not exist: {process_id}")
            if process.document_id != document_id or process.abs_path != document.source:
                raise ValueError("Document process does not own this canonical document")
            process = await self._ensure_process_run(process)
            if run_id is not None and run_id != process.processing_run_id:
                raise ValueError("Processing run does not match the document process candidate")
            run_id = process.processing_run_id

        if run_id is not None:
            run = await ProcessingRunRepository(self._session).find_run(run_id)
            if run is None or run.document_id != document_id:
                raise ValueError("Processing run belongs to a different canonical document")
        return document_id, process_id, run_id

    async def find_pending(self, limit: int = 10) -> list[BookProcessRow]:
        stmt = (
            select(BookProcessRow)
            .where(BookProcessRow.status == "pending")
            .order_by(BookProcessRow.created_at.asc(), BookProcessRow.id.asc())
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def create_entry(
        self,
        document_id: UUID,
        document_process_id: UUID | None = None,
        *,
        processing_run_id: UUID | None = None,
    ) -> BookProcessRow:
        document_id, document_process_id, processing_run_id = await self._validate_candidate(
            document_id, document_process_id, processing_run_id
        )
        row = BookProcessRow(
            document_id=document_id,
            processing_run_id=processing_run_id,
            document_process_id=document_process_id,
            status="pending",
            retry_count=0,
            max_retries=MAX_RETRIES,
        )
        row = await self._session.merge(row)
        await self._session.flush()
        _LOG.info(
            "Created book_process entry: document_id=%s document_process_id=%s id=%s",
            document_id,
            document_process_id,
            row.id,
        )
        return row

    async def reset_entry(
        self,
        row: BookProcessRow,
        document_process_id: UUID | None = None,
        *,
        processing_run_id: UUID | None = None,
    ) -> None:
        row = await self._session.merge(row)
        document_id, process_id, run_id = await self._validate_candidate(
            row.document_id,
            document_process_id,
            processing_run_id if processing_run_id is not None else row.processing_run_id,
        )
        if row.document_id != document_id or row.processing_run_id != run_id:
            raise ValueError("Cannot reset a book process row for a different candidate run")
        row.status = "pending"
        row.retry_count = 0
        row.error_message = None
        if process_id is not None:
            row.document_process_id = process_id
        row.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
        await self._session.flush()
        _LOG.info(
            "Reset book_process entry: document_id=%s document_process_id=%s id=%s",
            row.document_id,
            row.document_process_id,
            row.id,
        )

    async def mark_processing(self, row: BookProcessRow) -> None:
        row = await self._session.merge(row)
        if row.processing_run_id is not None:
            await ProcessingRunRepository(self._session).transition_run(
                row.processing_run_id, "running"
            )
        row.status = "processing"
        row.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
        await self._session.flush()

    async def mark_completed(self, row: BookProcessRow) -> None:
        row = await self._session.merge(row)
        if row.processing_run_id is not None:
            repository = ProcessingRunRepository(self._session)
            run = await repository.find_run(row.processing_run_id)
            if run is None or run.document_id != row.document_id:
                raise ValueError("Book process run belongs to a different canonical document")
            if run.status == "queued":
                await repository.transition_run(run.id, "running")
            await repository.transition_run(run.id, "completed")
        row.status = "completed"
        row.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
        await self._session.flush()

    async def mark_failed(self, row: BookProcessRow, error_message: str) -> None:
        row = await self._session.merge(row)
        if row.processing_run_id is not None:
            await ProcessingRunRepository(self._session).fail_run(row.processing_run_id)
        row.status = "failed"
        row.error_message = error_message
        row.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
        await self._session.flush()

    async def mark_retry(self, row: BookProcessRow, error_message: str) -> None:
        row = await self._session.merge(row)
        row.status = "pending"
        row.retry_count += 1
        row.error_message = error_message
        row.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
        await self._session.flush()

    async def find_processing(self, limit: int = 100) -> list[BookProcessRow]:
        stmt = (
            select(BookProcessRow)
            .where(BookProcessRow.status == "processing")
            .order_by(BookProcessRow.created_at.asc(), BookProcessRow.id.asc())
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def requeue_processing_after_restart(self, row: BookProcessRow, message: str) -> None:
        row = await self._session.merge(row)
        if row.retry_count + 1 >= row.max_retries:
            if row.processing_run_id is not None:
                await ProcessingRunRepository(self._session).fail_run(row.processing_run_id)
            row.status = "failed"
            row.error_message = message
        else:
            row.status = "pending"
            row.retry_count += 1
            row.error_message = message
        row.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
        await self._session.flush()
