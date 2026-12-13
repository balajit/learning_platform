"""Behavioral tests for the isolated equation-processing prototype."""

from __future__ import annotations

import json
from pathlib import Path

import pymupdf
import pytest

from learning_platform.prototypes.equations.corpus import load_corpus
from learning_platform.prototypes.equations.latex_parser import SympyLatexParser
from learning_platform.prototypes.equations.pdf_builder import render_corpus_tex
from learning_platform.prototypes.equations.pdf_reader import PyMuPDFEquationReader
from learning_platform.prototypes.equations.latex_structure import LatexStructureParser
from learning_platform.prototypes.equations.reconstruction_compare import compare_structures

CORPUS_PATH = (
    Path(__file__).parent / "fixtures" / "equations" / "reconstruction_corpus_v1.json.gz"
)


def test_corpus_has_broad_domain_and_topic_coverage() -> None:
    corpus = load_corpus(CORPUS_PATH)
    assert len(corpus.entries) == 68
    assert {entry.domain for entry in corpus.entries} == {
        "mathematics",
        "numerical_analysis",
        "physics",
        "chemistry",
    }
    assert len({entry.topic for entry in corpus.entries}) >= 20
    assert len({entry.entry_id for entry in corpus.entries}) == len(corpus.entries)


def test_latex_parser_parses_fourier_series_and_preserves_source() -> None:
    corpus = load_corpus(CORPUS_PATH)
    entry = next(item for item in corpus.entries if item.entry_id == "math-fourier-series")
    result = SympyLatexParser().parse(entry)
    assert result.status == "ambiguous"
    assert result.source_latex == entry.latex
    assert len(result.alternatives) >= 2
    assert all("Sum" in alternative for alternative in result.alternatives)


def test_latex_parser_does_not_claim_chemical_markup_as_symbolically_parsed() -> None:
    corpus = load_corpus(CORPUS_PATH)
    entry = next(item for item in corpus.entries if item.entry_id == "chem-water-reaction")
    result = SympyLatexParser().parse(entry)
    assert result.status == "unsupported"
    assert result.source_latex == entry.latex
    assert "syntax-only" in result.diagnostics[0]


def test_tex_builder_contains_domain_packages_and_each_entry_id() -> None:
    corpus = load_corpus(CORPUS_PATH)
    tex = render_corpus_tex(corpus)
    assert r"\usepackage[version=4]{mhchem}" in tex
    assert r"\usepackage{amsmath,amssymb,mathtools,bm,esint}" in tex
    for entry in corpus.entries:
        assert entry.entry_id in tex
        assert entry.latex in tex


def test_pdf_reader_captures_text_characters_and_geometry(tmp_path: Path) -> None:
    path = tmp_path / "observation-fixture.pdf"
    document = pymupdf.open()
    page = document.new_page(width=300, height=200)
    page.insert_text((30, 50), "E = mc^2", fontsize=16)
    page.draw_line((25, 70), (150, 70), width=1)
    document.save(path)
    document.close()

    observed = PyMuPDFEquationReader().read(path)
    assert observed.page_count == 1
    assert observed.pages[0].text_unsorted.strip() == "E = mc^2"
    assert observed.pages[0].character_count == len("E = mc^2")
    assert observed.pages[0].blocks[0].lines[0].spans[0].characters[0].value == "E"
    assert observed.pages[0].blocks[0].lines[0].spans[0].characters[0].bbox is not None
    assert observed.pages[0].drawings
    assert observed.pages[0].text_traces
    assert observed.pages[0].text_traces[0].characters
    assert observed.pages[0].span_stream_text
    assert len(observed.source_sha256) == 64


def test_corpus_json_round_trips_through_pydantic() -> None:
    corpus = load_corpus(CORPUS_PATH)
    reloaded = type(corpus).model_validate_json(corpus.model_dump_json())
    assert reloaded == corpus
    assert json.loads(corpus.model_dump_json())["schema_version"] == "1.0"


@pytest.mark.slow
def test_generated_corpus_pdf_is_readable_end_to_end(tmp_path: Path) -> None:
    from learning_platform.prototypes.equations.driver import run_prototype

    corpus = load_corpus(CORPUS_PATH)
    report = run_prototype(corpus_path=CORPUS_PATH, output_dir=tmp_path)
    observation = report.pdf_observation
    assert report.pdf_build is not None
    assert report.pdf_build.status == "compiled"
    assert report.pdf_build.page_count == len(corpus.entries)
    assert observation.page_count == len(corpus.entries)
    assert sum(page.character_count for page in observation.pages) > 1_000
    assert all(page.blocks for page in observation.pages)
    assert len(report.page_cases) == len(corpus.entries)
    reconstruction_report = json.loads((tmp_path / "reconstruction_report.json").read_text(encoding="utf-8"))
    assert reconstruction_report["case_count"] == len(corpus.entries)
    assert reconstruction_report["cases"][0]["source_tree"]["source_latex"] == corpus.entries[0].latex
    for entry, page, case in zip(corpus.entries, observation.pages, report.page_cases, strict=True):
        assert entry.entry_id in page.text_unsorted
        assert case.entry_id == entry.entry_id
        assert case.source_latex == entry.latex
        assert case.character_stream_text == page.character_stream_text
        assert case.symbolic_parse_status in {"parsed", "ambiguous", "unsupported", "failed"}


def test_latex_structure_parser_builds_fraction_radical_and_script_nodes() -> None:
    from learning_platform.prototypes.equations.models import EquationCorpusEntry

    entry = EquationCorpusEntry(entry_id="unit-expression-tree", domain="mathematics",
        topic="algebra", subtopic="nested structure", difficulty="advanced",
        latex=r"\frac{x_i^2+\sqrt{y}}{n+1}")
    tree = LatexStructureParser().parse(entry)
    kinds = []
    def visit(node):
        kinds.append(node.kind)
        for child in node.children:
            visit(child)
    visit(tree.root)
    assert {"fraction", "radical", "script"}.issubset(set(kinds))
    assert tree.source_latex == entry.latex
    assert not tree.diagnostics


def test_source_pdf_feature_comparison_reports_missing_geometry_candidates() -> None:
    from learning_platform.prototypes.equations.models import PageObservation
    from learning_platform.prototypes.equations.reconstruction_models import GeometryReconstruction

    entry = load_corpus(CORPUS_PATH).entries[2]
    tree = LatexStructureParser().parse(entry)
    page = PageObservation(page_index=0, width=600, height=800, rotation=0,
        text_unsorted="", text_sorted="", span_stream_text="", character_stream_text="",
        word_count_unsorted=0, word_count_sorted=0, character_count=0)
    geometry = GeometryReconstruction(entry_id=entry.entry_id, page_index=0, glyphs=(), candidates=())
    comparison = compare_structures(entry.entry_id, tree.root, geometry)
    assert comparison.status in {"partial_relationship_match", "relationship_mismatch", "not_comparable"}
    assert comparison.entry_id == entry.entry_id



def test_layout_reconstructor_attaches_fraction_operands_by_bar_partition() -> None:
    from learning_platform.prototypes.equations.layout_reconstructor import GeometryReconstructor
    from learning_platform.prototypes.equations.models import (
        BlockObservation, CharacterObservation, DrawingObservation, LineObservation,
        PageObservation, SpanObservation,
    )
    from learning_platform.prototypes.equations.reconstruction_models import SourceExpressionNode
    from learning_platform.prototypes.equations.reconstruction_compare import compare_structures

    def span(text: str, y0: float, y1: float) -> SpanObservation:
        chars = tuple(
            CharacterObservation(index=i, value=char,
                bbox=(50.0 + i * 9, y0, 58.0 + i * 9, y1),
                origin=(50.0 + i * 9, y1))
            for i, char in enumerate(text)
        )
        return SpanObservation(index=0, text=text, bbox=(50.0, y0, 58.0 + (len(text)-1)*9, y1),
            origin=(50.0, y1), font="Test", size=12.0, characters=chars)

    page = PageObservation(
        page_index=0, width=200, height=120, rotation=0,
        text_unsorted="a+b c+d", text_sorted="a+b c+d",
        span_stream_text="a+bc+d", character_stream_text="a+bc+d",
        blocks=(BlockObservation(index=0, block_type=0, lines=(
            LineObservation(index=0, bbox=(50, 20, 76, 32), spans=(span("a+b", 20, 32),)),
            LineObservation(index=1, bbox=(50, 52, 76, 64), spans=(span("c+d", 52, 64),)),
        )),),
        drawings=(DrawingObservation(index=0, bbox=(48, 40, 80, 41),
            item_count=1, width=0.5),),
        word_count_unsorted=2, word_count_sorted=2, character_count=6,
    )
    geometry = GeometryReconstructor().reconstruct("fraction-case", page)
    fraction = next(item for item in geometry.relations if item.relation == "fraction")
    groups = {role: indices for role, indices in fraction.operand_groups}
    assert len(groups["numerator"]) == 3
    assert len(groups["denominator"]) == 3

    source = SourceExpressionNode(
        node_id="0", kind="fraction", value="frac",
        children=(
            SourceExpressionNode(node_id="0.0", kind="group", source_start=6, source_end=9,
                children=(SourceExpressionNode(node_id="0.0.0", kind="symbol", value="a", source_start=6, source_end=7),
                          SourceExpressionNode(node_id="0.0.1", kind="operator", value="+", source_start=7, source_end=8),
                          SourceExpressionNode(node_id="0.0.2", kind="symbol", value="b", source_start=8, source_end=9))),
            SourceExpressionNode(node_id="0.1", kind="group", source_start=9, source_end=12,
                children=(SourceExpressionNode(node_id="0.1.0", kind="symbol", value="c", source_start=9, source_end=10),
                          SourceExpressionNode(node_id="0.1.1", kind="operator", value="+", source_start=10, source_end=11),
                          SourceExpressionNode(node_id="0.1.2", kind="symbol", value="d", source_start=11, source_end=12))),
        ), source_start=0, source_end=12,
    )
    comparison = compare_structures("fraction-case", source, geometry)
    assert comparison.status == "relationship_match"
    assert comparison.matched_relationships == ("fraction:0",)


def test_layout_reconstructor_attaches_superscript_to_nearest_base() -> None:
    from learning_platform.prototypes.equations.layout_reconstructor import GeometryReconstructor
    from learning_platform.prototypes.equations.models import (
        BlockObservation, CharacterObservation, LineObservation, PageObservation, SpanObservation,
    )

    base = CharacterObservation(index=0, value="x", bbox=(20, 30, 30, 45), origin=(20, 45))
    script = CharacterObservation(index=0, value="2", bbox=(31, 20, 37, 29), origin=(31, 26))
    base_span = SpanObservation(index=0, text="x", bbox=(20, 30, 30, 45),
        origin=(20, 45), font="Test", size=12.0, characters=(base,))
    script_span = SpanObservation(index=1, text="2", bbox=(31, 20, 37, 29),
        origin=(31, 26), font="Test", size=7.0, characters=(script,))
    page = PageObservation(
        page_index=0, width=100, height=100, rotation=0,
        text_unsorted="x2", text_sorted="x2", span_stream_text="x2",
        character_stream_text="x2",
        blocks=(BlockObservation(index=0, block_type=0, lines=(
            LineObservation(index=0, bbox=(20, 20, 37, 45), spans=(base_span, script_span)),
        )),),
        word_count_unsorted=1, word_count_sorted=1, character_count=2,
    )
    geometry = GeometryReconstructor().reconstruct("script-case", page)
    superscript = next(item for item in geometry.relations if item.relation == "superscript")
    assert superscript.operand_groups == (("base", (0,)), ("script", (1,)))
    assert geometry.graph_resolution is not None
    assert geometry.graph_resolution.selected_relation_indices == (0,)



def test_source_to_layout_operand_validation_reports_exact_fraction_and_errors() -> None:
    from learning_platform.prototypes.equations.reconstruction_models import (
        GeometryReconstruction, GlyphBox, LayoutRelation, SourceExpressionNode,
    )
    source = SourceExpressionNode(node_id="0", kind="fraction", value="frac",
        children=(
            SourceExpressionNode(node_id="0.0", kind="group", source_start=6, source_end=9,
                children=(SourceExpressionNode(node_id="0.0.0", kind="symbol", value="x", source_start=6, source_end=7),
                          SourceExpressionNode(node_id="0.0.1", kind="operator", value="+", source_start=7, source_end=8),
                          SourceExpressionNode(node_id="0.0.2", kind="number", value="1", source_start=8, source_end=9))),
            SourceExpressionNode(node_id="0.1", kind="group", source_start=10, source_end=11,
                children=(SourceExpressionNode(node_id="0.1.0", kind="symbol", value="y", source_start=10, source_end=11),)),
        ), source_start=0, source_end=12)
    glyphs = tuple(GlyphBox(value=value, bbox=(float(i * 10), 10, float(i * 10 + 8), 20),
        block_index=0, line_index=0, span_index=0, character_index=i)
        for i, value in enumerate("x+1y"))
    geometry = GeometryReconstruction(entry_id="fraction-validation", page_index=0,
        glyphs=glyphs, candidates=(), relations=(LayoutRelation(
            relation="fraction", anchor_glyph_indices=(),
            operand_groups=(("numerator", (0, 1, 2)), ("denominator", (3,))),
            evidence=("test-fixture",), confidence=1.0),))
    result = compare_structures("fraction-validation", source, geometry)
    assert result.status == "relationship_match"
    assert result.validation_precision == 1.0
    assert result.validation_recall == 1.0
    assert result.exact_relationship_count == 1
    assert all(item.exact for item in result.relationship_validations[0].operands)

    incorrect_geometry = geometry.model_copy(update={"relations": (LayoutRelation(
        relation="fraction", anchor_glyph_indices=(),
        operand_groups=(("numerator", (0, 1)), ("denominator", (3,))),
        evidence=("incorrect-membership",), confidence=0.5),)})
    incorrect = compare_structures("fraction-validation", source, incorrect_geometry)
    assert incorrect.status == "partial_relationship_match"
    numerator = next(item for item in incorrect.relationship_validations[0].operands
        if item.role == "numerator")
    assert numerator.missing_text == "1"
    assert numerator.recall < 1.0


def test_source_to_layout_validation_keeps_unknown_commands_unscorable() -> None:
    from learning_platform.prototypes.equations.reconstruction_models import (
        GeometryReconstruction, LayoutRelation,
    )
    entry = load_corpus(CORPUS_PATH).entries[0].model_copy(update={
        "latex": r"\frac{\unknownsymbol}{x}"})
    tree = LatexStructureParser().parse(entry)
    geometry = GeometryReconstruction(entry_id=entry.entry_id, page_index=0,
        glyphs=(), candidates=(), relations=(LayoutRelation(
            relation="fraction", anchor_glyph_indices=(),
            operand_groups=(("numerator", ()), ("denominator", ())),
            evidence=("empty-test",), confidence=0.1),))
    result = compare_structures(entry.entry_id, tree.root, geometry)
    numerator = next(item for item in result.relationship_validations[0].operands
        if item.role == "numerator")
    assert numerator.status == "unscorable"
    assert numerator.expected_text is None



def test_relation_matching_uses_global_one_to_one_assignment() -> None:
    from learning_platform.prototypes.equations.reconstruction_compare import (
        _maximum_weight_assignment,
    )
    # A greedy first-row choice scores 9, but the global assignment scores 16.
    assert _maximum_weight_assignment([[9, 8], [8, 0]]) == {0: 1, 1: 0}
