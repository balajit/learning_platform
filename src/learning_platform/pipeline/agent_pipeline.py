"""Agent pipeline pinned to one immutable Book revision.

Loads the exact persisted revision for an agent job, verifies it is still
current and learning-ready, and runs CuratorAgent over eligible mapped nodes.

This stage is independent of book assembly and can be
re-run without re-assembling the book.
"""

from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.agents.curator.orchestrator import CuratorAgent
from learning_platform.infrastructure.persistence.repositories.agent_pipeline_outputs import (
    AGENT_EXECUTION_SCOPE_KEY,
)
from learning_platform.infrastructure.persistence.repositories.agent_process import (
    AgentProcessRepository,
    AgentRevisionNotEligibleError,
)
from learning_platform.models.agent_pipeline import AgentPipelineResult

_LOG = logging.getLogger(__name__)


class AgentPipelinePartialFailureError(Exception):
    """Raised when one or more mapped Book nodes failed during processing.

    The poller catches this and marks lp_agent_process as failed, scheduling
    a retry. On retry, only nodes without a completed row for the exact
    process/revision/node scope are reprocessed; completed agents remain skipped.
    """


class AgentPipeline:
    """Runs the CuratorAgent over one exact Book/StudyPlan assessment tuple.

    Sub-agents own all DB writes for their output tables. This class only
    orchestrates the top-level flow: load book → run orchestrator → handle
    partial failure signal.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._agent_process_repo = AgentProcessRepository(session)
        self._curator = CuratorAgent()

    async def run(
        self,
        document_id: UUID,
        book_revision_id: UUID | None,
        study_plan_version_id: UUID | None,
        readiness_assessment_id: UUID | None,
        agent_process_id: UUID,
    ) -> AgentPipelineResult:
        """Run for one exact current Book revision, plan version, and READY assessment.

        Args:
            document_id: UUID of the source document.
            book_revision_id: immutable revision pinned to the agent process row.
            study_plan_version_id: immutable StudyPlan version pinned to the job.
            readiness_assessment_id: immutable readiness assessment pinned to the job.
            agent_process_id: The lp_agent_process row id for this run.
                Passed through to sub-agents for completion tracking.

        Returns:
            AgentPipelineResult with all sub-agent outputs.

        Raises:
            AgentRevisionNotEligibleError: if the pinned tuple is missing, stale,
                mismatched, not current, or not learning-ready.
            AgentPipelinePartialFailureError: if one or more mapped nodes failed.
        """
        _LOG.info(
            "AgentPipeline: starting for document %s (agent_process_id=%s)",
            document_id,
            agent_process_id,
        )

        process = await self._agent_process_repo.find_by_id(agent_process_id)
        if process is None:
            raise AgentRevisionNotEligibleError(
                f"Agent process {agent_process_id} does not exist"
            )
        if (
            process.document_id != document_id
            or process.book_revision_id != book_revision_id
            or process.processing_run_id is None
        ):
            raise AgentRevisionNotEligibleError(
                "Agent process execution scope does not match the requested document/revision/run"
            )

        revision, assessment = await self._agent_process_repo.require_ready_current_assessment(
            document_id,
            book_revision_id,
            study_plan_version_id,
            readiness_assessment_id,
            processing_run_id=process.processing_run_id,
        )
        if assessment.processing_run_id != process.processing_run_id:
            raise AgentRevisionNotEligibleError(
                "Agent process and readiness assessment belong to different ProcessingRuns"
            )

        _LOG.info(
            "AgentPipeline: loaded revision %s assessment %s with %d content block(s) "
            "for document %s",
            revision.id,
            assessment.id,
            len(revision.content_blocks),
            document_id,
        )

        # Orchestrator manages revision/node progress; sub-agents manage their
        # own output and completion markers. The session is shared for the
        # duration of this run so all writes are in one transaction.
        previous_scope = self._session.info.get(AGENT_EXECUTION_SCOPE_KEY)
        self._session.info[AGENT_EXECUTION_SCOPE_KEY] = {
            "agent_process_id": agent_process_id,
            "processing_run_id": process.processing_run_id,
            "book_revision_id": revision.id,
            "document_id": document_id,
        }
        try:
            result: AgentPipelineResult = await self._curator.run_pipeline(
                revision=revision,
                document_id=document_id,
                agent_process_id=agent_process_id,
                session=self._session,
            )
        finally:
            if previous_scope is None:
                self._session.info.pop(AGENT_EXECUTION_SCOPE_KEY, None)
            else:
                self._session.info[AGENT_EXECUTION_SCOPE_KEY] = previous_scope

        _LOG.info(
            "AgentPipeline: completed for document %s — "
            "%d keywords, %d summaries, %d flashcards, %d quizzes, %d practice",
            document_id,
            len(result.keywords),
            len(result.summaries),
            len(result.flashcards),
            len(result.quiz_questions),
            len(result.practice_questions),
        )
        return result
