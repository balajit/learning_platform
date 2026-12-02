"""Repository for revision-scoped agent node completion markers."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import select

from learning_platform.infrastructure.persistence.models.agent_lesson_completions import (
    AgentLessonCompletionRow,
)
from learning_platform.infrastructure.persistence.repositories.agent_pipeline_outputs import (
    require_agent_execution_scope,
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

_LOG = logging.getLogger(__name__)


class AgentLessonCompletionRepository:
    """Read/write completion markers for one process, revision, node, and agent."""

    def __init__(self, session: AsyncSession) -> None:
        self._session: AsyncSession = session

    async def find_completed_agents(
        self, agent_process_id: UUID, book_revision_id: UUID, node_key: str
    ) -> set[str]:
        processing_run_id = require_agent_execution_scope(
            self._session, agent_process_id, book_revision_id
        )
        stmt = select(AgentLessonCompletionRow.agent_type).where(
            AgentLessonCompletionRow.agent_process_id == agent_process_id,
            AgentLessonCompletionRow.processing_run_id == processing_run_id,
            AgentLessonCompletionRow.book_revision_id == book_revision_id,
            AgentLessonCompletionRow.book_structure_node_key == node_key,
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return set(rows)

    async def has_completed(
        self,
        agent_process_id: UUID,
        book_revision_id: UUID,
        node_key: str,
        agent_type: str,
    ) -> bool:
        processing_run_id = require_agent_execution_scope(
            self._session, agent_process_id, book_revision_id
        )
        stmt = select(AgentLessonCompletionRow.id).where(
            AgentLessonCompletionRow.agent_process_id == agent_process_id,
            AgentLessonCompletionRow.processing_run_id == processing_run_id,
            AgentLessonCompletionRow.book_revision_id == book_revision_id,
            AgentLessonCompletionRow.book_structure_node_key == node_key,
            AgentLessonCompletionRow.agent_type == agent_type,
        )
        result = (await self._session.execute(stmt)).scalars().first()
        return result is not None

    async def mark_done(
        self,
        agent_process_id: UUID,
        document_id: UUID,
        book_revision_id: UUID,
        node_key: str,
        agent_type: str,
    ) -> None:
        """Write a completion marker, idempotent within the exact revision/node."""
        processing_run_id = require_agent_execution_scope(
            self._session, agent_process_id, book_revision_id, document_id
        )
        already = await self.has_completed(
            agent_process_id, book_revision_id, node_key, agent_type
        )
        if already:
            return
        row = AgentLessonCompletionRow(
            agent_process_id=agent_process_id,
            processing_run_id=processing_run_id,
            document_id=document_id,
            book_revision_id=book_revision_id,
            book_structure_node_key=node_key,
            agent_type=agent_type,
        )
        self._session.add(row)
        await self._session.flush()
        _LOG.debug(
            "Completion marker written: process=%s revision=%s node=%s agent=%s",
            agent_process_id,
            book_revision_id,
            node_key,
            agent_type,
        )
