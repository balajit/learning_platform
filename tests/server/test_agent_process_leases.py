"""PostgreSQL qualification for AgentProcess leases and revision uniqueness.

This module writes only synthetic rows to the explicitly isolated
``book_redesign_agent_test`` database. It never creates or drops tables and
leaves its rows in place with unique IDs.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from learning_platform.config import get_settings
from learning_platform.infrastructure.persistence.engine import create_engine
from learning_platform.infrastructure.persistence.models.agent_process import AgentProcessRow
from learning_platform.infrastructure.persistence.models.book import BookRow
from learning_platform.infrastructure.persistence.models.book_readiness_assessment import (
    BookReadinessAssessmentRow,
)
from learning_platform.infrastructure.persistence.models.book_revision import BookRevisionRow
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    CanonicalSourceSnapshotRow,
    DocumentProcessingRunArtifactRow,
    DocumentProcessingRunRow,
)
from learning_platform.infrastructure.persistence.models.sequence import StudyPlanRow
from learning_platform.infrastructure.persistence.repositories.agent_process import (
    AgentProcessRepository,
)

pytestmark = pytest.mark.server


@pytest.fixture
async def session_factory():
    settings = get_settings()
    database = make_url(settings.database_url).database
    if database != "book_redesign_agent_test":
        raise RuntimeError(
            "AgentProcess lease qualification is restricted to the dedicated "
            "book_redesign_agent_test database"
        )
    engine = create_engine(settings)
    async with engine.connect() as connection:
        current_database = await connection.scalar(text("SELECT current_database()"))
        current_head = await connection.scalar(text("SELECT version_num FROM alembic_version_lp"))
        if current_database != "book_redesign_agent_test" or current_head != "lp016":
            raise RuntimeError(
                "AgentProcess lease qualification requires book_redesign_agent_test "
                "at LP migration head lp016"
            )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    yield factory
    await engine.dispose()


async def _seed_agent_job(session) -> AgentProcessRow:
    document_id = uuid4()
    run_id = uuid4()
    snapshot_id = uuid4()
    book_id = uuid4()
    revision_id = uuid4()
    plan_id = uuid4()
    assessment_id = uuid4()
    job = AgentProcessRow(
        id=uuid4(),
        document_id=document_id,
        processing_run_id=run_id,
        book_revision_id=revision_id,
        study_plan_version_id=plan_id,
        readiness_assessment_id=assessment_id,
        status="pending",
    )
    digest = "a" * 64
    now = datetime.now(timezone.utc)
    session.add(
        CanonicalDocumentRow(
            id=document_id,
            source="synthetic://agent-process-lease",
            title="Synthetic lease qualification",
            metadata_json={},
            nodes_json=[],
        )
    )
    await session.flush()
    session.add(
        DocumentProcessingRunRow(
            id=run_id,
            document_id=document_id,
            run_sequence=1,
            status="completed",
            expected_current_run_id=None,
            provenance_json={"kind": "synthetic-agent-process-lease"},
            detail_json={},
            started_at=now,
            completed_at=now,
        )
    )
    await session.flush()
    session.add(
        CanonicalSourceSnapshotRow(
            id=snapshot_id,
            document_id=document_id,
            processing_run_id=run_id,
            source="synthetic://agent-process-lease",
            source_type="synthetic",
            title="Synthetic lease qualification",
            metadata_json={},
            nodes_json=[],
            source_digest=digest,
            source_archive_id="synthetic-agent-process-lease",
        )
    )
    session.add(BookRow(id=book_id, document_id=document_id, title="Synthetic lease book"))
    session.add(
        StudyPlanRow(
            id=plan_id,
            document_id=document_id,
            title="Synthetic lease plan",
            is_current=False,
        )
    )
    await session.flush()
    session.add(
        BookRevisionRow(
            id=revision_id,
            book_id=book_id,
            source_document_id=document_id,
            processing_run_id=run_id,
            source_snapshot_id=snapshot_id,
            source_snapshot_digest=digest,
            source_provenance_version=1,
            revision_number=1,
            revision_fingerprint="b" * 64,
            source_digest=digest,
            source_archive_id="synthetic-agent-process-lease",
            domain_schema_version="1",
            structural_analyzer_version="1",
            assembler_version="1",
            mapping_version="1",
            normalization_version="1",
            content_transformation_version="1",
            configuration_digest="c" * 64,
            eligible_learning_unit_ids_json=[],
            learning_unit_mapping_digest="d" * 64,
            canonical_source_node_ids_json=[],
            validation_report_id=uuid4(),
            validation_report_json={},
        )
    )
    await session.flush()
    session.add(
        DocumentProcessingRunArtifactRow(
            id=uuid4(),
            document_id=document_id,
            processing_run_id=run_id,
            canonical_source_snapshot_id=snapshot_id,
            book_id=book_id,
            book_revision_id=revision_id,
            study_plan_version_id=plan_id,
        )
    )
    await session.flush()
    session.add(
        BookReadinessAssessmentRow(
            id=assessment_id,
            book_revision_id=revision_id,
            study_plan_version_id=plan_id,
            processing_run_id=run_id,
            unit_set_digest="e" * 64,
            rules_version="synthetic-lease-test",
            assembly_status="ready",
            structural_status="valid",
            source_fidelity_status="supported",
            learning_readiness="ready",
            publication_status="published",
            validation_report_id=uuid4(),
            validation_report_json={},
            readiness_diagnostics_json=[],
        )
    )
    await session.flush()
    session.add(job)
    await session.flush()
    return job


@pytest.mark.asyncio
async def test_postgres_workers_claim_one_agent_process_once(session_factory) -> None:
    async with session_factory() as session:
        job = await _seed_agent_job(session)
        await session.commit()
        process_id = job.id

    claim_barrier = asyncio.Barrier(2)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    worker_claims: list[tuple[UUID, UUID]] = [(uuid4(), uuid4()), (uuid4(), uuid4())]

    async def claim_as_worker(worker_id: UUID, token: UUID) -> bool:
        async with session_factory() as session:
            candidate = await session.get(AgentProcessRow, process_id)
            assert candidate is not None and candidate.status == "pending"
            await claim_barrier.wait()
            claimed = await AgentProcessRepository(session).claim_pending(
                candidate,
                worker_id,
                token,
                now + timedelta(minutes=5),
                now=now,
            )
            await session.commit()
            return claimed

    outcomes = await asyncio.gather(
        *(claim_as_worker(worker_id, token) for worker_id, token in worker_claims)
    )
    assert sorted(outcomes) == [False, True]
    winner = worker_claims[outcomes.index(True)]

    async with session_factory() as session:
        claimed = await session.get(AgentProcessRow, process_id)
        assert claimed is not None
        assert claimed.status == "processing"
        assert (claimed.lease_owner_id, claimed.lease_token) == winner
        assert await AgentProcessRepository(session).mark_completed_claim(
            process_id, winner[0], winner[1]
        )
        await session.commit()


@pytest.mark.asyncio
async def test_postgres_expired_agent_process_lease_is_reclaimed(session_factory) -> None:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    owner_id, lease_token = uuid4(), uuid4()
    async with session_factory() as session:
        job = await _seed_agent_job(session)
        job.status = "processing"
        job.lease_owner_id = owner_id
        job.lease_token = lease_token
        job.lease_expires_at = now - timedelta(seconds=1)
        await session.commit()
        process_id = job.id

    async with session_factory() as session:
        repo = AgentProcessRepository(session)
        expired = await repo.find_expired_processing(now=now)
        candidate = next((row for row in expired if row.id == process_id), None)
        assert candidate is not None
        assert await repo.reclaim_expired_processing(
            candidate, "synthetic expired lease recovery", now=now
        )
        assert not await repo.mark_completed_claim(process_id, owner_id, lease_token, now=now)
        await session.commit()

    retry_owner, retry_token = uuid4(), uuid4()
    retry_now = datetime.now(timezone.utc).replace(tzinfo=None)
    async with session_factory() as session:
        reclaimed = await session.get(AgentProcessRow, process_id)
        assert reclaimed is not None
        assert reclaimed.status == "pending"
        assert reclaimed.retry_count == 1
        assert reclaimed.lease_owner_id is None
        assert reclaimed.lease_token is None
        assert reclaimed.lease_expires_at is None
        assert await AgentProcessRepository(session).claim_pending(
            reclaimed,
            retry_owner,
            retry_token,
            retry_now + timedelta(minutes=5),
            now=retry_now,
        )
        await session.commit()

    async with session_factory() as session:
        assert await AgentProcessRepository(session).mark_completed_claim(
            process_id, retry_owner, retry_token
        )
        await session.commit()


@pytest.mark.asyncio
async def test_postgres_partial_index_rejects_second_active_tuple_for_revision(
    session_factory,
) -> None:
    async with session_factory() as session:
        first = await _seed_agent_job(session)
        second_assessment = BookReadinessAssessmentRow(
            id=uuid4(),
            book_revision_id=first.book_revision_id,
            study_plan_version_id=first.study_plan_version_id,
            processing_run_id=first.processing_run_id,
            unit_set_digest="f" * 64,
            rules_version="synthetic-lease-test-second-assessment",
            assembly_status="ready",
            structural_status="valid",
            source_fidelity_status="supported",
            learning_readiness="ready",
            publication_status="published",
            validation_report_id=uuid4(),
            validation_report_json={},
            readiness_diagnostics_json=[],
        )
        session.add(second_assessment)
        await session.flush()
        second = AgentProcessRow(
            id=uuid4(),
            document_id=first.document_id,
            processing_run_id=first.processing_run_id,
            book_revision_id=first.book_revision_id,
            study_plan_version_id=first.study_plan_version_id,
            readiness_assessment_id=second_assessment.id,
            status="pending",
        )
        with pytest.raises(IntegrityError):
            async with session.begin_nested():
                session.add(second)
                await session.flush()

        active = (
            await session.scalars(
                select(AgentProcessRow).where(
                    AgentProcessRow.book_revision_id == first.book_revision_id,
                    AgentProcessRow.status.in_(("pending", "processing")),
                )
            )
        ).all()
        assert [row.id for row in active] == [first.id]
        await AgentProcessRepository(session).mark_cancelled(
            first, "synthetic active-index qualification complete"
        )
        await session.commit()
