"""Tests for selecting the eligible LearningUnit inventory used by readiness."""

from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest

from learning_platform.models.learning_unit import LearningUnit, NodeRef, UnitType
from learning_platform.services.book_studyplan_integrity import (
    _eligible_units,
    require_complete_pipeline_run,
)


def test_lesson_and_topic_inventory_takes_precedence_over_modules() -> None:
    lesson = LearningUnit(unit_type=UnitType.LESSON, title="Lesson")
    topic = LearningUnit(unit_type=UnitType.TOPIC, title="Topic")
    module = LearningUnit(
        unit_type=UnitType.MODULE,
        title="Parent module",
        content_references=[NodeRef(node_id=uuid4())],
    )
    course = LearningUnit(unit_type=UnitType.COURSE, title="Course")

    eligible, degraded = _eligible_units([course, module, topic, lesson])

    assert [unit.id for unit in eligible] == [topic.id, lesson.id]
    assert degraded is False


def test_content_bearing_leaf_module_is_explicit_degraded_fallback() -> None:
    module = LearningUnit(
        unit_type=UnitType.MODULE,
        title="Leaf module",
        source_node_ids=[uuid4()],
    )
    course = LearningUnit(unit_type=UnitType.COURSE, title="Course")

    eligible, degraded = _eligible_units([course, module])

    assert [unit.id for unit in eligible] == [module.id]
    assert degraded is True


def test_empty_or_non_content_inventory_is_not_learning_eligible() -> None:
    module = LearningUnit(unit_type=UnitType.MODULE, title="Empty module")
    course = LearningUnit(unit_type=UnitType.COURSE, title="Course")

    eligible, degraded = _eligible_units([course, module])

    assert eligible == []
    assert degraded is False


def test_pipeline_completion_requires_an_explicit_nonempty_artifact_profile() -> None:
    complete_outcome = {
        "status": "complete",
        "units_completed": True,
        "artifact_outputs_persisted": ["source_snapshot", "learning_units"],
    }

    with pytest.raises(ValueError, match="operationally incomplete"):
        require_complete_pipeline_run(
            SimpleNamespace(
                detail_json={
                    "pipeline_complete": True,
                    "pipeline_stage_outcome": complete_outcome,
                }
            )
        )

    with pytest.raises(ValueError, match="operationally incomplete"):
        require_complete_pipeline_run(
            SimpleNamespace(
                detail_json={
                    "pipeline_complete": True,
                    "pipeline_stage_outcome": {
                        **complete_outcome,
                        "required_artifacts": [],
                    },
                }
            )
        )
