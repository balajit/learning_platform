"""FlashcardsAgent — generates AI flashcard pairs per mapped Book node.

Follows the same pattern as all sub-agents:
  skip check → cleanup → LLM call → persist → completion marker → raise on failure
"""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING, Any
from uuid import UUID

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableLambda

from learning_platform.models.agent_pipeline import AgentFlashcard

if TYPE_CHECKING:
    from langchain_core.language_models import BaseChatModel
    from sqlalchemy.ext.asyncio import AsyncSession

_LOG = logging.getLogger(__name__)

AGENT_TYPE: str = "flashcards"

SYSTEM_PROMPT = """You are an educational flashcard generation assistant.

Generate flashcard pairs from the lesson content provided.

Rules:
- Generate between 5 and 10 flashcard pairs.
- Each front should be a concise question or key term (≤15 words).
- Each back should be a clear, accurate answer or definition (≤50 words).
- Do NOT invent facts not supported by the lesson.
- Prefer concepts, definitions, and important facts.
- Return ONLY valid JSON matching this schema:
  {"flashcards": [{"front": "string", "back": "string"}]}
"""

USER_PROMPT_TEMPLATE = """Generate flashcards from the following lesson.

LESSON TITLE: {title}

LESSON CONTENT:
---------------
{content}
---------------

Return JSON only.
"""


def _extract_json(text: str) -> dict[str, Any]:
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
        return result if isinstance(result, dict) else {"raw": result}
    except json.JSONDecodeError:
        return {"raw": text, "error": "Failed to parse JSON"}


class FlashcardsAgent:
    """Generates 5–10 front/back flashcard pairs per lesson using an LLM."""

    def __init__(self, llm: BaseChatModel | None = None) -> None:
        self._llm = llm

    @property
    def llm(self) -> BaseChatModel:
        if self._llm is None:
            from learning_platform.agents.llm import LLMFactory
            from learning_platform.config import get_settings

            self._llm = LLMFactory.create(get_settings())
        return self._llm

    async def run(
        self,
        book_revision_id: UUID,
        book_structure_node_key: str,
        node_title: str,
        node_text: str,
        document_id: UUID,
        agent_process_id: UUID,
        session: AsyncSession,
        key_concepts: list[str] | None = None,
    ) -> list[AgentFlashcard]:
        """Generate flashcards for one mapped Book node. Raises on LLM failure."""
        from learning_platform.infrastructure.persistence.repositories.agent_lesson_completions import (
            AgentLessonCompletionRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.agent_pipeline_outputs import (
            AgentPipelineOutputRepository,
        )

        completion_repo = AgentLessonCompletionRepository(session)
        output_repo = AgentPipelineOutputRepository(session, agent_process_id)
        if await completion_repo.has_completed(
            agent_process_id, book_revision_id, book_structure_node_key, AGENT_TYPE
        ):
            _LOG.info(
                "FlashcardsAgent: already completed node %s, skipping", book_structure_node_key
            )
            return []

        user_prompt = USER_PROMPT_TEMPLATE.format(title=node_title, content=node_text)
        if key_concepts:
            focus = "\n".join(f"- {c}" for c in key_concepts[:20])
            user_prompt += (
                "\nCover these key concepts extracted from the document "
                f"first (prioritise them over incidental details):\n{focus}\n"
            )
        messages = [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=user_prompt)]
        chain = (
            RunnableLambda(lambda _: messages)
            | self.llm
            | StrOutputParser()
            | RunnableLambda(_extract_json)
        )
        result: dict[str, Any] = await chain.ainvoke({})

        raw_cards = result.get("flashcards", [])
        items: list[AgentFlashcard] = []
        for entry in raw_cards:
            front = str(entry.get("front", "")).strip()
            back = str(entry.get("back", "")).strip()
            if front and back:
                items.append(
                    AgentFlashcard(
                        book_revision_id=book_revision_id,
                        book_structure_node_key=book_structure_node_key,
                        front=front,
                        back=back,
                    )
                )
        await output_repo.save_flashcards(
            document_id, book_revision_id, book_structure_node_key, items
        )

        await completion_repo.mark_done(
            agent_process_id,
            document_id,
            book_revision_id,
            book_structure_node_key,
            AGENT_TYPE,
        )
        _LOG.info(
            "FlashcardsAgent: generated %d card(s) for node %s",
            len(items),
            book_structure_node_key,
        )
        return items
