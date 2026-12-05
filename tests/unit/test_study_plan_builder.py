"""Unit tests for the in-memory study-plan builder (no DB, no writes)."""

from __future__ import annotations

from collections import Counter
from uuid import UUID, uuid4

from learning_platform.models.learning_unit import LearningUnit, NodeRef, UnitType
from learning_platform.pipeline.document.models import (
    Block,
    BlockKind,
    Column,
    Line,
    PageLayout,
    Span,
)
from learning_platform.pipeline.document.plan import build_plan
from learning_platform.pipeline.document.units import (
    stabilize_unit_ids,
    teachable_units,
)


def _layout(texts: list[str], page_no: int = 1) -> PageLayout:
    blocks = [
        Block(
            kind=BlockKind.HEADING if i == 0 else BlockKind.PROSE,
            bbox=(72.0, 72.0 + i * 40.0, 300.0, 90.0 + i * 40.0),
            lines=[
                Line(
                    spans=[Span(text=text, bbox=(72.0, 72.0, 200.0, 86.0))],
                    bbox=(72.0, 72.0, 200.0, 86.0),
                )
            ],
        )
        for i, text in enumerate(texts)
    ]
    return PageLayout(
        page_no=page_no,
        width=612.0,
        height=792.0,
        columns=[Column(x0=0.0, x1=612.0, blocks=blocks)],
    )


def test_teachable_units_map_modules_to_lessons() -> None:
    course = LearningUnit(unit_type=UnitType.COURSE, title="Course")
    module = LearningUnit(unit_type=UnitType.MODULE, title="Module")
    lesson = LearningUnit(unit_type=UnitType.LESSON, title="Lesson")
    out = teachable_units([course, module, lesson])
    assert out[0] is course
    assert out[2] is lesson
    assert out[1] is not module
    assert out[1].unit_type == UnitType.LESSON
    assert out[1].title == "Module"
    assert module.unit_type == UnitType.MODULE


def test_teachable_units_map_content_bearing_leaf_course_to_lesson() -> None:
    course = LearningUnit(unit_type=UnitType.COURSE, title="Headingless Course")
    course.content_references = [NodeRef(node_id=uuid4(), summary="content")]
    course.description = "Persisted description"
    course_id = course.id
    content = list(course.content_references)

    out = teachable_units([course])

    assert len(out) == 1
    assert out[0] is not course
    assert out[0].id == course_id
    assert out[0].unit_type == UnitType.LESSON
    assert out[0].content_references == content
    assert out[0].description == "Persisted description"
    assert out[0].parent_id == course.parent_id
    assert out[0].children_ids == course.children_ids
    assert course.unit_type == UnitType.COURSE


def test_teachable_units_keeps_content_bearing_course_with_children_as_container() -> None:
    child_id = uuid4()
    course = LearningUnit(unit_type=UnitType.COURSE, title="Container Course")
    course.content_references = [NodeRef(node_id=uuid4(), summary="course content")]
    course.children_ids = [child_id]

    out = teachable_units([course])

    assert out[0] is course
    assert out[0].unit_type == UnitType.COURSE
    assert out[0].children_ids == [child_id]


def test_stabilize_unit_ids_uses_document_scoped_anchors_not_titles_or_order() -> None:
    parent_anchors = (uuid4(), uuid4())
    child_anchor = uuid4()
    doc_id = uuid4()

    def _units(*, reverse: bool, renamed: bool) -> list[LearningUnit]:
        parent = LearningUnit(
            unit_type=UnitType.MODULE,
            title="Renamed module" if renamed else "Module",
            source_node_ids=list(reversed(parent_anchors)) if renamed else list(parent_anchors),
        )
        child = LearningUnit(
            unit_type=UnitType.LESSON,
            title="Renamed lesson" if renamed else "Lesson",
            parent_id=parent.id,
            prerequisite_ids=[parent.id],
            source_node_ids=[child_anchor],
        )
        parent.children_ids = [child.id]
        return [child, parent] if reverse else [parent, child]

    first = stabilize_unit_ids(_units(reverse=False, renamed=False), doc_id)
    second = stabilize_unit_ids(_units(reverse=True, renamed=True), doc_id)
    first_by_anchors = {frozenset(unit.source_node_ids): unit for unit in first}
    second_by_anchors = {frozenset(unit.source_node_ids): unit for unit in second}

    assert {anchors: unit.id for anchors, unit in first_by_anchors.items()} == {
        anchors: unit.id for anchors, unit in second_by_anchors.items()
    }
    for by_anchors in (first_by_anchors, second_by_anchors):
        parent = by_anchors[frozenset(parent_anchors)]
        child = by_anchors[frozenset((child_anchor,))]
        assert child.parent_id == parent.id
        assert child.prerequisite_ids == [parent.id]
        assert parent.children_ids == [child.id]


def test_stabilize_unit_ids_namespaces_same_anchors_by_document() -> None:
    anchor = uuid4()
    first = LearningUnit(
        unit_type=UnitType.LESSON, title="Same", source_node_ids=[anchor]
    )
    second = LearningUnit(
        unit_type=UnitType.LESSON, title="Same", source_node_ids=[anchor]
    )

    stabilize_unit_ids([first], uuid4())
    stabilize_unit_ids([second], uuid4())

    assert first.id != second.id


def test_same_title_and_order_with_different_anchors_get_different_ids() -> None:
    doc_id = uuid4()
    first_anchor, second_anchor = uuid4(), uuid4()
    first = LearningUnit(
        unit_type=UnitType.LESSON, title="Same title", source_node_ids=[first_anchor]
    )
    second = LearningUnit(
        unit_type=UnitType.LESSON, title="Same title", source_node_ids=[second_anchor]
    )

    stabilize_unit_ids([first], doc_id)
    stabilize_unit_ids([second], doc_id)

    assert first.id != second.id


def test_empty_duplicate_and_ambiguous_anchors_receive_fresh_ids() -> None:
    shared_anchors = (uuid4(), uuid4())
    repeated_anchor = uuid4()

    def _unstable_units() -> list[LearningUnit]:
        return [
            LearningUnit(unit_type=UnitType.LESSON, title="Empty"),
            LearningUnit(
                unit_type=UnitType.LESSON,
                title="Ambiguous one",
                source_node_ids=list(shared_anchors),
            ),
            LearningUnit(
                unit_type=UnitType.LESSON,
                title="Ambiguous two",
                source_node_ids=list(reversed(shared_anchors)),
            ),
            LearningUnit(
                unit_type=UnitType.LESSON,
                title="Internally duplicated",
                source_node_ids=[repeated_anchor, repeated_anchor],
            ),
        ]

    first = stabilize_unit_ids(_unstable_units(), uuid4())
    second = stabilize_unit_ids(_unstable_units(), uuid4())

    first_ids = {unit.id for unit in first}
    second_ids = {unit.id for unit in second}
    assert len(first_ids) == len(first)
    assert len(second_ids) == len(second)
    assert first_ids.isdisjoint(second_ids)


def test_build_plan_orders_lessons_and_groups_milestones() -> None:
    from learning_platform.models.concept import ConceptMap

    layouts = [
        _layout(["Unit 1: Kinematics", "- Position-Time Graphs", "Free fall."]),
        _layout(["Unit 2: Forces", "Newton's first law applies here."], page_no=2),
    ]
    plan = build_plan(layouts, doc_id=uuid4(), title="Physics", concepts=ConceptMap())
    assert plan.title == "Physics"
    assert plan.total_lessons >= 1
    assert len(plan.milestones) >= 1
    assert len(plan.checkpoints) == len(plan.milestones)
    assert all(lesson.unit_id is not None for lesson in plan.lessons)
    assert [lesson.order for lesson in plan.lessons] == sorted(
        lesson.order for lesson in plan.lessons
    )


def test_build_plan_rejects_empty_layouts() -> None:
    import pytest

    with pytest.raises(ValueError, match="no page layouts"):
        build_plan([], doc_id=uuid4(), title="Empty")


def test_build_plan_runs_local_extraction() -> None:
    layouts = [_layout(["Unit 1: Motion", "Velocity measures displacement over time."])]
    plan = build_plan(layouts, doc_id=uuid4(), title="Motion")
    assert plan.total_lessons >= 1


def test_attach_and_plan_share_units() -> None:
    from learning_platform.pipeline.document.structure import build_pages_and_units
    from learning_platform.pipeline.document.structure import (
        layouts_to_nodes as _layouts_to_nodes,
    )

    layouts = [_layout(["Unit 1: Motion", "Speed is distance over time."])]
    built = build_pages_and_units(_layouts_to_nodes(layouts))
    assert built is not None
    _, units, _ = built
    assert len(units) >= 1
    assert isinstance(units[0].id, UUID)


def test_attach_and_plan_paths_agree_on_lesson_ids() -> None:
    """Book attach and in-memory plans must derive identical unit ids.

    Both paths stabilize the same full builder output (copies made after
    stabilizing preserve ids), so every unit id matches — this is what
    lets book lessons join back to master lessons (``plan_lesson_id``).
    """
    from learning_platform.pipeline.document.structure import build_pages_and_units
    from learning_platform.pipeline.document.structure import (
        layouts_to_nodes as _layouts_to_nodes,
    )

    layouts = [_layout(["Unit 1: Motion", "Speed is distance over time."])]
    doc_id = uuid4()

    attach_built = build_pages_and_units(_layouts_to_nodes(layouts))
    assert attach_built is not None
    _, attach_units, _ = attach_built
    stabilize_unit_ids(attach_units, doc_id)

    plan_built = build_pages_and_units(_layouts_to_nodes(layouts))
    assert plan_built is not None
    _, plan_units, _ = plan_built
    stabilize_unit_ids(plan_units, doc_id)
    teachable = teachable_units(plan_units)
    assert [unit.id for unit in teachable] == [unit.id for unit in plan_units]

    def stable_ids(units: list[LearningUnit]) -> dict[tuple[str, tuple[UUID, ...]], UUID]:
        keys = [
            (unit.unit_type.value, tuple(sorted(unit.source_node_ids, key=str)))
            for unit in units
            if unit.source_node_ids and len(set(unit.source_node_ids)) == len(unit.source_node_ids)
        ]
        counts = Counter(keys)
        stable: dict[tuple[str, tuple[UUID, ...]], UUID] = {}
        for unit in units:
            anchors = tuple(sorted(unit.source_node_ids, key=str))
            key = (unit.unit_type.value, anchors)
            if anchors and len(set(anchors)) == len(anchors) and counts[key] == 1:
                stable[key] = unit.id
        return stable

    assert stable_ids(attach_units) == stable_ids(plan_units)
    assert len(stable_ids(attach_units)) >= 1
