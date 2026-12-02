"""Repository for revision- and structure-node-scoped agent outputs."""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import select

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.agent_pipeline_outputs import (
    AgentFlashcardRow,
    KeywordRow,
    PracticeQuestionRow,
    QuizQuestionRow,
    SummaryRow,
)
from learning_platform.models.agent_pipeline import (
    AgentFlashcard,
    KeywordItem,
    PracticeQuestion,
    QuizQuestion,
    SummaryItem,
)

_LOG = logging.getLogger(__name__)
AGENT_EXECUTION_SCOPE_KEY = "learning_platform.agent_execution_scope"


def require_agent_execution_scope(
    session: AsyncSession,
    agent_process_id: UUID,
    book_revision_id: UUID,
    document_id: UUID | None = None,
) -> UUID:
    """Return the active execution's run ID or reject an unscoped write."""
    scope = session.info.get(AGENT_EXECUTION_SCOPE_KEY)
    if not isinstance(scope, dict):
        raise ValueError("agent persistence requires an active execution scope")
    if (
        scope.get("agent_process_id") != agent_process_id
        or scope.get("book_revision_id") != book_revision_id
        or (document_id is not None and scope.get("document_id") != document_id)
    ):
        raise ValueError("agent persistence scope does not match the requested process/revision")
    processing_run_id = scope.get("processing_run_id")
    if not isinstance(processing_run_id, UUID):
        raise ValueError("agent persistence requires a non-null processing_run_id")
    return processing_run_id


class AgentPipelineOutputRepository:
    """Persist output rows under one exact AgentProcess execution."""

    def __init__(self, session: AsyncSession, agent_process_id: UUID) -> None:
        self._session: AsyncSession = session
        self._agent_process_id = agent_process_id

    @staticmethod
    def _validate_item_scope(
        items: list[KeywordItem | SummaryItem | QuizQuestion | AgentFlashcard],
        book_revision_id: UUID,
        book_structure_node_key: str,
    ) -> None:
        for item in items:
            if (
                item.book_revision_id != book_revision_id
                or item.book_structure_node_key != book_structure_node_key
            ):
                raise ValueError("agent output scope does not match the requested revision/node")

    async def save_keywords(
        self,
        document_id: UUID,
        book_revision_id: UUID,
        book_structure_node_key: str,
        items: list[KeywordItem],
    ) -> None:
        if not items:
            return
        processing_run_id = require_agent_execution_scope(
            self._session, self._agent_process_id, book_revision_id, document_id
        )
        self._validate_item_scope(items, book_revision_id, book_structure_node_key)
        rows = [
            KeywordRow(
                document_id=document_id,
                agent_process_id=self._agent_process_id,
                processing_run_id=processing_run_id,
                book_revision_id=book_revision_id,
                book_structure_node_key=book_structure_node_key,
                term=item.term,
                definition=item.definition,
            )
            for item in items
        ]
        await self._insert(rows, "keyword(s)", document_id)

    async def save_summaries(
        self,
        document_id: UUID,
        book_revision_id: UUID,
        book_structure_node_key: str,
        items: list[SummaryItem],
    ) -> None:
        if not items:
            return
        processing_run_id = require_agent_execution_scope(
            self._session, self._agent_process_id, book_revision_id, document_id
        )
        self._validate_item_scope(items, book_revision_id, book_structure_node_key)
        rows = [
            SummaryRow(
                document_id=document_id,
                agent_process_id=self._agent_process_id,
                processing_run_id=processing_run_id,
                book_revision_id=book_revision_id,
                book_structure_node_key=book_structure_node_key,
                content=item.content,
            )
            for item in items
        ]
        await self._insert(rows, "summary(ies)", document_id)

    async def save_quiz_questions(
        self,
        document_id: UUID,
        book_revision_id: UUID,
        book_structure_node_key: str,
        items: list[QuizQuestion],
    ) -> None:
        if not items:
            return
        processing_run_id = require_agent_execution_scope(
            self._session, self._agent_process_id, book_revision_id, document_id
        )
        self._validate_item_scope(items, book_revision_id, book_structure_node_key)
        rows = [
            QuizQuestionRow(
                document_id=document_id,
                agent_process_id=self._agent_process_id,
                processing_run_id=processing_run_id,
                book_revision_id=book_revision_id,
                book_structure_node_key=book_structure_node_key,
                question=item.question,
                choices=json.dumps(item.choices),
                correct_index=item.correct_index,
                explanation=item.explanation,
            )
            for item in items
        ]
        await self._insert(rows, "quiz question(s)", document_id)

    async def save_practice_questions(
        self,
        document_id: UUID,
        book_revision_id: UUID,
        book_structure_node_key: str,
        items: list[PracticeQuestion],
    ) -> None:
        if not items:
            return
        processing_run_id = require_agent_execution_scope(
            self._session, self._agent_process_id, book_revision_id, document_id
        )
        from learning_platform.models.practice import practice_question_to_row_dict

        rows = []
        for item in items:
            values = practice_question_to_row_dict(item)
            rows.append(
                PracticeQuestionRow(
                    document_id=document_id,
                    agent_process_id=self._agent_process_id,
                    processing_run_id=processing_run_id,
                    book_revision_id=book_revision_id,
                    book_structure_node_key=book_structure_node_key,
                    question=values["question"],
                    question_type=values["question_type"],
                    choices=values["choices"],
                    correct_index=values["correct_index"],
                    blanks=values["blanks"],
                    reference_answer=values["reference_answer"],
                    expected_word_range=values["expected_word_range"],
                    expected_word_count=values["expected_word_count"],
                    rubric=values["rubric"],
                    explanation=values["explanation"],
                    points=values["points"],
                    difficulty=values["difficulty"],
                    metadata_json=values["metadata_json"],
                )
            )
        await self._insert(rows, "practice question(s)", document_id)

    async def save_flashcards(
        self,
        document_id: UUID,
        book_revision_id: UUID,
        book_structure_node_key: str,
        items: list[AgentFlashcard],
    ) -> None:
        if not items:
            return
        processing_run_id = require_agent_execution_scope(
            self._session, self._agent_process_id, book_revision_id, document_id
        )
        self._validate_item_scope(items, book_revision_id, book_structure_node_key)
        rows = [
            AgentFlashcardRow(
                document_id=document_id,
                agent_process_id=self._agent_process_id,
                processing_run_id=processing_run_id,
                book_revision_id=book_revision_id,
                book_structure_node_key=book_structure_node_key,
                front=item.front,
                back=item.back,
                source_type=item.source_type,
            )
            for item in items
        ]
        await self._insert(rows, "agent flashcard(s)", document_id)

    async def _insert(self, rows: list[Any], label: str, document_id: UUID) -> None:
        if not rows:
            return
        model = type(rows[0])
        scope_stmt = select(model).where(
            model.agent_process_id == rows[0].agent_process_id,
            model.processing_run_id == rows[0].processing_run_id,
            model.document_id == document_id,
            model.book_revision_id == rows[0].book_revision_id,
            model.book_structure_node_key == rows[0].book_structure_node_key,
        )
        existing = (await self._session.execute(scope_stmt)).scalars().all()
        fields = tuple(
            column.name
            for column in model.__table__.columns
            if column.name not in {"id", "created_at"}
        )

        def signature(row: Any) -> tuple[Any, ...]:
            return tuple(getattr(row, field) for field in fields)

        known = {signature(row) for row in existing}
        unique_rows: list[Any] = []
        for row in rows:
            row_signature = signature(row)
            if row_signature not in known:
                unique_rows.append(row)
                known.add(row_signature)
        if not unique_rows:
            return
        self._session.add_all(unique_rows)
        await self._session.flush()
        _LOG.info("Saved %d %s for document %s", len(unique_rows), label, document_id)
