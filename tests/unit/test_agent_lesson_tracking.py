"""Tests for revision-pinned agent jobs and revision/node tracking repositories."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from learning_platform.infrastructure.persistence.models.agent_process import AgentProcessRow
from learning_platform.models.book import LearningReadinessStatus


@pytest.fixture
async def agent_session_factory(tmp_path):
    from learning_platform.infrastructure.persistence.models import Base

    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'agent-process.db'}",
        connect_args={"timeout": 10},
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    yield factory
    await engine.dispose()


def _set_execution_scope(session, process_id, revision_id, run_id=None, document_id=None) -> None:
    session.info = {
        "learning_platform.agent_execution_scope": {
            "agent_process_id": process_id,
            "processing_run_id": run_id or uuid4(),
            "book_revision_id": revision_id,
            "document_id": document_id or uuid4(),
        }
    }


class TestAgentProcessRepository:
    @pytest.mark.asyncio
    async def test_create_entry_rejects_incomplete_readiness_tuple(self) -> None:
        from learning_platform.infrastructure.persistence.repositories.agent_process import (
            AgentProcessRepository,
            AgentRevisionNotEligibleError,
        )

        repo = AgentProcessRepository(MagicMock())
        with pytest.raises(AgentRevisionNotEligibleError, match="require Book revision"):
            await repo.create_entry(uuid4(), book_revision_id=None)

    @pytest.mark.asyncio
    async def test_exact_current_tuple_is_loaded_and_verified(self) -> None:
        from learning_platform.infrastructure.persistence.repositories.agent_process import (
            AgentProcessRepository,
        )
        from learning_platform.services.book_revision_readiness import (
            BOOK_READINESS_RULES_VERSION,
            study_plan_unit_set_digest,
        )

        document_id, run_id, revision_id, plan_id, assessment_id, unit_id = (
            uuid4() for _ in range(6)
        )
        revision = MagicMock()
        revision.id = revision_id
        revision.is_current = True
        revision.manifest.source_document_id = document_id
        plan = MagicMock()
        plan.id = plan_id
        plan.lessons = [MagicMock(unit_id=unit_id)]
        assessment = MagicMock()
        assessment.id = assessment_id
        assessment.book_revision_id = revision_id
        assessment.processing_run_id = run_id
        assessment.study_plan_version_id = plan_id
        assessment.unit_set_digest = study_plan_unit_set_digest(plan_id, [unit_id])
        assessment.rules_version = BOOK_READINESS_RULES_VERSION
        assessment.readiness.learning_readiness = LearningReadinessStatus.READY
        with (
            patch(
                "learning_platform.infrastructure.persistence.repositories.agent_process.BookRepository"
            ) as book_repo_class,
            patch(
                "learning_platform.infrastructure.persistence.repositories.agent_process.StudyPlanRepository"
            ) as plan_repo_class,
            patch(
                "learning_platform.infrastructure.persistence.repositories.agent_process.BookReadinessAssessmentRepository"
            ) as assessment_repo_class,
            patch(
                "learning_platform.infrastructure.persistence.repositories.agent_process.validate_book_revision_readiness",
                return_value=assessment,
            ),
        ):
            book_repo = book_repo_class.return_value
            book_repo.find_revision_by_id = AsyncMock(return_value=revision)
            book_repo.find_current_revision_by_document = AsyncMock(return_value=revision)
            plan_repo_class.return_value.find_by_version = AsyncMock(return_value=plan)
            assessment_repo = assessment_repo_class.return_value
            assessment_repo.find_by_id = AsyncMock(return_value=assessment)
            assessment_repo.find_by_key = AsyncMock(return_value=assessment)
            assessment_repo.find_current_run_artifact = AsyncMock(
                return_value=MagicMock(
                    processing_run_id=run_id,
                    book_revision_id=revision_id,
                    study_plan_version_id=plan_id,
                )
            )
            result = await AgentProcessRepository(MagicMock()).require_ready_current_assessment(
                document_id, revision_id, plan_id, assessment_id, run_id
            )

        assert result == (revision, assessment)
        book_repo.find_revision_by_id.assert_awaited_once_with(revision_id)
        book_repo.find_current_revision_by_document.assert_awaited_once_with(document_id)

    @pytest.mark.asyncio
    async def test_superseded_plan_version_is_refused_without_assessment_fallback(self) -> None:
        from learning_platform.infrastructure.persistence.repositories.agent_process import (
            AgentProcessRepository,
            AgentRevisionNotEligibleError,
        )

        document_id, run_id, revision_id, pinned_plan_id, assessment_id = (
            uuid4() for _ in range(5)
        )
        assessment = MagicMock()
        assessment.processing_run_id = run_id
        with (
            patch(
                "learning_platform.infrastructure.persistence.repositories.agent_process.BookRepository"
            ),
            patch(
                "learning_platform.infrastructure.persistence.repositories.agent_process.BookReadinessAssessmentRepository"
            ) as assessment_repo_class,
        ):
            assessment_repo = assessment_repo_class.return_value
            assessment_repo.find_by_id = AsyncMock(return_value=assessment)
            assessment_repo.find_current_run_artifact = AsyncMock(
                return_value=MagicMock(
                    processing_run_id=run_id,
                    book_revision_id=revision_id,
                    study_plan_version_id=uuid4(),
                )
            )
            with pytest.raises(AgentRevisionNotEligibleError, match="current run artifact"):
                await AgentProcessRepository(MagicMock()).require_ready_current_assessment(
                    document_id, revision_id, pinned_plan_id, assessment_id, run_id
                )

    @pytest.mark.asyncio
    async def test_blocked_assessment_is_refused(self) -> None:
        from learning_platform.infrastructure.persistence.repositories.agent_process import (
            AgentProcessRepository,
            AgentRevisionNotEligibleError,
        )
        from learning_platform.services.book_revision_readiness import (
            BOOK_READINESS_RULES_VERSION,
            study_plan_unit_set_digest,
        )

        document_id, run_id, revision_id, plan_id, assessment_id, unit_id = (
            uuid4() for _ in range(6)
        )
        revision = MagicMock()
        revision.id = revision_id
        revision.is_current = True
        revision.manifest.source_document_id = document_id
        plan = MagicMock()
        plan.id = plan_id
        plan.lessons = [MagicMock(unit_id=unit_id)]
        assessment = MagicMock()
        assessment.id = assessment_id
        assessment.book_revision_id = revision_id
        assessment.processing_run_id = run_id
        assessment.study_plan_version_id = plan_id
        assessment.unit_set_digest = study_plan_unit_set_digest(plan_id, [unit_id])
        assessment.rules_version = BOOK_READINESS_RULES_VERSION
        assessment.readiness.learning_readiness = LearningReadinessStatus.BLOCKED
        with (
            patch(
                "learning_platform.infrastructure.persistence.repositories.agent_process.BookRepository"
            ) as book_repo_class,
            patch(
                "learning_platform.infrastructure.persistence.repositories.agent_process.StudyPlanRepository"
            ) as plan_repo_class,
            patch(
                "learning_platform.infrastructure.persistence.repositories.agent_process.BookReadinessAssessmentRepository"
            ) as assessment_repo_class,
        ):
            book_repo = book_repo_class.return_value
            book_repo.find_revision_by_id = AsyncMock(return_value=revision)
            book_repo.find_current_revision_by_document = AsyncMock(return_value=revision)
            plan_repo_class.return_value.find_by_version = AsyncMock(return_value=plan)
            assessment_repo_class.return_value.find_by_id = AsyncMock(return_value=assessment)
            assessment_repo_class.return_value.find_by_key = AsyncMock(return_value=assessment)
            assessment_repo_class.return_value.find_current_run_artifact = AsyncMock(
                return_value=MagicMock(
                    processing_run_id=run_id,
                    book_revision_id=revision_id,
                    study_plan_version_id=plan_id,
                )
            )
            with pytest.raises(AgentRevisionNotEligibleError, match="not READY"):
                await AgentProcessRepository(MagicMock()).require_ready_current_assessment(
                    document_id, revision_id, plan_id, assessment_id, run_id
                )

    @pytest.mark.asyncio
    async def test_mark_cancelled_sets_status(self) -> None:
        from learning_platform.infrastructure.persistence.repositories.agent_process import (
            AgentProcessRepository,
        )

        session = MagicMock()
        row = AgentProcessRow(document_id=uuid4(), book_revision_id=uuid4(), status="pending")
        session.execute = AsyncMock(return_value=MagicMock(rowcount=1))
        session.flush = AsyncMock()

        await AgentProcessRepository(session).mark_cancelled(row, "Superseded")

        assert row.status == "cancelled"
        assert row.error_message == "Superseded"

    @pytest.mark.asyncio
    async def test_claim_pending_uses_conditional_atomic_update(self) -> None:
        from learning_platform.infrastructure.persistence.repositories.agent_process import (
            AgentProcessRepository,
        )

        session = MagicMock()
        update_result = MagicMock(rowcount=1)
        session.execute = AsyncMock(return_value=update_result)
        session.flush = AsyncMock()
        row = AgentProcessRow(
            id=uuid4(), document_id=uuid4(), book_revision_id=uuid4(), status="pending"
        )
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        worker_id, lease_token = uuid4(), uuid4()
        lease_expires_at = now + timedelta(minutes=5)

        claimed = await AgentProcessRepository(session).claim_pending(
            row, worker_id, lease_token, lease_expires_at, now=now
        )

        assert claimed is True
        assert row.status == "processing"
        assert row.lease_owner_id == worker_id
        assert row.lease_token == lease_token
        assert row.lease_expires_at == lease_expires_at
        compiled_statement = session.execute.call_args.args[0].compile()
        statement = str(compiled_statement)
        assert "lp_agent_process.status =" in statement
        assert "pending" in compiled_statement.params.values()
        session.flush.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_claim_pending_loses_race_without_processing_row(self) -> None:
        from learning_platform.infrastructure.persistence.repositories.agent_process import (
            AgentProcessRepository,
        )

        session = MagicMock()
        session.execute = AsyncMock(return_value=MagicMock(rowcount=0))
        row = AgentProcessRow(
            id=uuid4(), document_id=uuid4(), book_revision_id=uuid4(), status="pending"
        )

        now = datetime.now(timezone.utc).replace(tzinfo=None)
        claimed = await AgentProcessRepository(session).claim_pending(
            row, uuid4(), uuid4(), now + timedelta(minutes=5), now=now
        )

        assert claimed is False
        assert row.status == "pending"
        session.flush.assert_not_called()

    @pytest.mark.asyncio
    async def test_concurrent_workers_claim_one_pending_job_once(
        self, agent_session_factory
    ) -> None:
        from learning_platform.infrastructure.persistence.repositories.agent_process import (
            AgentProcessRepository,
        )

        row = AgentProcessRow(
            document_id=uuid4(),
            book_revision_id=uuid4(),
            study_plan_version_id=uuid4(),
            readiness_assessment_id=uuid4(),
            processing_run_id=uuid4(),
            status="pending",
        )
        async with agent_session_factory() as session:
            session.add(row)
            await session.commit()
            row_id = row.id

        claim_barrier = asyncio.Barrier(2)

        async def claim_as_worker() -> bool:
            async with agent_session_factory() as session:
                candidate = await session.get(AgentProcessRow, row_id)
                assert candidate is not None and candidate.status == "pending"
                await claim_barrier.wait()
                now = datetime.now(timezone.utc).replace(tzinfo=None)
                claimed = await AgentProcessRepository(session).claim_pending(
                    candidate,
                    uuid4(),
                    uuid4(),
                    now + timedelta(minutes=5),
                    now=now,
                )
                await session.commit()
                return claimed

        claim_results = await asyncio.gather(claim_as_worker(), claim_as_worker())
        assert sorted(claim_results) == [False, True]

        async with agent_session_factory() as session:
            claimed_row = await session.get(AgentProcessRow, row_id)
            assert claimed_row is not None and claimed_row.status == "processing"
            assert claimed_row.lease_owner_id is not None
            assert claimed_row.lease_token is not None
            assert claimed_row.lease_expires_at is not None

    @pytest.mark.asyncio
    async def test_active_job_unique_index_covers_different_readiness_tuples(
        self, agent_session_factory
    ) -> None:
        revision_id = uuid4()
        async with agent_session_factory() as session:
            session.add(
                AgentProcessRow(
                    document_id=uuid4(),
                    book_revision_id=revision_id,
                    study_plan_version_id=uuid4(),
                    readiness_assessment_id=uuid4(),
                    processing_run_id=uuid4(),
                    status="pending",
                )
            )
            await session.commit()

        async with agent_session_factory() as session:
            session.add(
                AgentProcessRow(
                    document_id=uuid4(),
                    book_revision_id=revision_id,
                    study_plan_version_id=uuid4(),
                    readiness_assessment_id=uuid4(),
                    processing_run_id=uuid4(),
                    status="pending",
                )
            )
            with pytest.raises(IntegrityError):
                await session.flush()

    @pytest.mark.asyncio
    async def test_create_entry_rejects_a_different_active_readiness_tuple(
        self, agent_session_factory
    ) -> None:
        from learning_platform.infrastructure.persistence.repositories.agent_process import (
            AgentProcessActiveConflictError,
            AgentProcessRepository,
        )

        document_id, run_id, revision_id = uuid4(), uuid4(), uuid4()
        first_plan_id, first_assessment_id = uuid4(), uuid4()
        second_plan_id, second_assessment_id = uuid4(), uuid4()
        revision = MagicMock(id=revision_id)
        assessments = [
            MagicMock(
                id=first_assessment_id,
                processing_run_id=run_id,
                study_plan_version_id=first_plan_id,
            ),
            MagicMock(
                id=second_assessment_id,
                processing_run_id=run_id,
                study_plan_version_id=second_plan_id,
            ),
        ]
        async with agent_session_factory() as session:
            repository = AgentProcessRepository(session)
            repository.require_ready_current_assessment = AsyncMock(
                side_effect=[(revision, assessments[0]), (revision, assessments[1])]
            )
            await repository.create_entry(
                document_id,
                processing_run_id=run_id,
                book_revision_id=revision_id,
                study_plan_version_id=first_plan_id,
                readiness_assessment_id=first_assessment_id,
            )
            with pytest.raises(AgentProcessActiveConflictError, match="already has active"):
                await repository.create_entry(
                    document_id,
                    processing_run_id=run_id,
                    book_revision_id=revision_id,
                    study_plan_version_id=second_plan_id,
                    readiness_assessment_id=second_assessment_id,
                )

    @pytest.mark.asyncio
    async def test_expired_lease_is_reclaimed_but_live_lease_is_preserved(
        self, agent_session_factory
    ) -> None:
        from learning_platform.infrastructure.persistence.repositories.agent_process import (
            AgentProcessRepository,
        )

        now = datetime.now(timezone.utc).replace(tzinfo=None)
        expired_owner, expired_token = uuid4(), uuid4()
        live_owner, live_token = uuid4(), uuid4()
        expired = AgentProcessRow(
            document_id=uuid4(),
            book_revision_id=uuid4(),
            study_plan_version_id=uuid4(),
            readiness_assessment_id=uuid4(),
            processing_run_id=uuid4(),
            status="processing",
            lease_owner_id=expired_owner,
            lease_token=expired_token,
            lease_expires_at=now - timedelta(seconds=1),
        )
        live = AgentProcessRow(
            document_id=uuid4(),
            book_revision_id=uuid4(),
            study_plan_version_id=uuid4(),
            readiness_assessment_id=uuid4(),
            processing_run_id=uuid4(),
            status="processing",
            lease_owner_id=live_owner,
            lease_token=live_token,
            lease_expires_at=now + timedelta(minutes=2),
        )
        async with agent_session_factory() as session:
            session.add_all([expired, live])
            await session.commit()
            expired_id, live_id = expired.id, live.id

        async with agent_session_factory() as session:
            repo = AgentProcessRepository(session)
            candidates = await repo.find_expired_processing(now=now)
            assert [candidate.id for candidate in candidates] == [expired_id]
            assert await repo.reclaim_expired_processing(
                candidates[0], "expired lease recovery", now=now
            )
            assert not await repo.mark_completed_claim(
                expired_id, expired_owner, expired_token, now=now
            )
            await session.commit()

        async with agent_session_factory() as session:
            reclaimed = await session.get(AgentProcessRow, expired_id)
            still_live = await session.get(AgentProcessRow, live_id)
            assert reclaimed is not None
            assert reclaimed.status == "pending"
            assert reclaimed.retry_count == 1
            assert reclaimed.lease_owner_id is None
            assert reclaimed.lease_token is None
            assert reclaimed.lease_expires_at is None
            assert still_live is not None
            assert still_live.status == "processing"
            assert still_live.lease_owner_id == live_owner
            assert still_live.lease_token == live_token

    @pytest.mark.asyncio
    async def test_lease_renewal_and_completion_require_current_owner_token(
        self, agent_session_factory
    ) -> None:
        from learning_platform.infrastructure.persistence.repositories.agent_process import (
            AgentProcessRepository,
        )

        now = datetime.now(timezone.utc).replace(tzinfo=None)
        worker_id, lease_token = uuid4(), uuid4()
        row = AgentProcessRow(
            document_id=uuid4(),
            book_revision_id=uuid4(),
            study_plan_version_id=uuid4(),
            readiness_assessment_id=uuid4(),
            processing_run_id=uuid4(),
            status="pending",
        )
        async with agent_session_factory() as session:
            session.add(row)
            await session.commit()
            row_id = row.id

        async with agent_session_factory() as session:
            candidate = await session.get(AgentProcessRow, row_id)
            assert candidate is not None
            repo = AgentProcessRepository(session)
            assert await repo.claim_pending(
                candidate,
                worker_id,
                lease_token,
                now + timedelta(minutes=5),
                now=now,
            )
            await session.commit()

        async with agent_session_factory() as session:
            repo = AgentProcessRepository(session)
            assert not await repo.renew_claim(
                row_id,
                worker_id,
                uuid4(),
                now + timedelta(minutes=8),
                now=now,
            )
            assert not await repo.mark_completed_claim(row_id, uuid4(), lease_token, now=now)
            assert await repo.renew_claim(
                row_id,
                worker_id,
                lease_token,
                now + timedelta(minutes=8),
                now=now,
            )
            await session.commit()

        async with agent_session_factory() as session:
            repo = AgentProcessRepository(session)
            assert await repo.mark_completed_claim(row_id, worker_id, lease_token, now=now)
            await session.commit()
            completed = await session.get(AgentProcessRow, row_id)
            assert completed is not None
            assert completed.status == "completed"
            assert completed.lease_owner_id is None
            assert completed.lease_token is None
            assert completed.lease_expires_at is None

    @pytest.mark.asyncio
    async def test_agent_process_poller_renews_lease_during_long_operation(
        self, agent_session_factory
    ) -> None:
        from learning_platform.infrastructure.persistence.repositories.agent_process import (
            AgentProcessRepository,
        )
        from learning_platform.poller import AgentProcessPoller

        poller = AgentProcessPoller(
            agent_session_factory,
            lease_ttl=timedelta(seconds=1),
            lease_renew_interval=timedelta(milliseconds=5),
        )
        row = AgentProcessRow(
            document_id=uuid4(),
            book_revision_id=uuid4(),
            study_plan_version_id=uuid4(),
            readiness_assessment_id=uuid4(),
            processing_run_id=uuid4(),
            status="pending",
        )
        async with agent_session_factory() as session:
            session.add(row)
            await session.commit()
            row_id = row.id

        worker_token = uuid4()
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        initial_expiry = now + timedelta(seconds=1)
        async with agent_session_factory() as session:
            candidate = await session.get(AgentProcessRow, row_id)
            assert candidate is not None
            assert await AgentProcessRepository(session).claim_pending(
                candidate,
                poller._worker_id,
                worker_token,
                initial_expiry,
                now=now,
            )
            await session.commit()

        await poller._run_with_lease_heartbeat(asyncio.sleep(0.04), row_id, worker_token)

        async with agent_session_factory() as session:
            renewed = await session.get(AgentProcessRow, row_id)
            assert renewed is not None
            assert renewed.status == "processing"
            assert renewed.lease_expires_at is not None
            assert renewed.lease_expires_at > initial_expiry

    @pytest.mark.asyncio
    async def test_agent_process_poller_cancels_operation_when_lease_is_lost(
        self, agent_session_factory
    ) -> None:
        from learning_platform.infrastructure.persistence.repositories.agent_process import (
            AgentProcessLeaseLostError,
            AgentProcessRepository,
        )
        from learning_platform.poller import AgentProcessPoller

        poller = AgentProcessPoller(
            agent_session_factory,
            lease_ttl=timedelta(seconds=1),
            lease_renew_interval=timedelta(milliseconds=5),
        )
        cancelled = asyncio.Event()

        async def long_operation() -> None:
            try:
                await asyncio.sleep(1)
            finally:
                cancelled.set()

        with (
            patch.object(AgentProcessRepository, "renew_claim", new=AsyncMock(return_value=False)),
            pytest.raises(AgentProcessLeaseLostError, match="ownership lost"),
        ):
            await poller._run_with_lease_heartbeat(long_operation(), uuid4(), uuid4())

        assert cancelled.is_set()

    @pytest.mark.asyncio
    async def test_agent_process_poller_shutdown_cancels_and_awaits_operation(
        self, agent_session_factory
    ) -> None:
        from learning_platform.poller import AgentProcessPoller

        poller = AgentProcessPoller(
            agent_session_factory,
            lease_ttl=timedelta(seconds=1),
            lease_renew_interval=timedelta(milliseconds=5),
        )
        started = asyncio.Event()
        cancelled = asyncio.Event()

        async def blocked_operation() -> None:
            started.set()
            try:
                await asyncio.Future()
            finally:
                cancelled.set()

        wrapper = asyncio.create_task(
            poller._run_with_lease_heartbeat(blocked_operation(), uuid4(), uuid4())
        )
        await started.wait()
        wrapper.cancel()
        with pytest.raises(asyncio.CancelledError):
            await wrapper

        assert cancelled.is_set()

    @pytest.mark.asyncio
    async def test_duplicate_delivery_reuses_same_readiness_job(
        self, agent_session_factory
    ) -> None:
        from learning_platform.infrastructure.persistence.repositories.agent_process import (
            AgentProcessRepository,
        )

        document_id, run_id, revision_id, plan_id, assessment_id = (uuid4() for _ in range(5))
        revision = MagicMock(id=revision_id)
        assessment = MagicMock(
            id=assessment_id,
            processing_run_id=run_id,
            study_plan_version_id=plan_id,
        )
        async with agent_session_factory() as session:
            repository = AgentProcessRepository(session)
            repository.require_ready_current_assessment = AsyncMock(
                return_value=(revision, assessment)
            )
            first = await repository.create_entry(
                document_id,
                processing_run_id=run_id,
                book_revision_id=revision_id,
                study_plan_version_id=plan_id,
                readiness_assessment_id=assessment_id,
            )
            duplicate = await repository.create_entry(
                document_id,
                processing_run_id=run_id,
                book_revision_id=revision_id,
                study_plan_version_id=plan_id,
                readiness_assessment_id=assessment_id,
            )
            row_count = await session.scalar(select(func.count()).select_from(AgentProcessRow))

        assert duplicate.id == first.id
        assert row_count == 1


class TestAgentLessonProgressRepository:
    @pytest.mark.asyncio
    async def test_create_is_revision_and_node_scoped(self) -> None:
        from learning_platform.infrastructure.persistence.repositories.agent_lesson_progress import (
            AgentLessonProgressRepository,
        )

        process_id, document_id, revision_id = uuid4(), uuid4(), uuid4()
        node_key = "book/section-1"
        session = MagicMock()
        execute_result = MagicMock()
        execute_result.scalars.return_value.first.return_value = None
        session.execute = AsyncMock(return_value=execute_result)
        session.add = MagicMock()
        session.flush = AsyncMock()
        _set_execution_scope(session, process_id, revision_id, document_id=document_id)

        row = await AgentLessonProgressRepository(session).create(
            process_id, document_id, revision_id, node_key
        )

        assert row.agent_process_id == process_id
        assert row.document_id == document_id
        assert row.book_revision_id == revision_id
        assert row.book_structure_node_key == node_key
        assert row.status == "pending"
        session.add.assert_called_once_with(row)
        session.flush.assert_awaited_once()
        query = str(session.execute.call_args.args[0])
        assert "book_revision_id" in query
        assert "book_structure_node_key" in query

    @pytest.mark.asyncio
    async def test_create_idempotent_in_exact_scope(self) -> None:
        from learning_platform.infrastructure.persistence.models.agent_lesson_progress import (
            AgentLessonProgressRow,
        )
        from learning_platform.infrastructure.persistence.repositories.agent_lesson_progress import (
            AgentLessonProgressRepository,
        )

        process_id, document_id, revision_id = uuid4(), uuid4(), uuid4()
        run_id = uuid4()
        existing = AgentLessonProgressRow(
            agent_process_id=process_id,
            processing_run_id=run_id,
            document_id=document_id,
            book_revision_id=revision_id,
            book_structure_node_key="book/section-1",
            status="completed",
        )
        execute_result = MagicMock()
        execute_result.scalars.return_value.first.return_value = existing
        session = MagicMock()
        session.execute = AsyncMock(return_value=execute_result)
        _set_execution_scope(session, process_id, revision_id, run_id, document_id)

        row = await AgentLessonProgressRepository(session).create(
            process_id, document_id, revision_id, "book/section-1"
        )
        assert row is existing
        session.add.assert_not_called()

    @pytest.mark.asyncio
    async def test_mark_completed_and_failed(self) -> None:
        import json

        from learning_platform.infrastructure.persistence.models.agent_lesson_progress import (
            AgentLessonProgressRow,
        )
        from learning_platform.infrastructure.persistence.repositories.agent_lesson_progress import (
            AgentLessonProgressRepository,
        )

        process_id, revision_id, run_id = uuid4(), uuid4(), uuid4()
        row = AgentLessonProgressRow(
            agent_process_id=process_id,
            processing_run_id=run_id,
            document_id=uuid4(),
            book_revision_id=revision_id,
            book_structure_node_key="book/section-1",
            status="pending",
        )
        session = MagicMock()
        _set_execution_scope(session, process_id, revision_id, run_id, row.document_id)
        session.merge = AsyncMock(return_value=row)
        session.flush = AsyncMock()
        repo = AgentLessonProgressRepository(session)

        await repo.mark_failed(row, ["quizzes", "practice"], "LLM timeout")
        assert row.status == "failed"
        assert json.loads(row.missing_agents or "[]") == ["quizzes", "practice"]
        assert row.error_message == "LLM timeout"
        await repo.mark_completed(row)
        assert row.status == "completed"
        assert row.missing_agents is None
        assert row.error_message is None

    def test_count_failed(self) -> None:
        from learning_platform.infrastructure.persistence.models.agent_lesson_progress import (
            AgentLessonProgressRow,
        )
        from learning_platform.infrastructure.persistence.repositories.agent_lesson_progress import (
            AgentLessonProgressRepository,
        )

        def row(status: str) -> AgentLessonProgressRow:
            return AgentLessonProgressRow(
                agent_process_id=uuid4(),
                document_id=uuid4(),
                book_revision_id=uuid4(),
                book_structure_node_key="book/section",
                status=status,
            )

        assert (
            AgentLessonProgressRepository(MagicMock()).count_failed(
                [row("completed"), row("failed"), row("failed")]
            )
            == 2
        )


class TestAgentLessonCompletionRepository:
    @pytest.mark.asyncio
    async def test_has_completed_scopes_revision_and_node(self) -> None:
        from learning_platform.infrastructure.persistence.repositories.agent_lesson_completions import (
            AgentLessonCompletionRepository,
        )

        process_id, revision_id = uuid4(), uuid4()
        session = MagicMock()
        _set_execution_scope(session, process_id, revision_id)
        execute_result = MagicMock()
        execute_result.scalars.return_value.first.return_value = uuid4()
        session.execute = AsyncMock(return_value=execute_result)

        assert await AgentLessonCompletionRepository(session).has_completed(
            process_id, revision_id, "book/section-1", "keywords"
        )
        query = str(session.execute.call_args.args[0])
        assert "book_revision_id" in query
        assert "book_structure_node_key" in query

    @pytest.mark.asyncio
    async def test_mark_done_is_idempotent_and_writes_exact_scope(self) -> None:
        from learning_platform.infrastructure.persistence.repositories.agent_lesson_completions import (
            AgentLessonCompletionRepository,
        )

        process_id, document_id, revision_id = uuid4(), uuid4(), uuid4()
        session = MagicMock()
        _set_execution_scope(session, process_id, revision_id, document_id=document_id)
        execute_result = MagicMock()
        execute_result.scalars.return_value.first.return_value = None
        session.execute = AsyncMock(return_value=execute_result)
        session.add = MagicMock()
        session.flush = AsyncMock()

        await AgentLessonCompletionRepository(session).mark_done(
            process_id, document_id, revision_id, "book/section-1", "keywords"
        )
        row = session.add.call_args.args[0]
        assert row.book_revision_id == revision_id
        assert row.book_structure_node_key == "book/section-1"
        assert row.agent_process_id == process_id
        assert (
            row.processing_run_id
            == session.info["learning_platform.agent_execution_scope"]["processing_run_id"]
        )
        session.flush.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_mark_done_skips_existing_marker(self) -> None:
        from learning_platform.infrastructure.persistence.repositories.agent_lesson_completions import (
            AgentLessonCompletionRepository,
        )

        process_id, document_id, revision_id = uuid4(), uuid4(), uuid4()
        session = MagicMock()
        _set_execution_scope(session, process_id, revision_id, document_id=document_id)
        execute_result = MagicMock()
        execute_result.scalars.return_value.first.return_value = uuid4()
        session.execute = AsyncMock(return_value=execute_result)

        await AgentLessonCompletionRepository(session).mark_done(
            process_id, document_id, revision_id, "book/section-1", "keywords"
        )
        session.add.assert_not_called()
