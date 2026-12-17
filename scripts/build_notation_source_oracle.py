"""Build deterministic source-derived notation oracles from generated PDF inputs.

The exporter is independent of recognizer output. It preserves generation inputs,
derives source-atom inventories and unadjudicated construct candidates, and binds them only to archive-backed
P1/P2 observations. Semantic expectations remain explicitly unreviewed until a
qualified independent reviewer signs the case record.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

ORACLE_SCHEMA_VERSION = "1.2"
_TOKEN_RE = re.compile(
    r"\s+|\\[A-Za-z]+|\\.|[A-Za-z]+|\d+(?:\.\d+)?|->|<->|<=|>=|!=|==|[+*/=^_{}()\[\]<>|&%!-]|[^\s]",
    re.UNICODE,
)
_OPERATOR_SURFACES = {
    "+", "-", "*", "/", "=", "^", "_", "->", "<->", "<", ">", "<=", ">=", "!=",
    "==", "\\times", "\\cdot", "\\pm", "\\leq", "\\geq", "\\neq", "\\rightarrow",
}
_TEX_FAMILY = {
    "frac": "fraction", "dfrac": "fraction", "tfrac": "fraction", "cfrac": "fraction",
    "sqrt": "radical", "int": "integral", "iint": "integral", "iiint": "integral",
    "sum": "summation", "prod": "product", "lim": "limit", "partial": "derivative",
    "nabla": "vector_calculus", "vec": "vector_accent", "overrightarrow": "vector_accent",
    "hat": "accent", "bar": "accent", "tilde": "accent", "dot": "accent",
    "ddot": "accent", "mathbf": "bold_identifier", "mathcal": "calligraphic_identifier",
    "mathrm": "upright_identifier_or_unit", "begin": "environment",
    "rightarrow": "reaction_or_relation_arrow", "to": "limit_or_relation_arrow",
    "in": "set_membership", "notin": "set_membership",
    "times": "multiplication", "cdot": "multiplication", "pm": "signed_operator",
    "leq": "relation", "geq": "relation", "neq": "relation",
}


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _tokenize(
    text: str,
    *,
    source_kind: str,
    token_prefix: str = "",
    source_segment_id: str | None = None,
) -> list[dict[str, Any]]:
    return [
        {
            "token_id": f"{token_prefix}t{index:04d}",
            "ordinal": index,
            "surface": match.group(0),
            "start": match.start(),
            "end": match.end(),
            "offset_unit": "unicode_codepoint",
            "source_kind": source_kind,
            "source_segment_id": source_segment_id,
        }
        for index, match in enumerate(_TOKEN_RE.finditer(text), start=1)
    ]


def _token_role(surface: str, source_kind: str) -> str:
    if source_kind == "latex" and surface.startswith("\\"):
        return "tex_command"
    if surface in _OPERATOR_SURFACES:
        return "operator_or_relation"
    if surface in {"(", ")", "[", "]", "{", "}"}:
        return "delimiter"
    if re.fullmatch(r"\d+(?:\.\d+)?", surface):
        return "numeric_literal"
    if re.fullmatch(r"[A-Za-z]+", surface):
        return "identifier_candidate"
    if surface.isspace():
        return "whitespace"
    return "literal_or_unclassified_glyph"


def _source_tree(
    text: str,
    tokens: list[dict[str, Any]],
    *,
    source_kind: str,
) -> dict[str, Any]:
    """Lossless source tree with delimiter grouping and explicit lexical roles."""
    root: dict[str, Any] = {
        "node_id": "root",
        "node_type": "source_sequence",
        "source_kind": source_kind,
        "children": [],
    }
    stack = [root]
    open_to_close = {"(": ")", "[": "]", "{": "}"}
    for token in tokens:
        surface = token["surface"]
        node = {
            "node_id": token["token_id"],
            "node_type": "source_token",
            "surface": surface,
            "token_id": token["token_id"],
            "lexical_role": _token_role(surface, source_kind),
            "source_range": [token["start"], token["end"]],
        }
        if surface in open_to_close:
            group = {
                "node_id": f"group-{token['token_id']}",
                "node_type": "delimited_group",
                "open_token_id": token["token_id"],
                "close_token_id": None,
                "expected_closer": open_to_close[surface],
                "source_range": [token["start"], None],
                "children": [],
            }
            stack[-1]["children"].append(group)
            stack.append(group)
        elif surface in {")", "]", "}"}:
            if len(stack) > 1 and stack[-1].get("expected_closer") == surface:
                stack[-1]["close_token_id"] = token["token_id"]
                stack[-1]["source_range"][1] = token["end"]
                stack.pop()
            else:
                stack[-1]["children"].append({**node, "node_type": "unmatched_closer"})
        else:
            stack[-1]["children"].append(node)
    for group in stack[1:]:
        group["group_status"] = "unclosed_in_generation_source"
    return root


def _balanced_group_end(text: str, open_index: int) -> int | None:
    if open_index >= len(text) or text[open_index] != "{":
        return None
    depth = 0
    escaped = False
    for index in range(open_index, len(text)):
        char = text[index]
        if char == "{" and not escaped:
            depth += 1
        elif char == "}" and not escaped:
            depth -= 1
            if depth == 0:
                return index + 1
        if char == "\\" and not escaped:
            escaped = True
        else:
            escaped = False
    return None


def _tex_constructs(text: str) -> list[dict[str, Any]]:
    constructs: list[dict[str, Any]] = []
    command_re = re.compile(r"\\([A-Za-z]+)")
    for match in command_re.finditer(text):
        command = match.group(1)
        family = _TEX_FAMILY.get(command)
        if family is None or command == "begin":
            continue
        item: dict[str, Any] = {
            "construct_id": f"construct-{len(constructs) + 1:04d}",
            "family": family,
            "source_command": "\\" + command,
            "source_range": [match.start(), match.end()],
            "evidence_basis": "explicit_generation_source_syntax",
            "expectation_status": "source_explicit_candidate",
        }
        cursor = match.end()
        if command in {"frac", "dfrac", "tfrac", "cfrac"}:
            ranges = []
            for _ in range(2):
                while cursor < len(text) and text[cursor].isspace():
                    cursor += 1
                if cursor < len(text) and text[cursor] == "{":
                    group_end = _balanced_group_end(text, cursor)
                    if group_end is None:
                        break
                    ranges.append([cursor + 1, group_end - 1])
                    cursor = group_end
                else:
                    break
            item["component_ranges"] = (
                {"numerator": ranges[0], "denominator": ranges[1]}
                if len(ranges) == 2 else None
            )
            item["structure_status"] = "components_source_delimited" if len(ranges) == 2 else "incomplete_source_arguments"
        elif command == "sqrt":
            while cursor < len(text) and text[cursor].isspace():
                cursor += 1
            if cursor < len(text) and text[cursor] == "[":
                closing = text.find("]", cursor + 1)
                item["root_index_range"] = [cursor + 1, closing] if closing >= 0 else None
                cursor = closing + 1 if closing >= 0 else cursor
            while cursor < len(text) and text[cursor].isspace():
                cursor += 1
            group_end = _balanced_group_end(text, cursor) if cursor < len(text) else None
            item["radicand_range"] = [cursor + 1, group_end - 1] if group_end else None
            item["structure_status"] = "radicand_source_delimited" if group_end else "radicand_scope_unresolved"
        else:
            item["structure_status"] = "operator_or_marker_present; attachment_not_adjudicated"
        constructs.append(item)

    for match in re.finditer(r"\\begin\s*\{([^}]+)\}", text):
        env = match.group(1)
        family = (
            "matrix_or_array" if any(name in env for name in ("matrix", "array"))
            else "piecewise_or_cases" if env == "cases"
            else "aligned_or_multiline" if env in {"aligned", "gathered", "align", "align*"}
            else "tex_environment"
        )
        constructs.append({
            "construct_id": f"construct-{len(constructs) + 1:04d}",
            "family": family,
            "source_command": match.group(0),
            "source_range": [match.start(), match.end()],
            "evidence_basis": "explicit_generation_source_syntax",
            "expectation_status": "source_explicit_candidate",
            "structure_status": "environment_marker_present; rendered grouping requires review",
        })
    return sorted(constructs, key=lambda item: (item["source_range"][0], item["construct_id"]))


def _plain_constructs(text: str) -> list[dict[str, Any]]:
    patterns = [
        ("fraction_or_quotient", r"/"),
        ("script_attachment_candidate", r"(?<![A-Za-z])(?:[A-Za-z]+|[0-9]+)[_^](?:\{[^{}]*\}|[A-Za-z0-9]+)"),
        ("derivative", r"\b(?:d\s*\^?\s*\d*\s*[A-Za-z]+|partial\s+[A-Za-z]+)\s*/\s*(?:d|partial)\s*[A-Za-z]+"),
        ("integral", r"\bINT\b|∫"),
        ("summation", r"\bSUM\b|∑"),
        ("product", r"\bPROD\b|∏"),
        ("limit", r"\blim\b"),
        ("radical", r"\bsqrt\b|√"),
        ("vector_operation", r"\b(?:grad|curl|div)\b|∇|cross|dot"),
        ("chemical_formula_or_reaction", r"(?:\b[A-Z][a-z]?\d*){2,}|->|→"),
        ("quantity_or_unit", r"\b(?:m/s|kg|mol|deg\s*C)\b"),
    ]
    constructs = []
    for family, pattern in patterns:
        for match in re.finditer(pattern, text):
            constructs.append({
                "construct_id": f"construct-{len(constructs) + 1:04d}",
                "family": family,
                "source_surface": match.group(0),
                "source_range": [match.start(), match.end()],
                "evidence_basis": "exact_generator_text",
                "expectation_status": "source_derived_candidate",
                "structure_status": "lexical_pattern_only; grouping_and_domain_role_not_adjudicated",
            })
    return sorted(constructs, key=lambda item: (item["source_range"][0], item["construct_id"]))


def _source_atom_inventory(
    tokens: list[dict[str, Any]],
    source_segments: list[dict[str, Any]],
) -> dict[str, Any]:
    """Account for every code point in each declared text/glyph source segment.

    Offsets are local to a segment. Glyph segments are not concatenated into an
    invented source string, and this inventory is not a semantic parse.
    """
    token_by_segment: dict[str, list[dict[str, Any]]] = {}
    for token in tokens:
        segment_id = token.get("source_segment_id")
        if segment_id is None:
            raise ValueError(f"source token {token['token_id']} has no source segment")
        token_by_segment.setdefault(segment_id, []).append(token)

    segment_records = []
    for segment in source_segments:
        segment_id = segment["source_segment_id"]
        source_text = segment["source_text"]
        segment_tokens = sorted(
            token_by_segment.get(segment_id, []),
            key=lambda token: (token["start"], token["end"], token["ordinal"]),
        )
        cursor = 0
        gaps = []
        overlaps = []
        for token in segment_tokens:
            if token["start"] > cursor:
                gaps.append([cursor, token["start"]])
            elif token["start"] < cursor:
                overlaps.append([token["start"], min(cursor, token["end"])])
            cursor = max(cursor, token["end"])
        if cursor < len(source_text):
            gaps.append([cursor, len(source_text)])
        covered = (
            not gaps
            and not overlaps
            and sum(token["end"] - token["start"] for token in segment_tokens) == len(source_text)
        )
        segment_records.append({
            "source_segment_id": segment_id,
            "segment_kind": segment["segment_kind"],
            "source_length_codepoints": len(source_text),
            "token_ids": [token["token_id"] for token in segment_tokens],
            "coverage_status": "complete" if covered else "incomplete",
            "gaps": gaps,
            "overlaps": overlaps,
        })

    known_segments = {item["source_segment_id"] for item in source_segments}
    unknown_segments = sorted(set(token_by_segment) - known_segments)
    all_complete = (
        not unknown_segments
        and all(item["coverage_status"] == "complete" for item in segment_records)
    )
    return {
        "schema_version": "1.0",
        "accounting_basis": "unicode_codepoint_ranges_within_declared_source_segments",
        "status": (
            "complete" if all_complete and source_segments
            else "not_applicable_no_text_segments" if not source_segments and not tokens
            else "incomplete"
        ),
        "source_atom_count": len(tokens),
        "source_segment_count": len(source_segments),
        "source_segments": segment_records,
        "atoms": [
            {
                "token_id": token["token_id"],
                "source_segment_id": token["source_segment_id"],
                "surface": token["surface"],
                "source_range": [token["start"], token["end"]],
                "lexical_role": _token_role(token["surface"], token["source_kind"]),
            }
            for token in tokens
        ],
        "unknown_segment_ids": unknown_segments,
    }


def _semantic_expectations(
    text: str | None,
    tokens: list[dict[str, Any]],
    *,
    source_kind: str,
) -> dict[str, Any]:
    """Return an explicitly unproduced semantic parse, never a source-token tree."""
    constructs = (
        _tex_constructs(text) if text is not None and source_kind == "latex"
        else _plain_constructs(text) if text is not None
        else []
    )
    return {
        "tree": {
            "node_id": "semantic-root",
            "node_type": "semantic_parse",
            "source_kind": source_kind,
            "parse_status": "not_produced",
            "children": [],
        },
        "constructs": constructs,
        "parse_status": "not_produced",
        "source_atom_count": len(tokens),
        "source_atom_accounting": "accounted_in_separate_inventory",
        "adjudication_status": "pending_independent_review",
        "review_boundary": (
            "No semantic parse is produced by this source oracle. Lexical roles, "
            "delimiter grouping and construct candidates are source-derived evidence "
            "only; grammar, attachment, competing parses and domain meaning require "
            "independent adjudication."
        ),
    }

def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_oracle(
    adversarial_suite_path: Path,
    adversarial_outcomes_path: Path,
    equation_suite_path: Path,
    latex_source_path: Path,
) -> dict[str, Any]:
    adversarial = _load_json(adversarial_suite_path)
    outcomes = _load_json(adversarial_outcomes_path)
    equations = _load_json(equation_suite_path)
    outcome_by_id = {item["case_id"]: item for item in outcomes["cases"]}
    adversarial_case_ids = {item["case_id"] for item in adversarial["cases"]}
    missing_outcomes = adversarial_case_ids - set(outcome_by_id)
    if missing_outcomes:
        raise ValueError(
            "Every adversarial generated PDF requires an explicit expected outcome: "
            + ", ".join(sorted(missing_outcomes))
        )
    cases: list[dict[str, Any]] = []

    for suite_kind, suite, suite_path in (
        ("adversarial", adversarial, adversarial_suite_path),
        ("equation", equations, equation_suite_path),
    ):
        suite_bytes = suite_path.read_bytes()
        for case in suite["cases"]:
            outcome = outcome_by_id.get(case["case_id"], {})
            pages = []
            for page_number, page in enumerate(case["pages"], start=1):
                elements = []
                for element in page.get("elements", []):
                    element_kind = element["kind"]
                    source_text = element.get("text")
                    source_kind = "latex" if element_kind == "pdf_page" else "generator_text"
                    prefix = f"{case['case_id']}:p{page_number}:{element['element_id']}:"
                    source_segments = []
                    tokens = []
                    if source_text is not None:
                        segment_id = f"{prefix}text"
                        source_segments.append({
                            "source_segment_id": segment_id,
                            "segment_kind": "latex_source" if source_kind == "latex" else "generator_text",
                            "source_text": source_text,
                        })
                        tokens = _tokenize(
                            source_text, source_kind=source_kind, token_prefix=prefix,
                            source_segment_id=segment_id,
                        )
                    if element_kind == "glyphs":
                        tokens = []
                        source_segments = []
                        for glyph_index, glyph in enumerate(element["glyphs"], start=1):
                            glyph_prefix = f"{prefix}g{glyph_index}:"
                            segment_id = f"{prefix}glyph-{glyph_index}"
                            source_segments.append({
                                "source_segment_id": segment_id,
                                "segment_kind": "generator_glyph",
                                "source_text": glyph["text"],
                            })
                            tokens.extend(_tokenize(
                                glyph["text"], source_kind="generator_glyph",
                                token_prefix=glyph_prefix, source_segment_id=segment_id,
                            ))
                    elements.append({
                        "source_element_id": element["element_id"],
                        "source_element_kind": element_kind,
                        "authoritative_generation_input": element,
                        "source_text": source_text,
                        "tokens": tokens,
                        "source_atom_inventory": _source_atom_inventory(tokens, source_segments),
                        "notation_tree": _source_tree(source_text, tokens, source_kind=source_kind)
                            if source_text is not None else {
                                "node_id": "root",
                                "node_type": "source_element",
                                "source_kind": element_kind,
                                "source_element_id": element["element_id"],
                                "children": [],
                            },
                        "semantic_expectations": _semantic_expectations(source_text, tokens, source_kind=source_kind),
                        "p1_p2_binding": {
                            "status": "pending_capture_binding",
                            "observation_refs": [],
                            "reason": "Bindings must be resolved from the actual captured archive and P2 index.",
                        },
                    })
                pages.append({"page_number": page_number, "elements": elements})
            cases.append({
                "case_id": case["case_id"],
                "corpus": suite_kind,
                "description": case.get("description", ""),
                "generation_suite_id": suite["suite_id"],
                "generation_suite_sha256": _sha256(suite_bytes),
                "generation_source_path": str(suite_path),
                "generation_source_sha256": _sha256(suite_bytes),
                "generation_source_case": case,
                "expected_outcome": outcome.get(
                    "expected_outcome",
                    "pending_independent_adjudication" if suite_kind == "equation" else "missing_expected_outcome",
                ),
                "expected_notation_family": outcome.get("notation_family"),
                "expected_owner_context": (
                    outcome.get("owner_context")
                    or ("standalone" if suite_kind == "equation" else None)
                ),
                "owner_context_provenance": (
                    "existing_independent_outcome_oracle" if outcome.get("owner_context")
                    else "generation_input_standalone_display" if suite_kind == "equation"
                    else "not_specified_by_generation_fixture"
                ),
                "canonical_owner_path": None,
                "canonical_owner_path_status": "not_supplied_by_generation_fixture",
                "expected_disposition_provenance": (
                    "existing_independent_outcome_oracle" if outcome else "generation_source_only"
                ),
                "adjudication": {
                    "status": "pending_independent_review",
                    "reviewer": None,
                    "reviewed_at": None,
                    "review_schema_version": "1.0",
                    "independence_rule": "Reviewer must not use recognizer output to author or alter expected truth.",
                    "required_checks": [
                        "generation input faithfully preserved",
                        "semantic constructs and alternatives reviewed",
                        "rendered PDF correspondence reviewed against P1/P2 evidence",
                        "ambiguities and unsupported constructs explicitly classified",
                        "family and owner-context disposition reviewed",
                    ],
                },
                "pages": pages,
            })

    latex_bytes = latex_source_path.read_bytes()
    latex_text = latex_bytes.decode("utf-8")
    latex_case_pattern = re.compile(r"^% ([A-Za-z0-9_-]+)\s*$", re.MULTILINE)
    markers = list(latex_case_pattern.finditer(latex_text))
    latex_cases = []
    for index, marker in enumerate(markers):
        start = marker.end()
        end = markers[index + 1].start() if index + 1 < len(markers) else latex_text.find(r"\end{document}", start)
        raw_body = latex_text[start:end]
        body_start = start + len(raw_body) - len(raw_body.lstrip())
        body_end = end - (len(raw_body) - len(raw_body.rstrip()))
        body = latex_text[body_start:body_end]
        token_prefix = f"{marker.group(1)}:latex:"
        segment_id = f"{marker.group(1)}:latex:body"
        tokens = _tokenize(
            body, source_kind="latex", token_prefix=token_prefix,
            source_segment_id=segment_id,
        )
        source_segments = [{
            "source_segment_id": segment_id,
            "segment_kind": "latex_source",
            "source_text": body,
        }]
        latex_cases.append({
            "case_id": marker.group(1),
            "source_path": str(latex_source_path),
            "source_sha256": _sha256(latex_bytes),
            "source_range": [body_start, body_end],
            "source_text": body,
            "tokens": tokens,
            "source_atom_inventory": _source_atom_inventory(tokens, source_segments),
            "notation_tree": _source_tree(body, tokens, source_kind="latex"),
            "semantic_expectations": _semantic_expectations(body, tokens, source_kind="latex"),
        })
    latex_by_id = {item["case_id"]: item for item in latex_cases}
    for case in cases:
        if case["corpus"] != "equation":
            continue
        source_case = latex_by_id.get(case["case_id"])
        if source_case:
            case["latex_generation_source"] = source_case
            page_element = case["pages"][0]["elements"][0]
            page_element["source_text"] = source_case["source_text"]
            page_element["tokens"] = source_case["tokens"]
            page_element["source_atom_inventory"] = source_case["source_atom_inventory"]
            page_element["notation_tree"] = source_case["notation_tree"]
            page_element["semantic_expectations"] = source_case["semantic_expectations"]
            page_element["authoritative_generation_input"] = {
                **page_element["authoritative_generation_input"],
                "latex_source_path": str(latex_source_path),
                "latex_source_sha256": source_case["source_sha256"],
                "latex_source_range": source_case["source_range"],
            }

    case_ids = [case["case_id"] for case in cases]
    if len(case_ids) != len(set(case_ids)):
        raise ValueError("case IDs must be unique across generated PDF corpora")
    return {
        "schema_version": ORACLE_SCHEMA_VERSION,
        "oracle_id": "generated-notation-source-oracle",
        "oracle_basis": "exact_pdf_generation_inputs",
        "recognizer_independence": "source-derived; no recognizer output is consumed",
        "corpora": {
            "adversarial": {"suite_id": adversarial["suite_id"], "case_count": len(adversarial["cases"])},
            "equation": {"suite_id": equations["suite_id"], "case_count": len(equations["cases"])},
        },
        "latex_source": {
            "path": str(latex_source_path),
            "sha256": _sha256(latex_bytes),
            "case_count": len(latex_cases),
        },
        "case_count": len(cases),
        "cases": cases,
        "binding_contract": {
            "p1": "sealed capture archive identity and page/facet evidence",
            "p2": "exact source observation identity, evidence location, and nested locator",
            "unresolved_policy": "ambiguous, partial, absent, unsupported, unavailable, and failed bindings remain explicit",
            "no_synthetic_ids": True,
        },
        "review_contract": {
            "required_reviewer": "independent human reviewer",
            "approval_requires": ["reviewer identity", "review timestamp", "reviewed case version", "disposition", "rationale"],
            "automated_generation_is_not_review": True,
        },
        "limitations": [
            "The semantic parse tree is intentionally not produced; lexical roles, delimiter grouping, and explicit construct candidates are source-derived evidence, not an adjudicated grammar parse or proof of mathematical interpretation.",
            "LaTeX token-to-rendered-glyph correspondence requires actual P1/P2 capture and may be one-to-many or unresolved.",
            "Independent human review status is not inferred from known generation inputs or automated tests.",
            "A rendered-PDF match establishes source support only at the recorded observation granularity; it does not establish recognition correctness.",
        ],
    }


def _bounds_match(expected: list[float], actual: Any, tolerance: float = 0.5) -> bool:
    if not isinstance(actual, (list, tuple)) or len(actual) != 4:
        return False
    return all(abs(float(left) - float(right)) <= tolerance for left, right in zip(expected, actual))


def _expected_element_bounds(element: dict[str, Any]) -> list[float] | None:
    kind = element.get("kind")
    if kind == "line":
        points = [element.get("p1"), element.get("p2")]
    elif kind == "polyline":
        points = element.get("points")
    elif kind == "rect":
        x, y, width, height = element.get("x"), element.get("y"), element.get("width"), element.get("height")
        return [float(x), float(y), float(x + width), float(y + height)] if None not in (x, y, width, height) else None
    elif kind == "circle":
        center, radius = element.get("center"), element.get("radius")
        return [float(center[0] - radius), float(center[1] - radius), float(center[0] + radius), float(center[1] + radius)] if center and radius is not None else None
    else:
        return None
    if not points:
        return None
    coordinates = [point for point in points if point is not None]
    if not coordinates:
        return None
    xs = [float(point[0]) for point in coordinates]
    ys = [float(point[1]) for point in coordinates]
    return [min(xs), min(ys), max(xs), max(ys)]


def bind_source_elements_to_p2(
    elements: list[dict[str, Any]],
    observations: list[dict[str, Any]],
    *,
    archive_id: str,
    source_index_sha256: str,
) -> list[dict[str, Any]]:
    """Attach source elements to real P2 locators without guessing uniqueness."""
    bound: list[dict[str, Any]] = []
    for element in elements:
        kind = element["source_element_kind"]
        source_text = element.get("source_text")
        generation_input = element.get("authoritative_generation_input", {})
        if kind == "pdf_page":
            candidates = observations
            status = "partial" if candidates else "unavailable"
            reason = "Imported page is linked at page scope; token-to-glyph correspondence is not inferred."
            granularity = "page"
        elif source_text is not None:
            candidates = [
                item for item in observations
                if item.get("kind") == "text_span"
                and item.get("text") is not None
                and source_text in item["text"]
            ]
            status = "observed" if len(candidates) == 1 else ("ambiguous" if candidates else "absent")
            reason = (
                "Unique source-text span match."
                if len(candidates) == 1
                else "Multiple source spans contain the same generated text."
                if candidates
                else "No captured text span contains the exact generated text."
            )
            granularity = "text_span" if status == "observed" else "unresolved"
        elif kind in {"line", "rect", "circle", "polyline"}:
            expected_bounds = _expected_element_bounds(generation_input)
            candidates = [
                item for item in observations
                if item.get("kind") == "drawing_component"
                and expected_bounds is not None
                and _bounds_match(expected_bounds, item.get("bounds"))
            ]
            status = "observed" if len(candidates) == 1 else ("ambiguous" if candidates else "absent")
            reason = (
                "Unique P2 drawing-component bounds match the exact generator geometry."
                if len(candidates) == 1
                else "Multiple drawing components match the generator geometry."
                if candidates
                else "No drawing component matches the exact generator geometry within the declared tolerance."
            )
            granularity = "drawing_component" if status == "observed" else "unresolved"
        elif kind == "glyphs":
            glyph_text = "".join(glyph["text"] for glyph in generation_input["glyphs"])
            candidates = [
                item for item in observations
                if item.get("kind") == "text_character" and item.get("text") in glyph_text
            ]
            status = "ambiguous" if candidates else "absent"
            reason = (
                "Matching character values exist, but this binding has no verified positional discriminator."
                if candidates else "No matching captured character observation."
            )
            granularity = "unresolved"
        else:
            candidates = []
            status = "unsupported"
            reason = f"No binding rule is defined for source element kind {kind!r}."
            granularity = "unresolved"

        refs = []
        for item in candidates:
            locator = {
                "observation_id": item["observation_id"],
                "kind": item["kind"],
                "p2_identity_key": item["p2_identity_key"],
                "evidence_location": item["evidence_location"],
                "nested_path": item["nested_path"],
                "source_address_id": item["source_address_id"],
                "page_number": item.get("page_number"),
            }
            refs.append(locator)
        binding = {
            "status": status,
            "archive_id": archive_id,
            "source_index_sha256": source_index_sha256,
            "observation_refs": refs,
            "locator_granularity": granularity,
            "reason": reason,
        }
        element["p1_p2_binding"] = binding
        element["token_bindings"] = [
            {
                "token_id": token["token_id"],
                "status": (
                    "observed_via_source_span" if status == "observed" and kind != "pdf_page"
                    else "page_scope_only" if status == "partial"
                    else status
                ),
                "observation_refs": refs,
                "source_range": [token["start"], token["end"]],
                "locator_granularity": granularity,
            }
            for token in element["tokens"]
        ]
        bound.append(binding)
    return bound


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adversarial-suite", type=Path, required=True)
    parser.add_argument("--adversarial-outcomes", type=Path, required=True)
    parser.add_argument("--equation-suite", type=Path, required=True)
    parser.add_argument("--latex-source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    oracle = build_oracle(
        args.adversarial_suite,
        args.adversarial_outcomes,
        args.equation_suite,
        args.latex_source,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(oracle, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {oracle['case_count']} source-derived cases to {args.output}")


if __name__ == "__main__":
    main()
