"""Build source-derived notation oracle records from controlled PDF inputs.

This exporter never reads recognizer output. It preserves the exact generation
inputs and emits a lossless source tree/token stream. P1/P2 bindings are added
only by the capture integration test from archive-backed observations.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

ORACLE_SCHEMA_VERSION = "1.0"
_TOKEN_RE = re.compile(
    r"\\[A-Za-z]+|\\.|[A-Za-z]+|\d+(?:\.\d+)?|"
    r"->|<->|<=|>=|!=|==|[+*/=^_{}()[\\]<>|&%!-]|[^\s]",
    re.UNICODE,
)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _tokenize(text: str, *, source_kind: str) -> list[dict[str, Any]]:
    return [
        {
            "token_id": f"t{index:04d}",
            "ordinal": index,
            "surface": match.group(0),
            "start": match.start(),
            "end": match.end(),
            "offset_unit": "unicode_codepoint",
            "source_kind": source_kind,
        }
        for index, match in enumerate(_TOKEN_RE.finditer(text), start=1)
    ]


def _source_tree(text: str, tokens: list[dict[str, Any]], *, source_kind: str) -> dict[str, Any]:
    """Lossless lexical/grouping tree; deliberately makes no semantic guesses."""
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
            "node_type": (
                "tex_command" if source_kind == "latex" and surface.startswith("\\")
                else "operator" if surface in {"+", "-", "*", "/", "=", "^", "_", "->", "<", ">", "<=", ">=", "!="}
                else "delimiter" if surface in set("()[]{}")
                else "lexical_atom"
            ),
            "surface": surface,
            "token_id": token["token_id"],
            "source_range": [token["start"], token["end"]],
        }
        if surface in open_to_close:
            group = {
                "node_id": f"group-{token['token_id']}",
                "node_type": "delimited_group",
                "open_token_id": token["token_id"],
                "close_token_id": None,
                "expected_closer": open_to_close[surface],
                "children": [],
            }
            stack[-1]["children"].append(group)
            stack.append(group)
        elif surface in {")", "]", "}"}:
            if len(stack) > 1 and stack[-1].get("expected_closer") == surface:
                stack[-1]["close_token_id"] = token["token_id"]
                stack.pop()
            else:
                stack[-1]["children"].append({**node, "node_type": "unmatched_closer"})
        else:
            stack[-1]["children"].append(node)
    for group in stack[1:]:
        group["group_status"] = "unclosed_in_generation_source"
    return root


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
                    tokens = _tokenize(source_text, source_kind=source_kind) if source_text is not None else []
                    if element_kind == "glyphs":
                        glyph_tokens = []
                        for glyph_index, glyph in enumerate(element["glyphs"], start=1):
                            glyph_tokens.extend(_tokenize(glyph["text"], source_kind="generator_glyph"))
                        for token_index, token in enumerate(glyph_tokens, start=1):
                            token["token_id"] = f"t{token_index:04d}"
                            token["ordinal"] = token_index
                        tokens = glyph_tokens
                    elements.append({
                        "source_element_id": element["element_id"],
                        "source_element_kind": element_kind,
                        "authoritative_generation_input": element,
                        "source_text": source_text,
                        "tokens": tokens,
                        "notation_tree": _source_tree(source_text, tokens, source_kind=source_kind)
                            if source_text is not None else {
                                "node_id": "root",
                                "node_type": "source_element",
                                "source_kind": element_kind,
                                "source_element_id": element["element_id"],
                                "children": [],
                            },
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
                "generation_source_case": case,
                "expected_outcome": outcome.get("expected_outcome", "source_content_only"),
                "expected_notation_family": outcome.get("notation_family"),
                "expected_owner_context": outcome.get("owner_context"),
                "expected_disposition_provenance": (
                    "existing_independent_outcome_oracle" if outcome else "generation_source_only"
                ),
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
        body = latex_text[start:end].strip()
        tokens = _tokenize(body, source_kind="latex")
        latex_cases.append({
            "case_id": marker.group(1),
            "source_path": str(latex_source_path),
            "source_sha256": _sha256(latex_bytes),
            "source_range": [start, end],
            "source_text": body,
            "tokens": tokens,
            "notation_tree": _source_tree(body, tokens, source_kind="latex"),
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
            page_element["notation_tree"] = source_case["notation_tree"]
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
        "limitations": [
            "The source tree is a lossless lexical and delimiter-grouping tree, not a fully adjudicated semantic parse tree.",
            "LaTeX token-to-rendered-glyph correspondence requires actual P1/P2 capture and may be one-to-many or unresolved.",
            "Independent human review status is not inferred from known generation inputs.",
        ],
    }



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
        if kind == "pdf_page":
            candidates = observations
            status = "partial" if candidates else "unavailable"
            reason = "Imported page is linked at page scope; token-to-glyph correspondence is not inferred."
        elif source_text is not None:
            candidates = [
                item for item in observations
                if item.get("kind") == "text_span"
                and item.get("text") is not None
                and source_text in item["text"]
            ]
            status = "observed" if len(candidates) == 1 else (
                "ambiguous" if candidates else "absent"
            )
            reason = (
                "Unique source-text span match."
                if len(candidates) == 1
                else "Multiple source spans contain the same generated text."
                if candidates
                else "No captured text span contains the exact generated text."
            )
        elif kind == "glyphs":
            glyph_text = "".join(
                glyph["text"]
                for glyph in element["authoritative_generation_input"]["glyphs"]
            )
            candidates = [
                item for item in observations
                if item.get("kind") == "text_character"
                and item.get("text") in glyph_text
            ]
            status = "observed" if len(candidates) == 1 else (
                "ambiguous" if candidates else "absent"
            )
            reason = (
                "Unique captured character candidate."
                if len(candidates) == 1
                else "Repeated glyph values prevent a unique source-to-character assignment."
                if candidates
                else "No matching captured character observation."
            )
        elif kind in {"line", "rect", "circle", "polyline", "clip", "transparency_group"}:
            candidates = [item for item in observations if item.get("kind") == "drawing_component"]
            status = "observed" if len(candidates) == 1 else (
                "ambiguous" if candidates else "absent"
            )
            reason = (
                "Only one drawing component is available on the page."
                if len(candidates) == 1
                else "The current binding does not have a verified element-to-drawing discriminator."
                if candidates
                else "No drawing component was captured."
            )
        else:
            candidates = []
            status = "unsupported"
            reason = f"No binding rule is defined for source element kind {kind!r}."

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
            "reason": reason,
        }
        element["p1_p2_binding"] = binding
        element["token_bindings"] = [
            {
                "token_id": token["token_id"],
                "status": (
                    "observed_via_source_span" if status == "observed"
                    else "page_scope_only" if status == "partial"
                    else status
                ),
                "observation_refs": refs,
                "source_range": [token["start"], token["end"]],
                "locator_granularity": (
                    "text_span" if status == "observed"
                    else "page" if status == "partial"
                    else "unresolved"
                ),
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
        json.dumps(oracle, ensure_ascii=False, sort_keys=True, indent=2) + "\\n",
        encoding="utf-8",
    )
    print(f"wrote {oracle['case_count']} source-derived cases to {args.output}")


if __name__ == "__main__":
    main()
