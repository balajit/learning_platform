"""Tests for 4-type practice questions: MCQ, fill-in-blank, short answer, essay."""

from __future__ import annotations

import json
from uuid import uuid4

import pytest
from pydantic import ValidationError

from learning_platform.models.practice import (
    BlankAnswer,
    PracticeQuestion,
    PracticeQuestionType,
    RubricCriterion,
    check_word_range,
    count_blanks_in_text,
    grade_fill_in_blank,
    practice_question_to_row_dict,
    row_dict_to_practice_question,
    word_count,
)

# ── Model validation ──────────────────────────────────────────────────────


class TestPracticeQuestionValidation:
    def test_mcq_requires_choices(self) -> None:
        with pytest.raises(ValidationError, match="multiple_choice requires"):
            PracticeQuestion(
                lesson_id=uuid4(), question="Q?", question_type="multiple_choice", choices=[]
            )

    def test_mcq_correct_index_out_of_range(self) -> None:
        with pytest.raises(ValidationError, match="correct_index"):
            PracticeQuestion(
                lesson_id=uuid4(),
                question="Q?",
                question_type="multiple_choice",
                choices=["a", "b"],
                correct_index=5,
            )

    def test_mcq_valid(self) -> None:
        q = PracticeQuestion.multiple_choice(
            uuid4(), "What is 2+2?", ["3", "4", "5", "6"], 1, explanation="4"
        )
        assert q.question_type == PracticeQuestionType.MULTIPLE_CHOICE
        assert q.correct_index == 1

    def test_fib_requires_blanks(self) -> None:
        with pytest.raises(ValidationError, match="fill_in_blank requires"):
            PracticeQuestion(
                lesson_id=uuid4(),
                question="The ___ is ___",
                question_type="fill_in_blank",
                blanks=[],
            )

    def test_fib_valid(self) -> None:
        q = PracticeQuestion.fill_in_blank(
            uuid4(), "The ___ is the powerhouse.", [{"blank_id": 0, "answer": "mitochondrion"}]
        )
        assert q.question_type == PracticeQuestionType.FILL_IN_BLANK
        assert len(q.blanks) == 1

    def test_fib_blank_ids_must_be_contiguous(self) -> None:
        with pytest.raises(ValidationError, match="blank_ids"):
            PracticeQuestion(
                lesson_id=uuid4(),
                question="The ___ is ___",
                question_type="fill_in_blank",
                blanks=[BlankAnswer(blank_id=0, answer="a"), BlankAnswer(blank_id=2, answer="b")],
            )

    def test_short_answer_requires_reference(self) -> None:
        with pytest.raises(ValidationError, match="short_answer requires"):
            PracticeQuestion(
                lesson_id=uuid4(),
                question="Explain X",
                question_type="short_answer",
                reference_answer="",
            )

    def test_short_answer_defaults_range(self) -> None:
        q = PracticeQuestion.short_answer(uuid4(), "Explain X", " ".join(["w"] * 35))
        assert q.expected_word_range == (30, 40)

    def test_essay_defaults_count(self) -> None:
        q = PracticeQuestion.essay(uuid4(), "Discuss X", " ".join(["w"] * 150))
        assert q.expected_word_count == 150

    def test_essay_requires_reference(self) -> None:
        with pytest.raises(ValidationError, match="essay requires"):
            PracticeQuestion(
                lesson_id=uuid4(),
                question="Discuss X",
                question_type="essay",
                reference_answer="  ",
            )


# ── Student dict (answer hiding) ──────────────────────────────────────────


class TestStudentDict:
    def test_mcq_hides_answer_by_default(self) -> None:
        q = PracticeQuestion.multiple_choice(uuid4(), "Q?", ["a", "b", "c", "d"], 2)
        d = q.to_student_dict(include_answer=False)
        assert "correct_index" not in d
        assert d["choices"] == ["a", "b", "c", "d"]

    def test_mcq_shows_answer_when_requested(self) -> None:
        q = PracticeQuestion.multiple_choice(
            uuid4(), "Q?", ["a", "b", "c", "d"], 2, explanation="because"
        )
        d = q.to_student_dict(include_answer=True)
        assert d["correct_index"] == 2
        assert d["explanation"] == "because"

    def test_fib_hides_answers(self) -> None:
        q = PracticeQuestion.fill_in_blank(
            uuid4(),
            "The ___ is ___",
            [{"blank_id": 0, "answer": "cat"}, {"blank_id": 1, "answer": "dog"}],
        )
        d = q.to_student_dict(include_answer=False)
        assert all("answer" not in b for b in d["blanks"])

    def test_fib_shows_answers_when_requested(self) -> None:
        q = PracticeQuestion.fill_in_blank(
            uuid4(), "The ___ is ___", [{"blank_id": 0, "answer": "cat"}]
        )
        d = q.to_student_dict(include_answer=True)
        assert d["blanks"][0]["answer"] == "cat"

    def test_short_answer_hides_reference(self) -> None:
        q = PracticeQuestion.short_answer(uuid4(), "Explain", " ".join(["w"] * 35))
        d = q.to_student_dict(include_answer=False)
        assert "reference_answer" not in d
        assert d["expected_word_range"] == (30, 40)

    def test_essay_hides_reference(self) -> None:
        q = PracticeQuestion.essay(uuid4(), "Discuss", " ".join(["w"] * 150))
        d = q.to_student_dict(include_answer=False)
        assert "reference_answer" not in d
        assert d["expected_word_count"] == 150


# ── Grading helpers ───────────────────────────────────────────────────────


class TestGradingHelpers:
    def test_grade_fib_all_correct(self) -> None:
        q = PracticeQuestion.fill_in_blank(
            uuid4(),
            "The ___ is ___",
            [{"blank_id": 0, "answer": "cat"}, {"blank_id": 1, "answer": "dog"}],
        )
        result = grade_fill_in_blank(q, {0: "cat", 1: "dog"})
        assert result["correct"] == 2

    def test_grade_fib_case_insensitive(self) -> None:
        q = PracticeQuestion.fill_in_blank(uuid4(), "___", [{"blank_id": 0, "answer": "Paris"}])
        assert grade_fill_in_blank(q, {0: "paris"})["correct"] == 1
        assert grade_fill_in_blank(q, {0: "PARIS"})["correct"] == 1

    def test_grade_fib_alternatives(self) -> None:
        q = PracticeQuestion.fill_in_blank(
            uuid4(),
            "___",
            [{"blank_id": 0, "answer": "mitochondrion", "alternatives": ["mitochondria"]}],
        )
        assert grade_fill_in_blank(q, {0: "mitochondria"})["correct"] == 1

    def test_grade_fib_wrong(self) -> None:
        q = PracticeQuestion.fill_in_blank(uuid4(), "___", [{"blank_id": 0, "answer": "cat"}])
        assert grade_fill_in_blank(q, {0: "dog"})["correct"] == 0

    def test_word_count(self) -> None:
        assert word_count("hello world") == 2
        assert word_count("") == 0
        assert word_count("  a  b  c  ") == 3

    def test_check_word_range_in_range(self) -> None:
        assert check_word_range(" ".join(["w"] * 35), (30, 40))["in_range"] is True

    def test_check_word_range_out_of_range(self) -> None:
        assert check_word_range(" ".join(["w"] * 10), (30, 40))["in_range"] is False

    def test_count_blanks(self) -> None:
        assert count_blanks_in_text("The ___ is ___") == 2
        assert count_blanks_in_text("No blanks here") == 0
        assert count_blanks_in_text("Fill [BLANK] and {{blank}}") == 2


# ── DB round-trip ─────────────────────────────────────────────────────────


class TestRowRoundTrip:
    def test_mcq_round_trip(self) -> None:
        lid = uuid4()
        q = PracticeQuestion.multiple_choice(lid, "Q?", ["a", "b", "c", "d"], 1, explanation="exp")
        d = practice_question_to_row_dict(q)
        q2 = row_dict_to_practice_question(lid, d, qid=q.id)
        assert q2.question == q.question
        assert q2.choices == q.choices
        assert q2.correct_index == q.correct_index

    def test_fib_round_trip(self) -> None:
        lid = uuid4()
        q = PracticeQuestion.fill_in_blank(
            lid,
            "The ___ is ___",
            [{"blank_id": 0, "answer": "cat"}, {"blank_id": 1, "answer": "dog"}],
        )
        d = practice_question_to_row_dict(q)
        assert json.loads(d["blanks"])[0]["answer"] == "cat"
        q2 = row_dict_to_practice_question(lid, d, qid=q.id)
        assert len(q2.blanks) == 2
        assert q2.blanks[0].answer == "cat"

    def test_short_answer_round_trip(self) -> None:
        lid = uuid4()
        ref = " ".join(["word"] * 35)
        q = PracticeQuestion.short_answer(
            lid, "Explain?", ref, rubric=[RubricCriterion(criterion="clarity", max_points=2)]
        )
        d = practice_question_to_row_dict(q)
        q2 = row_dict_to_practice_question(lid, d, qid=q.id)
        assert q2.reference_answer == ref
        assert q2.expected_word_range == (30, 40)
        assert q2.rubric[0].criterion == "clarity"

    def test_essay_round_trip(self) -> None:
        lid = uuid4()
        ref = " ".join(["word"] * 150)
        q = PracticeQuestion.essay(lid, "Discuss?", ref)
        d = practice_question_to_row_dict(q)
        q2 = row_dict_to_practice_question(lid, d, qid=q.id)
        assert q2.expected_word_count == 150


# ── PracticeAgent _validate_question ──────────────────────────────────────


class TestPracticeAgentValidation:
    def test_validate_mcq(self) -> None:
        from learning_platform.agents.curator.sub_agents.practice import _validate_question

        q = _validate_question(
            {
                "question_type": "multiple_choice",
                "question": "Q?",
                "choices": ["a", "b", "c", "d"],
                "correct_index": 1,
            },
            uuid4(),
        )
        assert q is not None
        assert q.question_type == PracticeQuestionType.MULTIPLE_CHOICE

    def test_validate_fib(self) -> None:
        from learning_platform.agents.curator.sub_agents.practice import _validate_question

        q = _validate_question(
            {
                "question_type": "fill_in_blank",
                "question": "The ___ is ___",
                "blanks": [{"blank_id": 0, "answer": "cat"}, {"blank_id": 1, "answer": "dog"}],
            },
            uuid4(),
        )
        assert q is not None
        assert q.question_type == PracticeQuestionType.FILL_IN_BLANK
        assert len(q.blanks) == 2

    def test_validate_short_answer(self) -> None:
        from learning_platform.agents.curator.sub_agents.practice import _validate_question

        q = _validate_question(
            {
                "question_type": "short_answer",
                "question": "Explain X",
                "reference_answer": " ".join(["w"] * 35),
            },
            uuid4(),
        )
        assert q is not None
        assert q.question_type == PracticeQuestionType.SHORT_ANSWER

    def test_validate_essay(self) -> None:
        from learning_platform.agents.curator.sub_agents.practice import _validate_question

        q = _validate_question(
            {
                "question_type": "essay",
                "question": "Discuss X",
                "reference_answer": " ".join(["w"] * 150),
            },
            uuid4(),
        )
        assert q is not None
        assert q.question_type == PracticeQuestionType.ESSAY

    def test_validate_returns_none_on_missing_question(self) -> None:
        from learning_platform.agents.curator.sub_agents.practice import _validate_question

        assert (
            _validate_question(
                {"question_type": "multiple_choice", "choices": ["a", "b"]}, uuid4()
            )
            is None
        )

    def test_validate_alias_mcq(self) -> None:
        from learning_platform.agents.curator.sub_agents.practice import _validate_question

        q = _validate_question(
            {
                "question_type": "mcq",
                "question": "Q?",
                "choices": ["a", "b", "c", "d"],
                "correct_index": 0,
            },
            uuid4(),
        )
        assert q is not None
        assert q.question_type == PracticeQuestionType.MULTIPLE_CHOICE


# ── Presentation views ────────────────────────────────────────────────────


class TestPresentationViews:
    def test_practice_question_view_fields(self) -> None:
        from learning_platform.presentation.models import PracticeQuestionView

        v = PracticeQuestionView(
            question_id=uuid4(),
            lesson_id=uuid4(),
            question_type="fill_in_blank",
            text="The ___ is ___",
            blanks=[],
        )
        assert v.question_type == "fill_in_blank"

    def test_pipeline_output_accepts_practice_questions(self) -> None:
        from learning_platform.models.concept import ConceptMap
        from learning_platform.models.document import CanonicalDocument
        from learning_platform.models.knowledge_graph import KnowledgeGraph
        from learning_platform.models.sequence import StudyPlan
        from learning_platform.presentation.mappers.learning_experience_output import (
            PipelineOutput,
        )

        lid = uuid4()
        q = PracticeQuestion.multiple_choice(lid, "Q?", ["a", "b", "c", "d"], 0)
        # minimal PipelineOutput construction — fields are required but can be empty
        po = PipelineOutput(
            document=CanonicalDocument(
                id=uuid4(), source="x", title="t", owner_sub=None, nodes=[]
            ),
            learning_units=[],
            annotations=[],
            concept_map=ConceptMap(id=uuid4(), document_id=uuid4(), concepts=[], relationships=[]),
            knowledge_graph=KnowledgeGraph(id=uuid4(), document_id=uuid4(), nodes=[], edges=[]),
            study_plan=StudyPlan(
                id=uuid4(),
                document_id=uuid4(),
                title="p",
                lessons=[],
                milestones=[],
                checkpoints=[],
            ),
            quizzes=[],
            practice_questions=[q],
        )
        assert len(po.practice_questions) == 1
