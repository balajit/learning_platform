"""B4 Resource processing acceptance transaction failure and replay tests."""

from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import event, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from learning_platform.api.routes import learning_resources
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.document_process import DocumentProcessRow
from learning_platform.infrastructure.persistence.models.organization import OrganizationRow
from learning_platform.infrastructure.persistence.models.principal import PrincipalRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    DocumentProcessingRunRow,
)
from learning_platform.infrastructure.persistence.repositories.learning_resource import (
    LearningResourceRepository,
)
from learning_platform.services.learning_resource_processing_service import (
    LearningResourceProcessingService as ProcessingService,
)


@pytest.fixture
async def processing_api_state(tmp_path, monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    organization_id, principal_id, document_id = uuid4(), uuid4(), uuid4()
    issuer, subject = "https://identity.example.test", "transaction-actor"
    source = (tmp_path / "transaction-source.pdf").resolve()
    source.write_bytes(b"%PDF-1.7 transaction failure matrix")

    async with factory() as session:
        session.add_all(
            [
                OrganizationRow(
                    id=organization_id,
                    slug=f"transaction-{organization_id.hex[:8]}",
                    name="Transaction Test",
                    status="active",
                ),
                PrincipalRow(id=principal_id, status="active"),
                CanonicalDocumentRow(
                    id=document_id,
                    source=str(source),
                    title=source.name,
                    owner_sub=subject,
                    metadata_json={},
                    nodes_json=[],
                ),
            ]
        )
        await session.flush()
        resource = await LearningResourceRepository(session).create(
            owner_sub=subject,
            title="Transaction Resource",
            organization_id=organization_id,
            created_by_principal_id=principal_id,
        )
        await LearningResourceRepository(session).attach_document_for_organization(
            resource.id, organization_id, document_id
        )
        await session.commit()
        resource_id = resource.id

    def service_factory(session):
        service = ProcessingService(session)

        async def authorized(**_kwargs):
            return principal_id

        service._authorization.require_permissions = authorized
        return service

    monkeypatch.setattr(
        learning_resources, "LearningResourceProcessingService", service_factory
    )
    principal = AuthenticatedPrincipal(issuer=issuer, subject=subject)
    yield {
        "factory": factory,
        "organization_id": organization_id,
        "resource_id": resource_id,
        "principal": principal,
        "source": source,
    }
    await engine.dispose()


async def _process(state, session, key):
    return await learning_resources.process_learning_resource(
        state["organization_id"],
        state["resource_id"],
        session,
        state["principal"],
        key,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("failure_boundary", ["processing_run_flush", "document_process_flush"])
async def test_flush_failure_rolls_back_entire_resource_acceptance(
    processing_api_state, failure_boundary
):
    state = processing_api_state
    async with state["factory"]() as session:
        target_model = (
            DocumentProcessingRunRow
            if failure_boundary == "processing_run_flush"
            else DocumentProcessRow
        )

        def fail_target_flush(sync_session, _flush_context, _instances):
            if any(isinstance(row, target_model) for row in sync_session.new):
                raise OperationalError(
                    "INSERT",
                    {},
                    RuntimeError(f"injected {failure_boundary} failure"),
                )

        event.listen(session.sync_session, "before_flush", fail_target_flush)
        with pytest.raises(HTTPException) as exc:
            await _process(state, session, f"failure-{failure_boundary}")
        event.remove(session.sync_session, "before_flush", fail_target_flush)
        assert exc.value.status_code == 503
        await session.rollback()

    async with state["factory"]() as session:
        process_count = await session.scalar(
            select(func.count()).select_from(DocumentProcessRow).where(
                DocumentProcessRow.resource_id == state["resource_id"]
            )
        )
        run_count = await session.scalar(
            select(func.count()).select_from(DocumentProcessingRunRow).where(
                DocumentProcessingRunRow.document_id.is_not(None)
            )
        )
        assert process_count == 0
        assert run_count == 0


@pytest.mark.asyncio
async def test_commit_failure_before_database_commit_leaves_no_partial_acceptance(
    processing_api_state, monkeypatch
):
    state = processing_api_state
    original_commit = AsyncSession.commit

    async def fail_before_commit(session):
        raise OperationalError("COMMIT", {}, RuntimeError("injected pre-commit failure"))

    monkeypatch.setattr(AsyncSession, "commit", fail_before_commit)
    async with state["factory"]() as session:
        with pytest.raises(HTTPException) as exc:
            await _process(state, session, "pre-commit-failure")
        assert exc.value.status_code == 503
        await session.rollback()

    monkeypatch.setattr(AsyncSession, "commit", original_commit)
    async with state["factory"]() as session:
        assert await session.scalar(select(func.count()).select_from(DocumentProcessRow)) == 0
        assert await session.scalar(
            select(func.count()).select_from(DocumentProcessingRunRow)
        ) == 0


@pytest.mark.asyncio
async def test_ambiguous_commit_is_resolved_by_exact_idempotent_api_replay(
    processing_api_state, monkeypatch
):
    state = processing_api_state
    original_commit = AsyncSession.commit
    lost_ack = {"pending": True}

    async def commit_then_lose_ack(session):
        await original_commit(session)
        if lost_ack["pending"]:
            lost_ack["pending"] = False
            raise OperationalError(
                "COMMIT", {}, RuntimeError("simulated connection loss after commit"),
                connection_invalidated=True,
            )

    monkeypatch.setattr(AsyncSession, "commit", commit_then_lose_ack)
    key = "ambiguous-commit-replay"
    async with state["factory"]() as session:
        with pytest.raises(HTTPException) as exc:
            await _process(state, session, key)
        assert exc.value.status_code == 503

    # The first transaction committed despite the lost acknowledgement. The
    # retry must discover and return the exact durable acceptance, not create
    # another process/run pair.
    async with state["factory"]() as session:
        replay = await _process(state, session, key)
        await session.commit()

    assert replay.resource_id == state["resource_id"]
    async with state["factory"]() as session:
        processes = (
            await session.scalars(
                select(DocumentProcessRow).where(
                    DocumentProcessRow.resource_id == state["resource_id"]
                )
            )
        ).all()
        assert len(processes) == 1
        assert replay.process_id == processes[0].id
        assert replay.processing_run_id == processes[0].processing_run_id
        runs = (
            await session.scalars(
                select(DocumentProcessingRunRow).where(
                    DocumentProcessingRunRow.id == processes[0].processing_run_id
                )
            )
        ).all()
        assert len(runs) == 1
