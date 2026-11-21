"""Unit tests for the in-memory study-plan builder (no DB, no writes)."""

from __future__ import annotations

from uuid import UUID, uuid4

from learning_platform.models.learning_unit import LearningUnit, UnitType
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


def test_stabilize_unit_ids_is_deterministic() -> None:
    doc_id = uuid4()

    def _units() -> list[LearningUnit]:
        parent = LearningUnit(unit_type=UnitType.MODULE, title="M")
        child = LearningUnit(
            unit_type=UnitType.LESSON, title="L", parent_id=parent.id
        )
        parent.children_ids = [child.id]
        return [parent, child]

    first = stabilize_unit_ids(_units(), doc_id)
    second = stabilize_unit_ids(_units(), doc_id)
    assert [u.id for u in first] == [u.id for u in second]
    assert first[1].parent_id == first[0].id
    assert first[0].children_ids == [first[1].id]
    assert stabilize_unit_ids(_units(), uuid4())[0].id != first[0].id


def test_build_plan_orders_lessons_and_groups_milestones() -> None:
    from learning_platform.models.concept import ConceptMap

    layouts = [
        _layout(["Unit 1: Kinematics", "- Position-Time Graphs", "Free fall."]),
        _layout(["Unit 2: Forces", "Newton's first law applies here."], page_no=2),
    ]
    plan = build_plan(
        layouts, doc_id=uuid4(), title="Physics", concepts=ConceptMap()
    )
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

    attach_ids = sorted(str(u.id) for u in attach_units)
    teachable_ids = sorted(str(u.id) for u in teachable)
    assert attach_ids == teachable_ids
    assert len(attach_ids) >= 1
