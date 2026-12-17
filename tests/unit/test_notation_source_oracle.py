from __future__ import annotations

import json
from pathlib import Path

from scripts.build_notation_source_oracle import build_oracle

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

    assert oracle["case_count"] == 44
    assert oracle["corpora"]["adversarial"]["case_count"] == 22
    assert oracle["corpora"]["equation"]["case_count"] == 22
    assert len({case["case_id"] for case in oracle["cases"]}) == 44
    assert oracle["oracle_basis"] == "exact_pdf_generation_inputs"
    assert oracle["recognizer_independence"].startswith("source-derived")

    adversarial_cases = [case for case in oracle["cases"] if case["corpus"] == "adversarial"]
    equation_cases = [case for case in oracle["cases"] if case["corpus"] == "equation"]
    assert len(adversarial_cases) == 22
    assert len(equation_cases) == 22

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

    latex_cases = [case for case in equation_cases if "latex_generation_source" in case]
    assert len(latex_cases) == 6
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

    malformed = cases["malformed_incomplete_and_unknown"]["pages"][0]["elements"]
    assert any(item["source_text"] == "a +" for item in malformed)
    assert any(item["source_text"] == "(a + b" for item in malformed)

    latex = cases["continued_fraction_nested_depth"]["latex_generation_source"]
    assert r"\cfrac{1}{1 + \cfrac{z^2}{2 + \cfrac{z^2}{3 + \ddots}}}" in latex["source_text"]
    assert any(node["node_type"] == "delimited_group" for node in latex["notation_tree"]["children"])
    assert "semantic parse tree" in " ".join(oracle["limitations"])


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
