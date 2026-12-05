"""Server integration test: poller syncs registry.txt → lp_document_process.

Verifies:
  1. FilePoller creates ``lp_document_process`` entries from registry.txt
  2. State transitions (pending → processing → completed / failed)
  3. ``DocumentProcessRepository`` queries and updates work as expected
  4. Entries are visible in the testing database

Requires a live PostgreSQL instance on port 5433 (testing DB).
Run with: uv run pytest learning_platform/tests/server/ -m server
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker

from learning_platform.config import get_settings
from learning_platform.infrastructure.persistence.engine import create_engine
from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.book import BookRow
from learning_platform.infrastructure.persistence.models.book_readiness_assessment import (
    BookReadinessAssessmentRow,
)
from learning_platform.infrastructure.persistence.models.book_revision import BookRevisionRow
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.repositories.book_process import (
    BookProcessRepository,
)
from learning_platform.infrastructure.persistence.repositories.document_process import (
    DocumentProcessRepository,
)
from learning_platform.poller import BookProcessPoller, FilePoller

pytestmark = pytest.mark.server


@pytest.fixture
def temp_upload_dir() -> Path:
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


@pytest.fixture
def registry_file(temp_upload_dir: Path) -> Path:
    reg = temp_upload_dir / "registry.txt"
    reg.write_text("7/sample.pdf\n8/test.docx\n")
    return reg


@pytest.fixture
async def session_factory():
    settings = get_settings()
    database = make_url(settings.database_url).database
    if database != "book_redesign_agent_test":
        raise RuntimeError(
            "PostgreSQL schema teardown is restricted to the disposable "
            "book_redesign_agent_test database"
        )
    engine = create_engine(settings)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False)
    yield factory

    async with engine.begin() as conn:
        # This fixture runs on a disposable database. Drop the schema rather
        # than relying on ORM metadata ordering, which does not include every
        # historical semantic-relationship dependency in PostgreSQL.
        await conn.execute(text("DROP SCHEMA public CASCADE"))
        await conn.execute(text("CREATE SCHEMA public"))

    await engine.dispose()


@pytest.fixture(autouse=True)
async def clean_db(session_factory):
    """Clear lp_document_process before each test for isolation."""
    try:
        async with session_factory() as session:
            await session.execute(text("DELETE FROM lp_document_process"))
            await session.commit()
    except Exception:
        pass  # Silently skip if table doesn't exist (e.g. SQLite test DB)


async def _persist_ready_assessment(
    session, document_id: UUID, processing_run_id: UUID, snapshot_id: UUID
) -> object:
    from learning_platform.infrastructure.persistence.models.learning_unit import LearningUnitRow
    from learning_platform.infrastructure.persistence.models.processing_run import (
        LearningUnitIdentityRow,
    )
    from learning_platform.infrastructure.persistence.repositories.book import BookRepository
    from learning_platform.infrastructure.persistence.repositories.book_readiness_assessment import (
        BookReadinessAssessmentRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.processing_run import (
        ProcessingRunRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.sequence import (
        StudyPlanRepository,
    )
    from learning_platform.models.book import (
        AssemblyStatus,
        BookLearningUnitMapping,
        BookRevision,
        BookRevisionManifest,
        BookSourceDisposition,
        BookStructureNode,
        BookStructureType,
        BookValidationReport,
        LearningMappingEvidence,
        LearningMappingMethod,
        LearningMappingStatus,
        SourceDispositionType,
    )
    from learning_platform.models.learning_unit import LearningUnit, UnitType
    from learning_platform.models.sequence import Lesson, StudyPlan
    from learning_platform.services.book_revision_readiness import (
        BOOK_READINESS_RULES_VERSION,
        validate_book_revision_readiness,
    )

    book_id, unit_id, source_id = uuid4(), uuid4(), uuid4()
    revision_id, report_id = uuid4(), uuid4()
    revision_fingerprint = "a" * 64
    unit = LearningUnit(
        id=unit_id,
        unit_type=UnitType.LESSON,
        title="Server qualification lesson",
        source_node_ids=[source_id],
    )
    session.add(
        LearningUnitIdentityRow(id=unit_id, document_id=document_id)
    )
    await session.flush()
    session.add(
        LearningUnitRow(
            id=unit_id,
            document_id=document_id,
            identity_id=unit_id,
            processing_run_id=processing_run_id,
            unit_type=unit.unit_type.value,
            title=unit.title,
            source_node_ids_json=[str(source_id)],
        )
    )
    await session.flush()
    plan = StudyPlan(lessons=[Lesson(unit_id=unit_id, title=unit.title)])
    await StudyPlanRepository(session).save_plan(plan, document_id)
    structure_key = "server-test:section"
    root = BookStructureNode(
        stable_key="server-test:book",
        type=BookStructureType.BOOK,
        title="Server Test Book",
        order=0,
        children=[
            BookStructureNode(
                stable_key=structure_key,
                type=BookStructureType.SECTION,
                title="Server Test Section",
                order=0,
                source_node_ids=[source_id],
            )
        ],
    )
    revision = BookRevision(
        id=revision_id,
        book_id=book_id,
        revision_number=1,
        revision_fingerprint=revision_fingerprint,
        manifest=BookRevisionManifest(
            source_document_id=document_id,
            source_digest="b" * 64,
            source_archive_id="server-test-archive",
            canonical_source_node_ids=[source_id],
            domain_schema_version="1",
            structural_analyzer_version="1",
            assembler_version="1",
            mapping_version="1",
            normalization_version="1",
            content_transformation_version="1",
            configuration_digest="c" * 64,
            revision_fingerprint=revision_fingerprint,
            learning_unit_mapping_digest="d" * 64,
            eligible_learning_unit_ids=[unit_id],
            validation_report_id=report_id,
        ),
        validation_report=BookValidationReport(id=report_id),
        root=root,
        source_dispositions=[
            BookSourceDisposition(
                source_node_id=source_id,
                disposition=SourceDispositionType.INCLUDED,
                owning_structure_keys=[structure_key],
            )
        ],
        learning_unit_mappings=[
            BookLearningUnitMapping(
                learning_unit_id=unit_id,
                structural_node_key=structure_key,
                method=LearningMappingMethod.STRUCTURAL_EVIDENCE,
                evidence=[LearningMappingEvidence(kind="source", reference=str(source_id))],
                status=LearningMappingStatus.EXACT,
            )
        ],
    )
    saved_revision = await BookRepository(session).save_revision(revision)
    await ProcessingRunRepository(session).select_artifact(
        processing_run_id,
        snapshot_id,
        book_id=saved_revision.book_id,
        book_revision_id=saved_revision.id,
        study_plan_version_id=plan.id,
    )
    assessment = validate_book_revision_readiness(
        saved_revision,
        processing_run_id=processing_run_id,
        study_plan_version_id=plan.id,
        study_plan_unit_ids=[unit_id],
        eligible_learning_unit_ids=[unit_id],
        assembly_status=AssemblyStatus.ASSEMBLED,
        rules_version=BOOK_READINESS_RULES_VERSION,
    )
    return await BookReadinessAssessmentRepository(session).save_assessment(assessment)


async def _create_book_processing_run(session, document_id: UUID) -> tuple[UUID, UUID]:
    from learning_platform.infrastructure.persistence.repositories.processing_run import (
        ProcessingRunRepository,
    )

    required_artifacts = ["source_snapshot", "learning_units", "study_plan"]
    run_repository = ProcessingRunRepository(session)
    run = await run_repository.create_run(
        document_id,
        detail_json={
            "pipeline_complete": True,
            "pipeline_stage_outcome": {
                "status": "complete",
                "units_completed": True,
                "required_artifacts": required_artifacts,
                "artifact_outputs_persisted": required_artifacts,
            },
        },
    )
    snapshot = await run_repository.create_source_snapshot(
        run.id,
        source="synthetic server test source",
        title="Server qualification source",
        source_digest="b" * 64,
        source_archive_id="server-test-archive",
    )
    return run.id, snapshot.id


@pytest.mark.asyncio
async def test_sync_registry_to_db_creates_entries(
    temp_upload_dir: Path,
    registry_file: Path,
    session_factory,
) -> None:
    poller = FilePoller(upload_path=str(temp_upload_dir), session_factory=session_factory)

    await poller._sync_registry_to_db()

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        entries = await repo.find_pending()
        sources = {e.source for e in entries}
        assert "7/sample.pdf" in sources
        assert "8/test.docx" in sources
        assert len(entries) == 2

        for entry in entries:
            assert entry.status == "pending"
            assert entry.retry_count == 0
            assert entry.max_retries == 3


@pytest.mark.asyncio
async def test_sync_is_idempotent(
    temp_upload_dir: Path,
    registry_file: Path,
    session_factory,
) -> None:
    poller = FilePoller(upload_path=str(temp_upload_dir), session_factory=session_factory)

    await poller._sync_registry_to_db()
    await poller._sync_registry_to_db()

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        entries = await repo.find_pending()
        assert len(entries) == 2


@pytest.mark.asyncio
async def test_state_transitions(
    temp_upload_dir: Path,
    registry_file: Path,
    session_factory,
) -> None:
    poller = FilePoller(upload_path=str(temp_upload_dir), session_factory=session_factory)

    await poller._sync_registry_to_db()

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        entries = await repo.find_pending()
        proc = entries[0]

        assert proc.status == "pending"

        await repo.mark_processing(proc)
        assert proc.status == "processing"

        await repo.mark_completed(proc)
        assert proc.status == "completed"
        await session.commit()

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        completed = await repo.find_by_id(proc.id)
        assert completed is not None
        assert completed.status == "completed"


@pytest.mark.asyncio
async def test_retry_and_failure(
    temp_upload_dir: Path,
    session_factory,
) -> None:
    reg = temp_upload_dir / "registry.txt"
    reg.write_text("9/fail.pdf\n")

    poller = FilePoller(upload_path=str(temp_upload_dir), session_factory=session_factory)
    await poller._sync_registry_to_db()

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        entries = await repo.find_pending()
        proc = entries[0]

        await repo.mark_processing(proc)

        await repo.mark_retry(proc, "temporary error")
        assert proc.status == "pending"
        assert proc.retry_count == 1
        await session.commit()

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        proc = await repo.find_by_id(proc.id)
        assert proc is not None
        assert proc.retry_count == 1
        assert proc.status == "pending"

        await repo.mark_processing(proc)

        await repo.mark_failed(proc, "permanent failure")
        assert proc.status == "failed"
        assert proc.error_message == "permanent failure"
        await session.commit()

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        proc = await repo.find_by_id(proc.id)
        assert proc is not None
        assert proc.status == "failed"
        assert proc.error_message == "permanent failure"


@pytest.mark.asyncio
async def test_registry_entries_visible_in_db(
    temp_upload_dir: Path,
    registry_file: Path,
    session_factory,
) -> None:
    """Verify that the test database actually holds the synced entries
    by querying directly via raw SQL."""
    poller = FilePoller(upload_path=str(temp_upload_dir), session_factory=session_factory)
    await poller._sync_registry_to_db()

    async with session_factory() as session:
        from sqlalchemy import text

        result = await session.execute(
            text("SELECT source, status FROM lp_document_process ORDER BY source")
        )
        rows = result.all()
        assert len(rows) == 2
        assert rows[0].source == "7/sample.pdf"
        assert rows[0].status == "pending"
        assert rows[1].source == "8/test.docx"
        assert rows[1].status == "pending"


@pytest.mark.asyncio
async def test_mark_processing_handles_detached_row(session_factory) -> None:
    """Regression: mark_processing should work with detached ORM rows.

    Poller state transitions can cross session boundaries.  This test ensures
    repository methods re-attach rows before mutation.
    """
    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        row = await repo.create_entry("11/detached.pdf", "/tmp/11/detached.pdf")
        await session.commit()

    # `row` is now detached (previous session closed).
    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        await repo.mark_processing(row)
        await session.commit()

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        loaded = await repo.find_by_source("11/detached.pdf")
        assert loaded is not None
        assert loaded.status == "processing"


@pytest.mark.asyncio
async def test_sync_registry_skips_unsafe_paths(
    temp_upload_dir: Path,
    session_factory,
) -> None:
    reg = temp_upload_dir / "registry.txt"
    reg.write_text("../escape.pdf\n/sneaky.pdf\n10/ok.pdf\n")

    poller = FilePoller(upload_path=str(temp_upload_dir), session_factory=session_factory)
    await poller._sync_registry_to_db()

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        entries = await repo.find_pending()
        sources = {e.source for e in entries}
        assert "10/ok.pdf" in sources
        assert "../escape.pdf" not in sources
        assert "/sneaky.pdf" not in sources


@pytest.mark.asyncio
async def test_process_pending_uses_single_pipeline(
    temp_upload_dir: Path,
    session_factory,
) -> None:
    rel_path = "12/service-path.pdf"
    abs_path = temp_upload_dir / rel_path
    abs_path.parent.mkdir(parents=True, exist_ok=True)
    abs_path.write_bytes(b"fake")

    poller = FilePoller(
        upload_path=str(temp_upload_dir),
        session_factory=session_factory,
    )

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        row = await repo.create_entry(rel_path, str(abs_path), run_mode="process")
        row_id = row.id
        await session.commit()

    with patch(
        "learning_platform.pipeline.document.runner.run_pipeline",
        new=AsyncMock(
            return_value={
                "units_total": 1,
                "units_failed": 0,
                "units_complete": 1,
                "attached": 1,
            }
        ),
    ) as run_pipeline:
        await poller._process_pending()

    run_pipeline.assert_awaited_once_with(row_id, str(abs_path), poller._session_factory)

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        completed = await repo.find_by_id(row_id)
        assert completed is not None
        assert completed.status == "completed"


@pytest.mark.asyncio
async def test_process_pending_requeues_stuck_processing_rows(
    temp_upload_dir: Path,
    session_factory,
) -> None:
    rel_path = "13/stuck.pdf"
    abs_path = temp_upload_dir / rel_path
    abs_path.parent.mkdir(parents=True, exist_ok=True)
    abs_path.write_bytes(b"fake")

    poller = FilePoller(upload_path=str(temp_upload_dir), session_factory=session_factory)

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        row = await repo.create_entry(rel_path, str(abs_path), run_mode="process")
        await repo.mark_processing(row)
        row_id = row.id
        await session.commit()

    with patch(
        "learning_platform.pipeline.document.runner.run_pipeline",
        new=AsyncMock(
            return_value={
                "units_total": 1,
                "units_failed": 0,
                "units_complete": 1,
                "attached": 1,
            }
        ),
    ):
        await poller._process_pending()

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        completed = await repo.find_by_id(row_id)
        assert completed is not None
        assert completed.status == "completed"
        assert completed.run_mode == "default"


@pytest.mark.asyncio
async def test_process_pending_does_not_reprocess_after_initial_run(
    temp_upload_dir: Path,
    session_factory,
) -> None:
    rel_path = "15/no-rerun.pdf"
    abs_path = temp_upload_dir / rel_path
    abs_path.parent.mkdir(parents=True, exist_ok=True)
    abs_path.write_bytes(b"fake")

    poller = FilePoller(upload_path=str(temp_upload_dir), session_factory=session_factory)

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        row = await repo.create_entry(rel_path, str(abs_path), run_mode="process")
        row_id = row.id
        await session.commit()

    with patch(
        "learning_platform.pipeline.document.runner.run_pipeline",
        new=AsyncMock(
            return_value={
                "units_total": 1,
                "units_failed": 0,
                "units_complete": 1,
                "attached": 1,
            }
        ),
    ) as run_pipeline:
        await poller._process_pending()
        await poller._process_pending()

    assert run_pipeline.await_count == 1

    async with session_factory() as session:
        repo = DocumentProcessRepository(session)
        row = await repo.find_by_id(row_id)
        assert row is not None
        assert row.status == "completed"


@pytest.mark.asyncio
async def test_book_process_completion_marks_document_process_completed(
    temp_upload_dir: Path,
    session_factory,
) -> None:
    rel_path = "14/book-finalize.pdf"
    abs_path = str(temp_upload_dir / rel_path)
    doc_id = uuid4()

    async with session_factory() as session:
        session.add(
            CanonicalDocumentRow(
                id=doc_id,
                source=abs_path,
                title="Book Finalize",
                metadata_json={},
                nodes_json={},
            )
        )
        await session.flush()
        processing_run_id, snapshot_id = await _create_book_processing_run(session, doc_id)

        doc_repo = DocumentProcessRepository(session)
        doc_proc = await doc_repo.create_entry(
            rel_path,
            abs_path,
            processing_run_id=processing_run_id,
        )
        await doc_repo.mark_processing(doc_proc)

        book_repo = BookProcessRepository(session)
        await book_repo.create_entry(
            doc_id,
            document_process_id=doc_proc.id,
            processing_run_id=processing_run_id,
        )
        await session.commit()

        doc_process_id = doc_proc.id

    poller = BookProcessPoller(session_factory=session_factory)

    async def _run_with_ready_revision(self, document_id, **kwargs):  # type: ignore[no-untyped-def]
        return await _persist_ready_assessment(
            self._session,
            UUID(str(document_id)),
            kwargs["processing_run_id"],
            snapshot_id,
        )

    with patch(
        "learning_platform.pipeline.book_pipeline.BookPipeline.run",
        new=_run_with_ready_revision,
    ):
        await poller._process_pending()

    async with session_factory() as session:
        doc_repo = DocumentProcessRepository(session)
        doc_proc = await doc_repo.find_by_id(doc_process_id)
        assert doc_proc is not None
        assert doc_proc.status == "completed"

        book_repo = BookProcessRepository(session)
        book_proc = await book_repo.find_by_document_id(doc_id)
        assert book_proc is not None
        assert book_proc.status == "completed"


@pytest.mark.asyncio
async def test_book_process_does_not_complete_document_without_ready_revision(
    temp_upload_dir: Path,
    session_factory,
) -> None:
    rel_path = "15/book-not-ready.pdf"
    abs_path = str(temp_upload_dir / rel_path)
    doc_id = uuid4()

    async with session_factory() as session:
        session.add(
            CanonicalDocumentRow(
                id=doc_id,
                source=abs_path,
                title="Book Not Ready",
                metadata_json={},
                nodes_json={},
            )
        )
        doc_repo = DocumentProcessRepository(session)
        doc_proc = await doc_repo.create_entry(rel_path, abs_path)
        await doc_repo.mark_processing(doc_proc)
        await BookProcessRepository(session).create_entry(
            str(doc_id), document_process_id=doc_proc.id
        )
        await session.commit()
        doc_process_id = doc_proc.id

    poller = BookProcessPoller(session_factory=session_factory)
    with patch(
        "learning_platform.pipeline.book_pipeline.BookPipeline.run",
        new=AsyncMock(return_value=SimpleNamespace()),
    ):
        await poller._process_pending()

    async with session_factory() as session:
        doc_proc = await DocumentProcessRepository(session).find_by_id(doc_process_id)
        assert doc_proc is not None
        assert doc_proc.status != "completed"


@pytest.mark.asyncio
async def test_book_process_commits_pipeline_writes(
    temp_upload_dir: Path,
    session_factory,
) -> None:
    """Book poller must commit writes produced by BookPipeline.run()."""
    rel_path = "16/book-commit.pdf"
    abs_path = str(temp_upload_dir / rel_path)
    doc_id = uuid4()

    async with session_factory() as session:
        session.add(
            CanonicalDocumentRow(
                id=doc_id,
                source=abs_path,
                title="Book Commit",
                metadata_json={},
                nodes_json={},
            )
        )
        await session.flush()
        processing_run_id, snapshot_id = await _create_book_processing_run(session, doc_id)

        doc_repo = DocumentProcessRepository(session)
        doc_proc = await doc_repo.create_entry(
            rel_path,
            abs_path,
            processing_run_id=processing_run_id,
        )
        await doc_repo.mark_processing(doc_proc)

        book_repo = BookProcessRepository(session)
        await book_repo.create_entry(
            doc_id,
            document_process_id=doc_proc.id,
            processing_run_id=processing_run_id,
        )
        await session.commit()

    async def _run_with_db_write(self, document_id, **kwargs):  # type: ignore[no-untyped-def]
        return await _persist_ready_assessment(
            self._session,
            UUID(str(document_id)),
            kwargs["processing_run_id"],
            snapshot_id,
        )

    poller = BookProcessPoller(session_factory=session_factory)
    with patch(
        "learning_platform.pipeline.book_pipeline.BookPipeline.run",
        new=_run_with_db_write,
    ):
        await poller._process_pending()

    async with session_factory() as session:
        from sqlalchemy import select

        revision_rows = (
            (
                await session.execute(
                    select(BookRevisionRow)
                    .join(BookRow, BookRow.id == BookRevisionRow.book_id)
                    .where(BookRow.document_id == doc_id)
                )
            )
            .scalars()
            .all()
        )
        assert len(revision_rows) == 1
        assert revision_rows[0].is_current is True
        assessments = (
            await session.scalars(
                select(BookReadinessAssessmentRow).where(
                    BookReadinessAssessmentRow.book_revision_id == revision_rows[0].id
                )
            )
        ).all()
        assert len(assessments) == 1
        assert assessments[0].learning_readiness == "ready"
