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
        spans=[
            Span(
                text=text,
                bbox=(0.0, y, 180.0, y + 12.0),
                size=12.0,
                provenance=SpanProvenance(source_reference=reference),
            )
        ],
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


def test_independent_semantic_adjudication_matrix() -> None:
    # Expected dispositions are adjudicated from notation semantics, not
    # inferred from whether the chemistry grammar happens to accept a string.
    cases = (
        ("2H2 + O2 -> 2H2O", "chemistry_reaction", "subscripted molecular participants"),
        ("NaCl -> Na+ + Cl-", "chemistry_reaction", "salt and ionic products"),
        ("H+ + OH- -> H2O", "chemistry_reaction", "explicit ionic charges"),
        (
            "2 CH 4 (g) ⇌ C 2 H 2 (g) + 3 H 2 (g)",
            "chemistry_reaction",
            "source-corpus molecular formula with spaced glyph runs",
        ),
        (
            "CaF 2 (s) ⇌ Ca 2+ (aq) + 2 F - (aq)",
            "chemistry_reaction",
            "source-corpus ionic reaction with spaced charges and phases",
        ),
        ("N 2 + 3H 2 ⇌ 2NH 3", "chemistry_reaction", "source-corpus spaced molecular formula"),
        (
            "AgCl(s) ⇌ Ag + (aq) + Cl - (aq)",
            "chemistry_reaction",
            "source-corpus phase-adjacent ionic charge notation",
        ),
        (
            "aA + bB ⇌ cC + dD",
            "unknown_scientific_expression",
            "abstract species are not element formulas",
        ),
        ("NaCl", "chemistry_formula", "multi-letter element symbols in a compound"),
        ("Na+", "chemistry_formula", "explicit ionic charge"),
        ("H2O", "chemistry_formula", "multi-element subscripted formula"),
        ("CO2", "chemistry_formula", "multi-element formula with an explicit subscript"),
        ("CO", "unknown_scientific_expression", "uppercase identifier is ambiguous"),
        ("Na", "unknown_scientific_expression", "single element symbol is context-dependent"),
        ("O2", "unknown_scientific_expression", "single-element subscript can be an identifier"),
        ("H2", "unknown_scientific_expression", "single-element subscript can be an identifier"),
        ("C2", "unknown_scientific_expression", "single-element subscript can be an identifier"),
        (
            "CO -> NO",
            "unknown_scientific_expression",
            "arrow plus uppercase identifiers is ambiguous",
        ),
        (
            "C -> O",
            "unknown_scientific_expression",
            "element symbols alone do not establish reaction semantics",
        ),
        ("x -> y", "unknown_scientific_expression", "ordinary mathematical mapping"),
    )

    for source, expected, rationale in cases:
        result = _math_reconstruction_result(_line(source))
        assert result is not None, source
        assert result.domain_classification == expected, (source, rationale)
        if expected == "chemistry_reaction":
            assert result.chemistry_profile["kind"] == "reaction", source
            assert "reaction-arrow" in result.domain_evidence, source
        elif expected == "chemistry_formula":
            assert result.chemistry_profile["kind"] == "formula", source
            assert result.domain_evidence, source
        else:
            assert result.chemistry_profile is None, source
            assert result.domain_classification == "unknown_scientific_expression", source


def test_public_emit_path_attaches_chemistry_metadata() -> None:
    line = _line("2H2 + O2 → 2H2O")
    line.is_display_math = True
    layout = PageLayout(
        page_no=1,
        width=200.0,
        height=100.0,
        columns=[
            Column(
                blocks=[
                    Block(
                        kind=BlockKind.EQUATION_SET,
                        bbox=(0.0, 0.0, 200.0, 100.0),
                        lines=[line],
                    )
                ]
            )
        ],
    )

    nodes = emit_nodes(layout)

    equations = [node for node in nodes if node.get("content", {}).get("type") == "equation"]
    assert equations
    profile = equations[0]["metadata"]["math_reconstruction"]["chemistry_profile"]
    assert profile["kind"] == "reaction"


def test_ordinary_equation_does_not_create_problem_graph() -> None:
    nodes = [
        {
            "id": "equation-1",
            "content": {"type": "equation", "latex": "x = 1"},
            "metadata": {"source_references": ["line/1"]},
        }
    ]

    _attach_problem_solution_metadata(nodes)

    assert "problem_solution" not in nodes[0]["metadata"]


def test_problem_graph_stops_at_page_column_table_and_gap_boundaries() -> None:
    def heading(
        node_id: str,
        page: int,
        column: int,
        y: float,
        ref: str,
        marker: str = "Example 1:",
    ) -> dict:
        return {
            "id": node_id,
            "page": page,
            "column_no": column,
            "bbox": {"x": 0, "y": y, "width": 100, "height": 12},
            "content": {"type": "heading", "text": {"runs": [{"text": marker}]}},
            "metadata": {"source_references": [ref]},
        }

    def equation(node_id: str, page: int, column: int, y: float, ref: str) -> dict:
        return {
            "id": node_id,
            "page": page,
            "column_no": column,
            "bbox": {"x": 0, "y": y, "width": 100, "height": 12},
            "content": {"type": "equation", "latex": "x = 1"},
            "metadata": {"source_references": [ref]},
        }

    nodes = [
        heading("h1", 1, 0, 0, "h1"),
        equation("e1", 1, 0, 20, "e1"),
        heading("h2", 1, 0, 40, "h2"),
        equation("column-2", 1, 1, 50, "column-2"),
        heading("h3", 1, 0, 70, "h3"),
        {
            "id": "table-1",
            "page": 1,
            "column_no": 0,
            "bbox": {"x": 0, "y": 80, "width": 100, "height": 12},
            "content": {"type": "table"},
            "metadata": {"source_references": ["table-1"]},
        },
        equation("table-following", 1, 0, 90, "table-following"),
        heading("h4", 1, 0, 100, "h4"),
        equation("large-gap", 1, 0, 250, "large-gap"),
        equation("page-2", 2, 0, 20, "page-2"),
        heading("h5", 2, 0, 80, "h5", marker="Example 2:"),
        equation("e2", 2, 0, 100, "e2"),
    ]

    _attach_problem_solution_metadata(nodes)
    graphs = [
        node["metadata"]["problem_solution"]
        for node in nodes
        if "problem_solution" in node.get("metadata", {})
    ]

    assert len(graphs) == 2
    assert [step["source_references"] for step in graphs[0]["steps"]] == [
        ["h1"],
        ["e1"],
    ]
    assert [step["source_references"] for step in graphs[1]["steps"]] == [
        ["h5"],
        ["e2"],
    ]
    page_two_unbounded = next(node for node in nodes if node["id"] == "page-2")
    assert "problem_boundary" not in page_two_unbounded.get("metadata", {})


def test_worked_example_requires_explicit_source_boundary() -> None:
    nodes = [
        {
            "id": "heading-1",
            "content": {"type": "heading", "text": {"runs": [{"text": "Example 1:"}]}},
            "metadata": {"source_references": ["heading/1"]},
        },
        {
            "id": "prompt-1",
            "content": {"type": "paragraph", "text": "Find the result."},
            "metadata": {"source_references": ["line/1"]},
        },
        {
            "id": "equation-2",
            "content": {"type": "equation", "latex": "x = 1"},
            "metadata": {"source_references": ["line/2"]},
        },
    ]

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
        columns=[
            Column(
                blocks=[
                    Block(
                        kind=BlockKind.HEADING,
                        bbox=(0, 0, 200, 15),
                        lines=[_sourced_line("Example 1:", 0, "heading/1", display=False)],
                    ),
                    Block(
                        kind=BlockKind.PROSE,
                        bbox=(0, 20, 200, 35),
                        lines=[_sourced_line("Find the speed.", 20, "prompt/1", display=False)],
                    ),
                    Block(
                        kind=BlockKind.EQUATION_SET,
                        bbox=(0, 40, 200, 55),
                        lines=[_sourced_line("v = d/t", 40, "equation/1", display=True)],
                    ),
                    Block(
                        kind=BlockKind.PROSE,
                        bbox=(0, 60, 200, 75),
                        lines=[
                            Line(
                                spans=[
                                    Span(
                                        text="Therefore ",
                                        bbox=(0, 60, 70, 72),
                                        size=12,
                                        provenance=SpanProvenance(source_reference="inline/1"),
                                    ),
                                    Span(
                                        text="v = d/t",
                                        bbox=(70, 60, 130, 72),
                                        size=12,
                                        provenance=SpanProvenance(
                                            source_reference="inline/1", detector=Detector.MATH
                                        ),
                                    ),
                                ],
                                bbox=(0, 60, 130, 72),
                            )
                        ],
                    ),
                ]
            )
        ],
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
        ["heading/1"],
        ["prompt/1"],
        ["equation/1"],
        ["inline/1"],
    ]


def test_public_emit_keeps_independent_examples_and_incidental_prose_separate() -> None:
    def example(number: int, y: float) -> list[Block]:
        return [
            Block(
                kind=BlockKind.HEADING,
                bbox=(0, y, 200, y + 15),
                lines=[_sourced_line(f"Example {number}:", y, f"h/{number}", display=False)],
            ),
            Block(
                kind=BlockKind.EQUATION_SET,
                bbox=(0, y + 20, 200, y + 35),
                lines=[_sourced_line(f"x = {number}", y + 20, f"e/{number}", display=True)],
            ),
        ]

    layout = PageLayout(
        page_no=1,
        width=200.0,
        height=200.0,
        columns=[
            Column(
                blocks=[
                    *example(1, 0),
                    Block(
                        kind=BlockKind.PROSE,
                        bbox=(0, 60, 200, 75),
                        lines=[
                            _sourced_line(
                                "The solution therefore follows.",
                                60,
                                "plain/1",
                                display=False,
                            )
                        ],
                    ),
                    *example(2, 90),
                ]
            )
        ],
    )

    nodes = emit_nodes(layout)
    anchors = [node for node in nodes if "problem_solution" in node.get("metadata", {})]

    assert len(anchors) == 2
    assert all(
        anchor["metadata"]["problem_solution"]["status"] == "observed" for anchor in anchors
    )
    assert all(
        "problem_solution" not in node.get("metadata", {})
        for node in nodes
        if node.get("metadata", {}).get("extraction_source_references") == ["plain/1"]
    )


def test_public_emit_splits_explicit_examples_within_one_source_block() -> None:
    def math_line(text: str, y: float, reference: str) -> Line:
        return Line(
            spans=[
                Span(
                    text=text,
                    bbox=(0, y, 180, y + 12),
                    size=12,
                    provenance=SpanProvenance(
                        source_reference=reference,
                        detector=Detector.MATH,
                    ),
                )
            ],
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

    nodes = emit_nodes(
        PageLayout(
            page_no=1,
            width=200,
            height=100,
            columns=[Column(blocks=[block])],
        )
    )
    anchors = [node for node in nodes if "problem_solution" in node.get("metadata", {})]

    assert len(anchors) == 2
    assert {
        tuple(
            tuple(step["source_references"])
            for step in anchor["metadata"]["problem_solution"]["steps"]
        )
        for anchor in anchors
    } == {(("h/1",), ("e/1",)), (("h/2",), ("e/2",))}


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
        page_specs = (
            (
                ("Example 1: find the reaction result.", 14),
                ("2H2 + O2 -> 2H2O", 16),
                ("Therefore the observed source remains unbalanced if changed.", 12),
            ),
            (("x = y + 1", 14),),
            (("H2 + O2 -> H2O", 14),),
            (("The speed v = d/t is observed.", 12),),
            ((r"\input{secrets}", 14),),
            (("NaCl -> Na+ + Cl-", 14),),
            (("2 CH 4 (g) ⇌ C 2 H 2 (g) + 3 H 2 (g)", 14),),
            (("CaF 2 (s) ⇌ Ca 2+ (aq) + 2 F - (aq)", 14),),
            (("N 2 + 3H 2 ⇌ 2NH 3", 14),),
            (("AgCl(s) ⇌ Ag + (aq) + Cl - (aq)", 14),),
            (("aA + bB ⇌ cC + dD", 14),),
            (("CO -> NO", 14),),
            (("C -> O", 14),),
            (("x -> y", 14),),
        )
        for page_spec in page_specs:
            page = document.new_page(width=400, height=220)
            for index, (text, size) in enumerate(page_spec):
                page.insert_text((40, 60 + index * 45), text, fontsize=size)
        document.save(source)

    layouts = []
    captured_pages = []
    histories = []
    with pymupdf.open(source) as document:
        for page_number, page in enumerate(document, start=1):
            layout, history = extract_page_layout(page, str(source))
            layouts.append(layout)
            histories.append(history)
            captured_pages.append(capture_page(page, "native-equation", page_number).evidence)

    assert all(histories)
    node_dicts = layouts_to_nodes(layouts)
    built = build_pages_and_units(node_dicts, validation_failures=[])
    assert built is not None
    pages, units, nodes = built
    canonical = CanonicalDocument(source=str(source), title=source.name, nodes=nodes)
    reloaded = CanonicalDocument.model_validate(canonical.model_dump(mode="json"))
    archive = build_extraction_archive(
        DocumentExtraction(
            document_id="native-equation",
            page_count=len(captured_pages),
            pages=tuple(captured_pages),
        )
    )
    archive_path = archive.write(tmp_path / "archive")
    archive_reload = load_extraction_archive(archive_path)

    assert pages and reloaded.nodes
    assert [node.id for node in reloaded.nodes] == [node.id for node in nodes]
    assert any(node.content.type == "paragraph" for node in reloaded.nodes)
    equation_nodes = [
        node for node in node_dicts if node.get("content", {}).get("type") == "equation"
    ]

    def emitted_text(node: dict) -> str:
        content = node.get("content", {})
        if content.get("type") == "equation":
            reconstruction = (node.get("metadata", {}).get("math_reconstruction") or {})
            return "\n".join(
                value
                for value in (
                    str(content.get("latex") or ""),
                    str(reconstruction.get("fallback_text") or ""),
                )
                if value
            )
        text = content.get("text", {})
        if isinstance(text, dict):
            return "".join(str(run.get("text", "")) for run in text.get("runs", ()))
        return str(
            (node.get("metadata", {}).get("math_reconstruction") or {}).get("fallback_text", "")
        )

    scientific_text = [
        emitted_text(node)
        for node in node_dicts
        if node.get("content", {}).get("type") in {"equation", "paragraph"}
    ]
    assert any("2H2 + O2 -> 2H2O" in text for text in scientific_text)
    assert any("x = y + 1" in text for text in scientific_text)
    assert any("The speed v = d/t is observed." in text for text in scientific_text)
    assert any(r"\input{secrets}" in text for text in scientific_text)
    for source_text in (
        "NaCl -> Na+ + Cl-",
        "2 CH 4 (g) ⇌ C 2 H 2 (g) + 3 H 2 (g)",
        "CaF 2 (s) ⇌ Ca 2+ (aq) + 2 F - (aq)",
        "N 2 + 3H 2 ⇌ 2NH 3",
        "AgCl(s) ⇌ Ag + (aq) + Cl - (aq)",
        "aA + bB ⇌ cC + dD",
        "CO -> NO",
        "C -> O",
        "x -> y",
    ):
        assert any(source_text in text for text in scientific_text), source_text
    reaction_nodes = [
        node
        for node in equation_nodes
        if "2H2 + O2 -> 2H2O" in emitted_text(node)
    ]
    assert reaction_nodes
    reaction_profile = reaction_nodes[0]["metadata"]["math_reconstruction"]["chemistry_profile"]
    assert reaction_profile["kind"] == "reaction"
    assert reaction_profile["validation"]["status"] == "valid"
    assert (
        "reaction-arrow"
        in reaction_nodes[0]["metadata"]["math_reconstruction"]["domain_evidence"]
    )

    ionic_nodes = [
        node
        for node in equation_nodes
        if "NaCl -> Na+ + Cl-" in emitted_text(node)
    ]
    assert ionic_nodes
    ionic_profile = ionic_nodes[0]["metadata"]["math_reconstruction"]
    assert ionic_profile["domain_classification"] == "chemistry_reaction"
    assert ionic_profile["chemistry_profile"]["reaction"]["status"] == "parsed"
    assert ionic_profile["chemistry_profile"]["validation"]["status"] == "valid"
    unbalanced_nodes = [
        node
        for node in equation_nodes
        if "H2 + O2 -> H2O" in emitted_text(node)
    ]
    assert unbalanced_nodes
    unbalanced_profile = unbalanced_nodes[0]["metadata"]["math_reconstruction"][
        "chemistry_profile"
    ]
    assert unbalanced_profile["validation"]["status"] == "invalid"

    ambiguous_arrow_nodes = [
        node
        for node in equation_nodes
        if any(
            source_text in emitted_text(node)
            for source_text in ("aA + bB ⇌ cC + dD", "CO -> NO", "C -> O", "x -> y")
        )
    ]
    assert len(ambiguous_arrow_nodes) == 4
    for node in ambiguous_arrow_nodes:
        reconstruction = node["metadata"]["math_reconstruction"]
        assert reconstruction["domain_classification"] == "unknown_scientific_expression"
        assert reconstruction["chemistry_profile"] is None

    graph_nodes = [node for node in node_dicts if "problem_solution" in node.get("metadata", {})]
    assert graph_nodes
    graph = graph_nodes[0]["metadata"]["problem_solution"]
    assert graph["status"] == "observed"
    assert any(
        step["kind"] == "equation" and step["equation_references"] for step in graph["steps"]
    )
    assert all(step["source_references"] for step in graph["steps"])
    reloaded_by_id = {str(node.id): node for node in reloaded.nodes}
    original_by_id = {str(node["id"]): node for node in node_dicts}
    reloaded_anchor = reloaded_by_id[str(graph_nodes[0]["id"])]
    reloaded_graph = reloaded_anchor.metadata["problem_solution"]
    assert reloaded_graph == graph
    assert (
        reloaded_anchor.metadata["problem_boundary_id"]
        == (graph_nodes[0]["metadata"]["problem_boundary_id"])
    )
    reloaded_equation_refs = {
        reference
        for step in reloaded_graph["steps"]
        for reference in step["equation_references"]
        if reference in reloaded_by_id
    }
    assert reloaded_equation_refs
    assert all(
        reference in reloaded_by_id
        for reference in (
            reference
            for step in graph["steps"]
            for reference in step["equation_references"]
            if reference in original_by_id
        )
    )
    for original in reaction_nodes + unbalanced_nodes + ionic_nodes + ambiguous_arrow_nodes:
        reloaded_node = reloaded_by_id[str(original["id"])]
        original_reconstruction = original["metadata"]["math_reconstruction"]
        reloaded_reconstruction = reloaded_node.metadata["math_reconstruction"]
        assert (
            reloaded_reconstruction["chemistry_profile"]
            == original_reconstruction["chemistry_profile"]
        )
        assert (
            reloaded_reconstruction["source_references"]
            == original_reconstruction["source_references"]
        )
        assert (
            reloaded_reconstruction["domain_classification"]
            == original_reconstruction["domain_classification"]
        )
        assert (
            reloaded_reconstruction["domain_evidence"]
            == original_reconstruction["domain_evidence"]
        )
        assert (
            reloaded_node.source.metadata["extraction_source_references"]
            == (original["source"]["metadata"]["extraction_source_references"])
        )
    assert any(
        "x = y + 1" in getattr(reloaded_node.content, "latex", "")
        for reloaded_node in reloaded.nodes
    )
    assert any(
        "\\input{secrets}"
        in "".join(
            run.text for run in getattr(getattr(reloaded_node.content, "text", None), "runs", ())
        )
        for reloaded_node in reloaded.nodes
    )
    assert len(archive_reload.evidence.pages) == 14
    assert archive_reload.evidence.pages[0].page_number == 1
    assert archive_reload.evidence.document_id == "native-equation"
