from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from scripts.build_notation_source_oracle import (
    bind_source_elements_to_p2,
    build_oracle,
)

_ROOT = Path(__file__).resolve().parents[1] / "fixtures"
_ADVERSARIAL = _ROOT / "notation_pdf_generator"
_EQUATIONS = _ROOT / "notation_recognition_oracle"


def test_source_oracle_accounts_for_every_generated_pdf_case() -> None:
    oracle = build_oracle(
        _ADVERSARIAL / "controlled_suite.json",
        _ADVERSARIAL / "expected_results.json",
        _EQUATIONS / "generated_equation_suite.json",
        _EQUATIONS / "equation_corpus.tex",
    )

    adversarial_suite = json.loads((_ADVERSARIAL / "controlled_suite.json").read_text(encoding="utf-8"))
    equation_suite = json.loads((_EQUATIONS / "generated_equation_suite.json").read_text(encoding="utf-8"))
    expected_case_ids = {
        case["case_id"] for case in adversarial_suite["cases"] + equation_suite["cases"]
    }
    assert oracle["case_count"] == len(expected_case_ids)
    assert oracle["corpora"]["adversarial"]["case_count"] == len(adversarial_suite["cases"])
    assert oracle["corpora"]["equation"]["case_count"] == len(equation_suite["cases"])
    assert {case["case_id"] for case in oracle["cases"]} == expected_case_ids
    assert len({case["case_id"] for case in oracle["cases"]}) == len(expected_case_ids)
    assert oracle["oracle_basis"] == "exact_pdf_generation_inputs"
    assert oracle["recognizer_independence"].startswith("source-derived")
    outcomes_path = _ADVERSARIAL / "expected_results.json"
    import hashlib
    assert oracle["expected_outcomes_source"]["sha256"] == hashlib.sha256(outcomes_path.read_bytes()).hexdigest()
    assert oracle["expected_outcomes_source"]["version"] == "1.2"
    assert all(
        case["expected_outcome_provenance"]["case_record_sha256"]
        for case in oracle["cases"] if case["corpus"] == "adversarial"
    )

    adversarial_cases = [case for case in oracle["cases"] if case["corpus"] == "adversarial"]
    equation_cases = [case for case in oracle["cases"] if case["corpus"] == "equation"]
    assert len(adversarial_cases) == len(adversarial_suite["cases"])
    assert len(equation_cases) == len(equation_suite["cases"])
    assert all(case["expected_outcome"] != "missing_expected_outcome" for case in adversarial_cases)
    footnote = next(case for case in adversarial_cases if case["case_id"] == "footnote_ambiguous")
    assert footnote["expected_outcome"] == "ambiguous"
    assert footnote["generation_source_case"]["case_id"] == "footnote_ambiguous"
    assert all(case["expected_outcome"] == "pending_independent_adjudication" for case in equation_cases)

    for case in oracle["cases"]:
        assert case["generation_source_sha256"] if "generation_source_sha256" in case else case["generation_suite_sha256"]
        assert case["generation_source_case"]["case_id"] == case["case_id"]
        assert case["pages"]
        for page in case["pages"]:
            assert page["elements"]
            for element in page["elements"]:
                assert element["authoritative_generation_input"]["element_id"] == element["source_element_id"]
                assert element["p1_p2_binding"]["status"] == "pending_capture_binding"
                assert element["p1_p2_binding"]["observation_refs"] == []
                token_ids = [token["token_id"] for token in element["tokens"]]
                assert len(token_ids) == len(set(token_ids))
                assert all(token["start"] < token["end"] for token in element["tokens"])
                inventory = element["source_atom_inventory"]
                assert inventory["source_atom_count"] == len(element["tokens"])
                assert [atom["token_id"] for atom in inventory["atoms"]] == token_ids
                assert inventory["status"] in {"complete", "not_applicable_no_text_segments"}
                assert all(segment["coverage_status"] == "complete" for segment in inventory["source_segments"])

    assert all(case["expected_owner_context"] == "standalone" for case in equation_cases)
    assert all(case["canonical_owner_path"] is None for case in oracle["cases"])
    assert all(case["canonical_owner_path_status"] == "not_available_from_p1_baseline_mapper" for case in oracle["cases"])
    assert all(case["owner_context_qualification_status"] == "not_qualified_without_canonical_owner_path" for case in oracle["cases"])

    latex_cases = [case for case in equation_cases if "latex_generation_source" in case]
    expected_latex_cases = [
        case for case in equation_suite["cases"]
        if any(element["kind"] == "pdf_page" for page in case["pages"] for element in page["elements"])
    ]
    assert len(latex_cases) == len(expected_latex_cases)
    assert all(case["pages"][0]["elements"][0]["tokens"] for case in latex_cases)
    assert all(case["latex_generation_source"]["source_sha256"] == oracle["latex_source"]["sha256"] for case in latex_cases)


def test_source_oracle_preserves_generator_input_without_semantic_guessing() -> None:
    oracle = build_oracle(
        _ADVERSARIAL / "controlled_suite.json",
        _ADVERSARIAL / "expected_results.json",
        _EQUATIONS / "generated_equation_suite.json",
        _EQUATIONS / "equation_corpus.tex",
    )
    cases = {case["case_id"]: case for case in oracle["cases"]}

    fraction = cases["fraction_positive"]["pages"][0]["elements"]
    assert [item["source_element_id"] for item in fraction] == [
        "numerator", "fraction-bar", "denominator"
    ]
    assert fraction[1]["authoritative_generation_input"]["kind"] == "line"

    inline = cases["chemistry_formula"]["pages"][0]["elements"][0]
    assert inline["source_element_kind"] == "inline_text"
    assert inline["source_atom_inventory"]["source_segment_count"] == len(inline["authoritative_generation_input"]["runs"])
    assert inline["source_atom_inventory"]["source_atom_count"] == len(inline["tokens"])
    assert sum(
        segment["source_length_codepoints"] for segment in inline["source_atom_inventory"]["source_segments"]
    ) == sum(len(run["text"]) for run in inline["authoritative_generation_input"]["runs"])
    assert all(segment["coverage_status"] == "complete" for segment in inline["source_atom_inventory"]["source_segments"])

    malformed = cases["malformed_incomplete_and_unknown"]["pages"][0]["elements"]
    assert any(item["source_text"] == "a +" for item in malformed)
    assert any(item["source_text"] == "(a + b" for item in malformed)

    latex = cases["continued_fraction_nested_depth"]["latex_generation_source"]
    assert r"\cfrac{1}{1 + \cfrac{z^2}{2 + \cfrac{z^2}{3 + \ddots}}}" in latex["source_text"]
    assert any(node["node_type"] == "delimited_group" for node in latex["notation_tree"]["children"])
    assert "semantic parse tree" in " ".join(oracle["limitations"])
    latex_source = (_EQUATIONS / "equation_corpus.tex").read_text(encoding="utf-8")
    source_start, source_end = latex["source_range"]
    assert latex_source[source_start:source_end] == latex["source_text"]


def test_source_oracle_is_deterministic_for_identical_generation_inputs() -> None:
    args = (
        _ADVERSARIAL / "controlled_suite.json",
        _ADVERSARIAL / "expected_results.json",
        _EQUATIONS / "generated_equation_suite.json",
        _EQUATIONS / "equation_corpus.tex",
    )
    first = build_oracle(*args)
    second = build_oracle(*args)
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)



def test_p2_binding_preserves_unique_ambiguous_and_absent_outcomes() -> None:
    elements = [
        {
            "source_element_id": "expression",
            "source_element_kind": "text",
            "source_text": "F = ma",
            "tokens": [{"token_id": "t0001", "start": 0, "end": 1}],
        },
        {
            "source_element_id": "repeated",
            "source_element_kind": "glyphs",
            "source_text": None,
            "tokens": [{"token_id": "t0001", "start": 0, "end": 1}],
            "authoritative_generation_input": {"glyphs": [{"text": "2", "x": 10, "y": 20}]},
        },
        {
            "source_element_id": "missing",
            "source_element_kind": "text",
            "source_text": "not present",
            "tokens": [{"token_id": "t0001", "start": 0, "end": 11}],
        },
    ]
    span = {
        "observation_id": "obs-span-1",
        "kind": "text_span",
        "text": "F = ma",
        "p2_identity_key": ["page", "address-1"],
        "evidence_location": {"role": "identity", "section": "mapper_input", "path": ["a"]},
        "nested_path": [],
        "source_address_id": "address-1",
        "page_number": 1,
    }
    span_characters = [
        {
            "observation_id": f"obs-span-char-{index}",
            "kind": "text_character",
            "text": character,
            "p2_identity_key": ["page", "address-1"],
            "evidence_location": {"role": "supporting", "section": "page_observations", "path": ["/text_rawdict/blocks/0/lines/0/spans/0"]},
            "nested_path": ["chars", index],
            "source_address_id": "address-1",
            "source_order": [0, 0, 0, index],
            "page_number": 1,
        }
        for index, character in enumerate("F = ma")
    ]
    observations = [
        span,
        *span_characters,
        {
            "observation_id": "obs-char-1",
            "kind": "text_character",
            "text": "2",
            "p2_identity_key": ["page", "address-2"],
            "evidence_location": {"role": "identity", "section": "mapper_input", "path": ["b"]},
            "nested_path": ["blocks", 0, "chars", 0],
            "source_address_id": "address-2",
            "origin": [10, 20],
            "page_number": 1,
        },
        {
            "observation_id": "obs-char-2",
            "kind": "text_character",
            "text": "2",
            "p2_identity_key": ["page", "address-3"],
            "evidence_location": {"role": "identity", "section": "mapper_input", "path": ["c"]},
            "nested_path": ["blocks", 0, "chars", 1],
            "source_address_id": "address-3",
            "origin": [11, 20],
            "page_number": 1,
        },
    ]

    statuses = bind_source_elements_to_p2(
        elements,
        observations,
        archive_id="archive-1",
        source_index_sha256="index-hash",
    )

    assert [item["status"] for item in statuses] == ["observed", "observed", "absent"]
    assert elements[0]["token_bindings"][0]["status"] == "observed_at_exact_character_positions"
    assert elements[0]["token_bindings"][0]["source_range"] == [0, 1]
    assert elements[0]["token_bindings"][0]["locator_granularity"] == "p2_character_nested_path_and_span_codepoint_range"
    assert len(elements[0]["token_bindings"][0]["observation_refs"]) == 1
    assert elements[1]["token_bindings"][0]["status"] == "observed_at_exact_character_position"
    assert elements[2]["token_bindings"][0]["status"] == "absent"
    assert elements[0]["p1_p2_binding"]["observation_refs"][0]["p2_identity_key"] == [
        "page", "address-1"
    ]
    assert elements[1]["token_bindings"][0]["observation_refs"][0]["nested_path"] == [
        "blocks", 0, "chars", 0
    ]



def test_p2_binding_maps_multiple_tokens_to_one_positioned_glyph() -> None:
    element = {
        "source_element_id": "charge",
        "source_element_kind": "glyphs",
        "source_text": None,
        "tokens": [
            {
                "token_id": "t0001",
                "surface": "3",
                "start": 0,
                "end": 1,
                "source_segment_id": "charge:glyph-1",
            },
            {
                "token_id": "t0002",
                "surface": "+",
                "start": 1,
                "end": 2,
                "source_segment_id": "charge:glyph-1",
            },
        ],
        "source_atom_inventory": {
            "source_segments": [
                {"source_segment_id": "charge:glyph-1"},
            ],
        },
        "authoritative_generation_input": {
            "glyphs": [{"text": "3+", "x": 10, "y": 20}],
        },
    }
    observation = {
        "observation_id": "obs-charge",
        "kind": "text_character",
        "text": "3+",
        "p2_identity_key": ["page", "charge"],
        "evidence_location": {
            "role": "identity",
            "section": "mapper_input",
            "path": ["charge"],
        },
        "nested_path": ["blocks", 0, "chars", 0],
        "source_address_id": "charge",
        "origin": [10, 20],
        "page_number": 1,
    }

    bindings = bind_source_elements_to_p2(
        [element],
        [observation],
        archive_id="archive-1",
        source_index_sha256="index-hash",
    )

    assert bindings[0]["status"] == "observed"
    assert len(element["token_bindings"]) == len(element["tokens"]) == 2
    assert [item["matched_surface"] for item in element["token_bindings"]] == ["3", "+"]
    assert [item["source_range"] for item in element["token_bindings"]] == [[0, 1], [1, 2]]
    assert all(
        item["status"] == "observed_at_exact_character_position"
        and item["observation_refs"][0]["observation_id"] == "obs-charge"
        for item in element["token_bindings"]
    )

def test_semantic_expectations_are_source_derived_and_review_gated() -> None:
    oracle = build_oracle(
        _ADVERSARIAL / "controlled_suite.json",
        _ADVERSARIAL / "expected_results.json",
        _EQUATIONS / "generated_equation_suite.json",
        _EQUATIONS / "equation_corpus.tex",
    )
    all_token_ids = []
    for case in oracle["cases"]:
        assert case["adjudication"]["status"] == "pending_independent_review"
        assert case["adjudication"]["reviewer"] is None
        for page in case["pages"]:
            for element in page["elements"]:
                semantic = element["semantic_expectations"]
                assert semantic["adjudication_status"] == "pending_independent_review"
                assert semantic["parse_status"] == "not_produced"
                assert semantic["tree"]["parse_status"] == "not_produced"
                assert semantic["tree"]["children"] == []
                assert semantic["source_atom_count"] == len(element["tokens"])
                assert semantic["source_atom_accounting"] == "accounted_in_separate_inventory"
                assert element["source_atom_inventory"]["source_atom_count"] == len(element["tokens"])
                all_token_ids.extend(token["token_id"] for token in element["tokens"])

    assert len(all_token_ids) == len(set(all_token_ids))

    continued = next(
        case for case in oracle["cases"]
        if case["case_id"] == "continued_fraction_nested_depth"
    )
    constructs = continued["latex_generation_source"]["semantic_expectations"]["constructs"]
    fractions = [item for item in constructs if item["family"] == "fraction"]
    assert len(fractions) == 3
    assert all(item["component_ranges"] for item in fractions)
    assert all(item["evidence_basis"] == "explicit_generation_source_syntax" for item in fractions)

    matrix = next(
        case for case in oracle["cases"]
        if case["case_id"] == "block_matrix_and_piecewise_function"
    )
    families = {
        item["family"]
        for item in matrix["latex_generation_source"]["semantic_expectations"]["constructs"]
    }
    assert "matrix_or_array" in families
    assert "piecewise_or_cases" in families


def test_generated_geometry_binding_uses_exact_p2_component_bounds() -> None:
    elements = [{
        "source_element_id": "fraction_bar",
        "source_element_kind": "line",
        "source_text": None,
        "tokens": [],
        "authoritative_generation_input": {
            "kind": "line",
            "p1": [10, 20],
            "p2": [40, 20],
        },
    }]
    observations = [{
        "observation_id": "drawing-1",
        "kind": "drawing_component",
        "bounds": [10, 20, 40, 20],
        "coordinate_space": "mupdf-top-left-y-down-unrotated",
        "attributes": {"provider_component_kind": "l"},
        "p2_identity_key": ["page", "address-1"],
        "evidence_location": {"role": "identity", "section": "mapper_input", "path": ["d"]},
        "nested_path": ["drawings", 0, "items", 0],
        "source_address_id": "address-1",
        "page_number": 1,
    }]
    bindings = bind_source_elements_to_p2(
        elements,
        observations,
        archive_id="archive-1",
        source_index_sha256="index-hash",
    )
    assert bindings[0]["status"] == "observed"
    assert bindings[0]["locator_granularity"] == "typed_drawing_component_position"
    assert bindings[0]["observation_refs"][0]["observation_id"] == "drawing-1"


def test_source_atom_inventory_is_lossless_for_whitespace_and_glyph_segments() -> None:
    oracle = build_oracle(
        _ADVERSARIAL / "controlled_suite.json",
        _ADVERSARIAL / "expected_results.json",
        _EQUATIONS / "generated_equation_suite.json",
        _EQUATIONS / "equation_corpus.tex",
    )
    elements = [
        element
        for case in oracle["cases"]
        for page in case["pages"]
        for element in page["elements"]
    ]

    text_element = next(
        element for element in elements
        if element["source_text"] and any(char.isspace() for char in element["source_text"])
    )
    assert any(token["surface"].isspace() for token in text_element["tokens"])
    assert "".join(token["surface"] for token in text_element["tokens"]) == text_element["source_text"]

    glyph_element = next(element for element in elements if element["source_element_kind"] == "glyphs")
    assert glyph_element["source_text"] is None
    assert glyph_element["tokens"]
    inventory = glyph_element["source_atom_inventory"]
    assert inventory["status"] == "complete"
    assert inventory["source_segment_count"] == len(glyph_element["authoritative_generation_input"]["glyphs"])
    for segment_index, segment in enumerate(inventory["source_segments"]):
        segment_tokens = [
            token for token in glyph_element["tokens"]
            if token["source_segment_id"] == segment["source_segment_id"]
        ]
        assert segment["coverage_status"] == "complete"
        assert "".join(token["surface"] for token in segment_tokens) == (
            glyph_element["authoritative_generation_input"]["glyphs"][segment_index]["text"]
        )

    # Source atoms are not semantic parse nodes. The semantic parse remains absent.
    assert glyph_element["semantic_expectations"]["tree"]["children"] == []
    assert glyph_element["semantic_expectations"]["parse_status"] == "not_produced"


def test_plain_candidate_inventory_finds_formulae_without_calling_arrows_chemistry() -> None:
    from scripts.build_notation_source_oracle import _plain_constructs

    source = "H2O NaCl Ca(OH)2 NH4+ SO4^2-; lim x->0 f(x)"
    candidates = _plain_constructs(source)
    formulas = [item["source_surface"] for item in candidates if item["family"] == "chemical_formula_candidate"]
    arrows = [item["source_surface"] for item in candidates if item["family"] == "reaction_or_relation_arrow_candidate"]
    assert {"H2O", "NaCl", "Ca(OH)2", "NH4+", "SO4^2-"} <= set(formulas)
    assert arrows == ["->"]
    assert all("non_exhaustive" in item["structure_status"] for item in candidates)


def test_text_binding_rejects_substring_and_duplicate_span_matches() -> None:
    element = {
        "source_element_id": "term",
        "source_element_kind": "text",
        "source_text": "F = ma",
        "tokens": [{"token_id": "t1", "start": 0, "end": 6}],
    }
    base = {
        "kind": "text_span",
        "text": "prefix F = ma suffix",
        "p2_identity_key": ["source", "span-1"],
        "evidence_location": {"role": "identity", "section": "mapper_input", "path": ["x"]},
        "nested_path": [],
        "source_address_id": "span-1",
        "page_number": 1,
    }
    absent = bind_source_elements_to_p2(
        [dict(element)], [dict(base, observation_id="substring")],
        archive_id="a", source_index_sha256="i",
    )
    assert absent[0]["status"] == "absent"
    duplicate = bind_source_elements_to_p2(
        [dict(element)], [
            dict(base, observation_id="one", text="F = ma"),
            dict(base, observation_id="two", text="F = ma", p2_identity_key=["source", "span-2"]),
        ],
        archive_id="a", source_index_sha256="i",
    )
    assert duplicate[0]["status"] == "ambiguous"







def test_textbox_overflow_is_accounted_as_expected_non_emission() -> None:
    element = {
        "source_element_id": "overflow",
        "source_element_kind": "textbox",
        "source_text": "too much text",
        "tokens": [{"token_id": "t1", "start": 0, "end": 13}],
        "generator_render_status": "textbox_overflow",
        "authoritative_generation_input": {"kind": "textbox", "text": "too much text", "rect": [0,0,5,5]},
    }
    result = bind_source_elements_to_p2(
        [element], [], archive_id="archive", source_index_sha256="index",
    )
    assert result[0]["status"] == "absent"
    assert element["pdf_render_disposition"] == "expected_not_rendered_due_to_textbox_overflow"
    assert "expected generator outcome" in result[0]["reason"]


def test_repeated_complete_text_spans_are_disambiguated_by_generator_baseline() -> None:
    element = {
        "source_element_id": "raised-two",
        "source_element_kind": "text",
        "source_text": "2",
        "tokens": [{"token_id": "t1", "start": 0, "end": 1}],
        "authoritative_generation_input": {
            "kind": "text", "text": "2", "x": 201, "y": 304, "fontsize": 15,
        },
    }
    common = {
        "kind": "text_span",
        "text": "2",
        "evidence_location": {"role": "identity", "section": "mapper_input", "path": ["span"]},
        "nested_path": [],
        "page_number": 1,
    }
    observations = [
        dict(common, observation_id="span-at-wrong-position", p2_identity_key=["source", "span-a"], source_address_id="span-a"),
        dict(common, observation_id="span-at-source-position", p2_identity_key=["source", "span-b"], source_address_id="span-b"),
        {
            "observation_id": "char-a", "kind": "text_character", "text": "2",
            "p2_identity_key": ["source", "span-a"],
            "evidence_location": {"role": "supporting", "section": "page_observations", "path": ["a"]},
            "nested_path": ["chars", 0], "source_address_id": "span-a",
            "source_order": [0, 0, 0, 0], "origin": [247, 304], "page_number": 1,
        },
        {
            "observation_id": "char-b", "kind": "text_character", "text": "2",
            "p2_identity_key": ["source", "span-b"],
            "evidence_location": {"role": "supporting", "section": "page_observations", "path": ["b"]},
            "nested_path": ["chars", 0], "source_address_id": "span-b",
            "source_order": [0, 0, 1, 0], "origin": [201, 304], "page_number": 1,
        },
    ]
    result = bind_source_elements_to_p2(
        [element], observations, archive_id="archive", source_index_sha256="index",
    )
    assert result[0]["status"] == "observed"
    assert result[0]["observation_refs"][0]["source_address_id"] == "span-b"
    assert element["p1_p2_binding"]["locator_granularity"] == "exact_text_span_and_first_character_baseline"
    assert element["token_bindings"][0]["observation_refs"][0]["observation_id"] == "char-b"


def test_repeated_complete_text_spans_remain_ambiguous_without_position_evidence() -> None:
    element = {
        "source_element_id": "raised-two",
        "source_element_kind": "text",
        "source_text": "2",
        "tokens": [{"token_id": "t1", "start": 0, "end": 1}],
    }
    common = {
        "kind": "text_span", "text": "2",
        "evidence_location": {"role": "identity", "section": "mapper_input", "path": ["span"]},
        "nested_path": [], "page_number": 1,
    }
    observations = [
        dict(common, observation_id="span-a", p2_identity_key=["source", "a"], source_address_id="a"),
        dict(common, observation_id="span-b", p2_identity_key=["source", "b"], source_address_id="b"),
    ]
    result = bind_source_elements_to_p2(
        [element], observations, archive_id="archive", source_index_sha256="index",
    )
    assert result[0]["status"] == "ambiguous"
    assert len(result[0]["observation_refs"]) == 2





def test_inline_text_runs_bind_to_ordered_spans_and_baseline_shifts() -> None:
    runs = [
        {"text": "2H"},
        {"text": "2", "baseline_shift": -3, "fontsize": 10},
        {"text": " + O"},
        {"text": "2", "baseline_shift": -3, "fontsize": 10},
        {"text": " -> 2H"},
        {"text": "2", "baseline_shift": -3, "fontsize": 10},
        {"text": "O"},
    ]
    element = {
        "source_element_id": "reaction", "source_element_kind": "inline_text",
        "source_text": None, "tokens": [], "source_atom_inventory": {"source_segments": []},
        "authoritative_generation_input": {"kind": "inline_text", "runs": runs},
    }
    texts = ["2H", "2", " + O", "2", " -> 2H", "2", "O"]
    spans = []
    chars = []
    x = 29.0
    for index, value in enumerate(texts):
        address = f"span-{index}"
        baseline = 61.6 + (3 if runs[index].get("baseline_shift") == -3 else 0)
        spans.append({
            "observation_id": f"span-obs-{index}", "kind": "text_span", "text": value,
            "p2_identity_key": ["source", address],
            "evidence_location": {"role": "identity", "section": "mapper_input", "path": [f"/pages/0/text_blocks/0/spans/{index}"]},
            "nested_path": [], "source_address_id": address, "source_order": [0,0,index],
            "page_number": 1, "coordinate_space": "mupdf-top-left-y-down-unrotated",
        })
        for char_index, char in enumerate(value):
            chars.append({
                "observation_id": f"char-{index}-{char_index}", "kind": "text_character", "text": char,
                "p2_identity_key": ["source", address],
                "evidence_location": {"role": "supporting", "section": "page_observations", "path": [f"/pages/0/text_blocks/0/spans/{index}/chars/{char_index}"]},
                "nested_path": ["chars", char_index], "source_address_id": address,
                "source_order": [0,0,index,char_index], "origin": [x, baseline],
                "page_number": 1,
            })
            x += 5
        x += 0.1

    # The source inventory is segment-scoped; tokenization is tested separately
    # by the source-oracle builder test below.
    element["source_atom_inventory"]["source_segments"] = [
        {"source_segment_id": f"case:p1:reaction:inline-run-{i}"}
        for i in range(1, 8)
    ]
    status = bind_source_elements_to_p2(
        [element], [*spans, *chars], archive_id="archive", source_index_sha256="index",
    )
    assert status[0]["status"] == "observed"
    assert len(element["p1_p2_binding"]["observation_refs"]) == 7
    assert element["p1_p2_binding"]["locator_granularity"] == "ordered_text_spans_and_run_baselines"


def test_mixed_layout_geometry_binds_rect_circle_polyline_and_image_occurrence() -> None:
    def observation(
        identifier: str, kind: str, *, provider_kind: str | None = None,
        points: list[list[float]] | None = None,
        bounds: list[float] | None = None,
    ) -> dict:
        attributes = {}
        if provider_kind is not None:
            attributes["provider_component_kind"] = provider_kind
        if points is not None:
            attributes["provider_component_points"] = points
        return {
            "observation_id": identifier,
            "kind": kind,
            "text": None,
            "p2_identity_key": ["source", identifier],
            "evidence_location": {"role": "identity", "section": "mapper_input", "path": [identifier]},
            "nested_path": ["payload", "items", 0] if kind == "drawing_component" else [],
            "source_address_id": identifier,
            "page_number": 1,
            "coordinate_space": "mupdf-top-left-y-down-unrotated",
            "bounds": bounds,
            "attributes": attributes,
        }

    rect = {
        "source_element_id": "rect", "source_element_kind": "rect", "source_text": None,
        "tokens": [], "authoritative_generation_input": {"kind": "rect", "rect": [26, 170, 118, 220]},
    }
    circle = {
        "source_element_id": "circle", "source_element_kind": "circle", "source_text": None,
        "tokens": [], "authoritative_generation_input": {"kind": "circle", "center": [185, 205], "radius": 18},
    }
    polyline = {
        "source_element_id": "polyline", "source_element_kind": "polyline", "source_text": None,
        "tokens": [], "authoritative_generation_input": {"kind": "polyline", "points": [[203, 205], [230, 205], [245, 190]]},
    }
    image = {
        "source_element_id": "image", "source_element_kind": "image", "source_text": None,
        "tokens": [], "authoritative_generation_input": {"kind": "image", "rect": [350, 175, 370, 195]},
    }

    k = 0.5522847498307936 * 18
    curves = [
        [[167,205],[167,205+k],[185-k,223],[185,223]],
        [[185,223],[185+k,223],[203,205+k],[203,205]],
        [[203,205],[203,205-k],[185+k,187],[185,187]],
        [[185,187],[185-k,187],[167,205-k],[167,205]],
    ]
    observations = [
        observation("rect-observation", "drawing_component", provider_kind="re", bounds=[26,170,118,220]),
        *[
            observation(f"circle-{i}", "drawing_component", provider_kind="c", points=curve)
            for i, curve in enumerate(curves)
        ],
        observation("polyline-a", "drawing_component", provider_kind="l", points=[[203,205],[230,205]]),
        observation("polyline-b", "drawing_component", provider_kind="l", points=[[230,205],[245,190]]),
        observation("image-occurrence", "image_occurrence", bounds=[350,175,370,195]),
    ]

    statuses = bind_source_elements_to_p2(
        [rect, circle, polyline, image], observations,
        archive_id="archive", source_index_sha256="index",
    )
    assert [item["status"] for item in statuses] == ["observed"] * 4
    assert len(rect["p1_p2_binding"]["observation_refs"]) == 1
    assert len(circle["p1_p2_binding"]["observation_refs"]) == 4
    assert len(polyline["p1_p2_binding"]["observation_refs"]) == 2
    assert len(image["p1_p2_binding"]["observation_refs"]) == 1
    assert circle["p1_p2_binding"]["locator_granularity"] == "four_provider_cubic_curves_and_control_points"
    assert polyline["p1_p2_binding"]["locator_granularity"] == "ordered_provider_line_components_and_endpoints"
    assert image["p1_p2_binding"]["locator_granularity"] == "image_occurrence_destination_rectangle"


def test_polyline_binding_does_not_accept_an_incomplete_component_set() -> None:
    element = {
        "source_element_id": "polyline", "source_element_kind": "polyline", "source_text": None,
        "tokens": [], "authoritative_generation_input": {"kind": "polyline", "points": [[0,0],[10,0],[10,10]]},
    }
    observation = {
        "observation_id": "only-first-segment", "kind": "drawing_component",
        "p2_identity_key": ["source", "one"], "evidence_location": {"role": "identity", "section": "mapper_input", "path": ["one"]},
        "nested_path": ["payload", "items", 0], "source_address_id": "one", "page_number": 1,
        "coordinate_space": "mupdf-top-left-y-down-unrotated",
        "attributes": {"provider_component_kind": "l", "provider_component_points": [[0,0],[10,0]]},
    }
    result = bind_source_elements_to_p2(
        [element], [observation], archive_id="archive", source_index_sha256="index",
    )
    assert result[0]["status"] == "ambiguous"
    assert "incomplete" in result[0]["reason"]


def test_source_oracle_allows_pending_adjudication_only_when_explicitly_requested(tmp_path: Path) -> None:
    candidate_suite = (
        Path(__file__).resolve().parents[2]
        / "docs" / "chatgpt" / "testdata" / "m2-03-v2-candidate"
        / "controlled_suite_v2_candidate.json"
    )
    outcomes_path = tmp_path / "pending-outcomes.json"
    outcomes_path.write_text(
        json.dumps({"schema_version": "1.0", "suite_id": "pending-probe", "cases": []}),
        encoding="utf-8",
    )
    equation_suite = _EQUATIONS / "generated_equation_suite.json"
    latex_source = _EQUATIONS / "equation_corpus.tex"

    with pytest.raises(ValueError, match="Every adversarial generated PDF requires an explicit expected outcome"):
        build_oracle(candidate_suite, outcomes_path, equation_suite, latex_source)

    oracle = build_oracle(
        candidate_suite,
        outcomes_path,
        equation_suite,
        latex_source,
        allow_pending_adjudication=True,
    )
    candidate_ids = {"fraction_competing_bars", "vector_arrow_ambiguous", "chemistry_charge_script"}
    cases = [case for case in oracle["cases"] if case["case_id"] in candidate_ids]
    assert {case["case_id"] for case in cases} == candidate_ids
    assert all(case["expected_outcome"] == "pending_independent_adjudication" for case in cases)
    assert all(case["expected_outcome_provenance"] is None for case in cases)
    assert all(case["expected_disposition_provenance"] == "generation_source_only" for case in cases)
    assert all(case["adjudication"]["status"] == "pending_independent_review" for case in cases)



def test_ai_semantic_disagreement_is_preserved_without_blocking_source_oracle(
    tmp_path: Path,
) -> None:
    adjudication_path = _EQUATIONS / "m2-03-independent-ai-semantic-adjudication.json"

    # Create a deliberate disagreement in an isolated copy of the
    # expected-outcomes fixture. Do not modify the authoritative fixture.
    expected_results = json.loads(
        (_ADVERSARIAL / "expected_results.json").read_text(encoding="utf-8")
    )
    quantity_expected = next(
        case for case in expected_results["cases"]
        if case["case_id"] == "quantity_unit"
    )
    quantity_expected["expected_outcome"] = "recognized"

    conflicting_outcomes_path = tmp_path / "expected_results.json"
    conflicting_outcomes_path.write_text(
        json.dumps(expected_results, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    oracle = build_oracle(
        _ADVERSARIAL / "controlled_suite.json",
        conflicting_outcomes_path,
        _EQUATIONS / "generated_equation_suite.json",
        _EQUATIONS / "equation_corpus.tex",
        semantic_adjudication_path=adjudication_path,
    )

    quantity = next(
        case for case in oracle["cases"]
        if case["case_id"] == "quantity_unit"
    )

    assert quantity["expected_outcome"] == "recognized"
    assert quantity["ai_semantic_adjudication"]["disposition"] == "recognized_with_profile"
    assert quantity["ai_semantic_adjudication"]["outcome_comparison"] == {
        "status": "conflict_requires_independent_resolution",
        "existing_expected_outcome_candidate": "recognized",
        "ai_semantic_disposition_candidate": "recognized_with_profile",
        "production_acceptance": False,
    }
    assert quantity["expected_outcome_provenance"]["source_path"].endswith(
        "expected_results.json"
    )
    assert quantity["ai_semantic_adjudication"]["production_acceptance"] is False

