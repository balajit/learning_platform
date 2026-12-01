"""Practice question domain models — 4 question types for student practice.

Types:
- ``multiple_choice`` — 4 choices, one correct.
- ``fill_in_blank`` — sentence(s) with one or more blanks; each blank has an answer.
- ``short_answer`` — 30–40 word free-text answer with reference answer and rubric.
- ``essay`` — ~150 word free-text answer with reference answer and rubric.

All types share ``PracticeQuestion`` as the envelope.  Type-specific payloads
are carried in optional fields so a single table/collection can store the mix
while keeping validation strict per-type.
"""

from __future__ import annotations

import json
import re
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, field_validator, model_validator

# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class PracticeQuestionType(StrEnum):
    """Discriminator for practice question variants."""

    MULTIPLE_CHOICE = "multiple_choice"
    FILL_IN_BLANK = "fill_in_blank"
    SHORT_ANSWER = "short_answer"
    ESSAY = "essay"


class PracticeDifficulty(StrEnum):
    """Optional difficulty hint (mapped from lesson difficulty if needed)."""

    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


# ---------------------------------------------------------------------------
# Sub-models
# ---------------------------------------------------------------------------


class BlankAnswer(BaseModel):
    """One blank inside a fill-in-the-blank question."""

    blank_id: int = Field(ge=0, description="0-based blank index in reading order")
    answer: str = Field(min_length=1, description="Canonical correct answer")
    alternatives: list[str] = Field(
        default_factory=list, description="Accepted alternative spellings/answers"
    )
    placeholder: str = Field(default="", description="Hint shown in the blank, e.g. '____'")
    case_sensitive: bool = False
    explanation: str = ""


class RubricCriterion(BaseModel):
    """One scoring criterion for short-answer / essay questions."""

    criterion: str
    max_points: float = 1.0
    description: str = ""


# ---------------------------------------------------------------------------
# Main envelope
# ---------------------------------------------------------------------------


class PracticeQuestion(BaseModel):
    """A single practice question of any of the four types.

    Presentation layer should branch on ``question_type``:

    - ``multiple_choice`` → render ``choices`` as radio buttons; grade via ``correct_index``.
    - ``fill_in_blank`` → render ``text`` with ``___`` placeholders replaced by inputs;
      compare each input against ``blanks[i].answer`` (+ alternatives, case-insensitive by default).
    - ``short_answer`` → textarea with ``expected_word_range`` hint (30–40);
      auto-grade or instructor-grade against ``reference_answer`` + ``rubric``.
    - ``essay`` → larger textarea with ``expected_word_count`` ≈150; graded via ``rubric``.

    For backward compatibility ``choices``/``correct_index`` remain on the model
    and are required only when ``question_type == multiple_choice``.
    """

    id: UUID = Field(default_factory=uuid4)
    lesson_id: UUID
    question_type: PracticeQuestionType = PracticeQuestionType.MULTIPLE_CHOICE
    question: str = Field(min_length=1, description="Prompt / stem text. For FIB contains blanks.")
    text: str = Field(
        default="",
        description="Alias for question — kept for FIB display where blanks are inline.",
    )
    explanation: str | None = None
    points: float = 1.0
    difficulty: PracticeDifficulty | None = None
    source_concept_names: list[str] = Field(default_factory=list)

    # — multiple_choice —
    choices: list[str] = Field(default_factory=list)
    correct_index: int = 0

    # — fill_in_blank —
    blanks: list[BlankAnswer] = Field(default_factory=list)

    # — short_answer / essay —
    reference_answer: str = Field(
        default="", description="Model answer shown after submission / for grading."
    )
    expected_word_range: tuple[int, int] | None = Field(
        default=None, description="e.g. (30, 40) for short_answer"
    )
    expected_word_count: int | None = Field(default=None, description="e.g. 150 for essay")
    rubric: list[RubricCriterion] = Field(default_factory=list)

    # Generic metadata (hints, Bloom level, etc.)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("question")
    @classmethod
    def _strip_question(cls, v: str) -> str:
        return v.strip()

    @model_validator(mode="after")
    def _validate_per_type(self) -> PracticeQuestion:
        qt = self.question_type
        if qt == PracticeQuestionType.MULTIPLE_CHOICE:
            if len(self.choices) < 2:
                raise ValueError("multiple_choice requires at least 2 choices")
            if not (0 <= self.correct_index < len(self.choices)):
                raise ValueError("correct_index out of range for choices")
        elif qt == PracticeQuestionType.FILL_IN_BLANK:
            if not self.blanks:
                raise ValueError("fill_in_blank requires at least one blank")
            # ensure blank_ids are 0..n-1 contiguous
            ids = sorted(b.blank_id for b in self.blanks)
            if ids != list(range(len(self.blanks))):
                raise ValueError(f"blank_ids must be 0..{len(self.blanks) - 1}, got {ids}")
        elif qt == PracticeQuestionType.SHORT_ANSWER:
            if not self.reference_answer.strip():
                raise ValueError("short_answer requires reference_answer")
            if self.expected_word_range is None:
                object.__setattr__(self, "expected_word_range", (30, 40))
        elif qt == PracticeQuestionType.ESSAY:
            if not self.reference_answer.strip():
                raise ValueError("essay requires reference_answer")
            if self.expected_word_count is None:
                object.__setattr__(self, "expected_word_count", 150)
        # sync text alias
        if not self.text:
            object.__setattr__(self, "text", self.question)
        return self

    # -- helpers for presentation / grading --

    @property
    def word_count_reference(self) -> int:
        """Word count of reference_answer (for display)."""
        return len(self.reference_answer.split()) if self.reference_answer else 0

    def blank_count(self) -> int:
        return len(self.blanks)

    def to_student_dict(self, *, include_answer: bool = False) -> dict[str, Any]:
        """Serialize for student-facing API.

        When ``include_answer`` is False, correct answers are omitted so the
        payload is safe to send before submission.
        """
        base: dict[str, Any] = {
            "id": str(self.id),
            "lesson_id": str(self.lesson_id),
            "question_type": self.question_type.value,
            "question": self.question,
            "text": self.text,
            "points": self.points,
            "difficulty": self.difficulty.value if self.difficulty else None,
        }
        if self.question_type == PracticeQuestionType.MULTIPLE_CHOICE:
            base["choices"] = list(self.choices)
            if include_answer:
                base["correct_index"] = self.correct_index
                base["explanation"] = self.explanation
        elif self.question_type == PracticeQuestionType.FILL_IN_BLANK:
            # blanks without answers when hidden
            base["blanks"] = [
                {"blank_id": b.blank_id, "placeholder": b.placeholder}
                if not include_answer
                else b.model_dump()
                for b in self.blanks
            ]
            if include_answer:
                base["explanation"] = self.explanation
        elif self.question_type in (
            PracticeQuestionType.SHORT_ANSWER,
            PracticeQuestionType.ESSAY,
        ):
            base["expected_word_range"] = self.expected_word_range
            base["expected_word_count"] = self.expected_word_count
            base["rubric"] = [r.model_dump() for r in self.rubric]
            if include_answer:
                base["reference_answer"] = self.reference_answer
                base["explanation"] = self.explanation
        return base

    @classmethod
    def multiple_choice(
        cls,
        lesson_id: UUID,
        question: str,
        choices: list[str],
        correct_index: int,
        explanation: str | None = None,
        **kw: Any,
    ) -> PracticeQuestion:
        return cls(
            lesson_id=lesson_id,
            question_type=PracticeQuestionType.MULTIPLE_CHOICE,
            question=question,
            choices=choices,
            correct_index=correct_index,
            explanation=explanation,
            **kw,
        )

    @classmethod
    def fill_in_blank(
        cls,
        lesson_id: UUID,
        question: str,
        blanks: list[BlankAnswer] | list[dict[str, Any]],
        explanation: str | None = None,
        **kw: Any,
    ) -> PracticeQuestion:
        parsed = [b if isinstance(b, BlankAnswer) else BlankAnswer(**b) for b in blanks]
        return cls(
            lesson_id=lesson_id,
            question_type=PracticeQuestionType.FILL_IN_BLANK,
            question=question,
            blanks=parsed,
            explanation=explanation,
            **kw,
        )

    @classmethod
    def short_answer(
        cls,
        lesson_id: UUID,
        question: str,
        reference_answer: str,
        expected_word_range: tuple[int, int] = (30, 40),
        rubric: list[RubricCriterion] | None = None,
        **kw: Any,
    ) -> PracticeQuestion:
        return cls(
            lesson_id=lesson_id,
            question_type=PracticeQuestionType.SHORT_ANSWER,
            question=question,
            reference_answer=reference_answer,
            expected_word_range=expected_word_range,
            rubric=rubric or [],
            **kw,
        )

    @classmethod
    def essay(
        cls,
        lesson_id: UUID,
        question: str,
        reference_answer: str,
        expected_word_count: int = 150,
        rubric: list[RubricCriterion] | None = None,
        **kw: Any,
    ) -> PracticeQuestion:
        return cls(
            lesson_id=lesson_id,
            question_type=PracticeQuestionType.ESSAY,
            question=question,
            reference_answer=reference_answer,
            expected_word_count=expected_word_count,
            rubric=rubric or [],
            **kw,
        )


# ---------------------------------------------------------------------------
# Grading helpers (used by API/presentation)
# ---------------------------------------------------------------------------

_BLANK_PLACEHOLDER_RE = re.compile(r"___+|\{\{\s*blank\s*\}\}|\[BLANK\]", re.IGNORECASE)


def count_blanks_in_text(text: str) -> int:
    """Count blank placeholders in a question stem."""
    return len(_BLANK_PLACEHOLDER_RE.findall(text))


def grade_fill_in_blank(
    question: PracticeQuestion, student_answers: dict[int, str]
) -> dict[str, Any]:
    """Grade a fill-in-the-blank submission.

    Returns ``{"correct": int, "total": int, "details": [...]}``.
    Comparison is case-insensitive unless ``blank.case_sensitive`` is True,
    and strips surrounding whitespace.
    """
    total = len(question.blanks)
    correct = 0
    details: list[dict[str, Any]] = []
    for blank in question.blanks:
        given = (student_answers.get(blank.blank_id) or "").strip()
        candidates = [blank.answer] + list(blank.alternatives)
        if blank.case_sensitive:
            is_correct = given in candidates
        else:
            is_correct = given.lower() in [c.lower() for c in candidates]
        if is_correct:
            correct += 1
        details.append(
            {
                "blank_id": blank.blank_id,
                "given": given,
                "expected": blank.answer,
                "correct": is_correct,
            }
        )
    return {"correct": correct, "total": total, "details": details}


def word_count(text: str) -> int:
    return len(text.split()) if text.strip() else 0


def check_word_range(text: str, expected: tuple[int, int] | None) -> dict[str, Any]:
    """Check whether a free-text answer is within the expected word range."""
    if expected is None:
        return {"word_count": word_count(text), "in_range": True}
    wc = word_count(text)
    lo, hi = expected
    return {"word_count": wc, "expected_range": [lo, hi], "in_range": lo <= wc <= hi}


# ---------------------------------------------------------------------------
# JSON serialization helpers for DB (choices/blanks/reference stored as JSON)
# ---------------------------------------------------------------------------


def practice_question_to_row_dict(q: PracticeQuestion) -> dict[str, Any]:
    """Convert to flat dict for ORM row insertion."""
    return {
        "question_type": q.question_type.value,
        "question": q.question,
        "choices": json.dumps(q.choices) if q.choices else None,
        "correct_index": q.correct_index
        if q.question_type == PracticeQuestionType.MULTIPLE_CHOICE
        else None,
        "blanks": json.dumps([b.model_dump() for b in q.blanks]) if q.blanks else None,
        "reference_answer": q.reference_answer or None,
        "expected_word_range": json.dumps(list(q.expected_word_range))
        if q.expected_word_range
        else None,
        "expected_word_count": q.expected_word_count,
        "rubric": json.dumps([r.model_dump() for r in q.rubric]) if q.rubric else None,
        "explanation": q.explanation,
        "points": q.points,
        "difficulty": q.difficulty.value if q.difficulty else None,
        "metadata_json": json.dumps(q.metadata) if q.metadata else None,
    }


def row_dict_to_practice_question(
    lesson_id: UUID, row: dict[str, Any], qid: UUID | None = None
) -> PracticeQuestion:
    """Reconstruct PracticeQuestion from DB row dict."""
    qt = PracticeQuestionType(row.get("question_type") or "multiple_choice")
    choices = json.loads(row["choices"]) if row.get("choices") else []
    blanks_raw = json.loads(row["blanks"]) if row.get("blanks") else []
    blanks = [BlankAnswer(**b) for b in blanks_raw]
    ewr = None
    if row.get("expected_word_range"):
        ewr_list = json.loads(row["expected_word_range"])
        ewr = (int(ewr_list[0]), int(ewr_list[1]))
    rubric_raw = json.loads(row["rubric"]) if row.get("rubric") else []
    rubric = [RubricCriterion(**r) for r in rubric_raw]
    return PracticeQuestion(
        id=qid or uuid4(),
        lesson_id=lesson_id,
        question_type=qt,
        question=row.get("question") or "",
        choices=choices,
        correct_index=int(row["correct_index"]) if row.get("correct_index") is not None else 0,
        blanks=blanks,
        reference_answer=row.get("reference_answer") or "",
        expected_word_range=ewr,
        expected_word_count=row.get("expected_word_count"),
        rubric=rubric,
        explanation=row.get("explanation"),
        points=float(row.get("points") or 1.0),
        metadata=json.loads(row["metadata_json"]) if row.get("metadata_json") else {},
    )
