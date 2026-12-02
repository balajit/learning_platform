"""Domain models for the agent pipeline.

These Pydantic models represent the structured output produced by the
CuratorAgent orchestrator and its sub-agents after book assembly completes.
"""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field


class KeywordItem(BaseModel):
    """A key term with definition extracted from one revision-owned Book node."""

    book_revision_id: UUID
    book_structure_node_key: str = Field(min_length=1)
    term: str
    definition: str


class SummaryItem(BaseModel):
    """A concise summary of one revision-owned Book node."""

    book_revision_id: UUID
    book_structure_node_key: str = Field(min_length=1)
    content: str


class QuizQuestion(BaseModel):
    """A multiple-choice quiz question generated from a Book structure node.

    ``choices`` is an ordered list of answer strings.
    ``correct_index`` is the 0-based index of the correct choice.
    """

    book_revision_id: UUID
    book_structure_node_key: str = Field(min_length=1)
    question: str
    choices: list[str] = Field(default_factory=list)
    correct_index: int = 0
    explanation: str | None = None


# Re-export rich PracticeQuestion from models.practice for backward compat.
# The canonical definition lives in learning_platform.models.practice.
from learning_platform.models.practice import (  # noqa: F401
    BlankAnswer,
    PracticeDifficulty,
    PracticeQuestion,
    PracticeQuestionType,
    RubricCriterion,
)


class AgentFlashcard(BaseModel):
    """An AI-generated flashcard seed from a Book structure node.

    Stored in ``lp_agent_flashcards``, distinct from the user-facing
    FSRS-tracked flashcards in ``lp_flashcards``.
    """

    book_revision_id: UUID
    book_structure_node_key: str = Field(min_length=1)
    front: str
    back: str
    source_type: str = "agent"


class AgentPipelineResult(BaseModel):
    """Aggregated output from one full agent pipeline run for a document."""

    document_id: UUID
    keywords: list[KeywordItem] = Field(default_factory=list)
    summaries: list[SummaryItem] = Field(default_factory=list)
    quiz_questions: list[QuizQuestion] = Field(default_factory=list)
    practice_questions: list[PracticeQuestion] = Field(default_factory=list)
    flashcards: list[AgentFlashcard] = Field(default_factory=list)
