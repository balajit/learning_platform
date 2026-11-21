"""Stable unit identity for the single document pipeline.

Unit ids derive deterministically from the document id
(``uuid5(doc_id, "index:type:title")``), so every builder that processes
the same layouts — book attach, in-memory study plans, reprocessing —
produces identical ids. That is what lets the book (``BookLesson.unit_id``)
join back to master lessons (``plan_lesson_id``) and to plan checkpoints.
"""

from __future__ import annotations

from uuid import UUID, uuid5

from learning_platform.models.learning_unit import LearningUnit, UnitType


def teachable_units(units: list[LearningUnit]) -> list[LearningUnit]:
    """Return planning copies with module units treated as lessons.

    The unit builder emits course/module granularity while the sequence
    planner only teaches lesson/topic units. Copies (persisted rows and
    caller data untouched) with ``module`` mapped to ``lesson``; the
    course container stays as-is and is skipped by the planner.
    """
    teachable: list[LearningUnit] = []
    for unit in units:
        if unit.unit_type == UnitType.MODULE:
            teachable.append(unit.model_copy(update={"unit_type": UnitType.LESSON}))
        else:
            teachable.append(unit)
    return teachable


def stabilize_unit_ids(units: list[LearningUnit], doc_id: UUID) -> list[LearningUnit]:
    """Rewrite unit ids deterministically from the document id.

    Rebuilds (cache expiry, reprocessing, parallel builders) yield
    identical ids, so ``plan_lesson_id`` mappings stay stable. Call this
    on the full builder output BEFORE ``teachable_units``: copies preserve
    ids, so modules taught as lessons keep the same id in the book, the
    plan, and future runs. Parent/child/prerequisite references are
    remapped through the same mapping; refs to units outside the list
    are dropped.
    """
    mapping: dict[UUID, UUID] = {}
    for index, unit in enumerate(units):
        mapping[unit.id] = uuid5(doc_id, f"{index}:{unit.unit_type.value}:{unit.title}")
    for unit in units:
        unit.id = mapping[unit.id]
        unit.parent_id = mapping.get(unit.parent_id) if unit.parent_id else None
        unit.children_ids = [mapping[c] for c in unit.children_ids if c in mapping]
        unit.prerequisite_ids = [mapping[p] for p in unit.prerequisite_ids if p in mapping]
    return units
