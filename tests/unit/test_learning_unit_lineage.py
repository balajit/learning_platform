"""Focused tests for append-only LearningUnit identity and lineage contracts."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from learning_platform.models.learning_unit import LearningUnit, UnitType
from learning_platform.models.processing_run import ProcessingRun, ProcessingRunStatus
from learning_platform.services.learning_unit_lineage import (
    LearningUnitLineageDecision,
    LearningUnitLineageEvidence,
    LearningUnitLineageRelation,
    LearningUnitVersion,
    SourceNodeEvidence,
    resolve_learning_unit_lineage,
)


def _version(
    identity_id: UUID,
    run_id: UUID,
    *,
    anchors: tuple[UUID, ...] = (),
    title: str = "Unit",
    description: str = "",
    parent_id: UUID | None = None,
    children_ids: tuple[UUID, ...] = (),
    prerequisite_ids: tuple[UUID, ...] = (),
    unit_type: UnitType = UnitType.LESSON,
) -> LearningUnitVersion:
    return LearningUnitVersion(
        processing_run_id=run_id,
        unit=LearningUnit(
            id=identity_id,
            unit_type=unit_type,
            title=title,
            description=description,
            parent_id=parent_id,
            children_ids=list(children_ids),
            prerequisite_ids=list(prerequisite_ids),
            source_node_ids=list(anchors),
        ),
    )


def _source_evidence(*versions: LearningUnitVersion) -> dict[UUID, SourceNodeEvidence]:
    return {
        version.version_id: SourceNodeEvidence(
            version_id=version.version_id,
            canonical_node_ids=tuple(version.unit.source_node_ids),
        )
        for version in versions
    }


def _decision_evidence(*node_ids: UUID) -> LearningUnitLineageEvidence:
    return LearningUnitLineageEvidence(
        source_node_ids=tuple(node_ids),
        description="Explicit source-node transition evidence",
        provenance="unit-test-operator-decision",
    )


def test_learning_unit_id_remains_logical_with_optional_legacy_version_fields() -> None:
    logical_id = uuid4()
    unit = LearningUnit(id=logical_id, unit_type=UnitType.LESSON, title="Legacy call site")

    assert unit.id == logical_id
    assert unit.version_id is None
    assert unit.processing_run_id is None


def test_exact_stable_anchors_preserve_logical_id_and_emit_unchanged() -> None:
    prior_run, current_run = uuid4(), uuid4()
    identity_id, proposed_id, anchor = uuid4(), uuid4(), uuid4()
    previous = _version(identity_id, prior_run, anchors=(anchor,), title="Old label")
    current = _version(proposed_id, current_run, anchors=(anchor,), title="New label")

    result = resolve_learning_unit_lineage(
        [previous], [current], source_evidence=_source_evidence(previous, current)
    )

    assert result.identity_for_version(current.version_id) == identity_id
    resolved = result.current_versions[0]
    assert resolved.unit.id == identity_id
    assert resolved.unit.version_id == current.version_id
    assert resolved.unit.processing_run_id == current_run
    assert len(result.lineage) == 1
    row = result.lineage[0]
    assert row.relation == LearningUnitLineageRelation.UNCHANGED
    assert row.predecessor_identity_id == row.successor_identity_id == identity_id


def test_parent_membership_change_does_not_infer_unchanged() -> None:
    prior_run, current_run = uuid4(), uuid4()
    identity_id, proposed_id, anchor = uuid4(), uuid4(), uuid4()
    previous = _version(
        identity_id, prior_run, anchors=(anchor,), parent_id=uuid4(), title="Same title"
    )
    current = _version(
        proposed_id, current_run, anchors=(anchor,), parent_id=uuid4(), title="Same title"
    )

    result = resolve_learning_unit_lineage(
        [previous], [current], source_evidence=_source_evidence(previous, current)
    )

    assert result.identity_for_version(current.version_id) == proposed_id
    assert {row.relation for row in result.lineage} == {LearningUnitLineageRelation.UNRESOLVED}
    assert {row.predecessor_version_id for row in result.lineage} == {previous.version_id, None}
    assert {row.successor_version_id for row in result.lineage} == {None, current.version_id}


def test_changed_fingerprint_with_same_anchors_gets_fresh_identity_when_unresolved() -> None:
    prior_run, current_run = uuid4(), uuid4()
    identity_id, anchor = uuid4(), uuid4()
    previous = _version(identity_id, prior_run, anchors=(anchor,), description="Prior content")
    current = _version(identity_id, current_run, anchors=(anchor,), description="Revised content")

    result = resolve_learning_unit_lineage(
        [previous], [current], source_evidence=_source_evidence(previous, current)
    )

    resolved_identity = result.identity_for_version(current.version_id)
    assert resolved_identity != identity_id
    assert result.current_versions[0].unit.id == resolved_identity
    assert {row.relation for row in result.lineage} == {LearningUnitLineageRelation.UNRESOLVED}
    successor_row = next(row for row in result.lineage if row.successor_version_id is not None)
    assert successor_row.successor_identity_id == resolved_identity


def test_root_continuity_remaps_child_hierarchy_to_resolved_identity() -> None:
    prior_run, current_run = uuid4(), uuid4()
    prior_root_id, proposed_root_id, child_id = uuid4(), uuid4(), uuid4()
    root_anchor, child_anchor = uuid4(), uuid4()
    previous_root = _version(
        prior_root_id,
        prior_run,
        anchors=(root_anchor,),
        children_ids=(child_id,),
        unit_type=UnitType.MODULE,
    )
    previous_child = _version(
        child_id,
        prior_run,
        anchors=(child_anchor,),
        parent_id=prior_root_id,
        prerequisite_ids=(prior_root_id,),
    )
    current_root = _version(
        proposed_root_id,
        current_run,
        anchors=(root_anchor,),
        children_ids=(child_id,),
        unit_type=UnitType.MODULE,
    )
    current_child = _version(
        child_id,
        current_run,
        anchors=(child_anchor,),
        description="Changed child version",
        parent_id=proposed_root_id,
        prerequisite_ids=(proposed_root_id,),
    )

    result = resolve_learning_unit_lineage(
        [previous_child, previous_root],
        [current_child, current_root],
        source_evidence=_source_evidence(
            previous_root, previous_child, current_root, current_child
        ),
    )

    resolved_by_version = {version.version_id: version for version in result.current_versions}
    resolved_child_id = result.identity_for_version(current_child.version_id)
    resolved_root = resolved_by_version[current_root.version_id].unit
    resolved_child = resolved_by_version[current_child.version_id].unit
    assert result.identity_for_version(current_root.version_id) == prior_root_id
    assert resolved_child_id != child_id
    assert resolved_root.children_ids == [resolved_child_id]
    assert resolved_child.parent_id == prior_root_id
    assert resolved_child.prerequisite_ids == [prior_root_id]
    assert any(
        row.relation == LearningUnitLineageRelation.UNCHANGED
        and row.predecessor_identity_id == prior_root_id
        for row in result.lineage
    )
    assert any(
        row.relation == LearningUnitLineageRelation.UNRESOLVED
        and row.successor_identity_id == resolved_child_id
        for row in result.lineage
    )


def test_explicit_unchanged_parent_resolves_before_child_decision() -> None:
    prior_run, current_run = uuid4(), uuid4()
    prior_root_id, proposed_root_id, child_id = uuid4(), uuid4(), uuid4()
    root_anchor, child_anchor = uuid4(), uuid4()
    previous_root = _version(
        prior_root_id,
        prior_run,
        anchors=(root_anchor,),
        children_ids=(child_id,),
        unit_type=UnitType.MODULE,
    )
    previous_child = _version(
        child_id, prior_run, anchors=(child_anchor,), parent_id=prior_root_id
    )
    current_root = _version(
        proposed_root_id,
        current_run,
        anchors=(root_anchor,),
        children_ids=(child_id,),
        unit_type=UnitType.MODULE,
    )
    current_child = _version(
        child_id, current_run, anchors=(child_anchor,), parent_id=proposed_root_id
    )
    child_decision = LearningUnitLineageDecision(
        relation=LearningUnitLineageRelation.UNCHANGED,
        predecessor_version_ids=(previous_child.version_id,),
        successor_version_ids=(current_child.version_id,),
        evidence=_decision_evidence(child_anchor),
    )
    root_decision = LearningUnitLineageDecision(
        relation=LearningUnitLineageRelation.UNCHANGED,
        predecessor_version_ids=(previous_root.version_id,),
        successor_version_ids=(current_root.version_id,),
        evidence=_decision_evidence(root_anchor),
    )

    result = resolve_learning_unit_lineage(
        [previous_child, previous_root],
        [current_child, current_root],
        decisions=[child_decision, root_decision],
        source_evidence=_source_evidence(
            previous_root, previous_child, current_root, current_child
        ),
    )

    resolved_by_version = {version.version_id: version for version in result.current_versions}
    assert result.identity_for_version(current_root.version_id) == prior_root_id
    assert result.identity_for_version(current_child.version_id) == child_id
    assert resolved_by_version[current_child.version_id].unit.parent_id == prior_root_id
    assert resolved_by_version[current_root.version_id].unit.children_ids == [child_id]
    assert all(row.relation == LearningUnitLineageRelation.UNCHANGED for row in result.lineage)


def test_unresolved_parent_prevents_child_identity_continuity() -> None:
    prior_run, current_run = uuid4(), uuid4()
    root_id, child_id = uuid4(), uuid4()
    root_anchor, child_anchor = uuid4(), uuid4()
    previous_root = _version(
        root_id,
        prior_run,
        anchors=(root_anchor,),
        children_ids=(child_id,),
        description="Prior parent content",
        unit_type=UnitType.MODULE,
    )
    previous_child = _version(
        child_id,
        prior_run,
        anchors=(child_anchor,),
        parent_id=root_id,
    )
    current_root = _version(
        root_id,
        current_run,
        anchors=(root_anchor,),
        children_ids=(child_id,),
        description="Changed parent content",
        unit_type=UnitType.MODULE,
    )
    current_child = _version(
        child_id,
        current_run,
        anchors=(child_anchor,),
        parent_id=root_id,
    )

    result = resolve_learning_unit_lineage(
        [previous_child, previous_root],
        [current_child, current_root],
        source_evidence=_source_evidence(
            previous_root, previous_child, current_root, current_child
        ),
    )

    assert result.identity_for_version(current_root.version_id) != root_id
    assert result.identity_for_version(current_child.version_id) != child_id
    assert all(row.relation == LearningUnitLineageRelation.UNRESOLVED for row in result.lineage)


def test_explicit_replacement_uses_new_identity_and_evidence() -> None:
    prior_run, current_run = uuid4(), uuid4()
    old_id, anchor = uuid4(), uuid4()
    previous = _version(old_id, prior_run, anchors=(anchor,))
    current = _version(old_id, current_run, anchors=(anchor,))
    decision = LearningUnitLineageDecision(
        relation=LearningUnitLineageRelation.REPLACED,
        predecessor_version_ids=(previous.version_id,),
        successor_version_ids=(current.version_id,),
        evidence=_decision_evidence(anchor),
    )

    result = resolve_learning_unit_lineage(
        [previous],
        [current],
        decisions=[decision],
        source_evidence=_source_evidence(previous, current),
    )

    new_identity_id = result.identity_for_version(current.version_id)
    assert new_identity_id != old_id
    assert result.lineage[0].relation == LearningUnitLineageRelation.REPLACED
    assert result.lineage[0].predecessor_identity_id == old_id
    assert result.lineage[0].successor_identity_id == new_identity_id


def test_explicit_split_expands_to_directed_lineage_rows() -> None:
    prior_run, current_run = uuid4(), uuid4()
    old_id, first_id, second_id = uuid4(), uuid4(), uuid4()
    first_anchor, second_anchor = uuid4(), uuid4()
    previous = _version(old_id, prior_run, anchors=(first_anchor, second_anchor))
    first = _version(first_id, current_run, anchors=(first_anchor,))
    second = _version(second_id, current_run, anchors=(second_anchor,))
    decision = LearningUnitLineageDecision(
        relation=LearningUnitLineageRelation.SPLIT,
        predecessor_version_ids=(previous.version_id,),
        successor_version_ids=(first.version_id, second.version_id),
        evidence=_decision_evidence(first_anchor, second_anchor),
    )

    result = resolve_learning_unit_lineage(
        [previous],
        [first, second],
        decisions=[decision],
        source_evidence=_source_evidence(previous, first, second),
    )

    split_rows = [row for row in result.lineage if row.relation == LearningUnitLineageRelation.SPLIT]
    assert len(split_rows) == 2
    assert {row.predecessor_identity_id for row in split_rows} == {old_id}
    assert {row.successor_identity_id for row in split_rows} == {first_id, second_id}
    assert len({row.decision_id for row in split_rows}) == 1


def test_explicit_merge_expands_to_directed_lineage_rows() -> None:
    prior_run, current_run = uuid4(), uuid4()
    first_id, second_id, merged_id = uuid4(), uuid4(), uuid4()
    first_anchor, second_anchor = uuid4(), uuid4()
    first = _version(first_id, prior_run, anchors=(first_anchor,))
    second = _version(second_id, prior_run, anchors=(second_anchor,))
    merged = _version(merged_id, current_run, anchors=(first_anchor, second_anchor))
    decision = LearningUnitLineageDecision(
        relation=LearningUnitLineageRelation.MERGED,
        predecessor_version_ids=(first.version_id, second.version_id),
        successor_version_ids=(merged.version_id,),
        evidence=_decision_evidence(first_anchor, second_anchor),
    )

    result = resolve_learning_unit_lineage(
        [first, second],
        [merged],
        decisions=[decision],
        source_evidence=_source_evidence(first, second, merged),
    )

    merge_rows = [row for row in result.lineage if row.relation == LearningUnitLineageRelation.MERGED]
    assert len(merge_rows) == 2
    assert {row.predecessor_identity_id for row in merge_rows} == {first_id, second_id}
    assert {row.successor_identity_id for row in merge_rows} == {merged_id}
    assert len({row.decision_id for row in merge_rows}) == 1


def test_explicit_removal_has_no_successor() -> None:
    prior_run = uuid4()
    old_id, anchor = uuid4(), uuid4()
    previous = _version(old_id, prior_run, anchors=(anchor,))
    decision = LearningUnitLineageDecision(
        relation=LearningUnitLineageRelation.REMOVED,
        predecessor_version_ids=(previous.version_id,),
        evidence=_decision_evidence(anchor),
    )

    result = resolve_learning_unit_lineage(
        [previous],
        [],
        decisions=[decision],
        source_evidence=_source_evidence(previous),
    )

    assert len(result.lineage) == 1
    assert result.lineage[0].relation == LearningUnitLineageRelation.REMOVED
    assert result.lineage[0].predecessor_identity_id == old_id
    assert result.lineage[0].successor_version_id is None


def test_titles_and_sequence_positions_never_create_continuity() -> None:
    prior_run, current_run = uuid4(), uuid4()
    old_one, old_two = uuid4(), uuid4()
    new_one, new_two = uuid4(), uuid4()
    previous = [
        _version(old_one, prior_run, title="Repeated title"),
        _version(old_two, prior_run, title="Repeated title"),
    ]
    current = [
        _version(new_two, current_run, title="Repeated title"),
        _version(new_one, current_run, title="Repeated title"),
    ]

    result = resolve_learning_unit_lineage(
        previous, current, source_evidence=_source_evidence(*previous, *current)
    )

    assert all(row.relation == LearningUnitLineageRelation.UNRESOLVED for row in result.lineage)
    assert result.identity_for_version(current[0].version_id) == new_two
    assert result.identity_for_version(current[1].version_id) == new_one


def test_first_run_units_emit_created_rows_with_exact_evidence_and_candidates() -> None:
    run_id = uuid4()
    first_id, second_id = uuid4(), uuid4()
    first_anchors = (uuid4(), uuid4())
    second_anchor = uuid4()
    current = [
        _version(first_id, run_id, anchors=first_anchors, title="Repeated title"),
        _version(second_id, run_id, anchors=(second_anchor,), title="Repeated title"),
    ]
    evidence = _source_evidence(*current)

    first_result = resolve_learning_unit_lineage([], current, source_evidence=evidence)
    second_result = resolve_learning_unit_lineage([], current, source_evidence=evidence)

    assert {
        version.version_id: version.identity_id for version in first_result.current_versions
    } == {current[0].version_id: first_id, current[1].version_id: second_id}
    assert all(row.relation == LearningUnitLineageRelation.CREATED for row in first_result.lineage)
    first_rows = {row.successor_version_id: row for row in first_result.lineage}
    second_rows = {row.successor_version_id: row for row in second_result.lineage}
    for version in current:
        row = first_rows[version.version_id]
        assert row.predecessor_version_id is None
        assert row.successor_identity_id == version.identity_id
        assert row.evidence.source_node_ids == tuple(
            sorted(evidence[version.version_id].canonical_node_ids, key=str)
        )
        assert row.evidence.provenance == "first-run-created-from-canonical-source-evidence"
        assert second_rows[version.version_id].decision_id == row.decision_id


def test_first_run_created_lineage_ignores_title_and_input_order() -> None:
    run_id = uuid4()
    first_id, second_id = uuid4(), uuid4()
    first = _version(first_id, run_id, anchors=(uuid4(),), title="Same title")
    second = _version(second_id, run_id, anchors=(uuid4(),), title="Same title")
    evidence = _source_evidence(first, second)
    retitled = [
        version.model_copy(
            update={
                "unit": version.unit.model_copy(update={"title": "Different title"})
            }
        )
        for version in (first, second)
    ]

    original = resolve_learning_unit_lineage([], [first, second], source_evidence=evidence)
    reordered = resolve_learning_unit_lineage([], list(reversed(retitled)), source_evidence=evidence)

    assert dict(original.identity_assignments) == dict(reordered.identity_assignments)
    assert {
        row.successor_version_id: (row.relation, row.successor_identity_id, row.decision_id)
        for row in original.lineage
    } == {
        row.successor_version_id: (row.relation, row.successor_identity_id, row.decision_id)
        for row in reordered.lineage
    }
    assert all(row.relation == LearningUnitLineageRelation.CREATED for row in reordered.lineage)


def test_invalid_lineage_references_and_fanout_are_rejected() -> None:
    prior_run, current_run = uuid4(), uuid4()
    old_id, new_id, anchor = uuid4(), uuid4(), uuid4()
    previous = _version(old_id, prior_run, anchors=(anchor,))
    current = _version(new_id, current_run, anchors=(anchor,))
    evidence = _source_evidence(previous, current)
    invalid_reference = LearningUnitLineageDecision(
        relation=LearningUnitLineageRelation.REPLACED,
        predecessor_version_ids=(uuid4(),),
        successor_version_ids=(current.version_id,),
        evidence=_decision_evidence(anchor),
    )
    with pytest.raises(ValueError, match="unknown predecessor"):
        resolve_learning_unit_lineage(
            [previous], [current], decisions=[invalid_reference], source_evidence=evidence
        )

    invalid_split = LearningUnitLineageDecision(
        relation=LearningUnitLineageRelation.SPLIT,
        predecessor_version_ids=(previous.version_id,),
        successor_version_ids=(current.version_id,),
        evidence=_decision_evidence(anchor),
    )
    with pytest.raises(ValueError, match="fan-out"):
        resolve_learning_unit_lineage(
            [previous], [current], decisions=[invalid_split], source_evidence=evidence
        )


def test_processing_run_identity_is_immutable_and_lifecycle_is_validated() -> None:
    expected_current_run_id = uuid4()
    run = ProcessingRun(
        document_id=uuid4(),
        run_sequence=1,
        expected_current_run_id=expected_current_run_id,
    )
    running = run.transition_to(ProcessingRunStatus.RUNNING)
    completed = running.transition_to(ProcessingRunStatus.COMPLETED)
    published = completed.transition_to(ProcessingRunStatus.PUBLISHED)
    superseded = completed.transition_to(ProcessingRunStatus.SUPERSEDED)

    assert run.status == ProcessingRunStatus.CREATED
    assert completed.processing_run_id == run.processing_run_id
    assert completed.run_sequence == run.run_sequence
    assert completed.expected_current_run_id == expected_current_run_id
    assert published.status == ProcessingRunStatus.PUBLISHED
    assert superseded.status == ProcessingRunStatus.SUPERSEDED
    assert run.expected_current_run_id == expected_current_run_id
    with pytest.raises(ValidationError):
        run.processing_run_id = uuid4()
    with pytest.raises(ValidationError):
        run.expected_current_run_id = uuid4()
    with pytest.raises(ValueError, match="Invalid ProcessingRun transition"):
        completed.transition_to(ProcessingRunStatus.RUNNING)
    with pytest.raises(ValueError, match="Invalid ProcessingRun transition"):
        published.transition_to(ProcessingRunStatus.SUPERSEDED)
    with pytest.raises(ValueError, match="Invalid ProcessingRun transition"):
        superseded.transition_to(ProcessingRunStatus.PUBLISHED)
    with pytest.raises(ValueError):
        ProcessingRun(document_id=uuid4(), run_sequence=0)

    assert run.transition_to(ProcessingRunStatus.FAILED).status == ProcessingRunStatus.FAILED
    assert running.transition_to(ProcessingRunStatus.FAILED).status == ProcessingRunStatus.FAILED
