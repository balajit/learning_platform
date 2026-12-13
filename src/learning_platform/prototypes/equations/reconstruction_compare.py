"""Validate source AST operand ownership against PDF glyph ownership.

Metrics are character-multiset precision/recall within supported operand text,
not semantic equivalence. Unsupported source constructs remain unscorable.
"""
from __future__ import annotations

import unicodedata
from collections import Counter
from dataclasses import dataclass
from typing import Iterator

from learning_platform.prototypes.equations.reconstruction_models import (
    GeometryReconstruction, LayoutRelation, OperandValidation,
    ReconstructionComparison, RelationshipValidation, SourceExpressionNode,
    StructuralFeatureCount,
)


@dataclass(frozen=True)
class _ExpectedRelation:
    node_id: str
    relation: str
    operands: tuple[tuple[str, str | None], ...]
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


def _walk(node: SourceExpressionNode) -> Iterator[SourceExpressionNode]:
    yield node
    for child in node.children:
        yield from _walk(child)


def _source_text(node: SourceExpressionNode) -> str | None:
    """Return a conservative visible-token projection for the supported subset."""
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
    if node.kind in {"fraction", "radical", "script"}:
        values = [_source_text(child) for child in node.children]
        return None if any(value is None for value in values) else "".join(value or "" for value in values)
    return None


def _expected_relations(root: SourceExpressionNode) -> tuple[_ExpectedRelation, ...]:
    result: list[_ExpectedRelation] = []

    def visit(node: SourceExpressionNode) -> None:
        if node.kind == "fraction":
            if len(node.children) >= 2:
                result.append(_ExpectedRelation(node.node_id, "fraction", (
                    ("numerator", _source_text(node.children[0])),
                    ("denominator", _source_text(node.children[1])),
                )))
            else:
                result.append(_ExpectedRelation(node.node_id, "fraction", (), ("fraction-node-missing-operands",)))
        elif node.kind == "radical":
            if node.children:
                result.append(_ExpectedRelation(node.node_id, "radical", (
                    ("radicand", _source_text(node.children[-1])), ("anchor", "√"),
                )))
            else:
                result.append(_ExpectedRelation(node.node_id, "radical", (), ("radical-node-missing-radicand",)))
        elif node.kind == "script":
            markers = tuple(marker for marker in node.value if marker in "^_")
            if len(node.children) >= 2 and markers:
                for index, marker in enumerate(markers):
                    relation = "superscript" if marker == "^" else "subscript"
                    if index + 1 >= len(node.children):
                        result.append(_ExpectedRelation(node.node_id, relation, (),
                            ("script-marker-without-corresponding-operand",)))
                    else:
                        result.append(_ExpectedRelation(node.node_id, relation, (
                            ("base", _source_text(node.children[0])),
                            ("script", _source_text(node.children[index + 1])),
                        )))
            else:
                result.append(_ExpectedRelation(node.node_id,
                    "superscript" if "^" in node.value else "subscript", (),
                    ("script-node-missing-base-or-script",)))
        for child in node.children:
            visit(child)

    visit(root)
    return tuple(result)


def _normalize(value: str) -> str:
    return unicodedata.normalize("NFC", value).replace("−", "-").replace("∗", "*").replace("\u00a0", "")


def _observed_group_text(indices: tuple[int, ...], geometry: GeometryReconstruction) -> str:
    valid = [index for index in indices if 0 <= index < len(geometry.glyphs)]
    ordered = sorted(valid, key=lambda index: (
        geometry.glyphs[index].bbox[0], geometry.glyphs[index].bbox[1], index
    ))
    return "".join(geometry.glyphs[index].value for index in ordered)


def _operand_validation(
    role: str, expected: str | None, observed: str,
    ownership_conflicts: tuple[int, ...] = (),
) -> OperandValidation:
    observed = _normalize(observed)
    if expected is None:
        return OperandValidation(role=role, expected_text=None, observed_text=observed,
            matched_characters=0, status="unscorable",
            ownership_conflicts=ownership_conflicts,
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
    status = "exact" if exact else "partial" if matched else "mismatch"
    return OperandValidation(role=role, expected_text=expected, observed_text=observed,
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
    all_indices = [index for indices in groups.values() for index in indices]
    repeated = {index for index, count in Counter(all_indices).items() if count > 1}
    operands = []
    for role, expected_text in expected.operands:
        indices = (observed.anchor_glyph_indices if observed else ()) if role == "anchor" else groups.get(role, ())
        text = _observed_group_text(indices, geometry)
        conflicts = tuple(sorted(set(indices) & repeated))
        operands.append(_operand_validation(role, expected_text, text, conflicts))
    states = {item.status for item in operands}
    if not operands or states == {"unscorable"}:
        status = "unscorable"
    elif all(item.exact for item in operands):
        status = "exact"
    elif any(item.matched_characters for item in operands):
        status = "partial"
    else:
        status = "unresolved" if observed is None else "mismatch"
    diagnostics = list(expected.diagnostics)
    if observed is None:
        diagnostics.append("no-unmatched-pdf-layout-relation-of-this-type")
    return RelationshipValidation(source_node_id=expected.node_id,
        relation=expected.relation, observed_relation_index=observed_index,
        operands=tuple(operands), status=status, diagnostics=tuple(diagnostics))


def _score(validation: RelationshipValidation) -> tuple[int, int]:
    return (sum(item.matched_characters for item in validation.operands),
            sum(len(item.expected_text or "") for item in validation.operands))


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
    available = list(enumerate(geometry.relations))
    validations = []
    for item in expected:
        possible = [(index, relation) for index, relation in available if relation.relation == item.relation]
        if not possible:
            validations.append(_validate_relation(item, None, None, geometry))
            continue
        scored = []
        for index, relation in possible:
            trial = _validate_relation(item, relation, index, geometry)
            matched_chars, expected_chars = _score(trial)
            scored.append((matched_chars, expected_chars, -index, index, trial))
        selected = max(scored, key=lambda value: value[:3])
        selected_index, selected_validation = selected[3], selected[4]
        validations.append(selected_validation)
        available = [(index, relation) for index, relation in available if index != selected_index]

    exact_count = sum(item.status == "exact" for item in validations)
    partial_count = sum(item.status == "partial" for item in validations)
    unresolved = tuple(f"{item.relation}:{item.source_node_id}" for item in validations
        if item.status in {"unresolved", "unscorable"})
    matched = tuple(f"{item.relation}:{item.source_node_id}" for item in validations if item.status == "exact")
    extras = tuple(f"{relation.relation}:{index}" for index, relation in available)
    expected_chars = observed_chars = matched_chars = 0
    for validation in validations:
        for operand in validation.operands:
            if operand.expected_text is not None:
                expected_chars += len(operand.expected_text)
                observed_chars += len(operand.observed_text)
                matched_chars += operand.matched_characters
    precision = matched_chars / observed_chars if observed_chars else (1.0 if not expected_chars else 0.0)
    recall = matched_chars / expected_chars if expected_chars else None
    comparable = bool(expected) and any(operand.expected_text is not None
        for item in validations for operand in item.operands)
    all_exact = comparable and all(item.status == "exact" for item in validations) and not extras
    status = ("not_comparable" if not comparable else "relationship_match" if all_exact
        else "partial_relationship_match" if exact_count + partial_count else "relationship_mismatch")
    return ReconstructionComparison(entry_id=entry_id, source_features=source_features,
        observed_candidates=candidate_features, matched_features=matched_features,
        missing_features=missing_features, extra_candidates=extra_candidates,
        matched_relationships=matched, unresolved_relationships=unresolved,
        extra_relationships=extras, relationship_validations=tuple(validations),
        validation_precision=precision, validation_recall=recall,
        exact_relationship_count=exact_count, expected_relationship_count=len(expected),
        extra_observed_relationship_count=len(extras), status=status,
        notes=(
            "Operand precision/recall are character-multiset metrics over source operands that the limited LaTeX projection can represent.",
            "Exact relationship match requires exact normalized operand strings and no repeated glyph ownership across roles within a relation.",
            "Unmapped commands, environments, image-only content and unsupported notation remain unscorable rather than being guessed.",
            "Metrics do not establish semantic equivalence, full glyph recovery, or generalization beyond this corpus and notation subset.",
        ))
