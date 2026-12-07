"""PostgreSQL qualification for Resource enqueue idempotency and serialization."""

from __future__ import annotations

import asyncio
from uuid import uuid4

import pytest
from sqlalchemy import func, select, text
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
    async with engine.connect() as connection:
        current_revision = await connection.scalar(
            text("SELECT version_num FROM alembic_version_lp")
        )
    if current_revision != "lp033":
        raise RuntimeError(
            "PostgreSQL B4 constraint/concurrency tests require the migration-created "
            f"lp033 schema; found {current_revision!r}"
        )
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


async def _retry(
    session_factory,
    *,
    resource_id,
    organization_id,
    principal_id,
    process_id,
    key,
):
    async with session_factory() as session:
        service = LearningResourceProcessingService(session)

        async def _authorized(**_kwargs):
            return principal_id

        service._authorization.require_permissions = _authorized
        row = await service.retry_resource_processing(
            issuer="https://identity.example.test",
            subject_identity="resource-processing-concurrency",
            organization_id=organization_id,
            resource_id=resource_id,
            process_id=process_id,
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
            select(func.count())
            .select_from(DocumentProcessRow)
            .where(DocumentProcessRow.resource_id == resource_id)
        )
        run_count = await session.scalar(
            select(func.count())
            .select_from(DocumentProcessingRunRow)
            .where(DocumentProcessingRunRow.id == results[0][1])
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
            select(func.count())
            .select_from(DocumentProcessRow)
            .where(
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
async def test_concurrent_same_key_resource_retry_returns_one_new_attempt(
    session_factory, tmp_path
):
    source = (tmp_path / "concurrent-resource-retry-same-key.pdf").resolve()
    source.write_bytes(b"%PDF-1.7 concurrent Resource retry")
    async with session_factory() as session:
        resource_id, organization_id, principal_id, _document_id = await _seed_resource(
            session, source
        )
        await session.commit()

    parent_id, parent_run_id = await _enqueue(
        session_factory,
        resource_id=resource_id,
        organization_id=organization_id,
        principal_id=principal_id,
        key="resource-retry-parent-same-key",
    )
    async with session_factory() as session:
        parent = await session.get(DocumentProcessRow, parent_id)
        parent_run = await session.get(DocumentProcessingRunRow, parent_run_id)
        assert parent is not None and parent_run is not None
        parent.status = "failed"
        parent_run.status = "failed"
        await session.commit()

    results = await asyncio.gather(
        *(
            _retry(
                session_factory,
                resource_id=resource_id,
                organization_id=organization_id,
                principal_id=principal_id,
                process_id=parent_id,
                key="same-concurrent-resource-retry-key",
            )
            for _ in range(2)
        )
    )
    assert results[0] == results[1]
    assert results[0][0] != parent_id
    assert results[0][1] != parent_run_id

    async with session_factory() as session:
        processes = (
            await session.scalars(
                select(DocumentProcessRow).where(DocumentProcessRow.resource_id == resource_id)
            )
        ).all()
        runs = (
            await session.scalars(
                select(DocumentProcessingRunRow).where(
                    DocumentProcessingRunRow.document_id == parent.document_id
                )
            )
        ).all()
        assert len(processes) == 2
        assert len(runs) == 2


@pytest.mark.asyncio
async def test_concurrent_distinct_resource_retry_keys_allow_only_one_active_attempt(
    session_factory, tmp_path
):
    source = (tmp_path / "concurrent-resource-retry-distinct-keys.pdf").resolve()
    source.write_bytes(b"%PDF-1.7 concurrent Resource retry distinct keys")
    async with session_factory() as session:
        resource_id, organization_id, principal_id, _document_id = await _seed_resource(
            session, source
        )
        await session.commit()

    parent_id, parent_run_id = await _enqueue(
        session_factory,
        resource_id=resource_id,
        organization_id=organization_id,
        principal_id=principal_id,
        key="resource-retry-parent-distinct-keys",
    )
    async with session_factory() as session:
        parent = await session.get(DocumentProcessRow, parent_id)
        parent_run = await session.get(DocumentProcessingRunRow, parent_run_id)
        assert parent is not None and parent_run is not None
        parent.status = "failed"
        parent_run.status = "failed"
        await session.commit()

    async def attempt(key):
        try:
            return await _retry(
                session_factory,
                resource_id=resource_id,
                organization_id=organization_id,
                principal_id=principal_id,
                process_id=parent_id,
                key=key,
            )
        except ValueError as exc:
            return exc

    outcomes = await asyncio.gather(
        attempt("resource-retry-distinct-one"),
        attempt("resource-retry-distinct-two"),
    )
    accepted = [value for value in outcomes if isinstance(value, tuple)]
    rejected = [value for value in outcomes if isinstance(value, ValueError)]
    assert len(accepted) == 1
    assert len(rejected) == 1
    assert "already pending or processing" in str(rejected[0])

    async with session_factory() as session:
        active_count = await session.scalar(
            select(func.count())
            .select_from(DocumentProcessRow)
            .where(
                DocumentProcessRow.resource_id == resource_id,
                DocumentProcessRow.status.in_({"pending", "processing"}),
            )
        )
        assert active_count == 1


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


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("field", "value", "constraint"),
    [
        ("resource_id", None, "ck_lp_document_process_resource_fields"),
        ("organization_id", None, "ck_lp_document_process_resource_fields"),
        ("resource_operation", None, "ck_lp_document_process_resource_fields"),
        ("idempotency_key_sha256", None, "ck_lp_document_process_resource_fields"),
        ("request_fingerprint_sha256", None, "ck_lp_document_process_resource_fields"),
        ("resource_operation", "retry", "ck_lp_document_process_resource_operation"),
        ("idempotency_key_sha256", "bad", "ck_lp_document_process_resource_key_digest"),
        (
            "request_fingerprint_sha256",
            "bad",
            "ck_lp_document_process_resource_fingerprint_digest",
        ),
        ("resource_id", uuid4(), "fk_lp_document_process_resource_organization"),
    ],
)
async def test_postgresql_rejects_invalid_resource_typed_field_combinations(
    session_factory, tmp_path, field, value, constraint
):
    """Exercise actual PostgreSQL CHECK constraints, not only metadata inspection."""
    from sqlalchemy.exc import IntegrityError

    source = (tmp_path / f"constraint-{field}-{uuid4().hex}.pdf").resolve()
    source.write_bytes(b"%PDF-1.7 typed identity constraint test")
    async with session_factory() as session:
        resource_id, organization_id, principal_id, _document_id = await _seed_resource(
            session, source
        )
        await session.commit()

    process_id, _run_id = await _enqueue(
        session_factory,
        resource_id=resource_id,
        organization_id=organization_id,
        principal_id=principal_id,
        key=f"constraint-baseline-{uuid4().hex}",
    )
    async with session_factory() as session:
        original = await session.get(DocumentProcessRow, process_id)
        assert original is not None
        values = {
            "id": uuid4(),
            "document_id": original.document_id,
            "processing_run_id": original.processing_run_id,
            "source": original.source,
            "abs_path": f"{original.abs_path}.invalid-{uuid4().hex}",
            "status": "failed",
            "resource_id": original.resource_id,
            "organization_id": original.organization_id,
            "resource_operation": original.resource_operation,
            "idempotency_key_sha256": "f" * 64,
            "request_fingerprint_sha256": "e" * 64,
        }
        values[field] = value
        with pytest.raises(IntegrityError) as exc:
            async with session.begin_nested():
                session.add(DocumentProcessRow(**values))
                await session.flush()
        assert constraint in str(exc.value.orig)


@pytest.mark.asyncio
async def test_postgresql_rejects_resource_organization_composite_fk_mismatch(
    session_factory, tmp_path
):
    from sqlalchemy.exc import IntegrityError

    source = (tmp_path / "constraint-resource-org.pdf").resolve()
    source.write_bytes(b"%PDF-1.7 resource organization FK")
    async with session_factory() as session:
        resource_id, organization_id, principal_id, _document_id = await _seed_resource(
            session, source
        )
        await session.commit()
    process_id, _run_id = await _enqueue(
        session_factory,
        resource_id=resource_id,
        organization_id=organization_id,
        principal_id=principal_id,
        key=f"constraint-org-baseline-{uuid4().hex}",
    )
    async with session_factory() as session:
        original = await session.get(DocumentProcessRow, process_id)
        assert original is not None
        with pytest.raises(IntegrityError) as exc:
            async with session.begin_nested():
                session.add(
                    DocumentProcessRow(
                        id=uuid4(),
                        document_id=original.document_id,
                        processing_run_id=original.processing_run_id,
                        source=original.source,
                        abs_path=f"{original.abs_path}.foreign-org",
                        status="failed",
                        resource_id=original.resource_id,
                        organization_id=uuid4(),
                        resource_operation=original.resource_operation,
                        idempotency_key_sha256="a" * 64,
                        request_fingerprint_sha256="b" * 64,
                    )
                )
                await session.flush()
        assert "fk_lp_document_process_resource_organization" in str(exc.value.orig)


@pytest.mark.asyncio
async def test_postgresql_rejects_resource_document_composite_fk_mismatch(
    session_factory, tmp_path
):
    from sqlalchemy.exc import IntegrityError

    from learning_platform.infrastructure.persistence.repositories.processing_run import (
        ProcessingRunRepository,
    )

    source = (tmp_path / "constraint-resource-document.pdf").resolve()
    source.write_bytes(b"%PDF-1.7 resource document FK")
    async with session_factory() as session:
        resource_id, organization_id, principal_id, _document_id = await _seed_resource(
            session, source
        )
        await session.commit()
    process_id, _run_id = await _enqueue(
        session_factory,
        resource_id=resource_id,
        organization_id=organization_id,
        principal_id=principal_id,
        key=f"constraint-doc-baseline-{uuid4().hex}",
    )
    async with session_factory() as session:
        original = await session.get(DocumentProcessRow, process_id)
        assert original is not None
        other_document_id = uuid4()
        other_source = f"{source}.other-document"
        session.add(
            CanonicalDocumentRow(
                id=other_document_id,
                source=other_source,
                title="Other document",
                metadata_json={},
                nodes_json=[],
            )
        )
        await session.flush()
        other_run = await ProcessingRunRepository(session).create_run(
            other_document_id, provenance_json={}
        )
        with pytest.raises(IntegrityError) as exc:
            async with session.begin_nested():
                session.add(
                    DocumentProcessRow(
                        id=uuid4(),
                        document_id=other_document_id,
                        processing_run_id=other_run.id,
                        source=other_source,
                        abs_path=f"{other_source}.process",
                        status="failed",
                        resource_id=original.resource_id,
                        organization_id=original.organization_id,
                        resource_operation=original.resource_operation,
                        idempotency_key_sha256="c" * 64,
                        request_fingerprint_sha256="d" * 64,
                    )
                )
                await session.flush()
        assert "fk_lp_document_process_resource_document" in str(exc.value.orig)


@pytest.mark.asyncio
async def test_postgresql_rejects_duplicate_resource_scoped_idempotency_digest(
    session_factory, tmp_path
):
    from sqlalchemy.exc import IntegrityError

    source = (tmp_path / "constraint-resource-key.pdf").resolve()
    source.write_bytes(b"%PDF-1.7 resource key uniqueness")
    async with session_factory() as session:
        resource_id, organization_id, principal_id, _document_id = await _seed_resource(
            session, source
        )
        await session.commit()
    process_id, _run_id = await _enqueue(
        session_factory,
        resource_id=resource_id,
        organization_id=organization_id,
        principal_id=principal_id,
        key=f"constraint-key-baseline-{uuid4().hex}",
    )
    async with session_factory() as session:
        original = await session.get(DocumentProcessRow, process_id)
        assert original is not None
        with pytest.raises(IntegrityError) as exc:
            async with session.begin_nested():
                session.add(
                    DocumentProcessRow(
                        id=uuid4(),
                        document_id=original.document_id,
                        processing_run_id=original.processing_run_id,
                        source=original.source,
                        abs_path=f"{original.abs_path}.duplicate-key",
                        status="failed",
                        resource_id=original.resource_id,
                        organization_id=original.organization_id,
                        resource_operation=original.resource_operation,
                        idempotency_key_sha256=original.idempotency_key_sha256,
                        request_fingerprint_sha256=original.request_fingerprint_sha256,
                    )
                )
                await session.flush()
        assert "uq_lp_document_process_resource_idempotency" in str(exc.value.orig)
