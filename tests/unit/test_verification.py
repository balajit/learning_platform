"""Unit tests for the verification harness (synthetic pages, no DB)."""

from __future__ import annotations


def _pdf_with_text(path, lines):
    import pymupdf as fitz

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    y = 72.0
    for line in lines:
        page.insert_text((72.0, y), line, fontsize=12)
        y += 20.0
    doc.save(path)
    doc.close()


def _node(ctype, text="", box=None, page=1, meta=None, extra=None):
    content: dict = {"type": ctype}
    if ctype == "equation":
        content["latex"] = text
    elif ctype in ("code", "code_block"):
        content["code"] = text
    elif ctype == "list":
        content["items"] = extra or []
    elif ctype == "figure":
        content["caption_text"] = text
    else:
        content["text"] = {"runs": [{"text": text}]}
    return {
        "content": content,
        "bbox": box or {"x": 72, "y": 72, "width": 400, "height": 12},
        "page": page,
        "metadata": meta or {},
    }


def test_recall_pass(tmp_path) -> None:
    from learning_platform.verification.harness import run_page

    pdf = str(tmp_path / "t.pdf")
    _pdf_with_text(pdf, ["The quick brown fox jumps.", "Second line here."])
    nodes = [
        _node("paragraph", "The quick brown fox jumps."),
        _node("paragraph", "Second line here."),
    ]
    card = run_page(pdf, 1, nodes, "pipeline")
    assert card["checks"]["recall"]["status"] == "pass"
    assert card["checks"]["attribution"]["status"] == "pass"


def test_recall_fail_on_missing(tmp_path) -> None:
    from learning_platform.verification.harness import run_page

    pdf = str(tmp_path / "t.pdf")
    _pdf_with_text(pdf, ["Alpha beta gamma delta.", "Epsilon zeta eta theta."])
    nodes = [_node("paragraph", "Alpha beta gamma delta.")]
    card = run_page(pdf, 1, nodes, "pipeline")
    assert card["checks"]["recall"]["status"] in ("degraded", "fail")


def test_attribution_wrong_page(tmp_path) -> None:
    from learning_platform.verification.harness import run_page

    pdf = str(tmp_path / "t.pdf")
    _pdf_with_text(pdf, ["Hello world."])
    nodes = [_node("paragraph", "Hello world.", page=7)]
    card = run_page(pdf, 1, nodes, "pipeline")
    assert card["checks"]["attribution"]["status"] == "fail"


def test_equation_drift_flagged(tmp_path) -> None:
    from learning_platform.verification.harness import run_page

    pdf = str(tmp_path / "t.pdf")
    _pdf_with_text(pdf, ["Velocity v = delta x over delta t."])
    nodes = [
        _node(
            "paragraph",
            "Velocity v = delta x over delta t.",
            box={"x": 72, "y": 72, "width": 400, "height": 12},
        ),
        _node("equation", "v = x/t", box={"x": 72, "y": 700, "width": 100, "height": 12}),
    ]
    card = run_page(pdf, 1, nodes, "pipeline")
    assert card["checks"]["equations"]["status"] in ("degraded", "fail")


def test_label_hygiene_violations(tmp_path) -> None:
    from learning_platform.verification.harness import run_page

    pdf = str(tmp_path / "t.pdf")
    _pdf_with_text(pdf, ["A diagram here."])
    labels = [f"label{i}" for i in range(20)] + [
        "This is a full sentence that should never be a figure label at all"
    ]
    nodes = [_node("figure", "", meta={"figure_labels": labels})]
    card = run_page(pdf, 1, nodes, "pipeline")
    assert card["checks"]["figures_tables_labels"]["status"] == "degraded"


def test_duplicates_flagged(tmp_path) -> None:
    from learning_platform.verification.harness import run_page

    pdf = str(tmp_path / "t.pdf")
    _pdf_with_text(pdf, ["Same line twice."])
    nodes = [_node("paragraph", "Same line twice."), _node("paragraph", "Same line twice.")]
    card = run_page(pdf, 1, nodes, "pipeline")
    assert card["checks"]["duplicates"]["status"] == "degraded"


def test_document_fidelity_report_separates_semantic_and_visual_status(tmp_path) -> None:
    from learning_platform.verification.fidelity import compare_document, write_report

    pdf = str(tmp_path / "fidelity.pdf")
    _pdf_with_text(pdf, ["Alpha beta gamma.", "Delta epsilon zeta."])
    nodes = {
        1: [
            _node(
                "paragraph",
                "Alpha beta gamma.",
                box={"x": 72, "y": 60, "width": 180, "height": 12},
            ),
            _node(
                "paragraph",
                "Delta epsilon zeta.",
                box={"x": 72, "y": 80, "width": 180, "height": 12},
            ),
        ],
    }

    report = compare_document(pdf, nodes)

    assert report["dimensions"]["semantic"] == "pass"
    assert report["dimensions"]["visual"]["status"] == "blocked"
    assert report["verdict"] == "blocked"
    assert report["pages"]["1"]["status"] == "pass"

    output = tmp_path / "fidelity.json"
    write_report(report, output)
    assert output.read_text(encoding="utf-8").endswith("\n")


def test_document_fidelity_report_classifies_missing_canonical_page(tmp_path) -> None:
    from learning_platform.verification.fidelity import compare_document

    pdf = str(tmp_path / "missing.pdf")
    _pdf_with_text(pdf, ["First page."])
    import pymupdf as fitz

    doc = fitz.open(pdf)
    doc.new_page(width=612, height=792)
    doc.save(str(tmp_path / "two-pages.pdf"))
    doc.close()

    report = compare_document(str(tmp_path / "two-pages.pdf"), {1: []})

    assert report["dimensions"]["page"] == "fail"
    assert any(
        item["stage"] == "extraction" and item["dimension"] == "page"
        for item in report["discrepancies"]
    )
    assert report["verdict"] == "fail"


def test_pipeline_page_runner_is_deterministic_across_repeated_runs(tmp_path) -> None:
    import hashlib
    import json

    from learning_platform.verification.dual_emit import run_pipeline_pages

    pdf = str(tmp_path / "repeat.pdf")
    _pdf_with_text(pdf, ["v = x/t", "A deterministic source page."])

    first = run_pipeline_pages(pdf, [1])
    second = run_pipeline_pages(pdf, [1])

    def digest(value) -> str:
        payload = json.dumps(value, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode()).hexdigest()

    assert digest(first) == digest(second)


def test_verification_runner_uses_production_extraction_path(tmp_path) -> None:
    import pymupdf

    from learning_platform.pipeline.document.emit import emit_nodes
    from learning_platform.pipeline.document.runner import extract_page_layout
    from learning_platform.pipeline.document.segment import clear_furniture_cache
    from learning_platform.verification.dual_emit import run_pipeline_pages

    pdf = str(tmp_path / "equivalent.pdf")
    _pdf_with_text(pdf, ["v = x/t", "A deterministic source page."])

    verification = run_pipeline_pages(pdf, [1])[1]
    with pymupdf.open(pdf) as doc:
        clear_furniture_cache(pdf)
        layout, _history = extract_page_layout(doc[0], pdf)
        production = emit_nodes(layout)

    assert verification == production
