"""SQLite tests for durable processing-run associations at queue boundaries."""

from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from learning_platform.core.source_identity import document_id_for_path
from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.book_process import BookProcessRow
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    DocumentProcessingRunRow,
)
from learning_platform.infrastructure.persistence.repositories.book_process import (
    BookProcessRepository,
)
from learning_platform.infrastructure.persistence.repositories.document_process import (
    DocumentProcessRepository,
)
from learning_platform.infrastructure.persistence.repositories.processing_run import (
    ProcessingRunRepository,
)


@pytest.fixture
async def session_factory():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def enable_foreign_keys(connection, _record) -> None:
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    yield factory
    await engine.dispose()


@pytest.mark.asyncio
async def test_new_queue_operations_get_distinct_durable_runs_without_overwriting_document(
    session_factory,
) -> None:
    async with session_factory() as session:
        path = "/library/source.pdf"
        document_id = uuid4()
        session.add(
            CanonicalDocumentRow(
                id=document_id,
                source=path,
                title="Existing current title",
                metadata_json={"preserve": True},
                nodes_json={"current": "content"},
            )
        )
        await session.flush()

        repository = DocumentProcessRepository(session)
        full = await repository.create_entry("source.pdf", path)
        await repository.mark_completed(full)
        targeted = await repository.create_entry(
            "source.pdf", path, target_stages=["graph_builder"], cascade_downstream=True
        )

        assert full.id != full.processing_run_id
        assert targeted.id != targeted.processing_run_id
        assert full.document_id == targeted.document_id == document_id
        assert full.processing_run_id != targeted.processing_run_id
        assert targeted.target_stages == ["graph_builder"]

        document = await session.get(CanonicalDocumentRow, document_id)
        assert document is not None
        assert document.title == "Existing current title"
        assert document.metadata_json == {"preserve": True}
        assert document.nodes_json == {"current": "content"}


@pytest.mark.asyncio
async def test_retry_reuses_run_but_reprocess_creates_a_new_run(session_factory) -> None:
    async with session_factory() as session:
        repository = DocumentProcessRepository(session)
        initial = await repository.create_entry("source.pdf", "/library/source.pdf")
        assert initial.document_id == document_id_for_path("/library/source.pdf")
        await repository.mark_completed(initial)
        retry = await repository.create_retry_entry(initial)
        await repository.mark_completed(retry)
        reprocess = await repository.create_reprocess_entry(initial)

        assert retry.id != initial.id
        assert retry.processing_run_id == initial.processing_run_id
        assert reprocess.id != retry.id
        assert reprocess.processing_run_id != initial.processing_run_id
        assert reprocess.processing_run_id != reprocess.id


@pytest.mark.asyncio
async def test_processing_transition_is_idempotent_and_transient_retry_keeps_run(
    session_factory,
) -> None:
    async with session_factory() as session:
        repository = DocumentProcessRepository(session)
        row = await repository.create_entry("source.pdf", "/library/source.pdf")
        run_id = row.processing_run_id

        await repository.mark_processing(row)
        run_repository = ProcessingRunRepository(session)
        run = await run_repository.find_run(run_id)
        assert run is not None and run.status == "running"
        first_started_at = run.started_at

        await repository.mark_processing(row)
        run = await run_repository.find_run(run_id)
        assert run is not None and run.status == "running"
        assert run.started_at == first_started_at

        await repository.mark_retry(row, "temporary failure")
        run = await run_repository.find_run(run_id)
        assert row.status == "pending"
        assert run is not None and run.status == "running"

        await repository.mark_failed(row, "final failure")
        run = await run_repository.find_run(run_id)
        assert row.status == "failed"
        assert run is not None and run.status == "failed"


@pytest.mark.asyncio
async def test_queue_creation_rejects_foreign_run_and_original_process(session_factory) -> None:
    async with session_factory() as session:
        repository = DocumentProcessRepository(session)
        first = await repository.create_entry("first.pdf", "/library/first.pdf")
        second = await repository.create_entry("second.pdf", "/library/second.pdf")

        with pytest.raises(ValueError, match="different source document"):
            await repository.create_entry(
                "second.pdf",
                "/library/second.pdf",
                original_process_id=first.id,
            )
        with pytest.raises(ValueError, match="this source document"):
            await repository.create_entry(
                "first.pdf",
                "/library/first.pdf",
                processing_run_id=second.processing_run_id,
            )


@pytest.mark.asyncio
async def test_book_jobs_are_pinned_to_candidate_run_and_not_reused_across_runs(
    session_factory,
) -> None:
    async with session_factory() as session:
        process_repository = DocumentProcessRepository(session)
        first_process = await process_repository.create_entry(
            "source.pdf", "/library/source.pdf"
        )
        await process_repository.mark_processing(first_process)
        book_repository = BookProcessRepository(session)

        await book_repository.ensure_entries_for_documents(
            {first_process.document_id},
            primary_doc_id=first_process.document_id,
            document_process_id=first_process.id,
        )
        first_book = await book_repository.find_by_document_and_run(
            first_process.document_id, first_process.processing_run_id
        )
        assert first_book is not None
        assert first_book.processing_run_id == first_process.processing_run_id
        await book_repository.mark_processing(first_book)
        await book_repository.mark_retry(first_book, "temporary book failure")
        await book_repository.ensure_entries_for_documents(
            {first_process.document_id},
            primary_doc_id=first_process.document_id,
            document_process_id=first_process.id,
        )
        same_run_book = await book_repository.find_by_document_and_run(
            first_process.document_id, first_process.processing_run_id
        )
        assert same_run_book is not None and same_run_book.id == first_book.id
        assert same_run_book.status == "pending"
        first_book.status = "completed"
        await session.flush()

        await process_repository.mark_completed(first_process)
        second_process = await process_repository.create_reprocess_entry(first_process)
        await book_repository.ensure_entries_for_documents(
            {second_process.document_id},
            primary_doc_id=second_process.document_id,
            document_process_id=second_process.id,
        )
        second_book = await book_repository.find_by_document_and_run(
            second_process.document_id, second_process.processing_run_id
        )

        assert second_book is not None
        assert second_book.id != first_book.id
        assert second_book.processing_run_id == second_process.processing_run_id
        assert first_book.processing_run_id == first_process.processing_run_id
        assert first_book.status == "completed"

        await book_repository.mark_processing(second_book)
        await book_repository.mark_failed(second_book, "final book failure")
        failed_run = await ProcessingRunRepository(session).find_run(
            second_process.processing_run_id
        )
        first_run = await ProcessingRunRepository(session).find_run(
            first_process.processing_run_id
        )
        assert failed_run is not None and failed_run.status == "failed"
        assert first_run is not None and first_run.status == "running"

        rows = list((await session.scalars(select(BookProcessRow))).all())
        assert len(rows) == 2


@pytest.mark.asyncio
async def test_book_queue_rejects_document_process_from_another_document(session_factory) -> None:
    async with session_factory() as session:
        process_repository = DocumentProcessRepository(session)
        first = await process_repository.create_entry("first.pdf", "/library/first.pdf")
        second = await process_repository.create_entry("second.pdf", "/library/second.pdf")
        repository = BookProcessRepository(session)

        with pytest.raises(ValueError, match="different primary document"):
            await repository.ensure_entries_for_documents(
                {second.document_id},
                primary_doc_id=second.document_id,
                document_process_id=first.id,
            )
        with pytest.raises(ValueError, match="does not own this canonical document"):
            await repository.create_entry(
                second.document_id,
                document_process_id=first.id,
            )


@pytest.mark.asyncio
async def test_each_new_queue_identity_has_a_separate_run_row(session_factory) -> None:
    async with session_factory() as session:
        repository = DocumentProcessRepository(session)
        first = await repository.create_entry("source.pdf", "/library/source.pdf")
        await repository.mark_completed(first)
        second = await repository.create_reprocess_entry(first)
        runs = list(
            (
                await session.scalars(
                    select(DocumentProcessingRunRow).where(
                        DocumentProcessingRunRow.document_id == first.document_id
                    )
                )
            ).all()
        )
        assert {run.id for run in runs} == {first.processing_run_id, second.processing_run_id}
        assert {run.run_sequence for run in runs} == {1, 2}
