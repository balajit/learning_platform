"""PostgreSQL qualification for Resource enqueue idempotency and serialization."""

from __future__ import annotations

import asyncio
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker

from learning_platform.config import get_settings
from learning_platform.infrastructure.persistence.engine import create_engine
from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.document_process import DocumentProcessRow
from learning_platform.infrastructure.persistence.models.organization import OrganizationRow
from learning_platform.infrastructure.persistence.models.principal import PrincipalRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    DocumentProcessingRunRow,
)
from learning_platform.infrastructure.persistence.repositories.document_process import (
    DocumentProcessRepository,
)
from learning_platform.infrastructure.persistence.repositories.document_process import (
    DocumentProcessRepository,
)
from learning_platform.infrastructure.persistence.repositories.learning_resource import (
    LearningResourceRepository,
)
from learning_platform.services.learning_resource_processing_service import (
    LearningResourceProcessingService,
)

pytestmark = pytest.mark.server


@pytest.fixture
async def session_factory():
    settings = get_settings()
    database = make_url(settings.database_url).database
    if database != "book_redesign_agent_test":
        raise RuntimeError(
            "Resource processing concurrency qualification is restricted to the "
            "dedicated book_redesign_agent_test database"
        )
    engine = create_engine(settings)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        yield factory
    finally:
        # The qualification runner owns disposable database cleanup.
        await engine.dispose()


async def _seed_resource(session, source_path):
    organization_id, principal_id, document_id = uuid4(), uuid4(), uuid4()
    owner_sub = "resource-processing-concurrency"
    session.add_all(
        [
            OrganizationRow(
                id=organization_id,
                slug=f"resource-processing-{organization_id.hex[:10]}",
                name="Resource processing concurrency",
                status="active",
            ),
            PrincipalRow(id=principal_id, status="active"),
            CanonicalDocumentRow(
                id=document_id,
                source=str(source_path),
                title=source_path.name,
                owner_sub=owner_sub,
                metadata_json={},
                nodes_json=[],
            ),
        ]
    )
    await session.flush()
    resource = await LearningResourceRepository(session).create(
        owner_sub=owner_sub,
        title="Concurrency Resource",
        organization_id=organization_id,
        created_by_principal_id=principal_id,
    )
    await LearningResourceRepository(session).attach_document_for_organization(
        resource.id, organization_id, document_id
    )
    await session.flush()
    return resource.id, organization_id, principal_id, document_id


async def _enqueue(
    session_factory,
    *,
    resource_id,
    organization_id,
    principal_id,
    key,
    operation="initial_process",
):
    async with session_factory() as session:
        service = LearningResourceProcessingService(session)

        async def _authorized(**_kwargs):
            return principal_id

        service._authorization.require_permissions = _authorized
        row = await service.enqueue_resource_processing(
            issuer="https://identity.example.test",
            subject_identity="resource-processing-concurrency",
            organization_id=organization_id,
            resource_id=resource_id,
            operation=operation,
            idempotency_key=key,
        )
        await session.commit()
        return row.id, row.processing_run_id


@pytest.mark.asyncio
async def test_concurrent_same_resource_key_returns_one_durable_acceptance(
    session_factory, tmp_path
):
    source = (tmp_path / "concurrent-resource.pdf").resolve()
    source.write_bytes(b"%PDF-1.7 concurrent Resource source")
    async with session_factory() as session:
        resource_id, organization_id, principal_id, _document_id = await _seed_resource(
            session, source
        )
        await session.commit()

    results = await asyncio.gather(
        *(
            _enqueue(
                session_factory,
                resource_id=resource_id,
                organization_id=organization_id,
                principal_id=principal_id,
                key="same-concurrent-resource-key",
            )
            for _ in range(2)
        )
    )
    assert results[0] == results[1]

    async with session_factory() as session:
        process_count = await session.scalar(
            select(func.count()).select_from(DocumentProcessRow).where(
                DocumentProcessRow.resource_id == resource_id
            )
        )
        run_count = await session.scalar(
            select(func.count()).select_from(DocumentProcessingRunRow).where(
                DocumentProcessingRunRow.id == results[0][1]
            )
        )
        assert process_count == 1
        assert run_count == 1


@pytest.mark.asyncio
async def test_concurrent_distinct_keys_cannot_create_two_active_resource_runs(
    session_factory, tmp_path
):
    source = (tmp_path / "concurrent-resource-distinct.pdf").resolve()
    source.write_bytes(b"%PDF-1.7 concurrent Resource distinct keys")
    async with session_factory() as session:
        resource_id, organization_id, principal_id, _document_id = await _seed_resource(
            session, source
        )
        await session.commit()

    async def attempt(key):
        try:
            return await _enqueue(
                session_factory,
                resource_id=resource_id,
                organization_id=organization_id,
                principal_id=principal_id,
                key=key,
            )
        except ValueError as exc:
            return exc

    outcomes = await asyncio.gather(attempt("distinct-key-one"), attempt("distinct-key-two"))
    accepted = [value for value in outcomes if isinstance(value, tuple)]
    rejected = [value for value in outcomes if isinstance(value, ValueError)]
    assert len(accepted) == 1
    assert len(rejected) == 1
    assert "already pending or processing" in str(rejected[0])

    async with session_factory() as session:
        active_count = await session.scalar(
            select(func.count()).select_from(DocumentProcessRow).where(
                DocumentProcessRow.resource_id == resource_id,
                DocumentProcessRow.status.in_({"pending", "processing"}),
            )
        )
        assert active_count == 1


@pytest.mark.asyncio
async def test_concurrent_workers_claim_one_pending_resource_process(session_factory, tmp_path):
    source = (tmp_path / "concurrent-worker-claim.pdf").resolve()
    source.write_bytes(b"%PDF-1.7 concurrent Resource worker claim")
    async with session_factory() as session:
        resource_id, organization_id, principal_id, _document_id = await _seed_resource(
            session, source
        )
        await session.commit()

    process_id, run_id = await _enqueue(
        session_factory,
        resource_id=resource_id,
        organization_id=organization_id,
        principal_id=principal_id,
        key="concurrent-worker-claim",
    )

    async def claim():
        async with session_factory() as session:
            repository = DocumentProcessRepository(session)
            process = await repository.find_by_id(process_id)
            assert process is not None
            claimed = await repository.mark_processing(process)
            if claimed:
                await session.commit()
            else:
                await session.rollback()
            return claimed

    claims = await asyncio.gather(claim(), claim())
    assert sorted(claims) == [False, True]

    async with session_factory() as session:
        process = await DocumentProcessRepository(session).find_by_id(process_id)
        run = await session.get(DocumentProcessingRunRow, run_id)
        assert process is not None and process.status == "processing"
        assert run is not None and run.status == "running"


@pytest.mark.asyncio
async def test_same_key_different_resource_operation_conflicts(session_factory, tmp_path):
    source = (tmp_path / "concurrent-resource-operation.pdf").resolve()
    source.write_bytes(b"%PDF-1.7 concurrent Resource operation")
    async with session_factory() as session:
        resource_id, organization_id, principal_id, _document_id = await _seed_resource(
            session, source
        )
        await session.commit()

    await _enqueue(
        session_factory,
        resource_id=resource_id,
        organization_id=organization_id,
        principal_id=principal_id,
        key="same-key-different-operation",
    )
    with pytest.raises(ValueError, match="different operation"):
        await _enqueue(
            session_factory,
            resource_id=resource_id,
            organization_id=organization_id,
            principal_id=principal_id,
            key="same-key-different-operation",
            operation="reprocess",
        )


@pytest.mark.asyncio
async def test_concurrent_pollers_claim_one_resource_process(session_factory, tmp_path):
    source = (tmp_path / "concurrent-resource-claim.pdf").resolve()
    source.write_bytes(b"%PDF-1.7 concurrent Resource worker claim")
    async with session_factory() as session:
        resource_id, organization_id, principal_id, _document_id = await _seed_resource(
            session, source
        )
        await session.commit()

    process_id, run_id = await _enqueue(
        session_factory,
        resource_id=resource_id,
        organization_id=organization_id,
        principal_id=principal_id,
        key="single-resource-worker-claim",
    )

    async def claim():
        async with session_factory() as session:
            process = await session.get(DocumentProcessRow, process_id)
            assert process is not None
            claimed = await DocumentProcessRepository(session).mark_processing(process)
            if claimed:
                await session.commit()
            else:
                await session.rollback()
            return claimed

    claims = await asyncio.gather(claim(), claim())
    assert sorted(claims) == [False, True]

    async with session_factory() as session:
        process = await session.get(DocumentProcessRow, process_id)
        run = await session.get(DocumentProcessingRunRow, run_id)
        assert process is not None and process.status == "processing"
        assert run is not None and run.status == "running"
