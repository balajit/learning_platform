"""PostgreSQL qualification for same-document ProcessingRun publication CAS."""

from __future__ import annotations

import asyncio
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker

from learning_platform.config import get_settings
from learning_platform.infrastructure.persistence.engine import create_engine
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    DocumentCurrentRunRow,
    DocumentProcessingRunRow,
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
    async with engine.connect() as connection:
        current_database = await connection.scalar(text("SELECT current_database()"))
        current_head = await connection.scalar(text("SELECT version_num FROM alembic_version_lp"))
        if current_database != "book_redesign_agent_test" or current_head != "lp016":
            raise RuntimeError(
                "ProcessingRun concurrency qualification requires book_redesign_agent_test "
                "at LP migration head lp016"
            )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    yield factory
    await engine.dispose()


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
            published = await ProcessingRunRepository(session).publish_run(document_id, run_id)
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
                select(DocumentProcessingRunRow).where(DocumentProcessingRunRow.id.in_(run_ids))
            )
        ).all()
        states = {run.id: run.status for run in runs}
        assert states[pointer.processing_run_id] == "published"
        losing_run_id = next(run_id for run_id in run_ids if run_id != pointer.processing_run_id)
        assert states[losing_run_id] == "superseded"
