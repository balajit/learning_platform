"""R4 production-path integration checks for domain metadata."""

from __future__ import annotations

from learning_platform.pipeline.document.emit import (
    _attach_problem_solution_metadata,
    _math_reconstruction_result,
    emit_nodes,
)
from learning_platform.pipeline.document.models import (
    Block,
    BlockKind,
    Column,
    Detector,
    Line,
    PageLayout,
    Span,
    SpanProvenance,
)


def _line(text: str) -> Line:
    return Line(
        spans=[Span(text=text, bbox=(0.0, 0.0, 180.0, 12.0), size=12.0)],
        bbox=(0.0, 0.0, 180.0, 12.0),
        is_display_math=True,
    )


def _sourced_line(text: str, y: float, reference: str, *, display: bool) -> Line:
    return Line(
        spans=[Span(
            text=text,
            bbox=(0.0, y, 180.0, y + 12.0),
            size=12.0,
            provenance=SpanProvenance(source_reference=reference),
        )],
        bbox=(0.0, y, 180.0, y + 12.0),
        is_display_math=display,
    )


def test_native_reconstruction_path_attaches_chemistry_profile() -> None:
    result = _math_reconstruction_result(_line("2H2 + O2 → 2H2O"))

    assert result is not None
    assert result.domain_classification == "chemistry_reaction"
    assert result.chemistry_profile["kind"] == "reaction"
    assert result.chemistry_profile["reaction"]["status"] == "parsed"
    assert result.chemistry_profile["validation"]["status"] == "valid"


def test_production_chemistry_classifier_is_conservative_for_no_digit_forms() -> None:
    chemistry = {"NaCl", "Na+", "Cl-", "H+", "Fe3+", "NH4+", "O2"}
    ambiguous = {"Na", "Cl", "CO", "Fe", "AB", "x1"}

    for source in chemistry:
        result = _math_reconstruction_result(_line(source))
        assert result is not None, source
        assert result.domain_classification == "chemistry_formula", source
    for source in ambiguous:
        result = _math_reconstruction_result(_line(source))
        assert result is not None, source
        assert result.domain_classification == "unknown_scientific_expression", source


def test_public_emit_path_attaches_chemistry_metadata() -> None:
    line = _line("2H2 + O2 → 2H2O")
    line.is_display_math = True
    layout = PageLayout(
        page_no=1,
        width=200.0,
        height=100.0,
        columns=[Column(blocks=[Block(
            kind=BlockKind.EQUATION_SET,
            bbox=(0.0, 0.0, 200.0, 100.0),
            lines=[line],
        )])],
    )

    nodes = emit_nodes(layout)

    equations = [node for node in nodes
                 if node.get("content", {}).get("type") == "equation"]
    assert equations
    profile = equations[0]["metadata"]["math_reconstruction"]["chemistry_profile"]
    assert profile["kind"] == "reaction"


def test_ordinary_equation_does_not_create_problem_graph() -> None:
    nodes = [{
        "id": "equation-1",
        "content": {"type": "equation", "latex": "x = 1"},
        "metadata": {"source_references": ["line/1"]},
    }]

    _attach_problem_solution_metadata(nodes)

    assert "problem_solution" not in nodes[0]["metadata"]


def test_worked_example_requires_explicit_source_boundary() -> None:
    nodes = [{
        "id": "heading-1",
        "content": {"type": "heading", "text": {"runs": [{"text": "Example 1:"}]}},
        "metadata": {"source_references": ["heading/1"]},
    }, {
        "id": "prompt-1",
        "content": {"type": "paragraph", "text": "Find the result."},
        "metadata": {"source_references": ["line/1"]},
    }, {
        "id": "equation-2",
        "content": {"type": "equation", "latex": "x = 1"},
        "metadata": {"source_references": ["line/2"]},
    }]

    _attach_problem_solution_metadata(nodes)

    graph = nodes[0]["metadata"]["problem_solution"]
    assert graph["status"] == "observed"
    assert graph["steps"][2]["equation_references"] == ["equation-2"]
    assert graph["steps"][1]["source_references"] == ["line/1"]
    assert graph["relationships"] == []


def test_public_emit_groups_cross_block_worked_example_and_inline_math() -> None:
    layout = PageLayout(
        page_no=1,
        width=200.0,
        height=160.0,
        columns=[Column(blocks=[
            Block(kind=BlockKind.HEADING, bbox=(0, 0, 200, 15),
                  lines=[_sourced_line("Example 1:", 0, "heading/1", display=False)]),
            Block(kind=BlockKind.PROSE, bbox=(0, 20, 200, 35),
                  lines=[_sourced_line("Find the speed.", 20, "prompt/1", display=False)]),
            Block(kind=BlockKind.EQUATION_SET, bbox=(0, 40, 200, 55),
                  lines=[_sourced_line("v = d/t", 40, "equation/1", display=True)]),
            Block(kind=BlockKind.PROSE, bbox=(0, 60, 200, 75),
                  lines=[Line(
                      spans=[
                          Span(text="Therefore ", bbox=(0, 60, 70, 72), size=12,
                               provenance=SpanProvenance(source_reference="inline/1")),
                          Span(text="v = d/t", bbox=(70, 60, 130, 72), size=12,
                               provenance=SpanProvenance(
                                   source_reference="inline/1", detector=Detector.MATH)),
                      ],
                      bbox=(0, 60, 130, 72),
                  )]),
        ])],
    )

    nodes = emit_nodes(layout)
    anchors = [node for node in nodes if "problem_solution" in node.get("metadata", {})]

    assert len(anchors) == 1
    graph = anchors[0]["metadata"]["problem_solution"]
    assert graph["status"] == "observed"
    assert any(step["equation_references"] for step in graph["steps"])
    assert any(
        ":inline-equation:" in ref
        for step in graph["steps"]
        for ref in step["equation_references"]
    )
    assert [step["source_references"] for step in graph["steps"]] == [
        ["heading/1"], ["prompt/1"], ["equation/1"], ["inline/1"],
    ]


def test_public_emit_keeps_independent_examples_and_incidental_prose_separate() -> None:
    def example(number: int, y: float) -> list[Block]:
        return [
            Block(kind=BlockKind.HEADING, bbox=(0, y, 200, y + 15),
                  lines=[_sourced_line(f"Example {number}:", y, f"h/{number}", display=False)]),
            Block(kind=BlockKind.EQUATION_SET, bbox=(0, y + 20, 200, y + 35),
                  lines=[_sourced_line(f"x = {number}", y + 20, f"e/{number}", display=True)]),
        ]

    layout = PageLayout(
        page_no=1,
        width=200.0,
        height=200.0,
        columns=[Column(blocks=[
            *example(1, 0),
            Block(kind=BlockKind.PROSE, bbox=(0, 60, 200, 75),
                  lines=[_sourced_line(
                      "The solution therefore follows.", 60, "plain/1", display=False,
                  )]),
            *example(2, 90),
        ])],
    )

    nodes = emit_nodes(layout)
    anchors = [node for node in nodes if "problem_solution" in node.get("metadata", {})]

    assert len(anchors) == 2
    assert all(anchor["metadata"]["problem_solution"]["status"] == "observed"
               for anchor in anchors)
    assert all(
        "problem_solution" not in node.get("metadata", {})
        for node in nodes
        if node.get("metadata", {}).get("extraction_source_references") == ["plain/1"]
    )


def test_public_emit_splits_explicit_examples_within_one_source_block() -> None:
    def math_line(text: str, y: float, reference: str) -> Line:
        return Line(
            spans=[Span(
                text=text,
                bbox=(0, y, 180, y + 12),
                size=12,
                provenance=SpanProvenance(
                    source_reference=reference,
                    detector=Detector.MATH,
                ),
            )],
            bbox=(0, y, 180, y + 12),
        )

    block = Block(
        kind=BlockKind.PROSE,
        bbox=(0, 0, 200, 60),
        lines=[
            _sourced_line("Example 1: find x", 0, "h/1", display=False),
            math_line("x = 1", 18, "e/1"),
            _sourced_line("Example 2: find y", 36, "h/2", display=False),
            math_line("y = 2", 54, "e/2"),
        ],
    )

    nodes = emit_nodes(PageLayout(
        page_no=1,
        width=200,
        height=100,
        columns=[Column(blocks=[block])],
    ))
    anchors = [node for node in nodes if "problem_solution" in node.get("metadata", {})]

    assert len(anchors) == 2
    assert {
        tuple(
            tuple(step["source_references"])
            for step in anchor["metadata"]["problem_solution"]["steps"]
        )
        for anchor in anchors
    } == {(('h/1',), ('e/1',)), (('h/2',), ('e/2',))}


def test_native_pdf_public_path_reaches_canonical_reload(tmp_path) -> None:
    import pymupdf

    from learning_platform.models.document import CanonicalDocument
    from learning_platform.pipeline.document.extraction import (
        DocumentExtraction,
        build_extraction_archive,
        capture_page,
        load_extraction_archive,
    )
    from learning_platform.pipeline.document.runner import extract_page_layout
    from learning_platform.pipeline.document.structure import (
        build_pages_and_units,
        layouts_to_nodes,
    )

    source = tmp_path / "native-equation.pdf"
    with pymupdf.open() as document:
        page = document.new_page(width=400, height=300)
        page.insert_text((40, 60), "Example 1: find the reaction result.", fontsize=14)
        page.insert_text((40, 100), "2H2 + O2 -> 2H2O", fontsize=16)
        page.insert_text(
            (40, 140),
            "Therefore the observed source remains unbalanced if changed.",
            fontsize=12,
        )
        document.save(source)

    with pymupdf.open(source) as document:
        layout, history = extract_page_layout(document[0], str(source))
        captured = capture_page(document[0], "native-equation", 1)

    assert history
    node_dicts = layouts_to_nodes([layout])
    built = build_pages_and_units(node_dicts, validation_failures=[])
    assert built is not None
    pages, units, nodes = built
    canonical = CanonicalDocument(source=str(source), title=source.name, nodes=nodes)
    reloaded = CanonicalDocument.model_validate(canonical.model_dump(mode="json"))
    archive = build_extraction_archive(DocumentExtraction(
        document_id="native-equation",
        page_count=1,
        pages=(captured.evidence,),
    ))
    archive_path = archive.write(tmp_path / "archive")
    archive_reload = load_extraction_archive(archive_path)

    assert pages and reloaded.nodes
    assert [node.id for node in reloaded.nodes] == [node.id for node in nodes]
    assert any(node.content.type == "paragraph" for node in reloaded.nodes)
    assert archive_reload.evidence.pages[0].page_number == 1
    assert archive_reload.evidence.document_id == "native-equation"
