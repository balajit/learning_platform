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
from learning_platform.infrastructure.persistence.repositories.learning_resource import (
    LearningResourceRepository,
)
from learning_platform.infrastructure.persistence.repositories.processing_run import (
    ProcessingRunRepository,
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
