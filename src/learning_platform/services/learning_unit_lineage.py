"""Pure, evidence-backed LearningUnit identity and lineage resolution.

This module deliberately does not inspect titles or list positions. Automatic
continuity requires an exact stable canonical source-node set, an exact unit
version fingerprint, and compatible unit type and parent identity. Every other
transition must be explicit or remains unresolved.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any
from uuid import UUID, uuid4, uuid5

from learning_platform.models.learning_unit import (
    LearningUnitLineage,
    LearningUnitLineageDecision,
    LearningUnitLineageEvidence,
    LearningUnitLineageRelation,
    LearningUnitLineageResolution,
    LearningUnitVersion,
    SourceNodeEvidence,
)


def learning_unit_version_fingerprint(
    version: LearningUnitVersion,
    source_node_ids: Sequence[UUID],
) -> str:
    """Hash content and membership without consulting title or list order.

    Node-reference collections and hierarchy membership are canonicalized as
    sets. The parent identity is checked separately after any parent continuity
    has been resolved.
    """
    unit = version.unit
    payload: dict[str, Any] = {
        "unit_type": unit.unit_type.value,
        "description": unit.description,
        "learning_objectives": list(unit.learning_objectives),
        "node_groups": {
            name: sorted(str(ref.node_id) for ref in getattr(unit, name))
            for name in (
                "content_references",
                "definitions",
                "examples",
                "figures",
                "tables",
                "equations",
                "exercises",
            )
        },
        "estimated_study_time_minutes": unit.estimated_study_time_minutes,
        "difficulty": unit.difficulty.value,
        "children": sorted(str(child_id) for child_id in unit.children_ids),
        "prerequisites": sorted(str(item_id) for item_id in unit.prerequisite_ids),
        "source_node_ids": sorted(str(node_id) for node_id in source_node_ids),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def resolve_learning_unit_lineage(
    previous_versions: Sequence[LearningUnitVersion],
    current_versions: Sequence[LearningUnitVersion],
    *,
    decisions: Sequence[LearningUnitLineageDecision] = (),
    source_evidence: Mapping[UUID, SourceNodeEvidence],
) -> LearningUnitLineageResolution:
    """Resolve exact unchanged continuity and validate all explicit transitions.

    With no previous versions, current units receive one-sided ``CREATED`` rows
    and retain their proposed identities. Otherwise unmatched versions receive
    one-sided ``UNRESOLVED`` rows. Titles and array positions are never used
    to associate units.
    """
    previous = tuple(previous_versions)
    current = tuple(current_versions)
    _validate_version_sets(previous, current)
    previous_by_id = {version.version_id: version for version in previous}
    current_by_id = {version.version_id: version for version in current}
    evidence_by_id = dict(source_evidence)
    _validate_source_evidence((*previous, *current), evidence_by_id)
    if not previous:
        return _resolve_first_run(current, current_by_id, evidence_by_id, decisions)

    consumed_previous: set[UUID] = set()
    consumed_current: set[UUID] = set()
    assignments = {version.version_id: version.identity_id for version in current}
    previous_identity_ids = {version.identity_id for version in previous}
    reserved_identity_ids = previous_identity_ids | set(assignments.values())
    lineage: list[LearningUnitLineage] = []

    explicit_decisions = tuple(decisions)
    for decision in explicit_decisions:
        _validate_decision_references(
            decision,
            previous_by_id,
            current_by_id,
            consumed_previous,
            consumed_current,
            evidence_by_id,
        )
        consumed_previous.update(decision.predecessor_version_ids)
        consumed_current.update(decision.successor_version_ids)

    for decision in explicit_decisions:
        if decision.relation == LearningUnitLineageRelation.UNCHANGED:
            continue
        predecessor_versions = tuple(
            previous_by_id[version_id] for version_id in decision.predecessor_version_ids
        )
        successor_versions = tuple(
            current_by_id[version_id] for version_id in decision.successor_version_ids
        )
        for successor in successor_versions:
            if assignments[successor.version_id] in previous_identity_ids:
                assignments[successor.version_id] = _fresh_logical_identity_id(
                    reserved_identity_ids
                )
        lineage.extend(
            _expand_decision(decision, predecessor_versions, successor_versions, assignments)
        )

    confirmed_unchanged: dict[UUID, UUID] = {}
    pending_unchanged = [
        decision
        for decision in explicit_decisions
        if decision.relation == LearningUnitLineageRelation.UNCHANGED
    ]
    while pending_unchanged:
        next_pending: list[LearningUnitLineageDecision] = []
        accepted_any = False
        for decision in pending_unchanged:
            predecessor = previous_by_id[decision.predecessor_version_ids[0]]
            successor = current_by_id[decision.successor_version_ids[0]]
            _validate_unchanged_content(predecessor, successor, evidence_by_id)
            if not _parents_compatible(
                predecessor, successor, current, confirmed_unchanged
            ):
                next_pending.append(decision)
                continue
            assignments[successor.version_id] = predecessor.identity_id
            confirmed_unchanged[successor.version_id] = predecessor.identity_id
            lineage.extend(
                _expand_decision(decision, (predecessor,), (successor,), assignments)
            )
            accepted_any = True
        pending_unchanged = next_pending
        if not accepted_any:
            break

    for decision in pending_unchanged:
        predecessor = previous_by_id[decision.predecessor_version_ids[0]]
        successor = current_by_id[decision.successor_version_ids[0]]
        if assignments[successor.version_id] in previous_identity_ids:
            assignments[successor.version_id] = _fresh_logical_identity_id(reserved_identity_ids)
        unresolved_decision = decision.model_copy(
            update={"relation": LearningUnitLineageRelation.UNRESOLVED}
        )
        lineage.extend(
            _expand_decision(unresolved_decision, (predecessor,), (successor,), assignments)
        )

    # Resolve automatic unchanged links from most-specific parent-independent
    # evidence first, then revisit descendants once parent identities are known.
    while True:
        candidates: dict[UUID, set[UUID]] = {}
        reverse_candidates: dict[UUID, set[UUID]] = {}
        for successor in current:
            if successor.version_id in consumed_current:
                continue
            current_anchor = _stable_anchor_set(successor, evidence_by_id)
            if not current_anchor:
                continue
            for predecessor in previous:
                if predecessor.version_id in consumed_previous:
                    continue
                prior_anchor = _stable_anchor_set(predecessor, evidence_by_id)
                if prior_anchor != current_anchor:
                    continue
                if predecessor.unit.unit_type != successor.unit.unit_type:
                    continue
                if not _parents_compatible(
                    predecessor, successor, current, confirmed_unchanged
                ):
                    continue
                if learning_unit_version_fingerprint(
                    predecessor, evidence_by_id[predecessor.version_id].canonical_node_ids
                ) != learning_unit_version_fingerprint(
                    successor, evidence_by_id[successor.version_id].canonical_node_ids
                ):
                    continue
                candidates.setdefault(successor.version_id, set()).add(predecessor.version_id)
                reverse_candidates.setdefault(predecessor.version_id, set()).add(
                    successor.version_id
                )
        matches = [
            (successor_id, next(iter(predecessor_ids)))
            for successor_id, predecessor_ids in candidates.items()
            if len(predecessor_ids) == 1
            and len(reverse_candidates[next(iter(predecessor_ids))]) == 1
        ]
        if not matches:
            break
        for successor_id, predecessor_id in matches:
            predecessor = previous_by_id[predecessor_id]
            successor = current_by_id[successor_id]
            assignments[successor_id] = predecessor.identity_id
            confirmed_unchanged[successor_id] = predecessor.identity_id
            evidence = LearningUnitLineageEvidence(
                source_node_ids=tuple(sorted(_stable_anchor_set(successor, evidence_by_id), key=str)),
                description="Exact stable canonical source-node anchors and unit fingerprint match",
                provenance="stable-canonical-anchor-resolver",
            )
            lineage.append(
                LearningUnitLineage(
                    relation=LearningUnitLineageRelation.UNCHANGED,
                    predecessor_identity_id=predecessor.identity_id,
                    successor_identity_id=predecessor.identity_id,
                    predecessor_version_id=predecessor.version_id,
                    successor_version_id=successor.version_id,
                    evidence=evidence,
                )
            )
            consumed_previous.add(predecessor_id)
            consumed_current.add(successor_id)

    for successor in current:
        if (
            successor.version_id not in consumed_current
            and assignments[successor.version_id] in previous_identity_ids
        ):
            assignments[successor.version_id] = _fresh_logical_identity_id(reserved_identity_ids)

    unresolved_evidence = LearningUnitLineageEvidence(
        source_node_ids=(),
        description="No unique exact stable canonical source-node match was established",
        provenance="conservative-lineage-resolver",
    )
    for predecessor in previous:
        if predecessor.version_id not in consumed_previous:
            lineage.append(
                LearningUnitLineage(
                    relation=LearningUnitLineageRelation.UNRESOLVED,
                    predecessor_identity_id=predecessor.identity_id,
                    predecessor_version_id=predecessor.version_id,
                    evidence=unresolved_evidence,
                )
            )
    for successor in current:
        if successor.version_id not in consumed_current:
            lineage.append(
                LearningUnitLineage(
                    relation=LearningUnitLineageRelation.UNRESOLVED,
                    successor_identity_id=assignments[successor.version_id],
                    successor_version_id=successor.version_id,
                    evidence=unresolved_evidence,
                )
            )

    proposed_to_resolved = {
        version.identity_id: assignments[version.version_id] for version in current
    }
    resolved_current = tuple(
        _with_identity(
            version,
            assignments[version.version_id],
            proposed_to_resolved,
        )
        for version in current
    )
    if len({version.identity_id for version in resolved_current}) != len(resolved_current):
        raise ValueError("Resolved current versions must have distinct logical identities")
    return LearningUnitLineageResolution(
        current_versions=resolved_current,
        lineage=tuple(lineage),
        identity_assignments=tuple(assignments.items()),
    )


def _resolve_first_run(
    current: tuple[LearningUnitVersion, ...],
    current_by_id: Mapping[UUID, LearningUnitVersion],
    source_evidence: Mapping[UUID, SourceNodeEvidence],
    decisions: Sequence[LearningUnitLineageDecision],
) -> LearningUnitLineageResolution:
    """Record first-run units as created without attempting continuity matching."""
    assignments = {version.version_id: version.identity_id for version in current}
    consumed_current: set[UUID] = set()
    lineage: list[LearningUnitLineage] = []

    for decision in decisions:
        if decision.relation != LearningUnitLineageRelation.CREATED:
            raise ValueError("First-run lineage decisions must be CREATED")
        _validate_decision_references(
            decision,
            {},
            current_by_id,
            set(),
            consumed_current,
            source_evidence,
        )
        successor = current_by_id[decision.successor_version_ids[0]]
        decision_id = _first_run_created_decision_id(successor)
        lineage.extend(
            row.model_copy(update={"decision_id": decision_id})
            for row in _expand_decision(decision, (), (successor,), assignments)
        )
        consumed_current.add(successor.version_id)

    for successor in current:
        if successor.version_id in consumed_current:
            continue
        anchors = tuple(
            sorted(source_evidence[successor.version_id].canonical_node_ids, key=str)
        )
        evidence = LearningUnitLineageEvidence(
            source_node_ids=anchors,
            description="Created in a run with no predecessor unit versions",
            provenance="first-run-created-from-canonical-source-evidence",
        )
        lineage.append(
            LearningUnitLineage(
                relation=LearningUnitLineageRelation.CREATED,
                successor_identity_id=successor.identity_id,
                successor_version_id=successor.version_id,
                evidence=evidence,
                decision_id=_first_run_created_decision_id(successor),
            )
        )

    proposed_to_resolved = {
        version.identity_id: assignments[version.version_id] for version in current
    }
    resolved_current = tuple(
        _with_identity(version, assignments[version.version_id], proposed_to_resolved)
        for version in current
    )
    return LearningUnitLineageResolution(
        current_versions=resolved_current,
        lineage=tuple(lineage),
        identity_assignments=tuple(assignments.items()),
    )


def _first_run_created_decision_id(version: LearningUnitVersion) -> UUID:
    return uuid5(
        version.processing_run_id,
        f"learning-unit-lineage:created:{version.version_id}",
    )


def _validate_version_sets(
    previous: tuple[LearningUnitVersion, ...], current: tuple[LearningUnitVersion, ...]
) -> None:
    for label, versions in (("previous", previous), ("current", current)):
        if len({version.version_id for version in versions}) != len(versions):
            raise ValueError(f"{label} versions contain duplicate version IDs")
        if len({version.identity_id for version in versions}) != len(versions):
            raise ValueError(f"{label} versions contain duplicate logical identities")
        if len({version.processing_run_id for version in versions}) > 1:
            raise ValueError(f"{label} versions must belong to one ProcessingRun")
    previous_runs = {version.processing_run_id for version in previous}
    current_runs = {version.processing_run_id for version in current}
    if previous_runs & current_runs:
        raise ValueError("Previous and current versions must belong to different runs")


def _validate_source_evidence(
    versions: tuple[LearningUnitVersion, ...], evidence: Mapping[UUID, SourceNodeEvidence]
) -> None:
    version_ids = {version.version_id for version in versions}
    if set(evidence) != version_ids:
        raise ValueError("Source evidence must be supplied exactly once for every input version")
    for version in versions:
        item = evidence[version.version_id]
        if item.version_id != version.version_id:
            raise ValueError("Source evidence key and version_id do not match")
        if set(item.canonical_node_ids) != set(version.unit.source_node_ids):
            raise ValueError(
                "Source evidence must exactly match the version's source_node_ids"
            )


def _validate_decision_references(
    decision: LearningUnitLineageDecision,
    previous: Mapping[UUID, LearningUnitVersion],
    current: Mapping[UUID, LearningUnitVersion],
    consumed_previous: set[UUID],
    consumed_current: set[UUID],
    source_evidence: Mapping[UUID, SourceNodeEvidence],
) -> None:
    relation = decision.relation
    sources = decision.predecessor_version_ids
    targets = decision.successor_version_ids
    if len(set(sources)) != len(sources) or len(set(targets)) != len(targets):
        raise ValueError("A lineage decision cannot repeat version references")
    if any(version_id not in previous for version_id in sources):
        raise ValueError("Lineage decision references an unknown predecessor version")
    if any(version_id not in current for version_id in targets):
        raise ValueError("Lineage decision references an unknown successor version")
    if set(sources) & consumed_previous or set(targets) & consumed_current:
        raise ValueError("A version cannot participate in multiple lineage decisions")

    cardinalities = {
        LearningUnitLineageRelation.UNCHANGED: (len(sources) == 1 and len(targets) == 1),
        LearningUnitLineageRelation.REPLACED: (len(sources) == 1 and len(targets) == 1),
        LearningUnitLineageRelation.SPLIT: (len(sources) == 1 and len(targets) >= 2),
        LearningUnitLineageRelation.MERGED: (len(sources) >= 2 and len(targets) == 1),
        LearningUnitLineageRelation.REMOVED: (len(sources) == 1 and not targets),
        LearningUnitLineageRelation.CREATED: (not sources and len(targets) == 1),
        LearningUnitLineageRelation.UNRESOLVED: (bool(sources) or bool(targets)),
    }
    if not cardinalities[relation]:
        raise ValueError(f"Invalid {relation.value} lineage fan-out")

    if relation != LearningUnitLineageRelation.UNRESOLVED:
        available_nodes = {
            node_id
            for version_id in (*sources, *targets)
            for node_id in source_evidence[version_id].canonical_node_ids
        }
        decision_nodes = set(decision.evidence.source_node_ids)
        if not decision_nodes or not decision_nodes <= available_nodes:
            raise ValueError(
                "Explicit lineage decisions require evidence from referenced source nodes"
            )


def _validate_unchanged_content(
    predecessor: LearningUnitVersion,
    successor: LearningUnitVersion,
    evidence: Mapping[UUID, SourceNodeEvidence],
) -> None:
    predecessor_evidence = evidence[predecessor.version_id]
    successor_evidence = evidence[successor.version_id]
    anchors = _stable_anchor_set(predecessor, evidence)
    if (
        not anchors
        or anchors != _stable_anchor_set(successor, evidence)
        or predecessor.unit.unit_type != successor.unit.unit_type
        or learning_unit_version_fingerprint(
            predecessor, predecessor_evidence.canonical_node_ids
        )
        != learning_unit_version_fingerprint(successor, successor_evidence.canonical_node_ids)
    ):
        raise ValueError(
            "UNCHANGED requires exact stable anchors, matching fingerprint, and compatible type/parent"
        )


def _stable_anchor_set(
    version: LearningUnitVersion, evidence: Mapping[UUID, SourceNodeEvidence]
) -> frozenset[UUID]:
    item = evidence[version.version_id]
    if not item.stable_canonical:
        return frozenset()
    return frozenset(item.canonical_node_ids)


def _parents_compatible(
    predecessor: LearningUnitVersion,
    successor: LearningUnitVersion,
    current: tuple[LearningUnitVersion, ...],
    confirmed_unchanged: Mapping[UUID, UUID],
) -> bool:
    successor_parent = successor.unit.parent_id
    if successor_parent is None:
        return predecessor.unit.parent_id is None
    parent_version = next(
        (version for version in current if version.identity_id == successor_parent), None
    )
    return (
        parent_version is not None
        and confirmed_unchanged.get(parent_version.version_id) == predecessor.unit.parent_id
    )


def _expand_decision(
    decision: LearningUnitLineageDecision,
    predecessors: tuple[LearningUnitVersion, ...],
    successors: tuple[LearningUnitVersion, ...],
    assignments: Mapping[UUID, UUID],
) -> list[LearningUnitLineage]:
    decision_id = uuid4()
    pairs: list[tuple[LearningUnitVersion | None, LearningUnitVersion | None]]
    if predecessors and successors:
        pairs = [(predecessor, successor) for predecessor in predecessors for successor in successors]
    elif predecessors:
        pairs = [(predecessor, None) for predecessor in predecessors]
    else:
        pairs = [(None, successor) for successor in successors]
    return [
        LearningUnitLineage(
            relation=decision.relation,
            predecessor_identity_id=predecessor.identity_id if predecessor else None,
            successor_identity_id=(
                assignments[successor.version_id] if successor is not None else None
            ),
            predecessor_version_id=predecessor.version_id if predecessor else None,
            successor_version_id=successor.version_id if successor else None,
            evidence=decision.evidence,
            decision_id=decision_id,
        )
        for predecessor, successor in pairs
    ]


def _fresh_logical_identity_id(reserved: set[UUID]) -> UUID:
    identity_id = uuid4()
    while identity_id in reserved:
        identity_id = uuid4()
    reserved.add(identity_id)
    return identity_id


def _with_identity(
    version: LearningUnitVersion,
    identity_id: UUID,
    proposed_to_resolved: Mapping[UUID, UUID],
) -> LearningUnitVersion:
    updated_unit = version.unit.model_copy(
        update={
            "id": identity_id,
            "version_id": version.version_id,
            "processing_run_id": version.processing_run_id,
            "parent_id": (
                proposed_to_resolved.get(version.unit.parent_id, version.unit.parent_id)
                if version.unit.parent_id is not None
                else None
            ),
            "children_ids": [
                proposed_to_resolved.get(child_id, child_id)
                for child_id in version.unit.children_ids
            ],
            "prerequisite_ids": [
                proposed_to_resolved.get(prerequisite_id, prerequisite_id)
                for prerequisite_id in version.unit.prerequisite_ids
            ],
        }
    )
    return version.model_copy(update={"unit": updated_unit})
