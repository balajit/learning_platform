"""Tests for normalized LearningUnit graph validation."""

from __future__ import annotations

from uuid import uuid4

import pytest

from learning_platform.infrastructure.persistence.repositories.learning_unit import (
    LearningUnitRepository,
)
from learning_platform.models.learning_unit import LearningUnit, UnitType


def _unit(unit_id, prerequisites=None, children=None, parent_id=None) -> LearningUnit:
    return LearningUnit(
        id=unit_id,
        unit_type=UnitType.LESSON,
        title="Unit",
        parent_id=parent_id,
        prerequisite_ids=prerequisites or [],
        children_ids=children or [],
    )


def test_prerequisite_cycle_is_rejected() -> None:
    first = uuid4()
    second = uuid4()

    with pytest.raises(ValueError, match="cycle"):
        LearningUnitRepository._validate_graph(
            [_unit(first, [second]), _unit(second, [first])]
        )


def test_self_parent_and_self_prerequisite_are_rejected() -> None:
    unit_id = uuid4()

    with pytest.raises(ValueError, match="parent itself"):
        LearningUnitRepository._validate_graph([_unit(unit_id, parent_id=unit_id)])

    with pytest.raises(ValueError, match="require itself"):
        LearningUnitRepository._validate_graph([_unit(unit_id, prerequisites=[unit_id])])
