"""PracticeAgent — generates 4-type practice questions per lesson.

Follows the same pattern as all sub-agents:
  skip check → cleanup → LLM call → persist → completion marker → raise on failure

Generates a mix of:
- multiple_choice (MCQ, 4 choices)
- fill_in_blank (sentence with ___ blanks)
- short_answer (30-40 words, with reference answer + rubric)
- essay (150 words, with reference answer + rubric)
"""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING, Any
from uuid import UUID

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableLambda

from learning_platform.models.practice import (
    BlankAnswer,
    PracticeQuestion,
    PracticeQuestionType,
    RubricCriterion,
)

if TYPE_CHECKING:
    from langchain_core.language_models import BaseChatModel
    from sqlalchemy.ext.asyncio import AsyncSession

_LOG = logging.getLogger(__name__)

AGENT_TYPE: str = "practice"

SYSTEM_PROMPT = """You are an educational practice exercise generation assistant.

Generate a MIX of practice questions from the lesson content provided covering all 4 types.

Rules:
- Generate 4 to 6 questions total, with at least one of each type:
  1. multiple_choice
  2. fill_in_blank
  3. short_answer (30-40 words)
  4. essay (approx 150 words)
- For multiple_choice: exactly 4 answer choices, correct_index is 0-based, plus one-sentence explanation.
- For fill_in_blank: provide "question" text containing "___" for each blank, and a "blanks" array with {blank_id, answer, alternatives?, explanation?}. blank_id is 0-based in reading order.
- For short_answer: provide "question" and "reference_answer" (30-40 words) plus optional "rubric" array of {criterion, max_points, description}.
- For essay: provide "question" and "reference_answer" (~150 words) plus optional "rubric".
- Do NOT invent facts not supported by the lesson.
- Return ONLY valid JSON:

{
  "questions": [
    {
      "question_type": "multiple_choice",
      "question": "string",
      "choices": ["a","b","c","d"],
      "correct_index": 0,
      "explanation": "string"
    },
    {
      "question_type": "fill_in_blank",
      "question": "The ___ is the powerhouse of the ___.",
      "blanks": [
        {"blank_id": 0, "answer": "mitochondrion", "alternatives": ["mitochondria"]},
        {"blank_id": 1, "answer": "cell"}
      ],
      "explanation": "string"
    },
    {
      "question_type": "short_answer",
      "question": "Explain ... in 30-40 words.",
      "reference_answer": "string of 30-40 words",
      "rubric": [{"criterion": "...", "max_points": 2, "description": "..."}],
      "explanation": "grading hint"
    },
    {
      "question_type": "essay",
      "question": "Discuss ... in about 150 words.",
      "reference_answer": "string of ~150 words",
      "rubric": [{"criterion": "...", "max_points": 5, "description": "..."}],
      "explanation": "grading hint"
    }
  ]
}
"""

USER_PROMPT_TEMPLATE = """Generate practice questions from the following lesson.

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


def _validate_question(entry: dict[str, Any], lesson_id: UUID) -> PracticeQuestion | None:
    raw_type = str(entry.get("question_type", "multiple_choice")).strip().lower()
    # normalize aliases
    aliases = {
        "mcq": "multiple_choice",
        "mc": "multiple_choice",
        "fib": "fill_in_blank",
        "fill_in_blanks": "fill_in_blank",
        "short": "short_answer",
        "essay_question": "essay",
    }
    raw_type = aliases.get(raw_type, raw_type)
    try:
        qtype = PracticeQuestionType(raw_type)
    except ValueError:
        qtype = PracticeQuestionType.MULTIPLE_CHOICE

    question = str(entry.get("question", "") or entry.get("text", "")).strip()
    if not question:
        return None
    explanation = entry.get("explanation")
    explanation_str = str(explanation).strip() if explanation else None
    points = entry.get("points", 1)

    try:
        pts = float(points)
    except Exception:
        pts = 1.0

    if qtype == PracticeQuestionType.MULTIPLE_CHOICE:
        choices = entry.get("choices", [])
        correct_index = entry.get("correct_index", 0)
        if not isinstance(choices, list) or len(choices) < 2:
            return None
        if not isinstance(correct_index, int) or not (0 <= correct_index < len(choices)):
            correct_index = 0
        return PracticeQuestion(
            lesson_id=lesson_id,
            question_type=qtype,
            question=question,
            choices=[str(c) for c in choices],
            correct_index=correct_index,
            explanation=explanation_str,
            points=pts,
        )

    if qtype == PracticeQuestionType.FILL_IN_BLANK:
        blanks_raw = entry.get("blanks", [])
        if not isinstance(blanks_raw, list) or not blanks_raw:
            return None
        blanks: list[BlankAnswer] = []
        for b in blanks_raw:
            if not isinstance(b, dict):
                continue
            bid = b.get("blank_id", len(blanks))
            try:
                bid = int(bid)
            except Exception:
                bid = len(blanks)
            ans = str(b.get("answer", "")).strip()
            if not ans:
                continue
            alts = b.get("alternatives", [])
            if not isinstance(alts, list):
                alts = []
            blanks.append(
                BlankAnswer(
                    blank_id=bid,
                    answer=ans,
                    alternatives=[str(a) for a in alts if str(a).strip()],
                    placeholder=str(b.get("placeholder", "") or ""),
                    explanation=str(b.get("explanation", "") or ""),
                )
            )
        if not blanks:
            return None
        # re-normalize blank_ids to 0..n-1 in order
        for idx, b in enumerate(sorted(blanks, key=lambda x: x.blank_id)):
            b.blank_id = idx
        blanks = sorted(blanks, key=lambda x: x.blank_id)
        return PracticeQuestion(
            lesson_id=lesson_id,
            question_type=qtype,
            question=question,
            blanks=blanks,
            explanation=explanation_str,
            points=pts,
        )

    if qtype in (PracticeQuestionType.SHORT_ANSWER, PracticeQuestionType.ESSAY):
        ref = str(
            entry.get("reference_answer", "")
            or entry.get("sample_answer", "")
            or entry.get("answer", "")
        ).strip()
        if not ref:
            return None
        rubric_raw = entry.get("rubric", [])
        rubric: list[RubricCriterion] = []
        if isinstance(rubric_raw, list):
            for r in rubric_raw:
                if isinstance(r, dict) and r.get("criterion"):
                    try:
                        rubric.append(
                            RubricCriterion(
                                **{k: v for k, v in r.items() if k in RubricCriterion.model_fields}
                            )
                        )
                    except Exception:
                        continue
        if qtype == PracticeQuestionType.SHORT_ANSWER:
            return PracticeQuestion.short_answer(
                lesson_id=lesson_id,
                question=question,
                reference_answer=ref,
                rubric=rubric,
                explanation=explanation_str,
                points=pts,
            )
        else:
            return PracticeQuestion.essay(
                lesson_id=lesson_id,
                question=question,
                reference_answer=ref,
                rubric=rubric,
                explanation=explanation_str,
                points=pts,
            )

    return None


class PracticeAgent:
    """Generates mixed-type practice questions per lesson using an LLM."""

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
        structure_node_id: UUID,
        node_title: str,
        node_text: str,
        document_id: UUID,
        agent_process_id: UUID,
        session: AsyncSession,
        key_concepts: list[str] | None = None,
    ) -> list[PracticeQuestion]:
        """Generate practice questions for one mapped Book node."""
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
                "PracticeAgent: already completed node %s, skipping", book_structure_node_key
            )
            return []

        user_prompt = USER_PROMPT_TEMPLATE.format(title=node_title, content=node_text)
        if key_concepts:
            focus = "\n".join(f"- {c}" for c in key_concepts[:20])
            user_prompt += (
                "\nDesign the exercises around these key concepts extracted "
                f"from the document (prioritise them over incidental details):\n{focus}\n"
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
        items: list[PracticeQuestion] = []
        for entry in raw_questions:
            if not isinstance(entry, dict):
                continue
            q = _validate_question(entry, structure_node_id)
            if q is not None:
                items.append(q)

        await output_repo.save_practice_questions(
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
            "PracticeAgent: generated %d question(s) for node %s",
            len(items),
            book_structure_node_key,
        )
        return items
