"""Unit tests for the agent pipeline.

Tests cover:
- AgentPipeline.run() — happy path with mocked CuratorAgent and BookRepository
- AgentPipeline.run() — raises ValueError when no book found
- CuratorAgent.run_pipeline() — delegates to sub-agents, lesson progress tracking
- CuratorAgent backward-compat analyze() interface
- Individual sub-agent JSON parsing and output validation
- AgentPipelineOutputRepository bulk-insert helpers
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from learning_platform.models.agent_pipeline import (
    AgentFlashcard,
    AgentPipelineResult,
    KeywordItem,
    PracticeQuestion,
    QuizQuestion,
    SummaryItem,
)
from learning_platform.models.book import (
    BookContentBlock,
    BookContentReference,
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
    Paragraph,
    SourceDispositionType,
    UnknownBookContent,
)

# ── Helpers ───────────────────────────────────────────────────────────────────


def _make_revision(num_nodes: int = 1) -> BookRevision:
    doc_id = uuid4()
    revision_id = uuid4()
    source_ids = [uuid4() for _ in range(num_nodes)]
    content_blocks = [
        BookContentBlock(
            stable_key=f"content/{index}",
            payload=Paragraph(text={"runs": [{"text": f"Content for node {index}."}]}),
            source_node_ids=[source_id],
        )
        for index, source_id in enumerate(source_ids)
    ]
    nodes = [
        BookStructureNode(
            id=uuid4(),
            stable_key=f"book/node-{index}",
            type=BookStructureType.SECTION,
            title=f"Node {index}",
            order=index,
            content_references=[
                BookContentReference(content_block_key=f"content/{index}", order=0)
            ],
        )
        for index in range(num_nodes)
    ]
    root = BookStructureNode(
        id=uuid4(),
        stable_key="book/root",
        type=BookStructureType.BOOK,
        title="Book",
        order=0,
        children=nodes,
        source_node_ids=source_ids,
    )
    report_id = uuid4()
    eligible_ids = [uuid4() for _ in range(num_nodes)]
    manifest = BookRevisionManifest(
        source_document_id=doc_id,
        source_digest="a" * 64,
        source_archive_id="archive",
        canonical_source_node_ids=source_ids,
        domain_schema_version="1",
        structural_analyzer_version="1",
        assembler_version="1",
        mapping_version="1",
        normalization_version="1",
        content_transformation_version="1",
        configuration_digest="b" * 64,
        revision_fingerprint="c" * 64,
        learning_unit_mapping_digest="d" * 64,
        eligible_learning_unit_ids=eligible_ids,
        validation_report_id=report_id,
    )
    return BookRevision(
        id=revision_id,
        book_id=uuid4(),
        revision_number=1,
        revision_fingerprint="c" * 64,
        manifest=manifest,
        validation_report=BookValidationReport(id=report_id),
        is_current=True,
        root=root,
        content_blocks=content_blocks,
        source_dispositions=[
            BookSourceDisposition(
                source_node_id=source_id,
                disposition=SourceDispositionType.INCLUDED,
                owning_structure_keys=[root.stable_key],
            )
            for source_id in source_ids
        ],
        learning_unit_mappings=[
            BookLearningUnitMapping(
                learning_unit_id=unit_id,
                structural_node_key=nodes[index].stable_key,
                method=LearningMappingMethod.STRUCTURAL_EVIDENCE,
                evidence=[LearningMappingEvidence(kind="heading", reference=f"source:{index}")],
                status=LearningMappingStatus.SUPPORTED,
            )
            for index, unit_id in enumerate(eligible_ids)
        ],
    )


def _make_session_mock() -> MagicMock:
    """Return a session mock that satisfies repository calls."""
    session = MagicMock()
    execute_result = MagicMock()
    execute_result.scalars.return_value.first.return_value = None
    session.execute = AsyncMock(return_value=execute_result)
    session.flush = AsyncMock()
    session.merge = AsyncMock(side_effect=lambda row: row)
    session.add = MagicMock()
    session.add_all = MagicMock()
    return session


def test_curator_only_selects_manifest_eligible_and_evidence_supported_nodes() -> None:
    from learning_platform.agents.curator.orchestrator import CuratorAgent

    revision = _make_revision(num_nodes=2)
    inferred_mapping = revision.learning_unit_mappings[1].model_copy(
        update={"status": LearningMappingStatus.INFERRED}
    )
    unlisted_mapping = revision.learning_unit_mappings[1].model_copy(
        update={"learning_unit_id": uuid4()}
    )
    revision = revision.model_copy(
        update={
            "learning_unit_mappings": [
                revision.learning_unit_mappings[0],
                inferred_mapping,
                unlisted_mapping,
            ]
        }
    )

    assert [node.stable_key for node in CuratorAgent._eligible_nodes(revision)] == ["book/node-0"]


def test_curator_omits_unknown_payload_and_reports_its_count() -> None:
    from learning_platform.agents.curator.orchestrator import CuratorAgent

    revision = _make_revision()
    supported = revision.content_blocks[0]
    unknown = supported.model_copy(
        update={
            "stable_key": "content/unknown",
            "payload": UnknownBookContent(
                original_type="future_widget",
                original_payload={"text": "unreviewed content"},
            ),
        }
    )
    node = revision.root.children[0].model_copy(
        update={
            "content_references": [
                BookContentReference(content_block_key=unknown.stable_key, order=0),
                BookContentReference(content_block_key=supported.stable_key, order=1),
            ]
        }
    )

    text, unsupported_count = CuratorAgent._extract_node_text(
        node, {unknown.stable_key: unknown, supported.stable_key: supported}
    )

    assert text == "Content for node 0."
    assert "unreviewed content" not in text
    assert unsupported_count == 1


@pytest.mark.asyncio
async def test_curator_labels_unknown_content_omitted_from_mixed_agent_input(monkeypatch) -> None:
    from importlib import import_module

    from learning_platform.agents.curator.orchestrator import CuratorAgent

    agent_lesson_completion = import_module(
        "learning_platform.infrastructure.persistence.repositories.agent_lesson_completions"
    )
    agent_lesson_progress = import_module(
        "learning_platform.infrastructure.persistence.repositories.agent_lesson_progress"
    )
    all_agent_types = agent_lesson_progress.ALL_AGENT_TYPES
    revision = _make_revision()
    supported = revision.content_blocks[0]
    unknown = supported.model_copy(
        update={
            "stable_key": "content/unknown",
            "payload": UnknownBookContent(
                original_type="future_widget",
                original_payload={"text": "unreviewed content"},
            ),
        }
    )
    node = revision.root.children[0].model_copy(
        update={
            "content_references": [
                BookContentReference(content_block_key=unknown.stable_key, order=0),
                BookContentReference(content_block_key=supported.stable_key, order=1),
            ]
        }
    )
    root = revision.root.model_copy(update={"children": [node]})
    revision = revision.model_copy(update={"root": root, "content_blocks": [unknown, supported]})

    progress = MagicMock(status="pending")
    progress_repository = MagicMock()
    progress_repository.find = AsyncMock(return_value=None)
    progress_repository.create = AsyncMock(return_value=progress)
    progress_repository.mark_completed = AsyncMock()
    progress_repository.mark_failed = AsyncMock()
    completion_repository = MagicMock()
    completion_repository.find_completed_agents = AsyncMock(return_value=all_agent_types)
    monkeypatch.setattr(
        agent_lesson_progress,
        "AgentLessonProgressRepository",
        lambda _session: progress_repository,
    )
    monkeypatch.setattr(
        agent_lesson_completion,
        "AgentLessonCompletionRepository",
        lambda _session: completion_repository,
    )

    agent = CuratorAgent()
    monkeypatch.setattr(agent, "_load_key_concepts", AsyncMock(return_value=[]))
    agent._run_sub_agents = AsyncMock()
    session = MagicMock()
    session.flush = AsyncMock()

    await agent.run_pipeline(revision, revision.manifest.source_document_id, uuid4(), session)

    node_text = agent._run_sub_agents.await_args.kwargs["node_text"]
    assert "Content for node 0." in node_text
    assert "unreviewed content" not in node_text
    assert "1 unsupported preserved content item(s) were omitted" in node_text


@pytest.mark.asyncio
async def test_curator_fails_unknown_only_node_instead_of_marking_it_completed(
    monkeypatch,
) -> None:
    from importlib import import_module

    from learning_platform.agents.curator.orchestrator import CuratorAgent
    from learning_platform.pipeline.agent_pipeline import AgentPipelinePartialFailureError

    agent_lesson_completion = import_module(
        "learning_platform.infrastructure.persistence.repositories.agent_lesson_completions"
    )
    agent_lesson_progress = import_module(
        "learning_platform.infrastructure.persistence.repositories.agent_lesson_progress"
    )
    ALL_AGENT_TYPES = agent_lesson_progress.ALL_AGENT_TYPES

    revision = _make_revision()
    unknown = revision.content_blocks[0].model_copy(
        update={
            "payload": UnknownBookContent(
                original_type="future_widget",
                original_payload={"text": "unreviewed content"},
            )
        }
    )
    revision = revision.model_copy(update={"content_blocks": [unknown]})

    progress = MagicMock(status="pending")
    progress_repository = MagicMock()
    progress_repository.find = AsyncMock(return_value=None)
    progress_repository.create = AsyncMock(return_value=progress)
    progress_repository.mark_failed = AsyncMock()
    progress_repository.mark_completed = AsyncMock()
    monkeypatch.setattr(
        agent_lesson_progress,
        "AgentLessonProgressRepository",
        lambda _session: progress_repository,
    )
    monkeypatch.setattr(
        agent_lesson_completion,
        "AgentLessonCompletionRepository",
        lambda _session: MagicMock(),
    )

    agent = CuratorAgent()
    monkeypatch.setattr(agent, "_load_key_concepts", AsyncMock(return_value=[]))
    session = MagicMock()
    session.flush = AsyncMock()

    with pytest.raises(AgentPipelinePartialFailureError, match=r"1 Book node\(s\) failed"):
        await agent.run_pipeline(revision, revision.manifest.source_document_id, uuid4(), session)

    progress_repository.mark_failed.assert_awaited_once_with(
        progress,
        sorted(ALL_AGENT_TYPES),
        "Mapped node contains only unsupported preserved content; learning agents were not run.",
    )
    progress_repository.mark_completed.assert_not_awaited()


# ── AgentPipeline ─────────────────────────────────────────────────────────────


class TestAgentPipeline:
    @pytest.mark.asyncio
    async def test_run_loads_the_exact_pinned_revision_and_passes_it_to_curator(self) -> None:
        from learning_platform.pipeline.agent_pipeline import AgentPipeline

        revision = _make_revision()
        document_id = revision.manifest.source_document_id
        study_plan_version_id = uuid4()
        readiness_assessment_id = uuid4()
        agent_process_id, processing_run_id = uuid4(), uuid4()
        session = MagicMock()
        session.info = {}
        pipeline = AgentPipeline(session)
        assessment = MagicMock()
        assessment.processing_run_id = processing_run_id
        process = MagicMock(
            document_id=document_id,
            book_revision_id=revision.id,
            processing_run_id=processing_run_id,
        )
        pipeline._agent_process_repo.find_by_id = AsyncMock(return_value=process)
        pipeline._agent_process_repo.require_ready_current_assessment = AsyncMock(
            return_value=(revision, assessment)
        )
        fake_result = AgentPipelineResult(
            document_id=document_id,
            keywords=[
                KeywordItem(
                    book_revision_id=revision.id,
                    book_structure_node_key=revision.root.children[0].stable_key,
                    term="T",
                    definition="D",
                )
            ],
        )
        pipeline._curator = MagicMock()
        pipeline._curator.run_pipeline = AsyncMock(return_value=fake_result)

        result = await pipeline.run(
            document_id,
            revision.id,
            study_plan_version_id,
            readiness_assessment_id,
            agent_process_id=agent_process_id,
        )

        assert result.document_id == document_id
        assert len(result.keywords) == 1
        pipeline._agent_process_repo.require_ready_current_assessment.assert_awaited_once_with(
            document_id,
            revision.id,
            study_plan_version_id,
            readiness_assessment_id,
            processing_run_id=processing_run_id,
        )
        pipeline._curator.run_pipeline.assert_awaited_once_with(
            revision=revision,
            document_id=document_id,
            agent_process_id=agent_process_id,
            session=session,
        )
        assert session.info == {}


# ── CuratorAgent orchestrator ─────────────────────────────────────────────────


class TestCuratorAgentOrchestrator:
    @pytest.mark.asyncio
    async def test_run_pipeline_collects_sub_agent_output(self) -> None:
        from learning_platform.agents.curator.orchestrator import CuratorAgent
        from learning_platform.infrastructure.persistence.repositories.agent_lesson_completions import (
            AgentLessonCompletionRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.agent_lesson_progress import (
            AgentLessonProgressRepository,
        )

        revision = _make_revision()
        node = revision.root.children[0]
        doc_id = revision.manifest.source_document_id
        process_id = uuid4()

        agent = CuratorAgent()
        session = _make_session_mock()

        kw = [
            KeywordItem(
                book_revision_id=revision.id,
                book_structure_node_key=node.stable_key,
                term="X",
                definition="Def",
            )
        ]
        sm = [
            SummaryItem(
                book_revision_id=revision.id,
                book_structure_node_key=node.stable_key,
                content="Sum",
            )
        ]
        fl = [
            AgentFlashcard(
                book_revision_id=revision.id,
                book_structure_node_key=node.stable_key,
                front="F",
                back="B",
            )
        ]
        qz = [
            QuizQuestion(
                book_revision_id=revision.id,
                book_structure_node_key=node.stable_key,
                question="Q?",
                choices=["a", "b", "c", "d"],
                correct_index=0,
            )
        ]
        pr = [
            PracticeQuestion(
                lesson_id=node.id,
                question="P?",
                choices=["a", "b", "c", "d"],
                correct_index=1,
            )
        ]

        agent._keywords_agent.run = AsyncMock(return_value=kw)
        agent._summaries_agent.run = AsyncMock(return_value=sm)
        agent._flashcards_agent.run = AsyncMock(return_value=fl)
        agent._quizzes_agent.run = AsyncMock(return_value=qz)
        agent._practice_agent.run = AsyncMock(return_value=pr)

        # Mock progress repo to return no existing progress (first run)
        progress_row = MagicMock()
        progress_row.status = "pending"

        # Mock completion repo to return all 5 agents completed after run
        with (
            patch.object(
                AgentLessonProgressRepository,
                "find",
                new=AsyncMock(return_value=None),
            ),
            patch.object(
                AgentLessonProgressRepository,
                "create",
                new=AsyncMock(return_value=progress_row),
            ),
            patch.object(
                AgentLessonProgressRepository,
                "mark_completed",
                new=AsyncMock(),
            ),
            patch.object(
                AgentLessonCompletionRepository,
                "find_completed_agents",
                new=AsyncMock(
                    return_value={"keywords", "summaries", "flashcards", "quizzes", "practice"}
                ),
            ),
        ):
            result = await agent.run_pipeline(
                revision=revision,
                document_id=doc_id,
                agent_process_id=process_id,
                session=session,
            )

        assert result.document_id == doc_id
        assert result.keywords == kw
        assert result.summaries == sm
        assert result.flashcards == fl
        assert result.quiz_questions == qz
        assert result.practice_questions == pr
        for sub_agent in (
            agent._keywords_agent,
            agent._summaries_agent,
            agent._flashcards_agent,
            agent._quizzes_agent,
            agent._practice_agent,
        ):
            assert sub_agent.run.await_args.kwargs["book_revision_id"] == revision.id
            assert sub_agent.run.await_args.kwargs["book_structure_node_key"] == node.stable_key

    @pytest.mark.asyncio
    async def test_run_pipeline_marks_node_failed_on_sub_agent_error(self) -> None:
        """When a sub-agent raises, the mapped node is marked failed."""
        from learning_platform.agents.curator.orchestrator import CuratorAgent
        from learning_platform.infrastructure.persistence.repositories.agent_lesson_completions import (
            AgentLessonCompletionRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.agent_lesson_progress import (
            AgentLessonProgressRepository,
        )
        from learning_platform.pipeline.agent_pipeline import AgentPipelinePartialFailureError

        revision = _make_revision()
        agent = CuratorAgent()
        session = _make_session_mock()

        agent._keywords_agent.run = AsyncMock(side_effect=RuntimeError("LLM down"))
        agent._summaries_agent.run = AsyncMock(return_value=[])
        agent._flashcards_agent.run = AsyncMock(return_value=[])
        agent._quizzes_agent.run = AsyncMock(return_value=[])
        agent._practice_agent.run = AsyncMock(return_value=[])

        progress_row = MagicMock()
        progress_row.status = "pending"
        mark_failed_mock = AsyncMock()

        with (
            patch.object(AgentLessonProgressRepository, "find", new=AsyncMock(return_value=None)),
            patch.object(
                AgentLessonProgressRepository, "create", new=AsyncMock(return_value=progress_row)
            ),
            patch.object(AgentLessonProgressRepository, "mark_failed", new=mark_failed_mock),
            patch.object(
                AgentLessonCompletionRepository,
                "find_completed_agents",
                new=AsyncMock(return_value=set()),
            ),
            pytest.raises(AgentPipelinePartialFailureError),
        ):
            await agent.run_pipeline(
                revision=revision,
                document_id=revision.manifest.source_document_id,
                agent_process_id=1,
                session=session,
            )

        mark_failed_mock.assert_awaited_once()

    def test_analyze_backward_compat_interface_exists(self) -> None:
        from learning_platform.agents.curator.orchestrator import CuratorAgent

        agent = CuratorAgent()
        assert callable(agent.analyze)
        assert callable(agent.aanalyze)


# ── QuizzesAgent output validation ───────────────────────────────────────────


class TestQuizzesAgent:
    def test_valid_mcq_parsed_correctly(self) -> None:
        from learning_platform.agents.curator.sub_agents.quizzes import _validate_question

        revision_id = uuid4()
        node_key = "book/node"
        entry = {
            "question": "What is an atom?",
            "choices": ["A fruit", "Smallest unit", "A planet", "A wave"],
            "correct_index": 1,
            "explanation": "Atoms are the smallest units of matter.",
        }
        q = _validate_question(entry, revision_id, node_key)

        assert q is not None
        assert q.question == "What is an atom?"
        assert len(q.choices) == 4
        assert q.correct_index == 1
        assert q.explanation == "Atoms are the smallest units of matter."
        assert q.book_revision_id == revision_id
        assert q.book_structure_node_key == node_key

    def test_invalid_correct_index_clamped_to_zero(self) -> None:
        from learning_platform.agents.curator.sub_agents.quizzes import _validate_question

        entry = {
            "question": "Q?",
            "choices": ["A", "B", "C", "D"],
            "correct_index": 99,
        }
        q = _validate_question(entry, uuid4(), "book/node")
        assert q is not None
        assert q.correct_index == 0

    def test_missing_question_returns_none(self) -> None:
        from learning_platform.agents.curator.sub_agents.quizzes import _validate_question

        entry = {"choices": ["A", "B"], "correct_index": 0}
        result = _validate_question(entry, uuid4(), "book/node")
        assert result is None

    def test_too_few_choices_returns_none(self) -> None:
        from learning_platform.agents.curator.sub_agents.quizzes import _validate_question

        entry = {"question": "Q?", "choices": ["Only one"], "correct_index": 0}
        result = _validate_question(entry, uuid4(), "book/node")
        assert result is None


# ── AgentPipelineOutputRepository ────────────────────────────────────────────


class TestAgentPipelineOutputRepository:
    @pytest.mark.asyncio
    async def test_save_keywords_calls_add_all(self) -> None:
        from learning_platform.infrastructure.persistence.repositories.agent_pipeline_outputs import (
            AgentPipelineOutputRepository,
        )

        session = MagicMock()
        process_id, document_id, processing_run_id = uuid4(), uuid4(), uuid4()
        session.info = {
            "learning_platform.agent_execution_scope": {
                "agent_process_id": process_id,
                "processing_run_id": processing_run_id,
                "book_revision_id": uuid4(),
                "document_id": document_id,
            }
        }
        revision_id = session.info["learning_platform.agent_execution_scope"]["book_revision_id"]
        session.execute = AsyncMock(return_value=MagicMock())
        session.execute.return_value.scalars.return_value.all.return_value = []
        session.flush = AsyncMock()
        repo = AgentPipelineOutputRepository(session, process_id)

        node_key = "book/node"
        items = [
            KeywordItem(
                book_revision_id=revision_id,
                book_structure_node_key=node_key,
                term="T",
                definition="D",
            )
        ]
        await repo.save_keywords(document_id, revision_id, node_key, items)

        session.add_all.assert_called_once()
        session.flush.assert_awaited_once()
        row = session.add_all.call_args.args[0][0]
        assert row.book_revision_id == revision_id
        assert row.book_structure_node_key == node_key
        assert row.agent_process_id == process_id
        assert row.processing_run_id == processing_run_id
        assert not hasattr(row, "lesson_id")

    @pytest.mark.asyncio
    async def test_save_empty_list_is_noop(self) -> None:
        from learning_platform.infrastructure.persistence.repositories.agent_pipeline_outputs import (
            AgentPipelineOutputRepository,
        )

        session = MagicMock()
        repo = AgentPipelineOutputRepository(session, uuid4())
        await repo.save_keywords(uuid4(), uuid4(), "book/node", [])
        session.add_all.assert_not_called()

    @pytest.mark.asyncio
    async def test_save_quiz_questions_serialises_choices_as_json(self) -> None:
        from learning_platform.infrastructure.persistence.models.agent_pipeline_outputs import (
            QuizQuestionRow,
        )
        from learning_platform.infrastructure.persistence.repositories.agent_pipeline_outputs import (
            AgentPipelineOutputRepository,
        )

        session = MagicMock()
        process_id, document_id, processing_run_id = uuid4(), uuid4(), uuid4()
        revision_id = uuid4()
        session.info = {
            "learning_platform.agent_execution_scope": {
                "agent_process_id": process_id,
                "processing_run_id": processing_run_id,
                "book_revision_id": revision_id,
                "document_id": document_id,
            }
        }
        session.execute = AsyncMock(return_value=MagicMock())
        session.execute.return_value.scalars.return_value.all.return_value = []
        session.flush = AsyncMock()
        repo = AgentPipelineOutputRepository(session, process_id)

        node_key = "book/node"
        items = [
            QuizQuestion(
                book_revision_id=revision_id,
                book_structure_node_key=node_key,
                question="Q?",
                choices=["A", "B", "C", "D"],
                correct_index=0,
            )
        ]
        await repo.save_quiz_questions(document_id, revision_id, node_key, items)

        rows = session.add_all.call_args[0][0]
        assert len(rows) == 1
        row = rows[0]
        assert isinstance(row, QuizQuestionRow)
        assert json.loads(row.choices) == ["A", "B", "C", "D"]
        assert row.book_revision_id == revision_id
        assert row.book_structure_node_key == node_key
        assert row.agent_process_id == process_id
        assert row.processing_run_id == processing_run_id
