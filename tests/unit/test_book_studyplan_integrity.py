"""Tests for the pure Book/Study Plan LearningUnit integrity validator."""

from __future__ import annotations

from uuid import uuid4

from learning_platform.models.book import BookChapter, BookLesson, CanonicalBook
from learning_platform.models.learning_unit import LearningUnit, NodeRef, UnitType
from learning_platform.models.sequence import Lesson, StudyPlan
from learning_platform.services.book_studyplan_integrity import (
    IntegrityCode,
    IntegritySeverity,
    validate_book_study_plan,
)


def _book(document_id, *lessons: BookLesson) -> CanonicalBook:
    return CanonicalBook(
        document_id=document_id,
        chapters=[BookChapter(title="Chapter", lessons=list(lessons))],
    )


def test_exact_lesson_topic_mapping_is_valid_and_does_not_mutate_inputs() -> None:
    document_id = uuid4()
    lesson_id = uuid4()
    topic_id = uuid4()
    units = [
        LearningUnit(
            id=lesson_id,
            unit_type=UnitType.LESSON,
            title="Lesson",
            source_node_ids=[uuid4()],
        ),
        LearningUnit(
            id=topic_id,
            unit_type=UnitType.TOPIC,
            title="Topic",
            source_node_ids=[uuid4()],
        ),
        LearningUnit(unit_type=UnitType.MODULE, title="Structure"),
    ]
    book_lessons = [
        BookLesson(unit_id=lesson_id, title="Different Book title"),
        BookLesson(unit_id=topic_id, title="Topic section"),
    ]
    plan = StudyPlan(
        lessons=[
            Lesson(unit_id=lesson_id, title="Lesson activity"),
            Lesson(unit_id=topic_id, title="Topic activity"),
        ]
    )

    result = validate_book_study_plan(_book(document_id, *book_lessons), plan, units)

    assert result.valid is True
    assert result.degraded_module_only is False
    assert result.issues == []
    assert [lesson.unit_id for lesson in book_lessons] == [lesson_id, topic_id]
    assert [lesson.unit_id for lesson in plan.lessons] == [lesson_id, topic_id]


def test_reports_plan_missing_book_and_book_missing_plan() -> None:
    document_id = uuid4()
    present_id = uuid4()
    absent_from_book_id = uuid4()
    absent_from_plan_id = uuid4()
    units = [
        LearningUnit(id=present_id, unit_type=UnitType.LESSON, title="Present"),
        LearningUnit(
            id=absent_from_book_id,
            unit_type=UnitType.TOPIC,
            title="Plan only",
        ),
        LearningUnit(
            id=absent_from_plan_id,
            unit_type=UnitType.LESSON,
            title="Book only",
        ),
    ]
    book = _book(
        document_id,
        BookLesson(unit_id=present_id, title="Present"),
        BookLesson(unit_id=absent_from_plan_id, title="Book only"),
    )
    plan = StudyPlan(
        lessons=[
            Lesson(unit_id=present_id),
            Lesson(unit_id=absent_from_book_id),
        ]
    )

    result = validate_book_study_plan(book, plan, units)
    codes = {issue.code for issue in result.issues}

    assert result.valid is False
    assert IntegrityCode.PLAN_UNIT_NOT_IN_BOOK in codes
    assert IntegrityCode.BOOK_UNIT_NOT_IN_PLAN in codes


def test_reports_duplicates_nulls_fallback_and_ambiguity() -> None:
    document_id = uuid4()
    unit_id = uuid4()
    candidate_a = uuid4()
    candidate_b = uuid4()
    unit = LearningUnit(id=unit_id, unit_type=UnitType.LESSON, title="Lesson")
    duplicate_a = BookLesson(
        unit_id=unit_id,
        title="A",
        metadata={"mapping_method": "order_fallback"},
    )
    duplicate_b = BookLesson(
        unit_id=unit_id,
        title="B",
        metadata={
            "mapping_status": "ambiguous",
            "mapping_candidates": [str(candidate_a), str(candidate_b)],
        },
    )
    result = validate_book_study_plan(
        _book(document_id, duplicate_a, duplicate_b, BookLesson(title="Unmatched")),
        StudyPlan(lessons=[Lesson(unit_id=unit_id)]),
        [unit],
    )
    by_code = {issue.code: issue for issue in result.issues}

    assert result.valid is False
    assert by_code[IntegrityCode.DUPLICATE_BOOK_UNIT_MAPPING].severity == IntegritySeverity.ERROR
    assert by_code[IntegrityCode.ORDER_BASED_FALLBACK].severity == IntegritySeverity.WARNING
    assert by_code[IntegrityCode.AMBIGUOUS_UNIT_MAPPING].candidate_unit_ids == [
        candidate_a,
        candidate_b,
    ]
    assert by_code[IntegrityCode.BOOK_LESSON_MISSING_UNIT].severity == IntegritySeverity.ERROR


def test_module_only_content_bearing_mode_is_explicit_and_excludes_course() -> None:
    document_id = uuid4()
    module_id = uuid4()
    module = LearningUnit(
        id=module_id,
        unit_type=UnitType.MODULE,
        title="Module",
        content_references=[NodeRef(node_id=uuid4())],
    )
    course = LearningUnit(unit_type=UnitType.COURSE, title="Course")
    result = validate_book_study_plan(
        _book(document_id, BookLesson(unit_id=module_id, title="Module")),
        StudyPlan(lessons=[Lesson(unit_id=module_id)]),
        [course, module],
    )

    assert result.valid is True
    assert result.degraded_module_only is True
    assert result.eligible_unit_ids == [module_id]
    assert [issue.code for issue in result.issues] == [
        IntegrityCode.DEGRADED_MODULE_ONLY_MODE,
    ]
