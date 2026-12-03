"""Curator Agent — orchestrates revision-scoped Book node processing.

CuratorAgent coordinates five sub-agents over structure nodes with eligible,
evidence-supported LearningUnit mappings in one immutable Book revision.

Parallelism is controlled by the ``AGENT_PIPELINE_PARALLEL`` env var:
  - ``false`` (default) — sub-agents run sequentially per lesson (safe for
    local LLMs such as Ollama where parallel requests cause contention).
  - ``true`` — sub-agents fan out concurrently with ``asyncio.gather``.

Backward compatibility:
  The legacy ``analyze(lesson_text)`` / ``aanalyze(lesson_text)`` methods are
  preserved.  They delegate only to KeywordsAgent and return the original
  ``{"key_terms": [...]}`` dict format used by FlashCardGenerator.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from typing import TYPE_CHECKING, Any, TypedDict
from uuid import UUID

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableLambda
from langgraph.graph import END, START, StateGraph

from learning_platform.agents.curator.sub_agents.flashcards import FlashcardsAgent
from learning_platform.agents.curator.sub_agents.keywords import KeywordsAgent
from learning_platform.agents.curator.sub_agents.practice import PracticeAgent
from learning_platform.agents.curator.sub_agents.quizzes import QuizzesAgent
from learning_platform.agents.curator.sub_agents.summaries import SummariesAgent
from learning_platform.models.agent_pipeline import (
    AgentFlashcard,
    AgentPipelineResult,
    KeywordItem,
    PracticeQuestion,
    QuizQuestion,
    SummaryItem,
)
from learning_platform.models.book import UnknownBookContent

if TYPE_CHECKING:
    from langchain_core.language_models import BaseChatModel
    from sqlalchemy.ext.asyncio import AsyncSession

    from learning_platform.models.book import BookContentBlock, BookRevision, BookStructureNode

_LOG = logging.getLogger(__name__)

# ── Legacy system prompt (kept for backward-compat analyze()) ─────────────────

SYSTEM_PROMPT = """You are an educational content analysis assistant.

Your task is to analyze a lesson and extract structured learning metadata.

Analyze the lesson from a student's learning perspective.

Goals:
1. Identify important vocabulary and terms.
2. Identify key words the student has to memorize
Rules:
- Do not invent facts that are not supported by the lesson.
- Preserve technical accuracy.
- Distinguish between examples and core concepts.
- Prefer concepts that help a student understand the subject.
- Return only valid JSON matching the required schema as { 
    "Key_words" :["Valence Electron", "Anion", "Inert Gas", "Halogen"],
    "Definitions" :[
            {"Inert Gas": "They have the valence shells filled up and will not pariticipate in reactions.  Examples Helium, Neon"}, 
            {"Anion" : "A negatively charged ion. When an atom gains an electron, it becomes negatively charged."}
            ] 
        }

## Key Terms

Identify terms that:
- students should remember
- are introduced or defined
- represent important vocabulary
- are likely to appear in exams

Do not include:
- common words
- names of examples
- incidental nouns
"""

USER_PROMPT_TEMPLATE = """Analyze the following lesson.

LESSON:
---------------
{lesson_text}
---------------

Return JSON
"""


def _build_messages(inputs: dict[str, Any]) -> list[SystemMessage | HumanMessage]:
    user_prompt = USER_PROMPT_TEMPLATE.format(lesson_text=inputs["lesson_text"])
    return [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=user_prompt)]


def _parse_json(text: str) -> dict[str, Any]:
    return _extract_json(text)


def _extract_json(text: str) -> dict[str, Any]:
    """Extract and parse JSON from LLM output."""
    cleaned = text.strip()
    if "```" in cleaned:
        start = cleaned.find("```")
        next_newline = cleaned.find("\n", start)
        if next_newline != -1:
            end = cleaned.rfind("```")
            if end > next_newline:
                cleaned = cleaned[next_newline + 1 : end].strip()
    first_brace = cleaned.find("{")
    last_brace = cleaned.rfind("}")
    if first_brace != -1 and last_brace > first_brace:
        cleaned = cleaned[first_brace : last_brace + 1]
    try:
        result = json.loads(cleaned)
        if isinstance(result, dict):
            return result
        return {"raw": result}
    except json.JSONDecodeError:
        return {"raw": text, "error": "Failed to parse JSON from LLM output"}


# ── LangGraph state ───────────────────────────────────────────────────────────


class _PipelineState(TypedDict):
    revision: Any  # BookRevision — avoid circular import at module load
    document_id: UUID
    agent_process_id: UUID
    session: Any  # AsyncSession
    result: AgentPipelineResult
    failed_nodes: list[str]  # stable node keys with a sub-agent failure


# ── CuratorAgent ─────────────────────────────────────────────────────────────


class CuratorAgent:
    """Orchestrates the Agent Pipeline over one immutable Book revision.

    For each eligible structure node the orchestrator calls five sub-agents. Sequential vs
    parallel execution is determined by the ``AGENT_PIPELINE_PARALLEL`` env var.
    """

    def __init__(self, llm: BaseChatModel | None = None) -> None:
        self._llm = llm
        self._chain: Any = None

        shared_llm = self._llm  # may be None; sub-agents lazy-load via LLMFactory
        self._keywords_agent = KeywordsAgent(llm=shared_llm)
        self._summaries_agent = SummariesAgent(llm=shared_llm)
        self._flashcards_agent = FlashcardsAgent(llm=shared_llm)
        self._quizzes_agent = QuizzesAgent(llm=shared_llm)
        self._practice_agent = PracticeAgent(llm=shared_llm)

    @property
    def llm(self) -> BaseChatModel:
        if self._llm is None:
            from learning_platform.agents.llm import LLMFactory
            from learning_platform.config import get_settings

            self._llm = LLMFactory.create(get_settings())
        return self._llm

    # ── Legacy backward-compat interface ──────────────────────────────────────

    def _build_chain(self) -> Any:
        if self._chain is None:
            prompt = RunnableLambda(_build_messages)
            parser = RunnableLambda(_parse_json)
            self._chain = prompt | self.llm | StrOutputParser() | parser
        return self._chain

    def analyze(self, lesson_text: str) -> dict[str, Any]:
        """Legacy: extract key_terms from lesson text (sync)."""
        chain = self._build_chain()
        return chain.invoke({"lesson_text": lesson_text})

    async def aanalyze(self, lesson_text: str) -> dict[str, Any]:
        """Legacy: extract key_terms from lesson text (async)."""
        chain = self._build_chain()
        return await chain.ainvoke({"lesson_text": lesson_text})

    # ── Agent Pipeline orchestration ──────────────────────────────────────────

    @staticmethod
    def _parallel_enabled() -> bool:
        return os.getenv("AGENT_PIPELINE_PARALLEL", "false").lower() == "true"

    @staticmethod
    def _eligible_nodes(revision: BookRevision) -> list[BookStructureNode]:
        """Return only nodes named by eligible, evidence-supported mappings."""
        nodes: list[BookStructureNode] = []
        content_nodes: dict[str, set[str]] = {}

        def visit(node: BookStructureNode) -> None:
            nodes.append(node)
            for reference in node.content_references:
                content_nodes.setdefault(reference.content_block_key, set()).add(node.stable_key)
            for child in node.children:
                visit(child)

        visit(revision.root)
        eligible_unit_ids = set(revision.manifest.eligible_learning_unit_ids)
        eligible_keys: set[str] = set()
        for mapping in revision.learning_unit_mappings:
            if (
                mapping.learning_unit_id not in eligible_unit_ids
                or not mapping.eligible_for_learning_readiness
            ):
                continue
            if mapping.structural_node_key is not None:
                eligible_keys.add(mapping.structural_node_key)
            elif mapping.content_block_key is not None:
                eligible_keys.update(content_nodes.get(mapping.content_block_key, set()))
        return [node for node in nodes if node.stable_key in eligible_keys]

    @staticmethod
    def _content_text(block: BookContentBlock) -> str:
        """Extract user-facing text fields from a typed semantic content payload."""
        if isinstance(block.payload, UnknownBookContent):
            return ""
        text_fields = {
            "text",
            "content",
            "title",
            "caption",
            "problem",
            "solution",
            "explanation",
            "expression",
            "latex",
            "mathml",
            "code",
            "question",
            "answer",
            "description",
            "label",
        }
        containers = {
            "content",
            "items",
            "children",
            "rows",
            "cells",
            "spans",
            "segments",
            "runs",
        }
        values: list[str] = []

        def collect(value: Any, key: str | None = None) -> None:
            if isinstance(value, str):
                if key in text_fields or key in containers:
                    cleaned = value.strip()
                    if cleaned:
                        values.append(cleaned)
            elif isinstance(value, list):
                for item in value:
                    collect(item, key)
            elif isinstance(value, dict):
                for child_key, child_value in value.items():
                    if child_key in text_fields or child_key in containers:
                        collect(child_value, child_key)

        collect(block.payload.model_dump(mode="python"))
        return "\n".join(values)

    @classmethod
    def _extract_node_text(
        cls, node: BookStructureNode, content_by_key: dict[str, BookContentBlock]
    ) -> tuple[str, int]:
        """Extract supported text and count preserved unknown content in a node subtree."""
        parts: list[str] = []
        seen_content: set[str] = set()
        unsupported_content_count = 0

        def visit(current: BookStructureNode) -> None:
            nonlocal unsupported_content_count
            for reference in sorted(current.content_references, key=lambda item: item.order):
                key = reference.content_block_key
                block = content_by_key.get(key)
                if block is not None and key not in seen_content:
                    seen_content.add(key)
                    if isinstance(block.payload, UnknownBookContent):
                        unsupported_content_count += 1
                        continue
                    text = cls._content_text(block)
                    if text:
                        parts.append(text)
            for child in sorted(current.children, key=lambda item: item.order):
                visit(child)

        visit(node)
        return "\n".join(parts), unsupported_content_count

    @staticmethod
    async def _load_key_concepts(
        session: AsyncSession, document_id: UUID, limit: int = 15
    ) -> list[str]:
        """Load the document's top concepts for sub-agent focus lists.

        Returns ``"name (category)"`` strings ranked by importance.  Empty
        when the LP pipeline produced no concepts — sub-agents then behave
        exactly as before.
        """
        from learning_platform.infrastructure.persistence.repositories.concept import (
            ConceptRepository,
        )

        try:
            concept_map = await ConceptRepository(session).find_by_document(document_id)
        except Exception:
            _LOG.debug("Key concept lookup failed for %s", document_id, exc_info=True)
            return []
        ranked = sorted(
            concept_map.concepts,
            key=lambda c: getattr(c, "importance", 0.0) or 0.0,
            reverse=True,
        )
        return [f"{c.name} ({c.category.value})" for c in ranked[:limit] if c.name]

    async def _run_sub_agents(
        self,
        book_revision_id: UUID,
        node: BookStructureNode,
        node_text: str,
        document_id: UUID,
        agent_process_id: UUID,
        session: AsyncSession,
        result: AgentPipelineResult,
        key_concepts: list[str] | None = None,
    ) -> None:
        """Dispatch all 5 sub-agents for one mapped Book node.

        Sub-agents own their own skip-check, cleanup, DB write, and completion
        marker. They raise on LLM failure so this method propagates the error
        to the caller (node progress tracking in _build_graph).
        """
        shared = {
            "book_revision_id": book_revision_id,
            "book_structure_node_key": node.stable_key,
            "node_title": node.title,
            "node_text": node_text,
            "document_id": document_id,
            "agent_process_id": agent_process_id,
            "session": session,
        }
        if self._parallel_enabled():
            kw, sm, fl, qz, pr = await asyncio.gather(
                self._keywords_agent.run(**shared),
                self._summaries_agent.run(**shared),
                self._flashcards_agent.run(**shared, key_concepts=key_concepts),
                self._quizzes_agent.run(**shared, key_concepts=key_concepts),
                self._practice_agent.run(
                    **shared,
                    structure_node_id=node.id,
                    key_concepts=key_concepts,
                ),
            )
        else:
            kw: list[KeywordItem] = await self._keywords_agent.run(**shared)
            sm: list[SummaryItem] = await self._summaries_agent.run(**shared)
            fl: list[AgentFlashcard] = await self._flashcards_agent.run(
                **shared, key_concepts=key_concepts
            )
            qz: list[QuizQuestion] = await self._quizzes_agent.run(
                **shared, key_concepts=key_concepts
            )
            pr: list[PracticeQuestion] = await self._practice_agent.run(
                **shared,
                structure_node_id=node.id,
                key_concepts=key_concepts,
            )

        result.keywords.extend(kw)
        result.summaries.extend(sm)
        result.flashcards.extend(fl)
        result.quiz_questions.extend(qz)
        result.practice_questions.extend(pr)

    def _build_graph(self) -> Any:
        """Build the LangGraph StateGraph for the agent pipeline."""
        from learning_platform.infrastructure.persistence.repositories.agent_lesson_completions import (
            AgentLessonCompletionRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.agent_lesson_progress import (
            ALL_AGENT_TYPES,
            AgentLessonProgressRepository,
        )

        async def prepare(state: _PipelineState) -> _PipelineState:
            state["result"] = AgentPipelineResult(document_id=state["document_id"])
            state["failed_nodes"] = []
            return state

        async def process_nodes(state: _PipelineState) -> _PipelineState:
            revision: BookRevision = state["revision"]
            document_id = state["document_id"]
            agent_process_id = state["agent_process_id"]
            session = state["session"]
            result = state["result"]
            key_concepts = await self._load_key_concepts(session, document_id)

            progress_repo = AgentLessonProgressRepository(session)
            completion_repo = AgentLessonCompletionRepository(session)
            content_by_key = {block.stable_key: block for block in revision.content_blocks}

            for node in self._eligible_nodes(revision):
                node_key = node.stable_key
                progress = await progress_repo.find(agent_process_id, revision.id, node_key)
                if progress and progress.status == "completed":
                    _LOG.debug("CuratorAgent: node %s already completed, skipping", node_key)
                    continue

                if not progress:
                    progress = await progress_repo.create(
                        agent_process_id,
                        document_id,
                        revision.id,
                        node_key,
                    )
                    await session.flush()

                node_text, unsupported_content_count = self._extract_node_text(
                    node, content_by_key
                )
                if not node_text.strip():
                    if unsupported_content_count:
                        error_message = (
                            "Mapped node contains only unsupported preserved content; "
                            "learning agents were not run."
                        )
                        await progress_repo.mark_failed(
                            progress,
                            sorted(ALL_AGENT_TYPES),
                            error_message,
                        )
                        await session.flush()
                        state["failed_nodes"].append(node_key)
                        continue
                    _LOG.info(
                        "CuratorAgent: mapped node %s has no text, marking completed", node_key
                    )
                    await progress_repo.mark_completed(progress)
                    await session.flush()
                    continue

                if unsupported_content_count:
                    node_text += (
                        "\n\n[Note: "
                        f"{unsupported_content_count} unsupported preserved content item(s) "
                        "were omitted from learning-agent input.]"
                    )

                try:
                    await self._run_sub_agents(
                        book_revision_id=revision.id,
                        node=node,
                        node_text=node_text,
                        document_id=document_id,
                        agent_process_id=agent_process_id,
                        session=session,
                        result=result,
                        key_concepts=key_concepts,
                    )
                except Exception as exc:
                    _LOG.exception("CuratorAgent: sub-agent failure for node %s", node_key)
                    completed = await completion_repo.find_completed_agents(
                        agent_process_id, revision.id, node_key
                    )
                    missing = sorted(ALL_AGENT_TYPES - completed)
                    await progress_repo.mark_failed(progress, missing, str(exc))
                    await session.flush()
                    state["failed_nodes"].append(node_key)
                    continue

                completed = await completion_repo.find_completed_agents(
                    agent_process_id, revision.id, node_key
                )
                missing = sorted(ALL_AGENT_TYPES - completed)
                if missing:
                    await progress_repo.mark_failed(
                        progress,
                        missing,
                        f"Missing completion markers for: {', '.join(missing)}",
                    )
                    await session.flush()
                    state["failed_nodes"].append(node_key)
                else:
                    await progress_repo.mark_completed(progress)
                    await session.flush()

            return state

        async def finalize(state: _PipelineState) -> _PipelineState:
            r = state["result"]
            failed = state["failed_nodes"]
            _LOG.info(
                "CuratorAgent: pipeline complete for document %s — "
                "%d keywords, %d summaries, %d flashcards, %d quizzes, %d practice"
                " | failed_nodes=%d",
                state["document_id"],
                len(r.keywords),
                len(r.summaries),
                len(r.flashcards),
                len(r.quiz_questions),
                len(r.practice_questions),
                len(failed),
            )
            return state

        graph: StateGraph = StateGraph(_PipelineState)
        graph.add_node("prepare", prepare)
        graph.add_node("process_nodes", process_nodes)
        graph.add_node("finalize", finalize)
        graph.add_edge(START, "prepare")
        graph.add_edge("prepare", "process_nodes")
        graph.add_edge("process_nodes", "finalize")
        graph.add_edge("finalize", END)
        return graph.compile()

    async def run_pipeline(
        self,
        revision: BookRevision,
        document_id: UUID,
        agent_process_id: UUID,
        session: AsyncSession,
    ) -> AgentPipelineResult:
        """Run the full agent pipeline over one immutable Book revision.

        Args:
            revision: The exact current, ready Book revision to process.
            document_id: The document UUID (used to scope all output rows).
            agent_process_id: The lp_agent_process row id for this run.
            session: AsyncSession shared across all sub-agents for this run.

        Returns:
            AgentPipelineResult containing all sub-agent outputs.

        Raises:
            AgentPipelinePartialFailureError: if one or more mapped nodes failed.
        """
        from learning_platform.pipeline.agent_pipeline import AgentPipelinePartialFailureError

        compiled = self._build_graph()
        initial_state: _PipelineState = {
            "revision": revision,
            "document_id": document_id,
            "agent_process_id": agent_process_id,
            "session": session,
            "result": AgentPipelineResult(document_id=document_id),
            "failed_nodes": [],
        }
        final_state: _PipelineState = await compiled.ainvoke(initial_state)

        if final_state["failed_nodes"]:
            raise AgentPipelinePartialFailureError(
                f"{len(final_state['failed_nodes'])} Book node(s) failed: "
                + ", ".join(final_state["failed_nodes"])
            )

        return final_state["result"]


if __name__ == "__main__":
    agent = CuratorAgent()

    while True:
        lesson_text = input("prompt 'exit' > ")
        if lesson_text == "exit":
            break
        response: dict[str, Any] = agent.analyze(lesson_text)
        print(f"{lesson_text} \n")
        print(f" {response}")
