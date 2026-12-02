"""Repository for revision-scoped agent node progress."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import select

from learning_platform.infrastructure.persistence.models.agent_lesson_progress import (
    AgentLessonProgressRow,
)
from learning_platform.infrastructure.persistence.repositories.agent_pipeline_outputs import (
    require_agent_execution_scope,
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

_LOG = logging.getLogger(__name__)

ALL_AGENT_TYPES: frozenset[str] = frozenset(
    {"keywords", "summaries", "flashcards", "quizzes", "practice"}
)


class AgentLessonProgressRepository:
    """Manage progress rows scoped to a process, Book revision, and stable node key."""

    def __init__(self, session: AsyncSession) -> None:
        self._session: AsyncSession = session

    async def find(
        self, agent_process_id: UUID, book_revision_id: UUID, node_key: str
    ) -> AgentLessonProgressRow | None:
        processing_run_id = require_agent_execution_scope(
            self._session, agent_process_id, book_revision_id
        )
        stmt = select(AgentLessonProgressRow).where(
            AgentLessonProgressRow.agent_process_id == agent_process_id,
            AgentLessonProgressRow.processing_run_id == processing_run_id,
            AgentLessonProgressRow.book_revision_id == book_revision_id,
            AgentLessonProgressRow.book_structure_node_key == node_key,
        )
        return (await self._session.execute(stmt)).scalars().first()

    async def find_all_for_run(
        self, agent_process_id: UUID, book_revision_id: UUID
    ) -> list[AgentLessonProgressRow]:
        processing_run_id = require_agent_execution_scope(
            self._session, agent_process_id, book_revision_id
        )
        stmt = select(AgentLessonProgressRow).where(
            AgentLessonProgressRow.agent_process_id == agent_process_id,
            AgentLessonProgressRow.processing_run_id == processing_run_id,
            AgentLessonProgressRow.book_revision_id == book_revision_id,
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def create(
        self,
        agent_process_id: UUID,
        document_id: UUID,
        book_revision_id: UUID,
        node_key: str,
    ) -> AgentLessonProgressRow:
        """Create a pending row, idempotent within the exact revision/node scope."""
        existing = await self.find(agent_process_id, book_revision_id, node_key)
        if existing is not None:
            if existing.document_id != document_id:
                raise ValueError("progress row document does not match the active execution")
            return existing
        processing_run_id = require_agent_execution_scope(
            self._session, agent_process_id, book_revision_id, document_id
        )
        row = AgentLessonProgressRow(
            agent_process_id=agent_process_id,
            processing_run_id=processing_run_id,
            document_id=document_id,
            book_revision_id=book_revision_id,
            book_structure_node_key=node_key,
            status="pending",
        )
        self._session.add(row)
        await self._session.flush()
        _LOG.debug(
            "Created agent node progress: process=%s revision=%s node=%s",
            agent_process_id,
            book_revision_id,
            node_key,
        )
        return row

    async def mark_completed(self, row: AgentLessonProgressRow) -> None:
        processing_run_id = require_agent_execution_scope(
            self._session, row.agent_process_id, row.book_revision_id, row.document_id
        )
        if row.processing_run_id != processing_run_id:
            raise ValueError("progress row does not belong to the active execution")
        row = await self._session.merge(row)
        row.status = "completed"
        row.missing_agents = None
        row.error_message = None
        row.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
        await self._session.flush()

    async def mark_failed(
        self,
        row: AgentLessonProgressRow,
        missing_agents: list[str],
        error_message: str | None = None,
    ) -> None:
        processing_run_id = require_agent_execution_scope(
            self._session, row.agent_process_id, row.book_revision_id, row.document_id
        )
        if row.processing_run_id != processing_run_id:
            raise ValueError("progress row does not belong to the active execution")
        row = await self._session.merge(row)
        row.status = "failed"
        row.missing_agents = json.dumps(missing_agents)
        row.error_message = error_message
        row.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
        await self._session.flush()

    def count_failed(self, rows: list[AgentLessonProgressRow]) -> int:
        return sum(1 for row in rows if row.status == "failed")
