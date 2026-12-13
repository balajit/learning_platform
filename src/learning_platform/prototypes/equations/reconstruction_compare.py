"""Compare source-derived operand structure with PDF layout relations."""
from __future__ import annotations

from collections import Counter
from typing import Iterator, Literal

from learning_platform.prototypes.equations.reconstruction_models import (
    GeometryReconstruction,
    LayoutRelation,
    ReconstructionComparison,
    SourceExpressionNode,
    StructuralFeatureCount,
)


def _walk(node: SourceExpressionNode) -> Iterator[SourceExpressionNode]:
    yield node
    for child in node.children:
        yield from _walk(child)


def compare_structures(
    entry_id: str, source_root: SourceExpressionNode, geometry: GeometryReconstruction
) -> ReconstructionComparison:
    nodes = tuple(_walk(source_root))
    source = Counter()
    source["fraction"] = sum(node.kind == "fraction" for node in nodes)
    source["radical"] = sum(node.kind == "radical" for node in nodes)
    source["superscript"] = sum(
        node.kind == "script" and "^" in node.value for node in nodes
    )
    source["subscript"] = sum(
        node.kind == "script" and "_" in node.value for node in nodes
    )
    source["matrix_region"] = sum(
        node.kind == "environment"
        and any(name in node.value for name in ("matrix", "array", "cases", "aligned"))
        for node in nodes
    )

    observed_candidates = Counter(candidate.relation for candidate in geometry.candidates)
    usable_relations = Counter(
        relation.relation
        for relation in geometry.relations
        if _has_required_operands(relation)
    )
    source_features = tuple(
        StructuralFeatureCount(feature=name, count=count)
        for name, count in sorted(source.items()) if count
    )
    candidate_features = tuple(
        StructuralFeatureCount(feature=name, count=count)
        for name, count in sorted(observed_candidates.items()) if count
    )

    matched_features: list[str] = []
    missing_features: list[str] = []
    extra_candidates: list[str] = []
    matched_relationships: list[str] = []
    unresolved_relationships: list[str] = []
    extra_relationships: list[str] = []

    candidate_names = {
        "fraction": "fraction_bar",
        "radical": "radical_sign",
        "superscript": "superscript",
        "subscript": "subscript",
    }
    for feature, expected in source.items():
        candidate_count = observed_candidates.get(candidate_names.get(feature, feature), 0)
        if candidate_count:
            matched_features.append(feature)
        elif expected:
            missing_features.append(f"{feature}:{expected}")

        actual = usable_relations.get(feature, 0)
        matched_count = min(expected, actual)
        if matched_count:
            matched_relationships.append(f"{feature}:{matched_count}")
        if expected > matched_count:
            unresolved_relationships.append(f"{feature}:{expected - matched_count}")

    for feature, count in observed_candidates.items():
        if count and feature not in set(candidate_names.values()):
            extra_candidates.append(feature)
    for feature, count in usable_relations.items():
        if count and source.get(feature, 0) == 0:
            extra_relationships.append(f"{feature}:{count}")

    comparable = any(source.values())
    all_matched = comparable and not unresolved_relationships and not extra_relationships
    any_matched = bool(matched_relationships)
    status: Literal[
        "relationship_match", "partial_relationship_match",
        "relationship_mismatch", "not_comparable",
    ] = (
        "not_comparable" if not comparable
        else "relationship_match" if all_matched
        else "partial_relationship_match" if any_matched
        else "relationship_mismatch"
    )
    return ReconstructionComparison(
        entry_id=entry_id, source_features=source_features,
        observed_candidates=candidate_features,
        matched_features=tuple(matched_features),
        missing_features=tuple(missing_features),
        extra_candidates=tuple(extra_candidates),
        matched_relationships=tuple(matched_relationships),
        unresolved_relationships=tuple(unresolved_relationships),
        extra_relationships=tuple(extra_relationships),
        status=status,
        notes=(
            "A relationship match requires explicit non-empty operand groups; feature presence alone is insufficient.",
            "Counts remain diagnostic: glyph-level operand groups are not yet compared node-for-node with the source tree.",
            "A successful geometric relation is not proof of mathematical meaning or complete source recovery.",
        ),
    )


def _has_required_operands(relation: LayoutRelation) -> bool:
    groups = {role for role, indices in relation.operand_groups if indices}
    if relation.relation == "fraction":
        return {"numerator", "denominator"}.issubset(groups)
    if relation.relation in {"superscript", "subscript"}:
        return {"base", "script"}.issubset(groups)
    if relation.relation == "radical":
        return "radicand" in groups
    return False
