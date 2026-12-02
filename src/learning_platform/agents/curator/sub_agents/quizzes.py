"""QuizzesAgent — generates MCQ quiz questions per mapped Book node.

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

from learning_platform.models.agent_pipeline import QuizQuestion

if TYPE_CHECKING:
    from langchain_core.language_models import BaseChatModel
    from sqlalchemy.ext.asyncio import AsyncSession

_LOG = logging.getLogger(__name__)

AGENT_TYPE: str = "quizzes"

SYSTEM_PROMPT = """You are an educational quiz generation assistant.

Generate multiple-choice quiz questions from the lesson content provided.

Rules:
- Generate between 3 and 5 questions.
- Each question tests recall or conceptual understanding of the lesson content.
- Each question must have exactly 4 answer choices (strings).
- One choice must be clearly correct; the others plausible but wrong.
- ``correct_index`` is the 0-based index of the correct choice.
- ``explanation`` is a brief one-sentence justification of the correct answer.
- Do NOT invent facts not supported by the lesson.
- Return ONLY valid JSON matching this schema:
  {
    "questions": [
      {
        "question": "string",
        "choices": ["string", "string", "string", "string"],
        "correct_index": 0,
        "explanation": "string"
      }
    ]
  }
"""

USER_PROMPT_TEMPLATE = """Generate quiz questions from the following lesson.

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


def _validate_question(
    entry: dict[str, Any], book_revision_id: UUID, node_key: str
) -> QuizQuestion | None:
    question = str(entry.get("question", "")).strip()
    choices = entry.get("choices", [])
    correct_index = entry.get("correct_index", 0)
    explanation = entry.get("explanation")
    if not question:
        return None
    if not isinstance(choices, list) or len(choices) < 2:
        return None
    if not isinstance(correct_index, int) or not (0 <= correct_index < len(choices)):
        correct_index = 0
    return QuizQuestion(
        book_revision_id=book_revision_id,
        book_structure_node_key=node_key,
        question=question,
        choices=[str(c) for c in choices],
        correct_index=correct_index,
        explanation=str(explanation).strip() if explanation else None,
    )


class QuizzesAgent:
    """Generates 3–5 MCQ quiz questions per lesson using an LLM."""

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
    ) -> list[QuizQuestion]:
        """Generate MCQ questions for one mapped Book node."""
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
            _LOG.info("QuizzesAgent: already completed node %s, skipping", book_structure_node_key)
            return []

        user_prompt = USER_PROMPT_TEMPLATE.format(title=node_title, content=node_text)
        if key_concepts:
            focus = "\n".join(f"- {c}" for c in key_concepts[:20])
            user_prompt += (
                "\nFocus particularly on these key concepts extracted from "
                f"the document (prioritise them over incidental details):\n{focus}\n"
            )
        messages = [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=user_prompt)]
        chain = (
            RunnableLambda(lambda _: messages)
            | self.llm
            | StrOutputParser()
            | RunnableLambda(_extract_json)
        )
        result: dict[str, Any] = await chain.ainvoke({})

        raw_questions = result.get("questions", [])
        items: list[QuizQuestion] = []
        for entry in raw_questions:
            q = _validate_question(entry, book_revision_id, book_structure_node_key)
            if q is not None:
                items.append(q)
        await output_repo.save_quiz_questions(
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
            "QuizzesAgent: generated %d question(s) for node %s",
            len(items),
            book_structure_node_key,
        )
        return items
