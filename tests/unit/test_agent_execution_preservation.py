"""SQLite checks for execution-scoped agent output and tracking persistence."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from learning_platform.infrastructure.persistence.models.agent_lesson_completions import (
    AgentLessonCompletionRow,
)
from learning_platform.infrastructure.persistence.models.agent_lesson_progress import (
    AgentLessonProgressRow,
)
from learning_platform.infrastructure.persistence.models.agent_pipeline_outputs import KeywordRow
from learning_platform.infrastructure.persistence.repositories.agent_lesson_completions import (
    AgentLessonCompletionRepository,
)
from learning_platform.infrastructure.persistence.repositories.agent_lesson_progress import (
    AgentLessonProgressRepository,
)
from learning_platform.infrastructure.persistence.repositories.agent_pipeline_outputs import (
    AGENT_EXECUTION_SCOPE_KEY,
    AgentPipelineOutputRepository,
)
from learning_platform.models.agent_pipeline import KeywordItem


@pytest_asyncio.fixture
async def agent_session_factory():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(
            lambda sync_connection: [
                model.__table__.create(sync_connection)
                for model in (
                    KeywordRow,
                    AgentLessonProgressRow,
                    AgentLessonCompletionRow,
                )
            ]
        )
    yield async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    await engine.dispose()


def _set_execution_scope(
    session: AsyncSession,
    agent_process_id: UUID,
    processing_run_id: UUID,
    revision_id: UUID,
    document_id: UUID,
) -> None:
    session.info[AGENT_EXECUTION_SCOPE_KEY] = {
        "agent_process_id": agent_process_id,
        "processing_run_id": processing_run_id,
        "book_revision_id": revision_id,
        "document_id": document_id,
    }


@pytest.mark.asyncio
async def test_same_revision_node_retains_outputs_for_two_executions_and_deduplicates_writes(
    agent_session_factory,
) -> None:
    document_id, revision_id = uuid4(), uuid4()
    legacy_process_id = uuid4()
    execution_a = (uuid4(), uuid4())
    execution_b = (uuid4(), uuid4())
    node_key = "book/section-1"

    async with agent_session_factory() as session:
        # A legacy row has no provenance and remains queryable, but is not part
        # of either execution's idempotency scope.
        session.add(
            KeywordRow(
                agent_process_id=None,
                processing_run_id=None,
                document_id=document_id,
                book_revision_id=revision_id,
                book_structure_node_key=node_key,
                term="retained legacy term",
                definition="legacy definition",
            )
        )
        await session.flush()

        item = KeywordItem(
            book_revision_id=revision_id,
            book_structure_node_key=node_key,
            term="execution term",
            definition="execution definition",
        )
        for process_id, processing_run_id in (execution_a, execution_b):
            _set_execution_scope(
                session, process_id, processing_run_id, revision_id, document_id
            )
            repo = AgentPipelineOutputRepository(session, process_id)
            await repo.save_keywords(document_id, revision_id, node_key, [item])
            await repo.save_keywords(document_id, revision_id, node_key, [item])

        rows = list((await session.execute(select(KeywordRow))).scalars().all())
        assert len(rows) == 3
        legacy = next(row for row in rows if row.agent_process_id is None)
        assert legacy.term == "retained legacy term"
        assert {
            (row.agent_process_id, row.processing_run_id)
            for row in rows
            if row.agent_process_id is not None
        } == {execution_a, execution_b}
        assert all(
            row.book_revision_id == revision_id and row.book_structure_node_key == node_key
            for row in rows
        )


@pytest.mark.asyncio
async def test_progress_and_completion_are_exact_execution_scoped_and_idempotent(
    agent_session_factory,
) -> None:
    document_id, revision_id = uuid4(), uuid4()
    legacy_process_id = uuid4()
    execution_a = (uuid4(), uuid4())
    execution_b = (uuid4(), uuid4())
    node_key = "book/section-1"

    async with agent_session_factory() as session:
        session.add_all(
            [
                AgentLessonProgressRow(
                    agent_process_id=legacy_process_id,
                    processing_run_id=None,
                    document_id=document_id,
                    book_revision_id=revision_id,
                    book_structure_node_key=node_key,
                    status="completed",
                ),
                AgentLessonCompletionRow(
                    agent_process_id=legacy_process_id,
                    processing_run_id=None,
                    document_id=document_id,
                    book_revision_id=revision_id,
                    book_structure_node_key=node_key,
                    agent_type="keywords",
                ),
            ]
        )
        await session.flush()

        progress_repo = AgentLessonProgressRepository(session)
        completion_repo = AgentLessonCompletionRepository(session)
        for process_id, processing_run_id in (execution_a, execution_b):
            _set_execution_scope(
                session, process_id, processing_run_id, revision_id, document_id
            )
            assert await completion_repo.has_completed(
                process_id, revision_id, node_key, "keywords"
            ) is False
            progress = await progress_repo.create(
                process_id, document_id, revision_id, node_key
            )
            assert progress.processing_run_id == processing_run_id
            assert await progress_repo.create(
                process_id, document_id, revision_id, node_key
            ) is progress
            await completion_repo.mark_done(
                process_id, document_id, revision_id, node_key, "keywords"
            )
            await completion_repo.mark_done(
                process_id, document_id, revision_id, node_key, "keywords"
            )
            assert await completion_repo.has_completed(
                process_id, revision_id, node_key, "keywords"
            ) is True

        progress_rows = list(
            (await session.execute(select(AgentLessonProgressRow))).scalars().all()
        )
        completion_rows = list(
            (await session.execute(select(AgentLessonCompletionRow))).scalars().all()
        )
        assert len(progress_rows) == 3
        assert len(completion_rows) == 3
        assert {
            (row.agent_process_id, row.processing_run_id)
            for row in progress_rows
            if row.agent_process_id != legacy_process_id
        } == {execution_a, execution_b}
        assert {
            (row.agent_process_id, row.processing_run_id)
            for row in completion_rows
            if row.agent_process_id != legacy_process_id
        } == {execution_a, execution_b}


@pytest.mark.asyncio
async def test_pipeline_loads_execution_run_from_exact_agent_process_row() -> None:
    from learning_platform.pipeline.agent_pipeline import AgentPipeline

    process_id, document_id, revision_id, processing_run_id = (uuid4() for _ in range(4))
    study_plan_version_id, assessment_id = uuid4(), uuid4()
    process = SimpleNamespace(
        id=process_id,
        document_id=document_id,
        book_revision_id=revision_id,
        processing_run_id=processing_run_id,
    )
    revision = SimpleNamespace(id=revision_id, content_blocks=[])
    assessment = SimpleNamespace(id=assessment_id, processing_run_id=processing_run_id)
    session = MagicMock()
    session.info = {}

    with (
        patch(
            "learning_platform.pipeline.agent_pipeline.AgentProcessRepository"
        ) as process_repository_class,
        patch("learning_platform.pipeline.agent_pipeline.CuratorAgent") as curator_class,
    ):
        process_repository = process_repository_class.return_value
        process_repository.find_by_id = AsyncMock(return_value=process)
        process_repository.require_ready_current_assessment = AsyncMock(
            return_value=(revision, assessment)
        )
        curator = curator_class.return_value

        async def run_curator(**kwargs):
            assert session.info[AGENT_EXECUTION_SCOPE_KEY] == {
                "agent_process_id": process_id,
                "processing_run_id": processing_run_id,
                "book_revision_id": revision_id,
                "document_id": document_id,
            }
            return SimpleNamespace(
                document_id=document_id,
                keywords=[],
                summaries=[],
                flashcards=[],
                quiz_questions=[],
                practice_questions=[],
            )

        curator.run_pipeline = AsyncMock(side_effect=run_curator)
        result = await AgentPipeline(session).run(
            document_id=document_id,
            book_revision_id=revision_id,
            study_plan_version_id=study_plan_version_id,
            readiness_assessment_id=assessment_id,
            agent_process_id=process_id,
        )

    assert result.document_id == document_id
    process_repository.require_ready_current_assessment.assert_awaited_once_with(
        document_id,
        revision_id,
        study_plan_version_id,
        assessment_id,
        processing_run_id=processing_run_id,
    )
    assert AGENT_EXECUTION_SCOPE_KEY not in session.info
