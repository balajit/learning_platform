"""LearningUnit identity helpers for document processing."""

from __future__ import annotations

from collections import Counter
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from learning_platform.models.learning_unit import LearningUnit, UnitType


def teachable_units(units: list[LearningUnit]) -> list[LearningUnit]:
    """Return planning copies with module units treated as lessons.

    The unit builder emits course/module granularity while the sequence
    planner only teaches lesson/topic units. Copies (persisted rows and
    caller data untouched) with ``module`` mapped to ``lesson``; the
    course containers stay as-is and are skipped by the planner. A
    content-bearing leaf Course is copied as a Lesson so headingless
    documents remain teachable without changing the persisted unit type.
    """
    teachable: list[LearningUnit] = []
    for unit in units:
        if unit.unit_type == UnitType.MODULE or (
            unit.unit_type == UnitType.COURSE
            and not unit.children_ids
            and (
                unit.content_references
                or unit.figures
                or unit.tables
                or unit.equations
                or unit.exercises
            )
        ):
            teachable.append(unit.model_copy(update={"unit_type": UnitType.LESSON}))
        else:
            teachable.append(unit)
    return teachable


def stabilize_unit_ids(units: list[LearningUnit], doc_id: UUID) -> list[LearningUnit]:
    """Stabilize IDs only when exact source-node anchors are unambiguous.

    Stable IDs are namespaced by canonical document identity and use only unit
    type plus the exact canonical ``source_node_ids`` set. Empty, internally
    duplicated, or colliding same-type anchor sets receive fresh UUIDs and
    remain unresolved for the lineage resolver. Parent/child/prerequisite
    references are remapped; refs to units outside this list are dropped.
    """
    stable_keys: list[tuple[str, tuple[UUID, ...]] | None] = []
    for unit in units:
        anchors = tuple(sorted(unit.source_node_ids, key=str))
        if not anchors or len(set(anchors)) != len(anchors):
            stable_keys.append(None)
        else:
            stable_keys.append((unit.unit_type.value, anchors))

    key_counts = Counter(key for key in stable_keys if key is not None)
    original_ids = [unit.id for unit in units]
    mapping: dict[UUID, UUID] = {}
    for unit, original_id, stable_key in zip(units, original_ids, stable_keys, strict=True):
        if stable_key is None or key_counts[stable_key] > 1:
            mapping[original_id] = uuid4()
            continue
        unit_type, anchors = stable_key
        anchor_text = ",".join(str(anchor) for anchor in anchors)
        mapping[original_id] = uuid5(
            NAMESPACE_URL,
            f"learning-unit:{doc_id}:{unit_type}:canonical-source-nodes:{anchor_text}",
        )

    for unit, original_id in zip(units, original_ids, strict=True):
        unit.id = mapping[original_id]
        unit.parent_id = mapping.get(unit.parent_id) if unit.parent_id else None
        unit.children_ids = [mapping[c] for c in unit.children_ids if c in mapping]
        unit.prerequisite_ids = [mapping[p] for p in unit.prerequisite_ids if p in mapping]
    return units
