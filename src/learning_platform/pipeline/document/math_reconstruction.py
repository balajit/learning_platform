"""Additive serialization and outcome contract for mathematical reconstruction.

This module deliberately delegates parsing and LaTeX rendering to
``math_helper``. It records what the existing parser observed without treating
fallback text or a nonempty projection as structural success.
"""

from __future__ import annotations

import html
import json
import re
import unicodedata
from dataclasses import dataclass
from enum import StrEnum
from xml.etree import ElementTree

from learning_platform.pipeline.document.math_helper import (
    MathNode,
    MathToken,
    parse_equation,
    symbol_spec,
)


class MathReconstructionStatus(StrEnum):
    """Explicit outcomes for one mathematical reconstruction attempt."""

    RECONSTRUCTED = "reconstructed"
    RECONSTRUCTED_WITH_WARNINGS = "reconstructed_with_warnings"
    PARTIALLY_RECONSTRUCTED = "partially_reconstructed"
    PRESERVED_UNRESOLVED = "preserved_unresolved"
    UNRESOLVED = "unresolved"
    UNSUPPORTED = "unsupported"
    EXTRACTION_FAILURE = "extraction_failure"


_STATUS_VALUES = frozenset(status.value for status in MathReconstructionStatus)
_RENDERING_STATUS_VALUES = frozenset({"rendered", "unavailable", "invalid_output"})
_PHYSICS_UNITS = frozenset(
    {
        "A",
        "Hz",
        "J",
        "K",
        "N",
        "Pa",
        "V",
        "W",
        "cd",
        "g",
        "h",
        "kg",
        "m",
        "min",
        "mol",
        "rad",
        "s",
        "sr",
        "T",
        "Ω",
        "μm",
    }
)


def _unknown_symbol_diagnostics(tokens: tuple[MathToken, ...]) -> tuple[str, ...]:
    """Identify unregistered Unicode symbols/marks without dropping them."""
    unknown: list[str] = []
    for token in tokens:
        for glyph in token.text or "":
            if (
                glyph.isspace()
                or glyph.isalnum()
                or symbol_spec(glyph) is not None
                or unicodedata.category(glyph)[0] not in {"M", "S"}
            ):
                continue
            if glyph not in unknown:
                unknown.append(glyph)
    return tuple(unknown)


_UNSUPPORTED_GLYPHS = frozenset({"∬", "∭", "∮", "∐"})


@dataclass(frozen=True, slots=True)
class MathResourceLimits:
    """Optional reconstruction budgets with explicit fail-closed outcomes."""

    max_tokens: int | None = None
    max_nodes: int | None = None
    max_nesting: int | None = None
    max_matrix_rows: int | None = None
    max_matrix_columns: int | None = None
    max_render_input: int | None = None

    def __post_init__(self) -> None:
        for name in self.__dataclass_fields__:
            value = getattr(self, name)
            if value is not None and value < 0:
                raise ValueError(f"{name} must be non-negative")


@dataclass(frozen=True, slots=True)
class PhysicsExpressionProfile:
    """Additive physics hints derived only from observed expression evidence."""

    unit_bearing: bool = False
    vector_hint: bool = False
    tensor_hint: bool = False
    uncertainty: bool = False
    equation_group: str | None = None
    evidence: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {
            "unit_bearing": self.unit_bearing,
            "vector_hint": self.vector_hint,
            "tensor_hint": self.tensor_hint,
            "uncertainty": self.uncertainty,
            "equation_group": self.equation_group,
            "evidence": list(self.evidence),
        }


def validate_latex_projection(latex: str) -> dict[str, object]:
    """Perform bounded, non-executing validation of generated LaTeX syntax."""
    value = str(latex or "")
    environment_events, environment_error = _latex_environment_events(value)
    if environment_error is not None:
        return {"status": "invalid", "diagnostics": [environment_error]}
    depth = 0
    for character in value:
        if character == "{":
            depth += 1
        elif character == "}":
            depth -= 1
            if depth < 0:
                return {"status": "invalid", "diagnostics": ["unbalanced-braces"]}
    if depth:
        return {"status": "invalid", "diagnostics": ["unbalanced-braces"]}
    if any(ord(character) < 32 and character not in "\t\n" for character in value):
        return {"status": "invalid", "diagnostics": ["control-character"]}
    allowed_commands = {
        "bar",
        "begin",
        "cancel",
        "cdot",
        "circ",
        "div",
        "equiv",
        "end",
        "frac",
        "in",
        "infty",
        "land",
        "le",
        "leftrightarrow",
        "leftrightharpoons",
        "lim",
        "longleftrightarrow",
        "longrightarrow",
        "lor",
        "neq",
        "perp",
        "pm",
        "prod",
        "propto",
        "prime",
        "Rightarrow",
        "sqrt",
        "subset",
        "subseteq",
        "supset",
        "supseteq",
        "tag",
        "times",
        "to",
        "vec",
        "ge",
        "approx",
        "forall",
        "exists",
        "int",
        "sum",
        "rightarrows",
        "rightleftarrows",
        "rightleftharpoons",
        "sin",
        "cos",
        "tan",
        "sec",
        "csc",
        "cot",
        "log",
        "ln",
    }
    commands = set(re.findall(r"(?<!\\)\\([A-Za-z]+)", value))
    unsupported = []
    for command in sorted(commands):
        if command in allowed_commands:
            continue
        if command.startswith("cdot") and command[len("cdot") :].isalpha():
            continue
        unsupported.append(command)
    if unsupported:
        return {
            "status": "invalid",
            "diagnostics": [f"unsupported-command:{item}" for item in unsupported],
        }
    allowed_environments = {"aligned", "cases", "matrix", "vmatrix", "system"}
    if any(name not in allowed_environments for _, name in environment_events):
        return {"status": "invalid", "diagnostics": ["unsupported-environment"]}
    stack: list[str] = []
    for event, name in environment_events:
        if event == "begin":
            stack.append(name)
        elif not stack or stack.pop() != name:
            return {"status": "invalid", "diagnostics": ["unbalanced-environment"]}
    if stack:
        return {"status": "invalid", "diagnostics": ["unbalanced-environment"]}
    return {"status": "valid", "diagnostics": []}


def _latex_environment_events(
    value: str,
) -> tuple[list[tuple[str, str]], str | None]:
    """Tokenize begin/end commands before validating their arguments.

    A command-shaped ``\\begin`` or ``\\end`` is never allowed to disappear
    merely because its argument is malformed. This scanner is intentionally
    bounded and non-executing; it validates syntax only.
    """
    events: list[tuple[str, str]] = []
    command_re = re.compile(r"(?<!\\)\\(begin|end)\b")
    cursor = 0
    for match in command_re.finditer(value):
        if match.start() < cursor:
            continue
        index = match.end()
        while index < len(value) and value[index].isspace():
            index += 1
        if index >= len(value) or value[index] != "{":
            return [], f"malformed-environment:{match.group(1)}"
        close = value.find("}", index + 1)
        if close < 0:
            return [], f"malformed-environment:{match.group(1)}"
        name = value[index + 1 : close]
        if not name or not re.fullmatch(r"[A-Za-z][A-Za-z0-9*_-]*", name):
            return [], "malformed-environment-name"
        after = close + 1
        if after < len(value) and value[after] == "{":
            return [], "malformed-environment-extra-argument"
        events.append((match.group(1), name))
        cursor = after
    return events, None


def validate_mathml_projection(mathml: str | None) -> dict[str, object]:
    """Validate that a non-null bounded MathML projection is well-formed XML."""
    if mathml is None:
        return {"status": "unavailable", "diagnostics": []}
    try:
        ElementTree.fromstring(mathml)
    except ElementTree.ParseError:
        return {"status": "invalid", "diagnostics": ["malformed-xml"]}
    return {"status": "valid", "diagnostics": []}


def project_mathml(node: MathNode | None) -> str | None:
    """Project a bounded generic-node subset to MathML without claiming parity."""
    if node is None:
        return None
    if node.kind == "atom":
        text = html.escape(node.text or "")
        tag = "mn" if text.replace(".", "", 1).isdigit() else "mi"
        return f"<{tag}>{text}</{tag}>"
    if node.kind == "rel" and len(node.kids) == 2:
        left = project_mathml(node.kids[0])
        right = project_mathml(node.kids[1])
        if left is None or right is None:
            return None
        return f"<mrow>{left}<mo>{html.escape(node.text)}</mo>{right}</mrow>"
    if node.kind == "frac" and len(node.kids) == 2:
        numerator = project_mathml(node.kids[0])
        denominator = project_mathml(node.kids[1])
        if numerator is None or denominator is None:
            return None
        return f"<mfrac>{numerator}{denominator}</mfrac>"
    if node.kind in {"sup", "sub"} and len(node.kids) == 2:
        tag = "msup" if node.kind == "sup" else "msub"
        base = project_mathml(node.kids[0])
        script = project_mathml(node.kids[1])
        if base is None or script is None:
            return None
        return f"<{tag}>{base}{script}</{tag}>"
    if node.kind == "sqrt" and node.kids:
        radicand = project_mathml(node.kids[0])
        return f"<msqrt>{radicand}</msqrt>" if radicand is not None else None
    if node.kind in {"mul", "add", "group", "term"}:
        children = node.kids
        if node.kind == "term" and node.text:
            children = [MathNode(kind="atom", text=node.text), *children]
        projected = [project_mathml(child) for child in children]
        return (
            "<mrow>" + "".join(projected) + "</mrow>"
            if all(item is not None for item in projected)
            else None
        )
    if node.kind in {"vec", "bar"} and node.kids:
        accent = "⃗" if node.kind == "vec" else "¯"
        base = project_mathml(node.kids[0])
        return f"<mover>{base}<mo>{accent}</mo></mover>" if base is not None else None
    return None


def _walk_nodes(node: MathNode | None):
    if node is None:
        return
    yield node
    children = list(node.kids)
    children.extend(child for row in node.matrix_rows for child in row)
    children.extend(child for pair in node.pairs for child in pair)
    children.extend(child for child in (node.body, node.lower, node.upper) if child is not None)
    for child in children:
        yield from _walk_nodes(child)


def classify_physics_expression(
    tokens: tuple[MathToken, ...] | list[MathToken],
    node: MathNode | None,
) -> PhysicsExpressionProfile:
    """Classify observed physics hints without asserting scientific correctness."""
    token_tuple = tuple(tokens)
    texts = tuple((token.text or "").strip() for token in token_tuple)
    vector_hint = any(item.kind == "vec" for item in _walk_nodes(node)) or any(
        text.endswith("\u20d7") for text in texts
    )
    tensor_hint = any(item.kind == "tensor" for item in _walk_nodes(node)) or any(
        token.role_kind == "tensor" for token in token_tuple
    )
    uncertainty = any("±" in text or "\\pm" in text for text in texts)
    unit_bearing = any(
        text in _PHYSICS_UNITS
        and any(
            index > 0 and any(char.isdigit() for char in texts[index - 1])
            for index, candidate in enumerate(texts)
            if candidate == text
        )
        for text in texts
    )
    equation_group = "relation" if any(item.kind == "rel" for item in _walk_nodes(node)) else None
    evidence = []
    if unit_bearing:
        evidence.append("observed-unit-token")
    if vector_hint:
        evidence.append("observed-vector-notation")
    if tensor_hint:
        evidence.append("observed-tensor-notation")
    if uncertainty:
        evidence.append("observed-uncertainty-notation")
    if equation_group is not None:
        evidence.append("observed-equation-relation")
    return PhysicsExpressionProfile(
        unit_bearing=unit_bearing,
        vector_hint=vector_hint,
        tensor_hint=tensor_hint,
        uncertainty=uncertainty,
        equation_group=equation_group,
        evidence=tuple(evidence),
    )


def _resource_findings(
    tokens: tuple[MathToken, ...],
    node: MathNode | None,
    rendered: str,
    limits: MathResourceLimits | None,
) -> tuple[str, ...]:
    if limits is None:
        return ()
    findings: list[str] = []
    node_list = tuple(_walk_nodes(node))
    if limits.max_tokens is not None and len(tokens) > limits.max_tokens:
        findings.append("math_token_limit_exceeded")
    if limits.max_nodes is not None and len(node_list) > limits.max_nodes:
        findings.append("math_node_limit_exceeded")
    if (
        limits.max_nesting is not None
        and node is not None
        and _node_depth(node) > limits.max_nesting
    ):
        findings.append("math_nesting_limit_exceeded")
    for item in node_list:
        if item.kind != "matrix":
            continue
        rows = len(item.matrix_rows)
        columns = max((len(row) for row in item.matrix_rows), default=0)
        if limits.max_matrix_rows is not None and rows > limits.max_matrix_rows:
            findings.append("math_matrix_row_limit_exceeded")
        if limits.max_matrix_columns is not None and columns > limits.max_matrix_columns:
            findings.append("math_matrix_column_limit_exceeded")
    if limits.max_render_input is not None and len(rendered) > limits.max_render_input:
        findings.append("math_render_input_limit_exceeded")
    return tuple(findings)


def _ordered_unique(values) -> tuple[str, ...]:
    result: list[str] = []
    for value in values or ():
        if value is not None and value not in result:
            result.append(str(value))
    return tuple(result)


def _json_value(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(key): _json_value(value[key]) for key in sorted(value, key=str)}
    if isinstance(value, (tuple, list)):
        return [_json_value(item) for item in value]
    return None


def _token_ownership(tokens: tuple[MathToken, ...]) -> tuple[dict[str, object], ...]:
    return tuple(
        {
            "bound_to": token.bound_to,
            "claimed_by": _json_value(token.claimed_by),
            "group": token.group,
            "token_index": index,
        }
        for index, token in enumerate(tokens)
    )


def _box(token: MathToken) -> tuple[float, float, float, float]:
    try:
        return tuple(float(value) for value in token.bbox)
    except (TypeError, ValueError):
        return (0.0, 0.0, 0.0, 0.0)


def _text_matches(node_text: str, token_text: str, kind: str) -> bool:
    node_text = (node_text or "").strip()
    token_text = (token_text or "").strip()
    if node_text == token_text:
        return True
    if kind == "vec" and token_text.endswith("\u20d7"):
        return node_text == token_text[:-1]
    if kind == "bar" and token_text.endswith("\u0304"):
        return node_text == token_text[:-1]
    if kind == "sqrt" and token_text.startswith("√"):
        return node_text == token_text[1:].strip()
    return False


def _annotate_tree(node: MathNode, tokens: tuple[MathToken, ...]) -> tuple[int, ...]:
    """Attach deterministic token ownership and source facts to a parsed tree."""
    cursor = [0]
    used: set[int] = set()

    def find(text: str, kind: str) -> tuple[int, ...]:
        candidates = list(range(cursor[0], len(tokens))) + list(range(0, cursor[0]))
        for index in candidates:
            if index in used:
                continue
            if _text_matches(text, tokens[index].text, kind):
                used.add(index)
                cursor[0] = max(cursor[0], index + 1)
                return (index,)
        return ()

    def visit(current: MathNode) -> tuple[int, ...]:
        indexes: list[int] = []
        if current.kind in {"rel", "term"} and current.text:
            indexes.extend(find(current.text, current.kind))
        if current.kind == "atom":
            indexes.extend(find(current.text, current.kind))
        if current.kind == "matrix":
            for index, token in enumerate(tokens):
                if index in used or (token.text or "").strip() not in "[],;":
                    continue
                used.add(index)
                indexes.append(index)
        if current.kind in {"cases", "system"}:
            for index, token in enumerate(tokens):
                if index in used or (token.text or "").strip() not in "{}:;":
                    continue
                used.add(index)
                indexes.append(index)
        if current.kind in {"system", "multiline"}:
            for operator in current.alignment_operators:
                indexes.extend(find(operator, "rel"))
        operator_glyph = {
            "integral": "∫",
            "sum": "∑",
            "prod": "∏",
            "limit": "lim",
        }.get(current.kind)
        if operator_glyph:
            indexes.extend(find(operator_glyph, current.kind))
        nested_children = list(current.kids)
        nested_children.extend(child for row in current.matrix_rows for child in row)
        nested_children.extend(child for pair in current.pairs for child in pair)
        for child in (current.body, current.lower, current.upper):
            if child is not None:
                nested_children.append(child)
        for child in nested_children:
            indexes.extend(visit(child))
        if current.kind in {"vec", "bar", "sqrt"} and not indexes:
            indexes.extend(find(current.text, current.kind))
        indexes = sorted(set(indexes))
        current.token_indexes = tuple(indexes)
        refs = []
        boxes = []
        for index in indexes:
            token = tokens[index]
            refs.extend(token.source_references)
            boxes.append(_box(token))
        for child in nested_children:
            refs.extend(child.source_references)
            if child.bbox is not None:
                boxes.append(tuple(child.bbox))
        current.source_references = _ordered_unique(refs)
        if boxes:
            current.bbox = (
                min(box[0] for box in boxes),
                min(box[1] for box in boxes),
                max(box[2] for box in boxes),
                max(box[3] for box in boxes),
            )
        current.inference = "observed" if indexes else "inferred"
        return tuple(indexes)

    return visit(node)


def _deduplicated_indexes(tokens: tuple[MathToken, ...]) -> tuple[int, ...]:
    seen: set[tuple[object, ...]] = set()
    excluded: list[int] = []
    for index, token in enumerate(tokens):
        try:
            key = (
                (token.text or "").strip(),
                tuple(round(float(value), 6) for value in token.bbox),
            )
        except (TypeError, ValueError):
            continue
        if key[0] and key in seen:
            excluded.append(index)
        seen.add(key)
    return tuple(excluded)


def _node_depth(node: MathNode) -> int:
    """Return structural depth across every MathNode child container."""
    children = list(node.kids)
    children.extend(child for row in node.matrix_rows for child in row)
    children.extend(child for pair in node.pairs for child in pair)
    children.extend(child for child in (node.body, node.lower, node.upper) if child is not None)
    if not children:
        return 1
    return 1 + max(_node_depth(child) for child in children)


@dataclass(frozen=True, slots=True)
class MathReconstructionResult:
    """Serializable reconstruction result with explicit uncertainty."""

    status: str
    node: MathNode | None = None
    latex: str = ""
    fallback_text: str = ""
    warnings: tuple[str, ...] = ()
    unsupported_constructs: tuple[str, ...] = ()
    diagnostics: tuple[str, ...] = ()
    source_references: tuple[str, ...] = ()
    transformation_ids: tuple[str, ...] = ()
    tokens: tuple[dict[str, object], ...] = ()
    token_ownership: tuple[dict[str, object], ...] = ()
    token_dispositions: tuple[dict[str, object], ...] = ()
    accounting: dict[str, object] | None = None
    expression_schema_version: str = "1"
    domain_classification: str = "unknown_scientific_expression"
    domain_evidence: tuple[str, ...] = ()
    physics_profile: dict[str, object] | None = None
    chemistry_profile: dict[str, object] | None = None
    renderer_validation: dict[str, object] | None = None
    mathml_projection: str | None = None
    mathml_validation: dict[str, object] | None = None
    rendering_status: str = "unavailable"
    renderer_version: str = "math-helper-v1"

    def __post_init__(self) -> None:
        if self.status not in _STATUS_VALUES:
            raise ValueError(f"unsupported math reconstruction status: {self.status!r}")
        if self.rendering_status not in _RENDERING_STATUS_VALUES:
            raise ValueError(f"unsupported rendering status: {self.rendering_status!r}")
        if (
            self.status
            in {
                MathReconstructionStatus.UNSUPPORTED.value,
                MathReconstructionStatus.UNRESOLVED.value,
                MathReconstructionStatus.PRESERVED_UNRESOLVED.value,
                MathReconstructionStatus.EXTRACTION_FAILURE.value,
            }
            and self.rendering_status == "rendered"
        ):
            raise ValueError("non-success reconstruction cannot be rendered-success")
        object.__setattr__(self, "warnings", _ordered_unique(self.warnings))
        object.__setattr__(
            self, "unsupported_constructs", _ordered_unique(self.unsupported_constructs)
        )
        object.__setattr__(self, "diagnostics", _ordered_unique(self.diagnostics))
        object.__setattr__(self, "source_references", _ordered_unique(self.source_references))
        object.__setattr__(self, "transformation_ids", _ordered_unique(self.transformation_ids))
        object.__setattr__(self, "domain_evidence", _ordered_unique(self.domain_evidence))
        if self.physics_profile is not None:
            object.__setattr__(self, "physics_profile", _json_value(self.physics_profile))

    def to_dict(self) -> dict[str, object]:
        """Return deterministic, JSON-compatible reconstruction evidence."""
        result = {
            "diagnostics": list(self.diagnostics),
            "fallback_text": self.fallback_text,
            "latex": self.latex,
            "node": self.node.to_dict() if self.node is not None else None,
            "source_references": list(self.source_references),
            "status": self.status,
            "token_ownership": [dict(row) for row in self.token_ownership],
            "token_dispositions": [dict(row) for row in self.token_dispositions],
            "tokens": [dict(token) for token in self.tokens],
            "transformation_ids": list(self.transformation_ids),
            "unsupported_constructs": list(self.unsupported_constructs),
            "warnings": list(self.warnings),
            "expression_schema_version": self.expression_schema_version,
            "domain_classification": self.domain_classification,
            "domain_evidence": list(self.domain_evidence),
            "physics_profile": _json_value(self.physics_profile or {}),
            "chemistry_profile": _json_value(self.chemistry_profile or {}),
            "renderer_validation": _json_value(self.renderer_validation or {}),
            "mathml_projection": self.mathml_projection,
            "mathml_validation": _json_value(self.mathml_validation or {}),
            "rendering_status": self.rendering_status,
            "renderer_version": self.renderer_version,
        }
        result["accounting"] = _json_value(self.accounting or {})
        return result

    def to_json(self) -> str:
        """Return canonical JSON suitable for stable evidence comparisons."""
        return json.dumps(
            self.to_dict(), ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )


def reconstruct_equation(
    tokens: list[MathToken] | tuple[MathToken, ...],
    bars=(),
    *,
    fallback_text: str = "",
    status: str | MathReconstructionStatus | None = None,
    warnings=(),
    unsupported_constructs=(),
    diagnostics=(),
    source_references=(),
    transformation_ids=(),
    max_depth: int | None = None,
    resource_limits: MathResourceLimits | None = None,
) -> MathReconstructionResult:
    """Parse once and retain an explicit outcome plus source ownership.

    ``status`` is an analyst/provider assertion for cases such as unsupported
    constructs or extraction failure. Without one, this function derives only
    the narrow statuses supported by the existing parser result.
    """
    token_tuple = tuple(tokens)
    duplicate_indexes = set(_deduplicated_indexes(token_tuple))
    requested_status = status.value if isinstance(status, MathReconstructionStatus) else status
    if requested_status is None:
        unknown_symbols = _unknown_symbol_diagnostics(token_tuple)
        if unknown_symbols:
            requested_status = MathReconstructionStatus.UNSUPPORTED.value
            unsupported_constructs = (*unsupported_constructs, *unknown_symbols)
            diagnostics = (*diagnostics, "unknown-symbol")
        unsupported = sorted(
            {
                glyph
                for token in token_tuple
                for glyph in (token.text or "")
                if glyph in _UNSUPPORTED_GLYPHS
            }
        )
        if unsupported:
            requested_status = MathReconstructionStatus.UNSUPPORTED.value
            unsupported_constructs = (*unsupported_constructs, *unsupported)
            diagnostics = (*diagnostics, "unsupported-advanced-glyph")
    if requested_status in {
        MathReconstructionStatus.EXTRACTION_FAILURE.value,
        MathReconstructionStatus.UNSUPPORTED.value,
        MathReconstructionStatus.UNRESOLVED.value,
        MathReconstructionStatus.PRESERVED_UNRESOLVED.value,
    }:
        node = None
    else:
        try:
            node = parse_equation(list(token_tuple), bars=bars)
        except Exception as exc:  # noqa: BLE001 - preserve parser failure explicitly
            node = None
            requested_status = MathReconstructionStatus.EXTRACTION_FAILURE.value
            diagnostics = (*diagnostics, type(exc).__name__)
    if node is not None and max_depth is not None and _node_depth(node) > max_depth:
        diagnostics = (*diagnostics, "math_depth_limit_exceeded")
        node = None
        if requested_status not in {
            MathReconstructionStatus.EXTRACTION_FAILURE.value,
            MathReconstructionStatus.UNSUPPORTED.value,
        }:
            requested_status = MathReconstructionStatus.PRESERVED_UNRESOLVED.value
    resource_rejected = False
    resource_findings = _resource_findings(token_tuple, node, "", resource_limits)
    if resource_findings:
        resource_rejected = True
        diagnostics = (*diagnostics, *resource_findings)
        node = None
        if requested_status not in {
            MathReconstructionStatus.EXTRACTION_FAILURE.value,
            MathReconstructionStatus.UNSUPPORTED.value,
        }:
            requested_status = MathReconstructionStatus.PRESERVED_UNRESOLVED.value
    if node is not None:
        structural_findings = node.validate_structure()
        if structural_findings:
            diagnostics = (*diagnostics, *structural_findings)
            node = None
            if requested_status not in {
                MathReconstructionStatus.EXTRACTION_FAILURE.value,
                MathReconstructionStatus.UNSUPPORTED.value,
            }:
                requested_status = MathReconstructionStatus.PRESERVED_UNRESOLVED.value

    rendered_latex = node.to_latex() if node is not None else ""
    renderer_validation = validate_latex_projection(rendered_latex)
    mathml_projection = project_mathml(node)
    mathml_validation = validate_mathml_projection(mathml_projection)
    if renderer_validation["status"] != "valid" and node is not None:
        diagnostics = (*diagnostics, *renderer_validation["diagnostics"])
        node = None
        rendered_latex = ""
        mathml_projection = None
        mathml_validation = validate_mathml_projection(None)
        if requested_status not in {
            MathReconstructionStatus.EXTRACTION_FAILURE.value,
            MathReconstructionStatus.UNSUPPORTED.value,
        }:
            requested_status = MathReconstructionStatus.PRESERVED_UNRESOLVED.value
    render_findings = _resource_findings(token_tuple, node, rendered_latex, resource_limits)
    if render_findings:
        resource_rejected = True
        diagnostics = (*diagnostics, *render_findings)
        node = None
        rendered_latex = ""
        mathml_projection = None
        mathml_validation = validate_mathml_projection(None)
        renderer_validation = {
            "status": "invalid",
            "diagnostics": list(render_findings),
        }
        if requested_status not in {
            MathReconstructionStatus.EXTRACTION_FAILURE.value,
            MathReconstructionStatus.UNSUPPORTED.value,
        }:
            requested_status = MathReconstructionStatus.PRESERVED_UNRESOLVED.value

    if resource_rejected:
        renderer_validation = {
            "status": "invalid",
            "diagnostics": list(resource_findings or render_findings),
        }
        mathml_projection = None
        mathml_validation = validate_mathml_projection(None)
    elif node is None and renderer_validation["status"] == "valid":
        renderer_validation = {"status": "unavailable", "diagnostics": []}

    represented_indexes: tuple[int, ...] = ()
    if node is not None:
        represented_indexes = _annotate_tree(node, token_tuple)
    represented = set(represented_indexes)
    excluded = set(duplicate_indexes)
    for index, token in enumerate(token_tuple):
        if not (token.text or "").strip():
            excluded.add(index)
    unresolved = set(range(len(token_tuple))) - represented - excluded
    token_dispositions = tuple(
        {
            "token_index": index,
            "disposition": (
                "represented"
                if index in represented
                else "excluded"
                if index in excluded
                else "unresolved"
            ),
            "reason": (
                "parser_node_ownership"
                if index in represented
                else "duplicate_or_whitespace"
                if index in excluded
                else "no_parser_node_owner"
            ),
        }
        for index in range(len(token_tuple))
    )
    accounting = {
        "input": list(range(len(token_tuple))),
        "represented": sorted(represented),
        "excluded": sorted(excluded),
        "unresolved": sorted(unresolved),
        "partition_valid": not (
            represented & excluded or represented & unresolved or excluded & unresolved
        ),
    }
    if unresolved and requested_status is None:
        warnings = (*warnings, "unresolved-token-ownership")
    if requested_status is None:
        if node is None:
            result_status = MathReconstructionStatus.PRESERVED_UNRESOLVED.value
        elif unresolved:
            result_status = MathReconstructionStatus.PARTIALLY_RECONSTRUCTED.value
        elif warnings:
            result_status = MathReconstructionStatus.RECONSTRUCTED_WITH_WARNINGS.value
        else:
            result_status = MathReconstructionStatus.RECONSTRUCTED.value
    else:
        result_status = requested_status

    refs = _ordered_unique(
        (*source_references, *(ref for token in token_tuple for ref in token.source_references))
    )
    transforms = _ordered_unique(
        (
            *transformation_ids,
            *(item for token in token_tuple for item in token.transformation_ids),
        )
    )
    serialized_tokens = tuple(token.to_dict(index) for index, token in enumerate(token_tuple))
    return MathReconstructionResult(
        status=result_status,
        node=node,
        latex=rendered_latex,
        fallback_text=fallback_text,
        warnings=tuple(warnings),
        unsupported_constructs=tuple(unsupported_constructs),
        diagnostics=tuple(diagnostics),
        source_references=refs,
        transformation_ids=transforms,
        tokens=serialized_tokens,
        token_ownership=_token_ownership(token_tuple),
        token_dispositions=token_dispositions,
        accounting=accounting,
        physics_profile=classify_physics_expression(token_tuple, node).to_dict(),
        renderer_validation=renderer_validation,
        mathml_projection=mathml_projection,
        mathml_validation=mathml_validation,
        rendering_status=(
            "rendered" if node is not None and bool(rendered_latex) else "unavailable"
        ),
    )


__all__ = [
    "MathResourceLimits",
    "PhysicsExpressionProfile",
    "MathReconstructionResult",
    "MathReconstructionStatus",
    "classify_physics_expression",
    "project_mathml",
    "reconstruct_equation",
    "validate_latex_projection",
]
