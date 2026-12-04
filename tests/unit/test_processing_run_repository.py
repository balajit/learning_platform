"""SQLite-only tests for durable processing runs and atomic current publication."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from sqlalchemy import event, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.book import BookRow
from learning_platform.infrastructure.persistence.models.book_readiness_assessment import (
    BookReadinessAssessmentRow,
)
from learning_platform.infrastructure.persistence.models.book_revision import BookRevisionRow
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    DocumentCurrentRunRow,
    DocumentProcessingRunArtifactRow,
    DocumentProcessingRunRow,
)
from learning_platform.infrastructure.persistence.models.sequence import StudyPlanRow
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


async def _seed_document(session: AsyncSession) -> UUID:
    document_id = uuid4()
    session.add(
        CanonicalDocumentRow(
            id=document_id,
            source="synthetic source",
            title="Synthetic document",
        )
    )
    await session.flush()
    return document_id


async def _seed_book_revision_and_plan(
    session: AsyncSession, document_id: UUID
) -> tuple[BookRow, BookRevisionRow, StudyPlanRow]:
    book = BookRow(id=uuid4(), document_id=document_id, title="Synthetic book")
    session.add(book)
    await session.flush()
    revision = await _seed_revision(session, book.id, 1)
    plan = await _seed_plan(session, document_id, "Synthetic plan")
    return book, revision, plan


async def _seed_revision(
    session: AsyncSession, book_id: UUID, revision_number: int
) -> BookRevisionRow:
    revision = BookRevisionRow(
        id=uuid4(),
        book_id=book_id,
        revision_number=revision_number,
        revision_fingerprint=f"{revision_number:064x}",
        source_digest=f"{revision_number + 1:064x}",
        source_archive_id="synthetic-archive",
        domain_schema_version="1",
        structural_analyzer_version="1",
        assembler_version="1",
        mapping_version="1",
        normalization_version="1",
        content_transformation_version="1",
        configuration_digest=f"{revision_number + 2:064x}",
        eligible_learning_unit_ids_json=[],
        learning_unit_mapping_digest=f"{revision_number + 3:064x}",
        canonical_source_node_ids_json=[],
        validation_report_id=uuid4(),
        validation_report_json={},
    )
    session.add(revision)
    await session.flush()
    return revision


async def _seed_plan(
    session: AsyncSession, document_id: UUID, title: str
) -> StudyPlanRow:
    plan = StudyPlanRow(
        id=uuid4(), document_id=document_id, title=title, is_current=False
    )
    session.add(plan)
    await session.flush()
    return plan


def _assessment(
    processing_run_id: UUID,
    book_revision_id: UUID,
    study_plan_version_id: UUID,
) -> BookReadinessAssessmentRow:
    return BookReadinessAssessmentRow(
        id=uuid4(),
        processing_run_id=processing_run_id,
        book_revision_id=book_revision_id,
        study_plan_version_id=study_plan_version_id,
        unit_set_digest="e" * 64,
        rules_version="synthetic-rules-v1",
        assembly_status="ready",
        structural_status="ready",
        source_fidelity_status="ready",
        learning_readiness="ready",
        publication_status="draft",
        validation_report_id=uuid4(),
        validation_report_json={},
        readiness_diagnostics_json=[],
    )


async def _complete_with_artifact(
    repository: ProcessingRunRepository, document_id: UUID
) -> DocumentProcessingRunRow:
    run = await repository.create_run(document_id, provenance_json={"fixture": True})
    await repository.transition_run(run.id, "running")
    snapshot = await repository.create_source_snapshot(
        run.id,
        source="synthetic source",
        title="Synthetic document",
        source_digest="a" * 64,
    )
    await repository.select_artifact(run.id, snapshot.id)
    return await repository.transition_run(run.id, "completed")


async def _complete_with_selected_artifact(
    repository: ProcessingRunRepository,
    document_id: UUID,
    book_id: UUID,
    revision_id: UUID,
    plan_id: UUID,
    *,
    source_digest: str,
) -> DocumentProcessingRunRow:
    run = await repository.create_run(document_id, provenance_json={"fixture": True})
    await repository.transition_run(run.id, "running")
    snapshot = await repository.create_source_snapshot(
        run.id,
        source="synthetic source",
        title="Synthetic document",
        source_digest=source_digest,
    )
    await repository.select_artifact(
        run.id,
        snapshot.id,
        book_id=book_id,
        book_revision_id=revision_id,
        study_plan_version_id=plan_id,
    )
    return await repository.transition_run(run.id, "completed")


@pytest.mark.asyncio
async def test_first_run_publication_sets_pointer_and_published_status(session_factory) -> None:
    async with session_factory() as session:
        document_id = await _seed_document(session)
        repository = ProcessingRunRepository(session)
        run = await _complete_with_artifact(repository, document_id)

        assert await repository.find_current_run(document_id) is None
        assert await repository.publish_run(document_id, run.id)

        current = await repository.find_current_run(document_id)
        pointer = await repository.find_current_pointer(document_id)
        assert current is not None and current.id == run.id
        assert pointer is not None and pointer.processing_run_id == run.id
        assert current.status == "published"


@pytest.mark.asyncio
async def test_publication_without_book_revision_demotes_prior_book_marker(session_factory) -> None:
    async with session_factory() as session:
        document_id = await _seed_document(session)
        book, prior_revision, plan = await _seed_book_revision_and_plan(session, document_id)
        repository = ProcessingRunRepository(session)
        prior_run = await _complete_with_selected_artifact(
            repository,
            document_id,
            book.id,
            prior_revision.id,
            plan.id,
            source_digest="a" * 64,
        )
        assert await repository.publish_run(document_id, prior_run.id)
        assert prior_revision.is_current

        candidate = await repository.create_run(document_id)
        await repository.transition_run(candidate.id, "running")
        snapshot = await repository.create_source_snapshot(
            candidate.id,
            source="synthetic source",
            title="Synthetic document",
            source_digest="b" * 64,
        )
        artifact = await repository.select_artifact(
            candidate.id, snapshot.id, study_plan_version_id=plan.id
        )
        await repository.transition_run(candidate.id, "completed")
        assert artifact.book_id is None and artifact.book_revision_id is None
        assert await repository.publish_run(document_id, candidate.id)

        current = await repository.find_current_run(document_id)
        assert current is not None and current.id == candidate.id
        assert prior_revision.is_current is False
        assert plan.is_current is True


@pytest.mark.asyncio
async def test_resource_publication_can_preserve_existing_book_current_marker(
    session_factory,
) -> None:
    """A Resource-only run must not clear a Book marker for the same document."""
    async with session_factory() as session:
        document_id = await _seed_document(session)
        book, prior_revision, plan = await _seed_book_revision_and_plan(session, document_id)
        repository = ProcessingRunRepository(session)
        prior_run = await _complete_with_selected_artifact(
            repository,
            document_id,
            book.id,
            prior_revision.id,
            plan.id,
            source_digest="a" * 64,
        )
        assert await repository.publish_run(document_id, prior_run.id)
        assert prior_revision.is_current is True

        resource_run = await repository.create_run(document_id)
        await repository.transition_run(resource_run.id, "running")
        snapshot = await repository.create_source_snapshot(
            resource_run.id,
            source="synthetic source",
            title="Synthetic document",
            source_digest="b" * 64,
        )
        artifact = await repository.select_artifact(
            resource_run.id, snapshot.id, study_plan_version_id=plan.id
        )
        await repository.transition_run(resource_run.id, "completed")
        assert artifact.book_id is None and artifact.book_revision_id is None

        assert await repository.publish_run(
            document_id, resource_run.id, sync_book_markers=False
        )
        assert prior_revision.is_current is True
        assert plan.is_current is True


@pytest.mark.asyncio
async def test_new_run_captures_current_predecessor_and_increments_sequence(session_factory) -> None:
    async with session_factory() as session:
        document_id = await _seed_document(session)
        repository = ProcessingRunRepository(session)
        first = await _complete_with_artifact(repository, document_id)
        assert await repository.publish_run(document_id, first.id)

        second = await repository.create_run(document_id)
        assert second.id != first.id
        assert second.run_sequence == first.run_sequence + 1
        assert second.expected_current_run_id == first.id


@pytest.mark.asyncio
async def test_stale_completed_candidate_is_superseded_without_switching_pointer(
    session_factory,
) -> None:
    async with session_factory() as session:
        document_id = await _seed_document(session)
        book, baseline_revision, baseline_plan = await _seed_book_revision_and_plan(
            session, document_id
        )
        winner_revision = await _seed_revision(session, book.id, 2)
        winner_plan = await _seed_plan(session, document_id, "Winner plan")
        loser_revision = await _seed_revision(session, book.id, 3)
        loser_plan = await _seed_plan(session, document_id, "Loser plan")
        repository = ProcessingRunRepository(session)
        baseline = await _complete_with_selected_artifact(
            repository,
            document_id,
            book.id,
            baseline_revision.id,
            baseline_plan.id,
            source_digest="5" * 64,
        )
        assert await repository.publish_run(document_id, baseline.id)

        winner = await _complete_with_selected_artifact(
            repository,
            document_id,
            book.id,
            winner_revision.id,
            winner_plan.id,
            source_digest="6" * 64,
        )
        loser = await _complete_with_selected_artifact(
            repository,
            document_id,
            book.id,
            loser_revision.id,
            loser_plan.id,
            source_digest="7" * 64,
        )
        assert winner.expected_current_run_id == baseline.id
        assert loser.expected_current_run_id == baseline.id
        assert await repository.publish_run(document_id, winner.id)
        marker_state_before_loser = (
            baseline_revision.is_current,
            winner_revision.is_current,
            loser_revision.is_current,
            baseline_plan.is_current,
            winner_plan.is_current,
            loser_plan.is_current,
        )
        assert not await repository.publish_run(document_id, loser.id)

        current = await repository.find_current_run(document_id)
        persisted_loser = await repository.find_run(loser.id)
        assert current is not None and current.id == winner.id
        assert persisted_loser is not None and persisted_loser.status == "superseded"
        assert marker_state_before_loser == (False, True, False, False, True, False)
        assert marker_state_before_loser == (
            baseline_revision.is_current,
            winner_revision.is_current,
            loser_revision.is_current,
            baseline_plan.is_current,
            winner_plan.is_current,
            loser_plan.is_current,
        )


@pytest.mark.asyncio
async def test_failed_run_cannot_publish_or_change_existing_pointer(session_factory) -> None:
    async with session_factory() as session:
        document_id = await _seed_document(session)
        book, current_revision, current_plan = await _seed_book_revision_and_plan(
            session, document_id
        )
        failed_revision = await _seed_revision(session, book.id, 2)
        failed_plan = await _seed_plan(session, document_id, "Failed run plan")
        repository = ProcessingRunRepository(session)
        current = await _complete_with_selected_artifact(
            repository,
            document_id,
            book.id,
            current_revision.id,
            current_plan.id,
            source_digest="a" * 64,
        )
        assert await repository.publish_run(document_id, current.id)

        failed = await repository.create_run(document_id)
        await repository.transition_run(failed.id, "running")
        snapshot = await repository.create_source_snapshot(
            failed.id,
            source="synthetic source",
            title="Synthetic document",
            source_digest="c" * 64,
        )
        await repository.select_artifact(
            failed.id,
            snapshot.id,
            book_id=book.id,
            book_revision_id=failed_revision.id,
            study_plan_version_id=failed_plan.id,
        )
        await repository.fail_run(failed.id)
        with pytest.raises(ValueError, match="Only completed processing runs"):
            await repository.publish_run(document_id, failed.id)

        persisted_pointer = await repository.find_current_pointer(document_id)
        persisted_failed = await repository.find_run(failed.id)
        assert persisted_pointer is not None
        assert persisted_pointer.processing_run_id == current.id
        assert persisted_failed is not None and persisted_failed.status == "failed"
        assert current_revision.is_current is True
        assert current_plan.is_current is True
        assert failed_revision.is_current is False
        assert failed_plan.is_current is False


@pytest.mark.asyncio
async def test_completed_run_without_artifact_is_not_publishable(session_factory) -> None:
    async with session_factory() as session:
        document_id = await _seed_document(session)
        repository = ProcessingRunRepository(session)
        run = await repository.create_run(document_id)
        await repository.transition_run(run.id, "running")
        await repository.transition_run(run.id, "completed")

        with pytest.raises(ValueError, match="must select an artifact"):
            await repository.publish_run(document_id, run.id)
        assert await repository.find_current_pointer(document_id) is None
        assert run.status == "completed"


@pytest.mark.asyncio
async def test_republishing_same_current_run_is_idempotent(session_factory) -> None:
    async with session_factory() as session:
        document_id = await _seed_document(session)
        repository = ProcessingRunRepository(session)
        run = await _complete_with_artifact(repository, document_id)

        assert await repository.publish_run(document_id, run.id)
        first_pointer = await repository.find_current_pointer(document_id)
        first_published_at = first_pointer.published_at if first_pointer is not None else None
        assert await repository.publish_run(document_id, run.id)
        second_pointer = await repository.find_current_pointer(document_id)

        assert second_pointer is not None
        assert second_pointer.processing_run_id == run.id
        assert second_pointer.published_at == first_published_at
        assert run.status == "published"


@pytest.mark.asyncio
async def test_publication_refuses_a_different_documents_run(session_factory) -> None:
    async with session_factory() as session:
        first_document_id = await _seed_document(session)
        second_document_id = await _seed_document(session)
        repository = ProcessingRunRepository(session)
        run = await _complete_with_artifact(repository, first_document_id)

        with pytest.raises(ValueError, match="different document"):
            await repository.publish_run(second_document_id, run.id)

        assert await repository.find_current_pointer(second_document_id) is None
        assert run.status == "completed"


@pytest.mark.asyncio
async def test_artifact_selection_refuses_snapshot_from_another_run(session_factory) -> None:
    async with session_factory() as session:
        document_id = await _seed_document(session)
        repository = ProcessingRunRepository(session)
        first = await repository.create_run(document_id)
        second = await repository.create_run(document_id)
        snapshot = await repository.create_source_snapshot(
            first.id,
            source="synthetic source",
            title="Synthetic document",
            source_digest="b" * 64,
        )

        with pytest.raises(ValueError, match="does not belong to this processing run"):
            await repository.select_artifact(second.id, snapshot.id)


@pytest.mark.asyncio
async def test_artifact_selection_stages_one_row_from_source_to_plan_to_book_revision(
    session_factory,
) -> None:
    async with session_factory() as session:
        document_id = await _seed_document(session)
        book, revision, plan = await _seed_book_revision_and_plan(session, document_id)
        repository = ProcessingRunRepository(session)
        run = await repository.create_run(document_id)
        snapshot = await repository.create_source_snapshot(
            run.id,
            source="synthetic source",
            title="Synthetic document",
            source_digest="f" * 64,
        )

        source_only = await repository.select_artifact(run.id, snapshot.id)
        repeated_source = await repository.select_artifact(run.id, snapshot.id)
        plan_selected = await repository.select_artifact(
            run.id, snapshot.id, study_plan_version_id=plan.id
        )
        book_selected = await repository.select_artifact(
            run.id,
            snapshot.id,
            book_id=book.id,
            book_revision_id=revision.id,
        )

        assert source_only.id == repeated_source.id == plan_selected.id == book_selected.id
        assert source_only.canonical_source_snapshot_id == snapshot.id
        assert book_selected.study_plan_version_id == plan.id
        assert book_selected.book_id == book.id
        assert book_selected.book_revision_id == revision.id
        rows = (
            await session.scalars(
                select(DocumentProcessingRunArtifactRow).where(
                    DocumentProcessingRunArtifactRow.processing_run_id == run.id
                )
            )
        ).all()
        assert len(rows) == 1


@pytest.mark.asyncio
async def test_artifact_selection_is_frozen_by_assessment_and_assessment_fk(
    session_factory,
) -> None:
    async with session_factory() as session:
        document_id = await _seed_document(session)
        book, revision, plan = await _seed_book_revision_and_plan(session, document_id)
        replacement_plan = await _seed_plan(session, document_id, "Replacement plan")
        repository = ProcessingRunRepository(session)
        run = await repository.create_run(document_id)
        snapshot = await repository.create_source_snapshot(
            run.id,
            source="synthetic source",
            title="Synthetic document",
            source_digest="1" * 64,
        )
        artifact = await repository.select_artifact(
            run.id,
            snapshot.id,
            book_id=book.id,
            book_revision_id=revision.id,
            study_plan_version_id=plan.id,
        )
        session.add(_assessment(run.id, revision.id, plan.id))
        await session.flush()

        with pytest.raises(ValueError, match="selection is frozen"):
            await repository.select_artifact(
                run.id,
                snapshot.id,
                book_id=book.id,
                book_revision_id=revision.id,
                study_plan_version_id=replacement_plan.id,
            )

        with pytest.raises(IntegrityError):
            async with session.begin_nested():
                await session.execute(
                    update(DocumentProcessingRunArtifactRow)
                    .where(DocumentProcessingRunArtifactRow.processing_run_id == run.id)
                    .values(study_plan_version_id=replacement_plan.id)
                    .execution_options(synchronize_session=False)
                )
        unchanged = await repository.select_artifact(
            run.id,
            snapshot.id,
            book_id=book.id,
            book_revision_id=revision.id,
            study_plan_version_id=plan.id,
        )
        assert unchanged.id == artifact.id
        assert unchanged.study_plan_version_id == plan.id


@pytest.mark.asyncio
async def test_artifact_selection_is_frozen_on_run_completion(session_factory) -> None:
    async with session_factory() as session:
        document_id = await _seed_document(session)
        repository = ProcessingRunRepository(session)
        run = await repository.create_run(document_id)
        snapshot = await repository.create_source_snapshot(
            run.id,
            source="synthetic source",
            title="Synthetic document",
            source_digest="2" * 64,
        )
        replacement_snapshot = await repository.create_source_snapshot(
            run.id,
            source="replacement source",
            title="Replacement document",
            source_digest="3" * 64,
        )
        artifact = await repository.select_artifact(run.id, snapshot.id)
        await repository.transition_run(run.id, "running")
        await repository.transition_run(run.id, "completed")

        unchanged = await repository.select_artifact(run.id, snapshot.id)
        assert unchanged.id == artifact.id
        with pytest.raises(ValueError, match="selection is frozen"):
            await repository.select_artifact(run.id, replacement_snapshot.id)
        assert unchanged.canonical_source_snapshot_id == snapshot.id


@pytest.mark.asyncio
async def test_artifact_selection_rejects_foreign_book_revision_and_plan(session_factory) -> None:
    async with session_factory() as session:
        document_id = await _seed_document(session)
        other_document_id = await _seed_document(session)
        other_book, other_revision, other_plan = await _seed_book_revision_and_plan(
            session, other_document_id
        )
        repository = ProcessingRunRepository(session)
        run = await repository.create_run(document_id)
        snapshot = await repository.create_source_snapshot(
            run.id,
            source="synthetic source",
            title="Synthetic document",
            source_digest="4" * 64,
        )

        with pytest.raises(ValueError, match="does not belong to this document"):
            await repository.select_artifact(
                run.id, snapshot.id, study_plan_version_id=other_plan.id
            )
        with pytest.raises(ValueError, match="does not belong to this document and book"):
            await repository.select_artifact(
                run.id,
                snapshot.id,
                book_id=other_book.id,
                book_revision_id=other_revision.id,
            )


@pytest.mark.asyncio
async def test_repository_leaves_transaction_ownership_to_caller(session_factory) -> None:
    async with session_factory() as session:
        document_id = await _seed_document(session)
        repository = ProcessingRunRepository(session)
        run = await repository.create_run(document_id)
        run_id = run.id
        await session.rollback()

    async with session_factory() as session:
        assert await session.get(DocumentProcessingRunRow, run_id) is None
        assert await session.get(DocumentCurrentRunRow, document_id) is None


@pytest.mark.asyncio
async def test_publication_pointer_and_status_rollback_together(session_factory) -> None:
    async with session_factory() as session:
        document_id = await _seed_document(session)
        book, initial_revision, initial_plan = await _seed_book_revision_and_plan(
            session, document_id
        )
        repository = ProcessingRunRepository(session)
        initial = await _complete_with_selected_artifact(
            repository,
            document_id,
            book.id,
            initial_revision.id,
            initial_plan.id,
            source_digest="8" * 64,
        )
        assert await repository.publish_run(document_id, initial.id)
        initial_id = initial.id
        initial_revision_id = initial_revision.id
        initial_plan_id = initial_plan.id

        next_revision = await _seed_revision(session, book.id, 2)
        next_plan = await _seed_plan(session, document_id, "Next plan")
        run = await _complete_with_selected_artifact(
            repository,
            document_id,
            book.id,
            next_revision.id,
            next_plan.id,
            source_digest="9" * 64,
        )
        run_id = run.id
        next_revision_id = next_revision.id
        next_plan_id = next_plan.id
        await session.commit()

        assert await repository.publish_run(document_id, run_id)
        assert initial_revision.is_current is False
        assert next_revision.is_current is True
        assert initial_plan.is_current is False
        assert next_plan.is_current is True
        await session.rollback()

    async with session_factory() as session:
        repository = ProcessingRunRepository(session)
        persisted_run = await repository.find_run(run_id)
        current = await repository.find_current_run(document_id)
        persisted_initial_revision = await session.get(BookRevisionRow, initial_revision_id)
        persisted_next_revision = await session.get(BookRevisionRow, next_revision_id)
        persisted_initial_plan = await session.get(StudyPlanRow, initial_plan_id)
        persisted_next_plan = await session.get(StudyPlanRow, next_plan_id)
        assert current is not None and current.id == initial_id
        assert persisted_run is not None and persisted_run.status == "completed"
        assert persisted_initial_revision is not None and persisted_initial_revision.is_current
        assert persisted_next_revision is not None and not persisted_next_revision.is_current
        assert persisted_initial_plan is not None and persisted_initial_plan.is_current
        assert persisted_next_plan is not None and not persisted_next_plan.is_current
