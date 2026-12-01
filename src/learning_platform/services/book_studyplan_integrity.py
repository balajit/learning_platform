"""Validate the identity contract between a Book and its Study Plan.

The validator is deliberately pure: it reports mismatches and mapping
diagnostics without changing the Book, Study Plan, or LearningUnit inputs.
Normal eligibility is limited to LESSON/TOPIC units. Module-only planning is
reported as an explicit degraded mode and is never silently treated as the
normal one-to-one contract.
"""

from __future__ import annotations

import json
import logging
from collections import Counter
from enum import StrEnum
from typing import TYPE_CHECKING, Any
from uuid import UUID

from pydantic import BaseModel, Field

from learning_platform.models.learning_unit import UnitType

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from learning_platform.models.book import BookLesson, CanonicalBook
    from learning_platform.models.learning_unit import LearningUnit
    from learning_platform.models.sequence import Lesson, StudyPlan


_LOG = logging.getLogger(__name__)


class IntegritySeverity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class IntegrityCode(StrEnum):
    BOOK_LESSON_MISSING_UNIT = "BOOK_LESSON_MISSING_UNIT"
    PLAN_UNIT_NOT_IN_BOOK = "PLAN_UNIT_NOT_IN_BOOK"
    BOOK_UNIT_NOT_IN_PLAN = "BOOK_UNIT_NOT_IN_PLAN"
    ELIGIBLE_UNIT_NOT_IN_BOOK = "ELIGIBLE_UNIT_NOT_IN_BOOK"
    DUPLICATE_BOOK_UNIT_MAPPING = "DUPLICATE_BOOK_UNIT_MAPPING"
    DUPLICATE_PLAN_UNIT_MAPPING = "DUPLICATE_PLAN_UNIT_MAPPING"
    AMBIGUOUS_UNIT_MAPPING = "AMBIGUOUS_UNIT_MAPPING"
    ORDER_BASED_FALLBACK = "ORDER_BASED_FALLBACK"
    DEGRADED_MODULE_ONLY_MODE = "DEGRADED_MODULE_ONLY_MODE"


class IntegrityIssue(BaseModel):
    """One actionable Book/Study Plan consistency finding."""

    code: IntegrityCode
    severity: IntegritySeverity
    document_id: UUID | None = None
    unit_id: UUID | None = None
    book_lesson_id: UUID | None = None
    plan_lesson_id: UUID | None = None
    candidate_unit_ids: list[UUID] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)


class BookStudyPlanIntegrity(BaseModel):
    """Pure validation result for one Book/Study Plan pair."""

    document_id: UUID | None = None
    valid: bool
    degraded_module_only: bool = False
    eligible_unit_ids: list[UUID] = Field(default_factory=list)
    book_unit_ids: list[UUID] = Field(default_factory=list)
    plan_unit_ids: list[UUID] = Field(default_factory=list)
    issues: list[IntegrityIssue] = Field(default_factory=list)


def validate_book_study_plan(
    book: CanonicalBook,
    study_plan: StudyPlan,
    units: list[LearningUnit],
    *,
    document_id: UUID | None = None,
) -> BookStudyPlanIntegrity:
    """Validate Book lessons and Study Plan lessons by LearningUnit ID.

    ``LESSON`` and ``TOPIC`` units are eligible in the normal mode. If no such
    units exist, content-bearing modules without eligible descendants are
    admitted only as an explicit degraded module-only mode. Courses are never
    admitted by this validator.
    """
    resolved_document_id = document_id or book.document_id
    eligible, degraded = _eligible_units(units)
    eligible_ids = [unit.id for unit in eligible]
    eligible_id_set = set(eligible_ids)

    book_lessons = [lesson for chapter in book.chapters for lesson in chapter.lessons]
    plan_lessons = list(study_plan.lessons)
    book_unit_ids = [lesson.unit_id for lesson in book_lessons if lesson.unit_id is not None]
    plan_unit_ids = [lesson.unit_id for lesson in plan_lessons]
    issues: list[IntegrityIssue] = []

    if degraded:
        issues.append(
            IntegrityIssue(
                code=IntegrityCode.DEGRADED_MODULE_ONLY_MODE,
                severity=IntegritySeverity.INFO,
                document_id=resolved_document_id,
                details={"reason": "no eligible lesson/topic units; content-bearing modules used"},
            )
        )

    issues.extend(
        _duplicate_issues(
            book_unit_ids,
            IntegrityCode.DUPLICATE_BOOK_UNIT_MAPPING,
            resolved_document_id,
            book_lessons,
        )
    )
    issues.extend(_duplicate_plan_issues(plan_unit_ids, resolved_document_id, plan_lessons))

    for lesson in book_lessons:
        if lesson.unit_id is None:
            issues.append(
                IntegrityIssue(
                    code=IntegrityCode.BOOK_LESSON_MISSING_UNIT,
                    severity=(IntegritySeverity.WARNING if degraded else IntegritySeverity.ERROR),
                    document_id=resolved_document_id,
                    book_lesson_id=lesson.id,
                    details={"title": lesson.title},
                )
            )
            continue
        _append_mapping_metadata_issues(issues, lesson, resolved_document_id)

    book_id_set = set(book_unit_ids)
    plan_id_set = set(plan_unit_ids)

    for lesson in plan_lessons:
        if lesson.unit_id not in eligible_id_set or lesson.unit_id not in book_id_set:
            issues.append(
                IntegrityIssue(
                    code=IntegrityCode.PLAN_UNIT_NOT_IN_BOOK,
                    severity=IntegritySeverity.ERROR,
                    document_id=resolved_document_id,
                    unit_id=lesson.unit_id,
                    plan_lesson_id=lesson.id,
                    details={"title": lesson.title},
                )
            )

    for unit_id in eligible_ids:
        if unit_id not in book_id_set:
            issues.append(
                IntegrityIssue(
                    code=IntegrityCode.ELIGIBLE_UNIT_NOT_IN_BOOK,
                    severity=IntegritySeverity.ERROR,
                    document_id=resolved_document_id,
                    unit_id=unit_id,
                )
            )
        elif unit_id not in plan_id_set:
            issues.append(
                IntegrityIssue(
                    code=IntegrityCode.BOOK_UNIT_NOT_IN_PLAN,
                    severity=IntegritySeverity.ERROR,
                    document_id=resolved_document_id,
                    unit_id=unit_id,
                    details={"reason": "eligible Book lesson has no Study Plan lesson"},
                )
            )

    return BookStudyPlanIntegrity(
        document_id=resolved_document_id,
        valid=not any(issue.severity == IntegritySeverity.ERROR for issue in issues),
        degraded_module_only=degraded,
        eligible_unit_ids=eligible_ids,
        book_unit_ids=book_unit_ids,
        plan_unit_ids=plan_unit_ids,
        issues=issues,
    )


def _eligible_units(units: list[LearningUnit]) -> tuple[list[LearningUnit], bool]:
    normal = [unit for unit in units if unit.unit_type in (UnitType.LESSON, UnitType.TOPIC)]
    if normal:
        return normal, False

    modules = [
        unit
        for unit in units
        if unit.unit_type == UnitType.MODULE
        and _is_content_bearing(unit)
        and not unit.children_ids
    ]
    return modules, bool(modules)


def _is_content_bearing(unit: LearningUnit) -> bool:
    return bool(
        unit.source_node_ids
        or unit.content_references
        or unit.definitions
        or unit.examples
        or unit.figures
        or unit.tables
        or unit.equations
        or unit.exercises
    )


def _duplicate_issues(
    unit_ids: list[UUID],
    code: IntegrityCode,
    document_id: UUID,
    lessons: list[BookLesson],
) -> list[IntegrityIssue]:
    positions: dict[UUID, list[UUID]] = {}
    for lesson in lessons:
        if lesson.unit_id is not None:
            positions.setdefault(lesson.unit_id, []).append(lesson.id)
    return [
        IntegrityIssue(
            code=code,
            severity=IntegritySeverity.ERROR,
            document_id=document_id,
            unit_id=unit_id,
            candidate_unit_ids=[unit_id],
            details={"lesson_ids": [str(lesson_id) for lesson_id in lesson_ids]},
        )
        for unit_id, lesson_ids in positions.items()
        if len(lesson_ids) > 1
    ]


def _duplicate_plan_issues(
    unit_ids: list[UUID], document_id: UUID, lessons: list[Lesson]
) -> list[IntegrityIssue]:
    counts = Counter(unit_ids)
    lesson_by_unit: dict[UUID, list[UUID]] = {}
    for lesson in lessons:
        lesson_by_unit.setdefault(lesson.unit_id, []).append(lesson.id)
    return [
        IntegrityIssue(
            code=IntegrityCode.DUPLICATE_PLAN_UNIT_MAPPING,
            severity=IntegritySeverity.ERROR,
            document_id=document_id,
            unit_id=unit_id,
            candidate_unit_ids=[unit_id],
            details={"lesson_ids": [str(value) for value in lesson_by_unit[unit_id]]},
        )
        for unit_id, count in counts.items()
        if count > 1
    ]


def _append_mapping_metadata_issues(
    issues: list[IntegrityIssue], lesson: BookLesson, document_id: UUID
) -> None:
    metadata = lesson.metadata or {}
    method = str(metadata.get("mapping_method", "")).lower()
    if method in {"order", "order_fallback", "fallback"}:
        issues.append(
            IntegrityIssue(
                code=IntegrityCode.ORDER_BASED_FALLBACK,
                severity=IntegritySeverity.WARNING,
                document_id=document_id,
                unit_id=lesson.unit_id,
                book_lesson_id=lesson.id,
                details={"mapping_method": method},
            )
        )

    candidates = metadata.get("mapping_candidates")
    if isinstance(candidates, list) and len(candidates) > 1:
        candidate_ids = _uuid_list(candidates)
        issues.append(
            IntegrityIssue(
                code=IntegrityCode.AMBIGUOUS_UNIT_MAPPING,
                severity=IntegritySeverity.ERROR,
                document_id=document_id,
                unit_id=lesson.unit_id,
                book_lesson_id=lesson.id,
                candidate_unit_ids=candidate_ids,
                details={"mapping_method": method or "unspecified"},
            )
        )
    elif str(metadata.get("mapping_status", "")).lower() in {"ambiguous", "unresolved"}:
        issues.append(
            IntegrityIssue(
                code=IntegrityCode.AMBIGUOUS_UNIT_MAPPING,
                severity=IntegritySeverity.ERROR,
                document_id=document_id,
                unit_id=lesson.unit_id,
                book_lesson_id=lesson.id,
                details={"mapping_status": metadata.get("mapping_status")},
            )
        )


def _uuid_list(values: list[Any]) -> list[UUID]:
    result: list[UUID] = []
    for value in values:
        try:
            result.append(UUID(str(value)))
        except (ValueError, AttributeError, TypeError):
            continue
    return result


async def validate_and_record_book_study_plan(
    session: AsyncSession,
    book: CanonicalBook,
    units: list[LearningUnit],
    *,
    source_label: str,
    source_full: str | None = None,
    source_type: str | None = None,
    document_process_id: UUID | None = None,
) -> tuple[CanonicalBook, BookStudyPlanIntegrity | None]:
    """Validate a Book against its persisted plan and record readiness.

    Integrity errors are retained as durable diagnostics and do not discard the
    generated Book. The caller still owns the transaction and must commit it.
    Every invocation emits a structured application log and a pipeline event.
    """
    from learning_platform.infrastructure.persistence.repositories import (
        book_studyplan_integrity as integrity_repository,
    )
    from learning_platform.infrastructure.persistence.repositories.sequence import (
        StudyPlanRepository,
    )
    from learning_platform.services.pipeline_run import PipelineRunRecorder

    database_session = all(
        hasattr(session, attribute) for attribute in ("add", "execute", "flush")
    )
    plan = (
        await StudyPlanRepository(session).find_by_document(book.document_id)
        if database_session
        else None
    )
    result = validate_book_study_plan(book, plan, units) if plan is not None else None
    if database_session:
        await integrity_repository.BookStudyPlanIntegrityRepository(session).save_result(
            book.document_id, result
        )

    if result is None:
        payload: dict[str, Any] = {
            "status": "unavailable",
            "ready": False,
            "valid": False,
            "issues": [{"code": "STUDY_PLAN_UNAVAILABLE"}],
        }
    else:
        payload = {
            "status": "ready" if result.valid else "blocked",
            "ready": result.valid,
            **result.model_dump(mode="json"),
        }

    book = book.model_copy(update={"metadata": {**book.metadata, "study_plan_integrity": payload}})
    log_payload = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    log_method = _LOG.info if result is not None and result.valid else _LOG.warning
    log_method(
        "Book/Study Plan integrity status document_id=%s status=%s payload=%s",
        book.document_id,
        payload["status"],
        log_payload,
    )
    if database_session:
        await PipelineRunRecorder().record_book_event(
            session,
            source_label=source_label,
            source_full=source_full,
            source_type=source_type,
            document_process_id=document_process_id,
            success=bool(payload["ready"]),
            output=log_payload,
            stage="book_integrity",
        )
    return book, result
