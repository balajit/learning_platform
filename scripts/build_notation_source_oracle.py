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
            "source_segment_id": token.get("source_segment_id"),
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


def _segmented_source_tree(
    source_segments: list[dict[str, Any]],
    tokens: list[dict[str, Any]],
) -> dict[str, Any]:
    """Lossless token tree for ordered runs/glyphs without merging their identities."""
    root: dict[str, Any] = {
        "node_id": "root",
        "node_type": "source_sequence",
        "source_kind": "segmented_generator_source",
        "children": [],
    }
    tokens_by_segment: dict[str, list[dict[str, Any]]] = {}
    for token in tokens:
        segment_id = token.get("source_segment_id")
        if segment_id is not None:
            tokens_by_segment.setdefault(segment_id, []).append(token)
    for segment in source_segments:
        segment_id = segment["source_segment_id"]
        segment_text = segment["source_text"]
        segment_tree = _source_tree(
            segment_text,
            tokens_by_segment.get(segment_id, []),
            source_kind=segment.get("segment_kind", "generator_segment"),
        )
        root["children"].append({
            "node_id": segment_id,
            "node_type": "source_segment",
            "source_segment_id": segment_id,
            "segment_kind": segment.get("segment_kind"),
            "source_text": segment_text,
            "source_range": [0, len(segment_text)],
            "children": segment_tree["children"],
        })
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
    # Deliberately non-exhaustive seed inventory, not a notation classifier.
    element = r"[A-Z][a-z]?(?:[0-9]+)?"
    group = rf"(?:{element}|\({element}(?:{element})*\)(?:[0-9]+)?)"
    formula = rf"(?<![A-Za-z]){group}(?:{group})+(?:\^?\{{?[0-9]*[+-]\}}?)?(?![A-Za-z])"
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
        ("chemical_formula_candidate", formula),
        ("reaction_or_relation_arrow_candidate", r"<->|⇌|->|→"),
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
                "structure_status": "lexical_pattern_only; candidate_inventory_is_non_exhaustive; grouping_and_domain_role_not_adjudicated",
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
    *,
    allow_pending_adjudication: bool = False,
    semantic_adjudication_path: Path | None = None,
) -> dict[str, Any]:
    adversarial = _load_json(adversarial_suite_path)
    outcomes = _load_json(adversarial_outcomes_path)
    equations = _load_json(equation_suite_path)
    outcomes_bytes = adversarial_outcomes_path.read_bytes()
    outcomes_sha256 = _sha256(outcomes_bytes)
    outcomes_version = outcomes.get("oracle_version") or outcomes.get("schema_version")
    outcome_by_id = {item["case_id"]: item for item in outcomes["cases"]}
    outcome_record_sha256 = {
        item["case_id"]: _sha256(json.dumps(
            item, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8"))
        for item in outcomes["cases"]
    }
    adversarial_case_ids = {item["case_id"] for item in adversarial["cases"]}
    missing_outcomes = adversarial_case_ids - set(outcome_by_id)
    if missing_outcomes and not allow_pending_adjudication:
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
                    if element_kind == "inline_text":
                        for run_index, run in enumerate(element.get("runs", []), start=1):
                            segment_id = f"{prefix}inline-run-{run_index}"
                            run_text = run["text"]
                            source_segments.append({
                                "source_segment_id": segment_id,
                                "segment_kind": "generator_inline_run",
                                "source_text": run_text,
                            })
                            tokens.extend(_tokenize(
                                run_text,
                                source_kind="generator_inline_run",
                                token_prefix=f"{prefix}r{run_index}:",
                                source_segment_id=segment_id,
                            ))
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
                    semantic_text = source_text
                    semantic_tokens = tokens
                    if element_kind == "inline_text":
                        semantic_text = "".join(segment["source_text"] for segment in source_segments)
                        semantic_tokens = []
                        offset = 0
                        for segment in source_segments:
                            segment_id = segment["source_segment_id"]
                            for token in tokens:
                                if token.get("source_segment_id") == segment_id:
                                    semantic_tokens.append({
                                        **token,
                                        "start": token["start"] + offset,
                                        "end": token["end"] + offset,
                                    })
                            offset += len(segment["source_text"])
                    elements.append({
                        "source_element_id": element["element_id"],
                        "source_element_kind": element_kind,
                        "authoritative_generation_input": element,
                        "source_text": source_text,
                        "tokens": tokens,
                        "source_atom_inventory": _source_atom_inventory(tokens, source_segments),
                        "notation_tree": (
                            _source_tree(source_text, tokens, source_kind=source_kind)
                            if source_text is not None
                            else _segmented_source_tree(source_segments, tokens)
                            if source_segments
                            else {
                                "node_id": "root",
                                "node_type": "source_element",
                                "source_kind": element_kind,
                                "source_element_id": element["element_id"],
                                "children": [],
                            }
                        ),
                        "semantic_surface": semantic_text,
                        "semantic_surface_provenance": (
                            "ordered_inline_runs" if element_kind == "inline_text" else "generator_source_text"
                        ),
                        "semantic_expectations": _semantic_expectations(
                            semantic_text or "", semantic_tokens, source_kind=source_kind
                        ),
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
                    "pending_independent_adjudication"
                    if suite_kind == "equation" or allow_pending_adjudication
                    else "missing_expected_outcome",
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
                "canonical_owner_path_status": "not_available_from_p1_baseline_mapper",
                "owner_context_qualification_status": "not_qualified_without_canonical_owner_path",
                "expected_disposition_provenance": (
                    "existing_expected_outcome_candidate" if outcome else "generation_source_only"
                ),
                "expected_outcome_provenance": ({
                    "source_path": str(adversarial_outcomes_path),
                    "source_sha256": outcomes_sha256,
                    "source_version": outcomes_version,
                    "source_suite_id": outcomes.get("suite_id"),
                    "case_record_sha256": outcome_record_sha256[case["case_id"]],
                } if suite_kind == "adversarial" and outcome else None),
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

    semantic_adjudication = None
    semantic_adjudication_bytes = None
    if semantic_adjudication_path is not None:
        semantic_adjudication = _load_json(semantic_adjudication_path)
        semantic_adjudication_bytes = semantic_adjudication_path.read_bytes()
        reviews = {item["case_id"]: item for item in semantic_adjudication["case_reviews"]}
        if set(reviews) != set(case_ids):
            raise ValueError("Semantic adjudication case IDs must exactly cover the generated source oracle.")
        for case in cases:
            review = reviews[case["case_id"]]
            existing_outcome = case["expected_outcome"]
            outcome_comparison = None
            if case["corpus"] == "adversarial":
                comparison_status = (
                    "consistent_candidate"
                    if existing_outcome == review["disposition"]
                    else "conflict_requires_independent_resolution"
                )
                outcome_comparison = {
                    "status": comparison_status,
                    "existing_expected_outcome_candidate": existing_outcome,
                    "ai_semantic_disposition_candidate": review["disposition"],
                    "production_acceptance": False,
                }
            if case["corpus"] == "equation":
                case["expected_outcome"] = review["disposition"]
                case["expected_notation_family"] = review["notation_family"]
                case["expected_disposition_provenance"] = "source_only_ai_adjudication_candidate"
            case["ai_semantic_adjudication"] = {
                "status": semantic_adjudication["adjudication_status"],
                "reviewer": semantic_adjudication["reviewer"],
                "disposition": review["disposition"],
                "notation_family": review["notation_family"],
                "expected_structure": review["expected_structure"],
                "rationale": review["rationale"],
                "ambiguity_policy": review["ambiguity_policy"],
                "human_domain_review_required": review["human_domain_review_required"],
                "production_acceptance": False,
                "outcome_comparison": outcome_comparison,
                "source_path": str(semantic_adjudication_path),
                "source_sha256": _sha256(semantic_adjudication_bytes),
            }

    return {
        "schema_version": ORACLE_SCHEMA_VERSION,
        "oracle_id": "generated-notation-source-oracle",
        "oracle_basis": "exact_pdf_generation_inputs",
        "recognizer_independence": "source-derived; no recognizer output is consumed",
        "corpora": {
            "adversarial": {"suite_id": adversarial["suite_id"], "case_count": len(adversarial["cases"])},
            "equation": {"suite_id": equations["suite_id"], "case_count": len(equations["cases"])},
        },
        "semantic_adjudication_source": ({
            "path": str(semantic_adjudication_path),
            "sha256": _sha256(semantic_adjudication_bytes),
            "schema_version": semantic_adjudication["schema_version"],
            "status": semantic_adjudication["adjudication_status"],
            "case_count": len(semantic_adjudication["case_reviews"]),
            "candidate_count": len(semantic_adjudication["candidate_reviews"]),
            "production_acceptance": False,
        } if semantic_adjudication is not None else None),
        "expected_outcomes_source": {
            "path": str(adversarial_outcomes_path),
            "sha256": outcomes_sha256,
            "version": outcomes_version,
            "suite_id": outcomes.get("suite_id"),
            "case_count": len(outcomes["cases"]),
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
    elif kind in {"rect", "image"}:
        rect = element.get("rect")
        if isinstance(rect, (list, tuple)) and len(rect) == 4:
            return [float(value) for value in rect]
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
    """Bind exact source positions to archive-backed P2 locators.

    Text is accepted only when the complete source string equals one P2 span.
    Token ranges address exact code-point intervals inside that span. Glyphs
    require both character value and generator position. Drawing bounds alone
    are insufficient: provider primitive type and coordinate frame must agree.
    """
    bound: list[dict[str, Any]] = []
    for element in elements:
        kind = element["source_element_kind"]
        source_text = element.get("source_text")
        generation_input = element.get("authoritative_generation_input", {})
        token_bindings: list[dict[str, Any]] = []
        if kind == "pdf_page":
            candidates = observations
            status = "partial" if candidates else "unavailable"
            reason = "Imported page is linked at page scope; source-to-character correspondence is not inferred."
            granularity = "page"
        elif source_text is not None and element.get("pdf_clipping_expected"):
            crop_box = element.get("page_crop_box_pdf")
            expected_x, expected_y = generation_input.get("x"), generation_input.get("y")
            candidates = []
            visible_text = ""
            visible_characters: list[dict[str, Any]] = []
            if crop_box is not None and expected_x is not None and expected_y is not None:
                for span in observations:
                    if span.get("kind") != "text_span":
                        continue
                    candidate_text = span.get("text") or ""
                    bounds = span.get("bounds")
                    if (
                        not candidate_text
                        or len(candidate_text) >= len(source_text)
                        or not source_text.startswith(candidate_text)
                        or not isinstance(bounds, (list, tuple))
                        or len(bounds) != 4
                        or not (float(bounds[0]) <= float(crop_box[2]) < float(bounds[2]))
                        or not (float(bounds[1]) < float(crop_box[3]) and float(bounds[3]) > float(crop_box[1]))
                    ):
                        continue
                    characters = sorted(
                        (
                            item for item in observations
                            if item.get("kind") == "text_character"
                            and item.get("source_address_id") == span.get("source_address_id")
                            and item.get("origin") is not None
                        ),
                        key=lambda item: tuple(item.get("source_order", ())),
                    )
                    character_text = "".join(item.get("text") or "" for item in characters)
                    first = characters[0] if characters else None
                    if (
                        character_text == candidate_text
                        and first is not None
                        and abs(float(first["origin"][0]) - float(expected_x)) <= 0.25
                        and abs(float(first["origin"][1]) - float(expected_y)) <= 0.25
                    ):
                        candidates.append(span)
                        visible_text = candidate_text
                        visible_characters = characters
            status = "partial" if len(candidates) == 1 else "ambiguous" if candidates else "absent"
            reason = (
                "The visible P2 prefix is an exact source prefix at the generator baseline and crosses the declared crop-box edge; the remaining source characters are outside the captured page."
                if status == "partial"
                else "More than one clipped P2 prefix satisfies the source and crop-box constraints."
                if status == "ambiguous"
                else "No exact source-prefix observation crosses the declared crop-box edge at the generator baseline."
            )
            granularity = (
                "visible_prefix_text_span_character_positions_and_crop_box"
                if status == "partial" else "unresolved"
            )
            if status == "partial":
                element["pdf_render_disposition"] = "partially_visible_due_to_cropbox"
                for token in element.get("tokens", []):
                    token_start, token_end = token["start"], token["end"]
                    observed_start = max(token_start, 0)
                    observed_end = min(token_end, len(visible_text))
                    if observed_start >= observed_end:
                        continue
                    character_refs = [{
                        "observation_id": item["observation_id"],
                        "kind": item["kind"],
                        "p2_identity_key": item["p2_identity_key"],
                        "evidence_location": item["evidence_location"],
                        "nested_path": item["nested_path"],
                        "source_address_id": item["source_address_id"],
                        "page_number": item.get("page_number"),
                        "source_order": item.get("source_order", []),
                    } for item in visible_characters[observed_start:observed_end]]
                    token_bindings.append({
                        "token_id": token["token_id"],
                        "status": (
                            "partially_observed_at_exact_character_positions"
                            if observed_end < token_end else "observed_at_exact_character_positions"
                        ),
                        "observation_refs": character_refs,
                        "source_range": [observed_start, observed_end],
                        "source_token_range": [token_start, token_end],
                        "unobserved_source_range": [observed_end, token_end] if observed_end < token_end else None,
                        "offset_unit": "unicode_codepoint",
                        "matched_surface": source_text[observed_start:observed_end],
                        "locator_granularity": granularity,
                    })
        elif source_text is not None and not (
            kind == "textbox" and element.get("generator_render_status") == "textbox_overflow"
        ):
            candidates = [
                item for item in observations
                if item.get("kind") == "text_span" and item.get("text") == source_text
            ]
            # Controlled generator text is emitted at an explicit baseline
            # (x, y). When identical strings occur more than once, use the
            # first RAWDICT character's native origin within that exact P2
            # span to disambiguate. Text equality alone is never sufficient.
            expected_x = generation_input.get("x")
            expected_y = generation_input.get("y")
            position_qualified = False
            if len(candidates) > 1 and expected_x is not None and expected_y is not None:
                position_matches: list[dict[str, Any]] = []
                for candidate in candidates:
                    address_id = candidate.get("source_address_id")
                    characters = sorted(
                        (
                            item for item in observations
                            if item.get("kind") == "text_character"
                            and item.get("source_address_id") == address_id
                            and item.get("origin") is not None
                        ),
                        key=lambda item: tuple(item.get("source_order", ())),
                    )
                    first_character = characters[0] if characters else None
                    if first_character is None:
                        continue
                    if (
                        abs(float(first_character["origin"][0]) - float(expected_x)) <= 0.25
                        and abs(float(first_character["origin"][1]) - float(expected_y)) <= 0.25
                    ):
                        position_matches.append(candidate)
                if position_matches:
                    candidates = position_matches
                    position_qualified = len(position_matches) == 1
            status = "observed" if len(candidates) == 1 else ("ambiguous" if candidates else "absent")
            reason = (
                "One complete P2 text span matches the source string and the generator's exact baseline position."
                if len(candidates) == 1 and position_qualified
                else "Exactly one P2 text span equals the complete generator source string."
                if len(candidates) == 1
                else "Multiple P2 spans equal the complete generator source string and position evidence does not uniquely distinguish them."
                if candidates
                else "No P2 text span equals the complete generator source string; substring matches are not accepted."
            )
            granularity = (
                "exact_text_span_and_first_character_baseline"
                if status == "observed" and position_qualified
                else "exact_text_span_codepoint_range" if status == "observed" else "unresolved"
            )
            if status == "observed":
                span_ref = candidates[0]
                span_characters = sorted(
                    (
                        item for item in observations
                        if item.get("kind") == "text_character"
                        and item.get("source_address_id") == span_ref.get("source_address_id")
                    ),
                    key=lambda item: tuple(item.get("source_order", ())),
                )
                character_text = "".join(
                    item.get("text") or "" for item in span_characters
                )
                characters_are_exact = (
                    character_text == source_text
                    and len(span_characters) == len(source_text)
                    and all(len(item.get("text") or "") == 1 for item in span_characters)
                    and all(item.get("nested_path") for item in span_characters)
                )
                span_locator = {
                    "observation_id": span_ref["observation_id"],
                    "kind": span_ref["kind"],
                    "p2_identity_key": span_ref["p2_identity_key"],
                    "evidence_location": span_ref["evidence_location"],
                    "nested_path": span_ref["nested_path"],
                    "source_address_id": span_ref["source_address_id"],
                    "page_number": span_ref.get("page_number"),
                }
                if not characters_are_exact:
                    status = "partial"
                    granularity = "exact_text_span_only"
                    reason = "Exact source span matched, but complete ordered P2 character locators were unavailable."
                else:
                    token_granularity = "p2_character_nested_path_and_span_codepoint_range"
                    for token in element.get("tokens", []):
                        start, end = token["start"], token["end"]
                        character_refs = [{
                            "observation_id": item["observation_id"],
                            "kind": item["kind"],
                            "p2_identity_key": item["p2_identity_key"],
                            "evidence_location": item["evidence_location"],
                            "nested_path": item["nested_path"],
                            "source_address_id": item["source_address_id"],
                            "page_number": item.get("page_number"),
                            "source_order": item.get("source_order", []),
                        } for item in span_characters[start:end]]
                        token_bindings.append({
                            "token_id": token["token_id"],
                            "status": "observed_at_exact_character_positions",
                            "observation_refs": character_refs,
                            "source_range": [start, end],
                            "offset_unit": "unicode_codepoint",
                            "matched_surface": source_text[start:end],
                            "locator_granularity": token_granularity,
                        })
        elif kind == "glyphs":
            candidates: list[dict[str, Any]] = []
            glyphs = generation_input.get("glyphs", [])
            source_segments = element.get("source_atom_inventory", {}).get("source_segments", [])
            tokens_by_segment: dict[str, list[dict[str, Any]]] = {}
            for token in element.get("tokens", []):
                segment_id = token.get("source_segment_id")
                if segment_id is not None:
                    tokens_by_segment.setdefault(segment_id, []).append(token)

            # Each declared glyph is a source segment. A glyph may tokenize into
            # multiple lexical atoms (for example "3+" -> "3", "+"); all atoms
            # must retain their own source range while pointing to the same
            # position-qualified rendered glyph observation.
            segment_ids = [
                item["source_segment_id"] for item in source_segments
            ]
            if not segment_ids and len(glyphs) == 1:
                # Keep the small public helper contract usable for callers that
                # construct a single-glyph element without a full oracle record.
                segment_ids = [None]
            elif not segment_ids and len(glyphs) == len(element.get("tokens", [])):
                # Legacy hand-built fixtures can still express one token per
                # glyph without carrying the full source-segment inventory.
                segment_ids = [None] * len(glyphs)

            all_glyphs_observed = bool(glyphs) and len(segment_ids) == len(glyphs)
            for glyph_index, glyph in enumerate(glyphs):
                expected_text = glyph.get("text")
                expected_x, expected_y = glyph.get("x"), glyph.get("y")
                matches = [
                    item for item in observations
                    if item.get("kind") == "text_character"
                    and item.get("text") == expected_text
                    and item.get("origin") is not None
                    and expected_x is not None and expected_y is not None
                    and abs(float(item["origin"][0]) - float(expected_x)) <= 0.25
                    and abs(float(item["origin"][1]) - float(expected_y)) <= 0.25
                ]
                candidates.extend(matches)
                segment_id = segment_ids[glyph_index] if glyph_index < len(segment_ids) else None
                segment_tokens = (
                    tokens_by_segment.get(segment_id, [])
                    if segment_id is not None
                    else (
                        [element["tokens"][glyph_index]]
                        if len(glyphs) > 1 and glyph_index < len(element.get("tokens", []))
                        else element.get("tokens", [])
                    )
                )
                if len(matches) != 1:
                    all_glyphs_observed = False
                for token in segment_tokens:
                    token_start, token_end = token["start"], token["end"]
                    token_binding = {
                        "token_id": token["token_id"],
                        "status": (
                            "observed_at_exact_character_position"
                            if len(matches) == 1
                            else "ambiguous" if matches else "absent"
                        ),
                        "observation_refs": [{
                            "observation_id": item["observation_id"],
                            "kind": item["kind"],
                            "p2_identity_key": item["p2_identity_key"],
                            "evidence_location": item["evidence_location"],
                            "nested_path": item["nested_path"],
                            "source_address_id": item["source_address_id"],
                            "page_number": item.get("page_number"),
                        } for item in matches],
                        "source_range": [token_start, token_end],
                        "offset_unit": "unicode_codepoint",
                        "matched_surface": expected_text[token_start:token_end],
                        "source_segment_id": segment_id,
                        "locator_granularity": "p2_character_with_nested_path_and_origin",
                    }
                    token_bindings.append(token_binding)

            expected_count = len(glyphs)
            status = (
                "observed" if all_glyphs_observed and expected_count
                else "ambiguous" if candidates else "absent"
            )
            reason = (
                "Every glyph has one character-value and origin-position match; "
                "all source tokens within each glyph segment bind to that glyph."
                if status == "observed"
                else "At least one glyph has multiple or incomplete positional matches."
                if candidates
                else "No glyph has a character-value and origin-position match."
            )
            granularity = "p2_character_with_nested_path_and_origin" if status == "observed" else "unresolved"
        elif kind == "textbox" and element.get("generator_render_status") == "textbox_overflow":
            candidates = [
                item for item in observations
                if item.get("kind") == "text_span" and item.get("text") == source_text
            ]
            if not candidates:
                status = "absent"
                reason = (
                    "The PDF generator returned textbox_overflow and emitted no complete source-text span; "
                    "absence is an expected generator outcome, not a P2 extraction loss."
                )
                granularity = "generator_outcome_expected_non_emission"
                element["pdf_render_disposition"] = "expected_not_rendered_due_to_textbox_overflow"
            else:
                status = "ambiguous"
                reason = "The generator reported textbox_overflow but a complete source-text span is present; reconcile generator and PDF outcomes."
                granularity = "unresolved"
        elif kind == "inline_text":
            runs = generation_input.get("runs", [])
            ordered_spans = sorted(
                (
                    item for item in observations
                    if item.get("kind") == "text_span"
                    and item.get("page_number") == element.get("page_number", item.get("page_number"))
                    and item.get("coordinate_space") == "mupdf-top-left-y-down-unrotated"
                ),
                key=lambda item: tuple(item.get("source_order", ())),
            )
            # A run is bound only as part of one contiguous, ordered span
            # sequence in a single captured text block. Repeated run strings
            # are resolved by sequence position plus the source-declared
            # baseline-shift pattern, never by text equality alone.
            text_sequences: list[list[dict[str, Any]]] = []
            qualified_sequences: list[list[dict[str, Any]]] = []
            for start_index in range(max(0, len(ordered_spans) - len(runs) + 1)):
                sequence = ordered_spans[start_index:start_index + len(runs)]
                if len(sequence) != len(runs):
                    continue
                if [item.get("text") for item in sequence] != [run.get("text") for run in runs]:
                    continue
                block_paths = [
                    str(item.get("evidence_location", {}).get("path", "")).split("/spans/")[0]
                    for item in sequence
                ]
                if not block_paths or len(set(block_paths)) != 1:
                    continue
                text_sequences.append(sequence)
                baseline_origins: list[float] = []
                for span in sequence:
                    chars = sorted(
                        (
                            item for item in observations
                            if item.get("kind") == "text_character"
                            and item.get("source_address_id") == span.get("source_address_id")
                            and item.get("origin") is not None
                        ),
                        key=lambda item: tuple(item.get("source_order", ())),
                    )
                    if not chars:
                        baseline_origins = []
                        break
                    baseline_origins.append(float(chars[0]["origin"][1]))
                if len(baseline_origins) != len(runs):
                    continue
                base_y = baseline_origins[0]
                shifts_match = all(
                    abs(actual_y - (base_y - float(run.get("baseline_shift", 0)))) <= 0.35
                    for actual_y, run in zip(baseline_origins, runs)
                )
                if shifts_match:
                    qualified_sequences.append(sequence)

            candidates = [item for sequence in qualified_sequences for item in sequence]
            if len(qualified_sequences) == 1:
                status = "observed"
                reason = "Every generator inline run maps to one contiguous ordered P2 span sequence with matching baseline-shift geometry."
                granularity = "ordered_text_spans_and_run_baselines"
                sequence = qualified_sequences[0]
                token_bindings = []
                segments = element.get("source_atom_inventory", {}).get("source_segments", [])
                for run_index, (run, span) in enumerate(zip(runs, sequence), start=1):
                    segment = next(
                        (item for item in segments if item["source_segment_id"].endswith(f"inline-run-{run_index}")),
                        None,
                    )
                    if segment is None:
                        continue
                    chars = sorted(
                        (
                            item for item in observations
                            if item.get("kind") == "text_character"
                            and item.get("source_address_id") == span.get("source_address_id")
                        ),
                        key=lambda item: tuple(item.get("source_order", ())),
                    )
                    run_tokens = [
                        token for token in element.get("tokens", [])
                        if token.get("source_segment_id") == segment["source_segment_id"]
                    ]
                    for token in run_tokens:
                        start, end = token["start"], token["end"]
                        refs_for_token = [{
                            "observation_id": item["observation_id"],
                            "kind": item["kind"],
                            "p2_identity_key": item["p2_identity_key"],
                            "evidence_location": item["evidence_location"],
                            "nested_path": item["nested_path"],
                            "source_address_id": item["source_address_id"],
                            "page_number": item.get("page_number"),
                            "source_order": item.get("source_order", []),
                        } for item in chars[start:end]]
                        token_bindings.append({
                            "token_id": token["token_id"],
                            "status": "observed_at_exact_character_positions",
                            "observation_refs": refs_for_token,
                            "source_range": [start, end],
                            "offset_unit": "unicode_codepoint",
                            "matched_surface": run["text"][start:end],
                            "source_segment_id": segment["source_segment_id"],
                            "locator_granularity": granularity,
                        })
            elif text_sequences:
                status = "ambiguous"
                reason = "Inline run text appears in P2, but ordered span sequence and baseline-shift evidence do not identify one unique source sequence."
                granularity = "unresolved"
                candidates = [item for sequence in text_sequences for item in sequence]
            else:
                status = "absent"
                reason = "No contiguous ordered P2 text-span sequence matches every generator inline run."
                granularity = "unresolved"
        elif kind in {"line", "rect"}:
            expected_bounds = _expected_element_bounds(generation_input)
            provider_kind = {"line": "l", "rect": "re"}[kind]
            candidates = [
                item for item in observations
                if item.get("kind") == "drawing_component"
                and item.get("attributes", {}).get("provider_component_kind") == provider_kind
                and expected_bounds is not None
                and _bounds_match(expected_bounds, item.get("bounds"), tolerance=0.01)
                and item.get("coordinate_space") == "mupdf-top-left-y-down-unrotated"
            ]
            status = "observed" if len(candidates) == 1 else ("ambiguous" if candidates else "absent")
            reason = (
                "One provider primitive of matching type has the generator bounds in the declared coordinate frame."
                if len(candidates) == 1
                else "Multiple provider primitives satisfy type and position constraints."
                if candidates
                else "No provider primitive satisfies type, bounds and coordinate-frame constraints."
            )
            granularity = "typed_drawing_component_position" if status == "observed" else "unresolved"
        elif kind == "polyline":
            points = generation_input.get("points", [])
            expected_segments = list(zip(points, points[1:]))
            component_observations = [
                item for item in observations
                if item.get("kind") == "drawing_component"
                and item.get("attributes", {}).get("provider_component_kind") == "l"
                and item.get("coordinate_space") == "mupdf-top-left-y-down-unrotated"
            ]
            matched: list[dict[str, Any]] = []
            complete = bool(expected_segments)
            for start_point, end_point in expected_segments:
                segment_matches = []
                for item in component_observations:
                    actual = item.get("attributes", {}).get("provider_component_points")
                    if not isinstance(actual, list) or len(actual) != 2:
                        continue
                    forward = all(
                        abs(float(actual[0][axis]) - float(start_point[axis])) <= 0.01
                        and abs(float(actual[1][axis]) - float(end_point[axis])) <= 0.01
                        for axis in (0, 1)
                    )
                    reverse = all(
                        abs(float(actual[1][axis]) - float(start_point[axis])) <= 0.01
                        and abs(float(actual[0][axis]) - float(end_point[axis])) <= 0.01
                        for axis in (0, 1)
                    )
                    if forward or reverse:
                        segment_matches.append(item)
                if len(segment_matches) != 1:
                    complete = False
                else:
                    matched.append(segment_matches[0])
            candidates = matched
            if complete and len({item["observation_id"] for item in matched}) == len(expected_segments):
                status = "observed"
                reason = "Every ordered source polyline segment has one exact provider line-component endpoint match."
                granularity = "ordered_provider_line_components_and_endpoints"
            elif matched:
                status = "ambiguous"
                reason = "The source polyline has incomplete or non-unique provider line-component matches."
                granularity = "unresolved"
            else:
                status = "absent"
                reason = "No complete provider line-component correspondence exists for the source polyline."
                granularity = "unresolved"
        elif kind == "circle":
            center = generation_input.get("center")
            radius = generation_input.get("radius")
            kappa = 0.5522847498307936
            expected_curves: list[list[list[float]]] = []
            if center is not None and radius is not None:
                cx, cy = float(center[0]), float(center[1])
                r = float(radius)
                k = kappa * r
                expected_curves = [
                    [[cx-r,cy],[cx-r,cy+k],[cx-k,cy+r],[cx,cy+r]],
                    [[cx,cy+r],[cx+k,cy+r],[cx+r,cy+k],[cx+r,cy]],
                    [[cx+r,cy],[cx+r,cy-k],[cx+k,cy-r],[cx,cy-r]],
                    [[cx,cy-r],[cx-k,cy-r],[cx-r,cy-k],[cx-r,cy]],
                ]
            component_observations = [
                item for item in observations
                if item.get("kind") == "drawing_component"
                and item.get("attributes", {}).get("provider_component_kind") == "c"
                and item.get("coordinate_space") == "mupdf-top-left-y-down-unrotated"
            ]
            matched = []
            complete = bool(expected_curves)
            for expected_curve in expected_curves:
                curve_matches = []
                for item in component_observations:
                    actual = item.get("attributes", {}).get("provider_component_points")
                    if not isinstance(actual, list) or len(actual) != 4:
                        continue
                    forward = all(
                        abs(float(actual[i][axis]) - float(expected_curve[i][axis])) <= 0.02
                        for i in range(4) for axis in (0, 1)
                    )
                    reverse = all(
                        abs(float(actual[3-i][axis]) - float(expected_curve[i][axis])) <= 0.02
                        for i in range(4) for axis in (0, 1)
                    )
                    if forward or reverse:
                        curve_matches.append(item)
                if len(curve_matches) != 1:
                    complete = False
                else:
                    matched.append(curve_matches[0])
            candidates = matched
            if complete and len({item["observation_id"] for item in matched}) == 4:
                status = "observed"
                reason = "All four source-derived cubic circle arcs match unique provider curve control points."
                granularity = "four_provider_cubic_curves_and_control_points"
            elif matched:
                status = "ambiguous"
                reason = "The source circle has incomplete or non-unique provider curve correspondence."
                granularity = "unresolved"
            else:
                status = "absent"
                reason = "No source-derived provider cubic curve correspondence exists for the circle."
                granularity = "unresolved"
        elif kind == "image":
            expected_bounds = _expected_element_bounds(generation_input)
            candidates = [
                item for item in observations
                if item.get("kind") == "image_occurrence"
                and expected_bounds is not None
                and _bounds_match(expected_bounds, item.get("bounds"), tolerance=0.01)
                and item.get("coordinate_space") == "mupdf-top-left-y-down-unrotated"
            ]
            status = "observed" if len(candidates) == 1 else ("ambiguous" if candidates else "absent")
            reason = (
                "One archived image occurrence has the exact generator destination rectangle and coordinate frame; image content is not inferred."
                if len(candidates) == 1
                else "Multiple image occurrences share the generator destination rectangle."
                if candidates
                else "No archived image occurrence has the generator destination rectangle and coordinate frame."
            )
            granularity = "image_occurrence_destination_rectangle" if status == "observed" else "unresolved"
        else:
            candidates = []
            status = "unsupported"
            reason = f"No exact positional binding rule is defined for source element kind {kind!r}."
            granularity = "unresolved"

        refs = [{
            "observation_id": item["observation_id"],
            "kind": item["kind"],
            "p2_identity_key": item["p2_identity_key"],
            "evidence_location": item["evidence_location"],
            "nested_path": item["nested_path"],
            "source_address_id": item["source_address_id"],
            "page_number": item.get("page_number"),
        } for item in candidates]
        binding = {
            "status": status,
            "archive_id": archive_id,
            "source_index_sha256": source_index_sha256,
            "observation_refs": refs,
            "locator_granularity": granularity,
            "reason": reason,
        }
        element["p1_p2_binding"] = binding
        if not token_bindings:
            token_status = (
                "page_scope_only" if status == "partial"
                else "unresolved_character_correspondence" if status == "observed" and source_text is not None
                else status
            )
            token_bindings = [{
                "token_id": token["token_id"],
                "status": token_status,
                "observation_refs": refs,
                "source_range": [token["start"], token["end"]],
                "offset_unit": "unicode_codepoint",
                "locator_granularity": granularity,
            } for token in element.get("tokens", [])]
        element["token_bindings"] = token_bindings
        bound.append(binding)
    return bound

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adversarial-suite", type=Path, required=True)
    parser.add_argument("--adversarial-outcomes", type=Path, required=True)
    parser.add_argument("--equation-suite", type=Path, required=True)
    parser.add_argument("--latex-source", type=Path, required=True)
    parser.add_argument("--semantic-adjudication", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    oracle = build_oracle(
        args.adversarial_suite,
        args.adversarial_outcomes,
        args.equation_suite,
        args.latex_source,
        semantic_adjudication_path=args.semantic_adjudication,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(oracle, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {oracle['case_count']} source-derived cases to {args.output}")


if __name__ == "__main__":
    main()
