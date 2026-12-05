"""PostgreSQL qualification for same-document ProcessingRun publication CAS."""

from __future__ import annotations

import asyncio
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker

from learning_platform.config import get_settings
from learning_platform.infrastructure.persistence.engine import create_engine
from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.learning_resource import (
    ResourceRevisionRow,
)
from learning_platform.infrastructure.persistence.models.organization import OrganizationRow
from learning_platform.infrastructure.persistence.models.principal import PrincipalRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    DocumentCurrentRunRow,
    DocumentProcessingRunRow,
)
from learning_platform.infrastructure.persistence.models.sequence import StudyPlanRow
from learning_platform.infrastructure.persistence.repositories.learning_resource import (
    LearningResourceRepository,
)
from learning_platform.infrastructure.persistence.repositories.processing_run import (
    ProcessingRunRepository,
)
from learning_platform.services.resource_snapshot_publication import (
    ResourceSnapshotPublicationService,
)
from tests.unit.test_resource_snapshot_publication import (
    _seed_pipeline_evidence,
    _seed_resource_candidate,
)

pytestmark = pytest.mark.server


@pytest.fixture
async def session_factory():
    settings = get_settings()
    database = make_url(settings.database_url).database
    if database != "book_redesign_agent_test":
        raise RuntimeError(
            "ProcessingRun concurrency qualification is restricted to the dedicated "
            "book_redesign_agent_test database"
        )
    engine = create_engine(settings)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        yield factory
    finally:
        # This fixture runs only against a dedicated disposable database.
        # Schema teardown is owned by the external qualification runner, which
        # drops the entire database even when pytest fails. Base.metadata.drop_all
        # is unsafe here because legacy dependent foreign keys are not all
        # represented in this test's metadata dependency ordering.
        await engine.dispose()




@pytest.mark.asyncio
async def test_concurrent_resource_revision_creation_is_idempotent(session_factory):
    document_id, organization_id, principal_id = uuid4(), uuid4(), uuid4()
    owner_sub = "resource-owner"
    async with session_factory() as session:
        session.add_all(
            [
                OrganizationRow(
                    id=organization_id,
                    slug=f"resource-concurrency-{organization_id.hex[:8]}",
                    name="Resource concurrency",
                    status="active",
                ),
                PrincipalRow(id=principal_id, status="active"),
                CanonicalDocumentRow(
                    id=document_id,
                    source="synthetic://resource-concurrency",
                    title="Resource concurrency",
                    owner_sub=owner_sub,
                    metadata_json={},
                    nodes_json=[],
                ),
            ]
        )
        await session.flush()
        resources = LearningResourceRepository(session)
        resource = await resources.create(
            owner_sub=owner_sub,
            title="Concurrency Resource",
            organization_id=organization_id,
            created_by_principal_id=principal_id,
        )
        await resources.attach_document_for_organization(
            resource.id, organization_id, document_id
        )

        runs = ProcessingRunRepository(session)
        run = await runs.create_run(document_id, provenance_json={"kind": "resource-test"})
        await runs.transition_run(run.id, "running")
        snapshot = await runs.create_source_snapshot(
            run.id,
            source="synthetic://resource-concurrency",
            title="Resource concurrency",
            source_digest="c" * 64,
            metadata_json={},
            nodes_json=[],
        )
        await runs.select_artifact(run.id, snapshot.id)
        await runs.transition_run(run.id, "completed")
        assert await runs.publish_run(document_id, run.id)
        await session.commit()

    async def create_revision():
        async with session_factory() as session:
            revision = await LearningResourceRepository(session).create_revision_for_snapshot(
                resource.id,
                document_id,
                run.id,
                snapshot.id,
                "resource-actor",
                created_by_principal_id=principal_id,
            )
            await session.commit()
            return revision.id, revision.revision_number

    results = await asyncio.gather(create_revision(), create_revision())
    assert results[0] == results[1]
    assert results[0][1] == 1

    async with session_factory() as session:
        revisions = (
            await session.scalars(
                select(ResourceRevisionRow).where(
                    ResourceRevisionRow.resource_id == resource.id
                )
            )
        ).all()
        assert len(revisions) == 1
        assert revisions[0].created_by_principal_id == principal_id

@pytest.mark.asyncio
async def test_concurrent_same_document_runs_have_one_cas_publication_winner(session_factory):
    document_id = uuid4()
    run_ids: list[UUID] = []

    async with session_factory() as session:
        session.add(
            CanonicalDocumentRow(
                id=document_id,
                source="synthetic://concurrency-case",
                title="Concurrency case",
                metadata_json={},
                nodes_json=[],
            )
        )
        await session.flush()
        repo = ProcessingRunRepository(session)
        for _ in range(2):
            run = await repo.create_run(document_id, provenance_json={"kind": "test"})
            await repo.transition_run(run.id, "running")
            snapshot = await repo.create_source_snapshot(
                run.id,
                source="synthetic://concurrency-case",
                title="Concurrency case",
                source_digest=("a" * 63) + str(len(run_ids)),
                metadata_json={},
                nodes_json=[],
            )
            await repo.select_artifact(run.id, snapshot.id)
            await repo.transition_run(run.id, "completed")
            run_ids.append(run.id)
        await session.commit()

    async def publish(run_id: UUID) -> bool:
        async with session_factory() as session:
            published = await ProcessingRunRepository(session).publish_run(
                document_id, run_id
            )
            await session.commit()
            return published

    outcomes = await asyncio.gather(*(publish(run_id) for run_id in run_ids))
    assert sorted(outcomes) == [False, True]

    async with session_factory() as session:
        pointer = await session.get(DocumentCurrentRunRow, document_id)
        assert pointer is not None
        assert pointer.processing_run_id in run_ids
        runs = (
            await session.scalars(
                select(DocumentProcessingRunRow).where(
                    DocumentProcessingRunRow.id.in_(run_ids)
                )
            )
        ).all()
        states = {run.id: run.status for run in runs}
        assert states[pointer.processing_run_id] == "published"
        losing_run_id = next(run_id for run_id in run_ids if run_id != pointer.processing_run_id)
        assert states[losing_run_id] == "superseded"


@pytest.mark.asyncio
async def test_concurrent_resource_publication_cas_and_revision_are_one_atomic_outcome(
    session_factory,
):
    """Competing Resource runs produce one revision winner under PostgreSQL."""
    document_id, organization_id, principal_id = uuid4(), uuid4(), uuid4()

    # Establish a real prior Resource publication (R1).
    async with session_factory() as session:
        resource, first_run, first_snapshot, _plan, first_process, _unit = (
            await _seed_resource_candidate(
                session,
                document_id=document_id,
                organization_id=organization_id,
                principal_id=principal_id,
                run_sequence=1,
            )
        )
        assert await ResourceSnapshotPublicationService(session).publish_for_run(
            document_id, first_run.id, first_snapshot.id
        )
        first_process.status = "completed"
        await session.commit()
        resource_id = resource.id
        first_run_id = first_run.id

    # Two new runs capture the same published predecessor before either is
    # allowed to publish. Both carry complete Resource publication evidence.
    candidates = []
    async with session_factory() as session:
        resource = await LearningResourceRepository(session).find_by_id_for_organization(
            resource_id, organization_id
        )
        assert resource is not None
        for sequence in (2, 3):
            plan = StudyPlanRow(
                id=uuid4(),
                document_id=document_id,
                title=f"Concurrent Resource plan {sequence}",
                is_current=False,
            )
            session.add(plan)
            await session.flush()
            run = await ProcessingRunRepository(session).create_run(
                document_id,
                provenance_json={
                    "operation_type": "learning_resource",
                    "resource_operation": "reprocess",
                    "resource_id": str(resource_id),
                    "organization_id": str(organization_id),
                    "initiating_principal_id": str(principal_id),
                    "initiating_issuer": "https://identity.example.test",
                    "initiating_subject": "resource-actor",
                    "source_integrity": {"policy": "legacy_unverified"},
                },
            )
            await ProcessingRunRepository(session).transition_run(run.id, "running")
            process, _unit = await _seed_pipeline_evidence(
                session,
                resource,
                run,
                document_id,
                operation="reprocess",
                plan=plan,
                idempotency_key_digest=(str(sequence) * 64)[:64],
            )
            snapshot = await ProcessingRunRepository(session).create_source_snapshot(
                run.id,
                source=f"synthetic://resource/{document_id}",
                title=f"Concurrent source {sequence}",
                source_digest=(str(sequence) * 64)[:64],
                source_archive_id=f"resource-concurrent-archive-{sequence}",
                metadata_json={},
                nodes_json=[],
            )
            await ProcessingRunRepository(session).select_artifact(
                run.id, snapshot.id, study_plan_version_id=plan.id
            )
            # The two candidates are already-completed worker outputs awaiting
            # publication. This preserves the production invariant of one
            # active DocumentProcess per canonical source while allowing two
            # completed runs to race at the document-scoped publication CAS.
            process.status = "completed"
            await ProcessingRunRepository(session).transition_run(run.id, "completed")
            await session.flush()
            candidates.append((run.id, snapshot.id, process.id))
        await session.commit()

    async def publish_candidate(run_id: UUID, snapshot_id: UUID) -> bool:
        async with session_factory() as session:
            result = await ResourceSnapshotPublicationService(session).publish_for_run(
                document_id, run_id, snapshot_id
            )
            await session.commit()
            return result

    outcomes = await asyncio.gather(
        *(publish_candidate(run_id, snapshot_id) for run_id, snapshot_id, _ in candidates)
    )
    assert sorted(outcomes) == [False, True]

    async with session_factory() as session:
        pointer = await session.get(DocumentCurrentRunRow, document_id)
        assert pointer is not None
        winner_id = pointer.processing_run_id
        assert winner_id in {run_id for run_id, _snapshot_id, _process_id in candidates}
        runs = list(
            (
                await session.scalars(
                    select(DocumentProcessingRunRow).where(
                        DocumentProcessingRunRow.id.in_(
                            [run_id for run_id, _snapshot_id, _process_id in candidates]
                        )
                    )
                )
            ).all()
        )
        states = {run.id: run.status for run in runs}
        loser_id = next(run_id for run_id, _snapshot_id, _process_id in candidates if run_id != winner_id)
        assert states[winner_id] == "published"
        assert states[loser_id] == "superseded"

        revisions = list(
            (
                await session.scalars(
                    select(ResourceRevisionRow)
                    .where(ResourceRevisionRow.resource_id == resource_id)
                    .order_by(ResourceRevisionRow.revision_number)
                )
            ).all()
        )
        assert len(revisions) == 2
        assert revisions[0].processing_run_id == first_run_id
        assert revisions[1].processing_run_id == winner_id
        winner_snapshot_id = next(
            snapshot_id
            for run_id, snapshot_id, _process_id in candidates
            if run_id == winner_id
        )
        assert revisions[1].canonical_source_snapshot_id == winner_snapshot_id
        assert await LearningResourceRepository(session).find_revision_for_run(
            resource_id, loser_id
        ) is None

        loser_snapshot_id = next(
            snapshot_id
            for run_id, snapshot_id, _process_id in candidates
            if run_id == loser_id
        )
        with pytest.raises(ValueError, match="must select the supplied snapshot"):
            await ResourceSnapshotPublicationService(session).publish_for_run(
                document_id, winner_id, loser_snapshot_id
            )
        await session.rollback()

    # Snapshot substitution must not alter the already committed winner.
    async with session_factory() as session:
        pointer = await session.get(DocumentCurrentRunRow, document_id)
        revisions = list(
            (
                await session.scalars(
                    select(ResourceRevisionRow).where(
                        ResourceRevisionRow.resource_id == resource_id
                    )
                )
            ).all()
        )
        assert pointer is not None and pointer.processing_run_id == winner_id
        assert len(revisions) == 2


@pytest.mark.asyncio
async def test_concurrent_same_resource_run_publication_creates_one_exact_revision(
    session_factory,
):
    """Duplicate worker publication calls converge on one immutable revision."""
    document_id, organization_id, principal_id = uuid4(), uuid4(), uuid4()
    async with session_factory() as session:
        resource, run, snapshot, _plan, process, _unit = await _seed_resource_candidate(
            session,
            document_id=document_id,
            organization_id=organization_id,
            principal_id=principal_id,
            run_sequence=1,
        )
        await session.commit()
        resource_id, run_id, snapshot_id = resource.id, run.id, snapshot.id

    async def publish_duplicate() -> bool:
        async with session_factory() as session:
            published = await ResourceSnapshotPublicationService(session).publish_for_run(
                document_id, run_id, snapshot_id
            )
            await session.commit()
            return published

    outcomes = await asyncio.gather(publish_duplicate(), publish_duplicate())
    assert outcomes == [True, True]

    async with session_factory() as session:
        run = await session.get(DocumentProcessingRunRow, run_id)
        pointer = await session.get(DocumentCurrentRunRow, document_id)
        revisions = list(
            (
                await session.scalars(
                    select(ResourceRevisionRow).where(
                        ResourceRevisionRow.resource_id == resource_id
                    )
                )
            ).all()
        )
        assert run is not None and run.status == "published"
        assert pointer is not None and pointer.processing_run_id == run_id
        assert len(revisions) == 1
        assert revisions[0].processing_run_id == run_id
        assert revisions[0].canonical_source_snapshot_id == snapshot_id
