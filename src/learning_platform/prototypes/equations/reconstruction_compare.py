"""Validate source AST ownership against the complete observed glyph graph.

The visible-token projection is intentionally conservative. Metrics are character-
multiset measures over supported source operands, not semantic equivalence.
"""
from __future__ import annotations

import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Iterator, Literal

from learning_platform.prototypes.equations.reconstruction_models import (
    ContainmentEdge, GeometryReconstruction, GlyphOwnershipDisposition,
    LayoutRelation, OperandValidation, ReconstructionComparison,
    RelationTypeMetrics, RelationshipValidation, SourceExpressionNode,
    StructuralFeatureCount,
)

RelationKind = Literal["fraction", "superscript", "subscript", "radical"]


@dataclass(frozen=True)
class _ExpectedRelation:
    node_id: str
    relation: RelationKind
    operands: tuple[tuple[str, str | None], ...]
    parent_relationship_id: str | None = None
    depth: int = 0
    diagnostics: tuple[str, ...] = ()


_COMMAND_TEXT = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ",
    "epsilon": "ε", "varepsilon": "ε", "theta": "θ", "vartheta": "θ",
    "lambda": "λ", "mu": "μ", "nu": "ν", "pi": "π", "varpi": "π",
    "rho": "ρ", "sigma": "σ", "tau": "τ", "phi": "φ", "varphi": "φ",
    "chi": "χ", "psi": "ψ", "omega": "ω",
    "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ",
    "Xi": "Ξ", "Pi": "Π", "Sigma": "Σ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω",
    "cdot": "·", "times": "×", "div": "÷", "pm": "±", "mp": "∓",
    "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "neq": "≠",
    "approx": "≈", "equiv": "≡", "infty": "∞", "partial": "∂",
    "nabla": "∇", "to": "→", "rightarrow": "→", "leftarrow": "←",
    "in": "∈", "notin": "∉", "sum": "∑", "prod": "∏", "int": "∫",
    "oint": "∮", "ell": "ℓ", "hbar": "ℏ", "Re": "ℜ", "Im": "ℑ",
    "langle": "⟨", "rangle": "⟩", "ldots": "…", "cdots": "⋯",
    "sin": "sin", "cos": "cos", "tan": "tan", "cot": "cot",
    "log": "log", "ln": "ln", "exp": "exp", "lim": "lim",
    "max": "max", "min": "min", "det": "det", "arg": "arg",
    "sup": "sup", "inf": "inf", "ker": "ker", "dim": "dim",
}
_WRAPPER_COMMANDS = {"operatorname", "mathrm", "mathbf", "mathit", "text", "boldsymbol"}
_STRUCTURAL_KINDS = {"fraction", "radical", "script"}


def _walk(node: SourceExpressionNode) -> Iterator[SourceExpressionNode]:
    yield node
    for child in node.children:
        yield from _walk(child)


def _source_text(node: SourceExpressionNode) -> str | None:
    """Return a conservative visible-character projection for supported nodes."""
    if node.kind in {"symbol", "number", "operator"}:
        return node.value
    if node.kind in {"sequence", "group"}:
        values = [_source_text(child) for child in node.children]
        return None if any(value is None for value in values) else "".join(value or "" for value in values)
    if node.kind == "text":
        return node.value
    if node.kind == "command":
        if node.value in _COMMAND_TEXT:
            return _COMMAND_TEXT[node.value]
        if node.value in _WRAPPER_COMMANDS and node.children:
            return _source_text(node.children[0])
        if node.value in {"left", "right", "big", "Big", "bigl", "bigr", "Bigl", "Bigr"} and node.children:
            return _source_text(node.children[0])
        return None
    if node.kind in _STRUCTURAL_KINDS:
        values = [_source_text(child) for child in node.children]
        return None if any(value is None for value in values) else "".join(value or "" for value in values)
    return None


def _expected_relations(root: SourceExpressionNode) -> tuple[_ExpectedRelation, ...]:
    result: list[_ExpectedRelation] = []

    def visit(node: SourceExpressionNode, ancestors: tuple[str, ...]) -> None:
        current = ancestors
        if node.kind in _STRUCTURAL_KINDS:
            rels: list[tuple[RelationKind, tuple[tuple[str, str | None], ...]]] = []
            missing_script_relations: list[RelationKind] = []
            if node.kind == "fraction":
                if len(node.children) >= 2:
                    rels = [("fraction", (("numerator", _source_text(node.children[0])),
                                          ("denominator", _source_text(node.children[1]))))]
            elif node.kind == "radical":
                if node.children:
                    rels = [("radical", (("radicand", _source_text(node.children[-1])),
                                         ("anchor", "√")))]
            else:
                markers = tuple(marker for marker in node.value if marker in "^_")
                if len(node.children) >= 2 and markers:
                    for index, marker in enumerate(markers):
                        relation: RelationKind = "superscript" if marker == "^" else "subscript"
                        if index + 1 >= len(node.children):
                            missing_script_relations.append(relation)
                            continue
                        rels.append((relation, (("base", _source_text(node.children[0])),
                                                ("script", _source_text(node.children[index + 1])))))
            if not rels:
                relation: RelationKind = (
                    "fraction" if node.kind == "fraction"
                    else "radical" if node.kind == "radical"
                    else "superscript" if "^" in node.value
                    else "subscript"
                )
                result.append(_ExpectedRelation(node.node_id, relation, (),
                    ancestors[-1] if ancestors else None, len(ancestors),
                    (f"{node.kind}-node-missing-or-invalid-operands",)))
                current_relation = relation
            else:
                for relation, operands in rels:
                    result.append(_ExpectedRelation(node.node_id, relation, operands,
                        ancestors[-1] if ancestors else None, len(ancestors)))
                current_relation = rels[0][0]
            for relation in missing_script_relations:
                result.append(_ExpectedRelation(node.node_id, relation, (),
                    ancestors[-1] if ancestors else None, len(ancestors),
                    ("script-marker-without-corresponding-operand",)))
            # A script with both ^ and _ represents two relation edges on one AST node.
            current = ancestors + (f"{current_relation}:{node.node_id}",)
        for child in node.children:
            visit(child, current)

    visit(root, ())
    return tuple(result)


def _normalize(value: str) -> str:
    return unicodedata.normalize("NFC", value).replace("−", "-").replace("∗", "*").replace("\u00a0", "")


def _valid_indices(indices: tuple[int, ...], geometry: GeometryReconstruction) -> tuple[int, ...]:
    return tuple(index for index in indices if 0 <= index < len(geometry.glyphs))


def _observed_group_text(indices: tuple[int, ...], geometry: GeometryReconstruction) -> str:
    valid = _valid_indices(indices, geometry)
    ordered = sorted(valid, key=lambda index: (
        geometry.glyphs[index].bbox[0] if geometry.glyphs[index].bbox is not None else float("inf"),
        geometry.glyphs[index].bbox[1] if geometry.glyphs[index].bbox is not None else float("inf"),
        index,
    ))
    return "".join(geometry.glyphs[index].value for index in ordered)


def _operand_validation(
    role: str, expected: str | None, observed: str,
    observed_indices: tuple[int, ...] = (), ownership_conflicts: tuple[int, ...] = (),
) -> OperandValidation:
    observed = _normalize(observed)
    if expected is None:
        return OperandValidation(role=role, expected_text=None, expected_tokens=(),
            observed_text=observed, observed_glyph_indices=observed_indices,
            matched_characters=0, status="unscorable", ownership_conflicts=ownership_conflicts,
            diagnostics=("source-operand-contains-unsupported-or-unmapped-notation",))
    expected = _normalize(expected)
    expected_counts, observed_counts = Counter(expected), Counter(observed)
    overlap = expected_counts & observed_counts
    matched = sum(overlap.values())
    expected_total, observed_total = sum(expected_counts.values()), sum(observed_counts.values())
    missing, unexpected = expected_counts - overlap, observed_counts - overlap
    precision = matched / observed_total if observed_total else (1.0 if not expected_total else 0.0)
    recall = matched / expected_total if expected_total else (1.0 if not observed_total else 0.0)
    exact = expected == observed and not ownership_conflicts
    status: Literal["exact", "partial", "mismatch"] = "exact" if exact else "partial" if matched else "mismatch"
    return OperandValidation(role=role, expected_text=expected, expected_tokens=tuple(expected),
        observed_text=observed, observed_glyph_indices=observed_indices,
        matched_characters=matched,
        missing_text="".join(char * count for char, count in sorted(missing.items())),
        unexpected_text="".join(char * count for char, count in sorted(unexpected.items())),
        precision=precision, recall=recall, exact=exact, status=status,
        ownership_conflicts=ownership_conflicts,
        diagnostics=("glyph ownership overlaps multiple operand roles",) if ownership_conflicts else ())


def _validate_relation(
    expected: _ExpectedRelation, observed: LayoutRelation | None,
    observed_index: int | None, geometry: GeometryReconstruction,
) -> RelationshipValidation:
    groups = {role: indices for role, indices in observed.operand_groups} if observed else {}
    role_indices = {role: _valid_indices(indices, geometry) for role, indices in groups.items()}
    if observed:
        grouped_indices = {index for indices in role_indices.values() for index in indices}
        if not set(observed.anchor_glyph_indices).issubset(grouped_indices):
            role_indices["anchor"] = _valid_indices(observed.anchor_glyph_indices, geometry)
    all_indices = [index for indices in role_indices.values() for index in indices]
    repeated = {index for index, count in Counter(all_indices).items() if count > 1}
    operands = []
    for role, expected_text in expected.operands:
        indices = role_indices.get(role, ())
        conflicts = tuple(sorted(set(indices) & repeated))
        operands.append(_operand_validation(role, expected_text,
            _observed_group_text(indices, geometry), indices, conflicts))
    states = {item.status for item in operands}
    if not operands or states == {"unscorable"}:
        status: Literal["exact", "partial", "mismatch", "unresolved", "unscorable"] = "unscorable"
    elif all(item.exact for item in operands):
        status = "exact"
    elif any(item.matched_characters for item in operands):
        status = "partial"
    else:
        status = "unresolved" if observed is None else "mismatch"
    diagnostics = list(expected.diagnostics)
    if observed is None:
        diagnostics.append("no-unmatched-pdf-layout-relation-of-this-type")
    return RelationshipValidation(source_node_id=expected.node_id, relation=expected.relation,
        parent_relationship_id=expected.parent_relationship_id, depth=expected.depth,
        observed_relation_index=observed_index, operands=tuple(operands),
        status=status, diagnostics=tuple(diagnostics))


def _matching_weight(validation: RelationshipValidation) -> int:
    expected = sum(len(item.expected_text or "") for item in validation.operands if item.expected_text is not None)
    observed = sum(len(item.observed_text) for item in validation.operands if item.expected_text is not None)
    matched = sum(item.matched_characters for item in validation.operands if item.expected_text is not None)
    denominator = expected + observed
    return round(100_000 * (2 * matched / denominator)) if denominator else 0


def _maximum_weight_assignment(weights: list[list[int]]) -> dict[int, int]:
    """Solve rectangular maximum-weight one-to-one assignment in O(n^3)."""
    if not weights:
        return {}
    rows, columns = len(weights), max((len(row) for row in weights), default=0)
    size = max(rows, columns)
    if size == 0:
        return {}
    padded = [row + [0] * (size - len(row)) for row in weights]
    padded.extend([[0] * size for _ in range(size - rows)])
    maximum = max((value for row in padded for value in row), default=0)
    costs = [[maximum - value for value in row] for row in padded]
    u, v, p, way = [0] * (size + 1), [0] * (size + 1), [0] * (size + 1), [0] * (size + 1)
    for i in range(1, size + 1):
        p[0], j0 = i, 0
        min_values, used = [float("inf")] * (size + 1), [False] * (size + 1)
        while True:
            used[j0] = True
            i0, delta, j1 = p[j0], float("inf"), 0
            for j in range(1, size + 1):
                if used[j]:
                    continue
                current = costs[i0 - 1][j - 1] - u[i0] - v[j]
                if current < min_values[j]:
                    min_values[j], way[j] = current, j0
                if min_values[j] < delta:
                    delta, j1 = min_values[j], j
            for j in range(size + 1):
                if used[j]:
                    u[p[j]] += int(delta)
                    v[j] -= int(delta)
                else:
                    min_values[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break
    assignment: dict[int, int] = {}
    for column in range(1, size + 1):
        row = p[column]
        if 1 <= row <= rows and column <= columns and weights[row - 1][column - 1] > 0:
            assignment[row - 1] = column - 1
    return assignment


def _relation_members(relation: LayoutRelation, geometry: GeometryReconstruction) -> set[int]:
    members = set(_valid_indices(relation.anchor_glyph_indices, geometry))
    for _, indices in relation.operand_groups:
        members.update(_valid_indices(indices, geometry))
    return members


def _build_containment(
    expected: tuple[_ExpectedRelation, ...], geometry: GeometryReconstruction,
) -> tuple[ContainmentEdge, ...]:
    edges: list[ContainmentEdge] = []
    for item in expected:
        if item.parent_relationship_id:
            edges.append(ContainmentEdge(layer="source", parent_id=item.parent_relationship_id,
                child_id=f"{item.relation}:{item.node_id}", evidence=("source-ast-ancestor-containment",)))
    observed_sets = {index: _relation_members(relation, geometry)
        for index, relation in enumerate(geometry.relations)}
    for child_index, child_set in observed_sets.items():
        if not child_set:
            continue
        containers = [(parent_index, parent_set) for parent_index, parent_set in observed_sets.items()
            if parent_index != child_index and child_set < parent_set]
        immediate = [(parent_index, parent_set) for parent_index, parent_set in containers
            if not any(child_set < other_set < parent_set for other_index, other_set in containers
                if other_index != parent_index)]
        for parent_index, _ in immediate:
            edges.append(ContainmentEdge(layer="observed", parent_id=f"layout:{parent_index}",
                child_id=f"layout:{child_index}", evidence=("strict-glyph-membership-containment",)))
    return tuple(edges)


def _containment_validation(
    expected: tuple[_ExpectedRelation, ...],
    validations: list[RelationshipValidation],
    containment_edges: tuple[ContainmentEdge, ...],
) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    expected_edges = {
        (item.parent_relationship_id, f"{item.relation}:{item.node_id}")
        for item in expected if item.parent_relationship_id is not None
    }
    source_by_layout_index = {
        item.observed_relation_index: item.relationship_id
        for item in validations if item.observed_relation_index is not None
    }
    observed_edges: set[tuple[str, str]] = set()
    for edge in containment_edges:
        if edge.layer != "observed":
            continue
        try:
            parent_index = int(edge.parent_id.removeprefix("layout:"))
            child_index = int(edge.child_id.removeprefix("layout:"))
        except ValueError:
            continue
        parent_id = source_by_layout_index.get(parent_index, f"unmatched-layout:{parent_index}")
        child_id = source_by_layout_index.get(child_index, f"unmatched-layout:{child_index}")
        observed_edges.add((parent_id, child_id))
    matched = expected_edges & observed_edges
    missing = expected_edges - observed_edges
    extra = observed_edges - expected_edges
    return (
        tuple(f"{parent}->{child}" for parent, child in sorted(matched)),
        tuple(f"{parent}->{child}" for parent, child in sorted(missing)),
        tuple(f"{parent}->{child}" for parent, child in sorted(extra)),
    )


def _ownership_audit(
    geometry: GeometryReconstruction, validations: list[RelationshipValidation],
) -> tuple[tuple[GlyphOwnershipDisposition, ...], tuple[int, ...], tuple[int, ...], tuple[int, ...], tuple[int, ...]]:
    assignments: dict[int, list[tuple[str, str]]] = defaultdict(list)
    role_members: dict[tuple[str, str], list[int]] = defaultdict(list)
    invalid: set[int] = {
        glyph_index
        for candidate in geometry.candidates
        for glyph_index in (*candidate.source_glyph_indices, *candidate.target_glyph_indices)
        if glyph_index < 0 or glyph_index >= len(geometry.glyphs)
    }
    source_by_observed = {item.observed_relation_index: item for item in validations
        if item.observed_relation_index is not None}
    expected_roles_by_relationship: dict[str, dict[str, Counter[str] | None]] = {}

    for relation_index, relation in enumerate(geometry.relations):
        validation = source_by_observed.get(relation_index)
        relation_id = (f"{validation.relation}:{validation.source_node_id}" if validation
                       else f"extra:{relation.relation}:{relation_index}")
        expected_roles_by_relationship[relation_id] = {
            operand.role: Counter(operand.expected_tokens) if operand.expected_text is not None else None
            for operand in validation.operands
        } if validation else {}
        role_groups = list(relation.operand_groups)
        grouped_indices = {index for _, indices in role_groups for index in indices}
        # Script anchors duplicate the base operand membership; radical anchors are distinct.
        if relation.anchor_glyph_indices and not set(relation.anchor_glyph_indices).issubset(grouped_indices):
            role_groups.append(("anchor", relation.anchor_glyph_indices))
        for role, indices in role_groups:
            for glyph_index in indices:
                if glyph_index < 0 or glyph_index >= len(geometry.glyphs):
                    invalid.add(glyph_index)
                    continue
                assignments[glyph_index].append((relation_id, role))
                role_members[(relation_id, role)].append(glyph_index)

    # Determine surplus glyphs once per relationship-role rather than rescanning
    # every role's complete membership for each individual glyph.
    incorrectly_assigned: set[int] = set()
    for (relation_id, role), members in role_members.items():
        expected_roles = expected_roles_by_relationship.get(relation_id, {})
        if relation_id.startswith("extra:") or role not in expected_roles:
            incorrectly_assigned.update(members)
            continue
        expected_counter = expected_roles[role]
        if expected_counter is None:
            # The source operand is explicitly unscorable; do not turn uncertainty
            # into a false positive ownership error.
            continue
        remaining = expected_counter.copy()
        for glyph_index in sorted(members):
            value = _normalize(geometry.glyphs[glyph_index].value)
            if remaining[value] > 0:
                remaining[value] -= 1
            else:
                incorrectly_assigned.add(glyph_index)

    parent_map = {item.relationship_id: item.parent_relationship_id for item in validations}

    def ancestor_related(left: str, right: str) -> bool:
        if left == right:
            return False
        for start, target in ((left, right), (right, left)):
            seen: set[str] = set()
            current = parent_map.get(start)
            while current and current not in seen:
                if current == target:
                    return True
                seen.add(current)
                current = parent_map.get(current)
        return False

    records: list[GlyphOwnershipDisposition] = []
    unassigned: list[int] = []
    multiply: list[int] = []
    incorrect: list[int] = []
    for glyph_index in range(len(geometry.glyphs)):
        entries = assignments.get(glyph_index, [])
        is_unassigned = not entries
        incompatible = any(
            left_id == right_id
            or not ancestor_related(left_id, right_id)
            or left_id.startswith("extra:")
            or right_id.startswith("extra:")
            for index, (left_id, _left_role) in enumerate(entries)
            for right_id, _right_role in entries[index + 1:]
        )
        is_incorrect = glyph_index in incorrectly_assigned
        if is_unassigned:
            disposition = "unassigned"
            unassigned.append(glyph_index)
        elif incompatible:
            disposition = "multiply_assigned"
            multiply.append(glyph_index)
        elif is_incorrect:
            disposition = "incorrectly_assigned"
        else:
            disposition = "assigned"
        if is_incorrect:
            incorrect.append(glyph_index)
        records.append(GlyphOwnershipDisposition(glyph_index=glyph_index,
            disposition=disposition, assigned_relationship_ids=tuple(sorted({entry[0] for entry in entries})),
            assigned_operand_roles=tuple(sorted({entry[1] for entry in entries})),
            is_unassigned=is_unassigned, is_multiply_assigned=incompatible,
            is_incorrectly_assigned=is_incorrect,
            diagnostics=("glyph is not referenced by any reconstructed operand or anchor",) if is_unassigned else ()))
    return tuple(records), tuple(unassigned), tuple(multiply), tuple(incorrect), tuple(sorted(invalid))


def _relation_type_metrics(
    expected: tuple[_ExpectedRelation, ...], validations: list[RelationshipValidation],
    geometry: GeometryReconstruction, used_observed: set[int],
) -> tuple[RelationTypeMetrics, ...]:
    metrics: list[RelationTypeMetrics] = []
    all_types = {item.relation for item in expected} | {item.relation for item in geometry.relations}
    for relation in sorted(all_types):
        source_items = [item for item in expected if item.relation == relation]
        result_items = [item for item in validations if item.relation == relation]
        scorable_source_ids = {
            item.node_id for item in source_items
            if item.operands and all(expected_text is not None for _, expected_text in item.operands)
        }
        scorable_validations = [item for item in result_items if item.source_node_id in scorable_source_ids]
        expected_tokens = sum(len(operand.expected_tokens) for item in result_items
            for operand in item.operands if operand.expected_text is not None)
        observed_tokens = sum(len(operand.observed_text) for item in result_items
            for operand in item.operands if operand.expected_text is not None)
        matched_tokens = sum(operand.matched_characters for item in result_items
            for operand in item.operands if operand.expected_text is not None)
        observed_count = sum(item.relation == relation for item in geometry.relations)
        unmatched_indices = [index for index, item in enumerate(geometry.relations)
            if index not in used_observed and item.relation == relation]
        scorable_observed_indices = {
            item.observed_relation_index for item in scorable_validations
            if item.observed_relation_index is not None
        }
        all_expected_scorable = len(scorable_source_ids) == len(source_items)
        scorable_observed_count = (
            observed_count if all_expected_scorable else len(scorable_observed_indices)
        )
        exact_scorable_count = sum(item.status == "exact" for item in scorable_validations)
        unmatched_count = len(unmatched_indices)
        for index in unmatched_indices:
            extra_relation = geometry.relations[index]
            memberships = [glyph_index for _, indices in extra_relation.operand_groups for glyph_index in indices]
            grouped_indices = set(memberships)
            if not set(extra_relation.anchor_glyph_indices).issubset(grouped_indices):
                memberships.extend(extra_relation.anchor_glyph_indices)
            observed_tokens += sum(
                len(geometry.glyphs[glyph_index].value)
                for glyph_index in memberships
                if 0 <= glyph_index < len(geometry.glyphs)
            )
        metrics.append(RelationTypeMetrics(relation=relation,
            expected_relationship_count=len(source_items),
            scorable_expected_relationship_count=len(scorable_source_ids),
            unscorable_expected_relationship_count=len(source_items) - len(scorable_source_ids),
            observed_relationship_count=observed_count,
            scorable_observed_relationship_count=scorable_observed_count,
            exact_relationship_count=exact_scorable_count,
            unmatched_observed_relationship_count=unmatched_count,
            expected_token_count=expected_tokens, observed_token_count=observed_tokens,
            matched_token_count=matched_tokens,
            precision=exact_scorable_count / scorable_observed_count
                if all_expected_scorable and scorable_observed_count else None,
            recall=exact_scorable_count / len(scorable_source_ids)
                if all_expected_scorable and scorable_source_ids else None,
            token_precision=matched_tokens / observed_tokens if observed_tokens else None,
            token_recall=matched_tokens / expected_tokens if expected_tokens else None))
    return tuple(metrics)


def compare_structures(
    entry_id: str, source_root: SourceExpressionNode, geometry: GeometryReconstruction
) -> ReconstructionComparison:
    nodes = tuple(_walk(source_root))
    source = Counter()
    source["fraction"] = sum(node.kind == "fraction" for node in nodes)
    source["radical"] = sum(node.kind == "radical" for node in nodes)
    source["superscript"] = sum(node.kind == "script" and "^" in node.value for node in nodes)
    source["subscript"] = sum(node.kind == "script" and "_" in node.value for node in nodes)
    source["matrix_region"] = sum(node.kind == "environment" and
        any(name in node.value for name in ("matrix", "array", "cases", "aligned")) for node in nodes)
    observed_candidates = Counter(candidate.relation for candidate in geometry.candidates)
    source_features = tuple(StructuralFeatureCount(feature=name, count=count)
        for name, count in sorted(source.items()) if count)
    candidate_features = tuple(StructuralFeatureCount(feature=name, count=count)
        for name, count in sorted(observed_candidates.items()) if count)
    candidate_names = {"fraction": "fraction_bar", "radical": "radical_sign",
        "superscript": "superscript", "subscript": "subscript"}
    matched_features = tuple(feature for feature, count in source.items()
        if count and observed_candidates.get(candidate_names.get(feature, feature), 0))
    missing_features = tuple(f"{feature}:{count}" for feature, count in source.items()
        if count and not observed_candidates.get(candidate_names.get(feature, feature), 0))
    extra_candidates = tuple(feature for feature, count in observed_candidates.items()
        if count and feature not in set(candidate_names.values()))

    expected = _expected_relations(source_root)
    validations_by_source: dict[int, RelationshipValidation] = {}
    used_observed: set[int] = set()
    for relation_type in sorted({item.relation for item in expected}):
        source_indices = [index for index, item in enumerate(expected) if item.relation == relation_type]
        observed_indices = [index for index, item in enumerate(geometry.relations) if item.relation == relation_type]
        trial = [[_validate_relation(expected[source_index], geometry.relations[observed_index],
                    observed_index, geometry) for observed_index in observed_indices]
            for source_index in source_indices]
        assignment = _maximum_weight_assignment([[_matching_weight(item) for item in row] for row in trial])
        for local_source, local_observed in assignment.items():
            source_index, observed_index = source_indices[local_source], observed_indices[local_observed]
            validations_by_source[source_index] = trial[local_source][local_observed]
            used_observed.add(observed_index)
    validations = [validations_by_source[index] if index in validations_by_source
        else _validate_relation(item, None, None, geometry) for index, item in enumerate(expected)]
    extras = tuple(f"{item.relation}:{index}" for index, item in enumerate(geometry.relations)
        if index not in used_observed)
    exact_count = sum(item.status == "exact" for item in validations)
    partial_count = sum(item.status == "partial" for item in validations)
    unresolved = tuple(f"{item.relation}:{item.source_node_id}" for item in validations
        if item.status in {"unresolved", "unscorable"})
    matched = tuple(f"{item.relation}:{item.source_node_id}" for item in validations if item.status == "exact")

    expected_chars = observed_chars = matched_chars = 0
    for validation in validations:
        for operand in validation.operands:
            if operand.expected_text is not None:
                expected_chars += len(operand.expected_tokens)
                observed_chars += len(operand.observed_text)
                matched_chars += operand.matched_characters
    precision = matched_chars / observed_chars if observed_chars else (1.0 if not expected_chars else 0.0)
    recall = matched_chars / expected_chars if expected_chars else None
    comparable = bool(expected) and any(operand.expected_text is not None
        for item in validations for operand in item.operands)
    containment = _build_containment(expected, geometry)
    matched_containment, missing_containment, extra_containment = _containment_validation(
        expected, validations, containment
    )
    expected_containment_count = len(matched_containment) + len(missing_containment)
    containment_status: Literal["exact", "mismatch", "not_applicable"] = (
        "not_applicable" if expected_containment_count == 0 and not extra_containment
        else "exact" if not missing_containment and not extra_containment
        else "mismatch"
    )
    all_exact = (comparable and all(item.status == "exact" for item in validations)
        and not extras and containment_status != "mismatch")
    status: Literal["not_comparable", "relationship_match", "partial_relationship_match", "relationship_mismatch"] = (
        "not_comparable" if not comparable else "relationship_match" if all_exact
        else "partial_relationship_match" if exact_count + partial_count else "relationship_mismatch")

    ownership, unassigned, multiply, incorrect, invalid = _ownership_audit(geometry, validations)
    per_type = _relation_type_metrics(expected, validations, geometry, used_observed)
    accounted = len(ownership)
    return ReconstructionComparison(entry_id=entry_id, source_features=source_features,
        observed_candidates=candidate_features, matched_features=matched_features,
        missing_features=missing_features, extra_candidates=extra_candidates,
        matched_relationships=matched, unresolved_relationships=unresolved,
        extra_relationships=extras, relationship_validations=tuple(validations),
        containment_edges=containment, matched_containment_edges=matched_containment,
        missing_containment_edges=missing_containment, extra_containment_edges=extra_containment,
        containment_status=containment_status, glyph_ownership=ownership,
        unassigned_glyph_indices=unassigned, multiply_assigned_glyph_indices=multiply,
        incorrectly_assigned_glyph_indices=incorrect, invalid_glyph_references=invalid,
        glyph_count=len(geometry.glyphs), accounted_glyph_count=accounted,
        ownership_accounting_complete=(accounted == len(geometry.glyphs)
            and tuple(item.glyph_index for item in ownership) == tuple(range(len(geometry.glyphs)))
            and not invalid),
        end_to_end_glyph_accounting_complete=(
            geometry.observation_accounting_complete
            and accounted == len(geometry.glyphs)
            and tuple(item.glyph_index for item in ownership) == tuple(range(len(geometry.glyphs)))
            and not invalid
        ),
        relation_type_metrics=per_type, validation_precision=precision,
        validation_recall=recall, exact_relationship_count=exact_count,
        expected_relationship_count=len(expected), extra_observed_relationship_count=len(extras),
        status=status, notes=(
            "Every observed glyph receives one terminal ownership disposition; independent defect flags may overlap.",
            "Nested parent/child relation overlap is permitted only when supported by source-AST ancestry; observed containment uses strict glyph-set inclusion.",
            "Unassigned means not referenced by a supported reconstructed operand or anchor, not that the glyph is absent from the PDF observation stream.",
            "Incorrect assignment is measured against the limited source visible-character projection; unsupported operands remain unscorable.",
            "Per-relation precision/recall count only exact relationships; token_precision/token_recall are character-multiset metrics over the supported source projection.",
            "Strict per-relation metrics are undefined when any expected relationship of that type is unscorable.",
            "Unmapped commands, environments, image-only content and unsupported notation remain unscorable rather than being guessed.",
        ))
