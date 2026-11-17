"""Unit tests for the verification harness (synthetic pages, no DB)."""

from __future__ import annotations


def _pdf_with_text(path, lines):
    import fitz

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
    nodes = [_node("paragraph", "The quick brown fox jumps."),
             _node("paragraph", "Second line here.")]
    card = run_page(pdf, 1, nodes, "pipeline2")
    assert card["checks"]["recall"]["status"] == "pass"
    assert card["checks"]["attribution"]["status"] == "pass"


def test_recall_fail_on_missing(tmp_path) -> None:
    from learning_platform.verification.harness import run_page

    pdf = str(tmp_path / "t.pdf")
    _pdf_with_text(pdf, ["Alpha beta gamma delta.", "Epsilon zeta eta theta."])
    nodes = [_node("paragraph", "Alpha beta gamma delta.")]
    card = run_page(pdf, 1, nodes, "pipeline2")
    assert card["checks"]["recall"]["status"] in ("degraded", "fail")


def test_attribution_wrong_page(tmp_path) -> None:
    from learning_platform.verification.harness import run_page

    pdf = str(tmp_path / "t.pdf")
    _pdf_with_text(pdf, ["Hello world."])
    nodes = [_node("paragraph", "Hello world.", page=7)]
    card = run_page(pdf, 1, nodes, "pipeline2")
    assert card["checks"]["attribution"]["status"] == "fail"


def test_equation_drift_flagged(tmp_path) -> None:
    from learning_platform.verification.harness import run_page

    pdf = str(tmp_path / "t.pdf")
    _pdf_with_text(pdf, ["Velocity v = delta x over delta t."])
    nodes = [
        _node("paragraph", "Velocity v = delta x over delta t.",
              box={"x": 72, "y": 72, "width": 400, "height": 12}),
        _node("equation", "v = x/t",
              box={"x": 72, "y": 700, "width": 100, "height": 12}),
    ]
    card = run_page(pdf, 1, nodes, "pipeline2")
    assert card["checks"]["equations"]["status"] in ("degraded", "fail")


def test_label_hygiene_violations(tmp_path) -> None:
    from learning_platform.verification.harness import run_page

    pdf = str(tmp_path / "t.pdf")
    _pdf_with_text(pdf, ["A diagram here."])
    labels = [f"label{i}" for i in range(20)] + [
        "This is a full sentence that should never be a figure label at all"]
    nodes = [_node("figure", "", meta={"figure_labels": labels})]
    card = run_page(pdf, 1, nodes, "pipeline2")
    assert card["checks"]["figures_tables_labels"]["status"] == "degraded"


def test_duplicates_flagged(tmp_path) -> None:
    from learning_platform.verification.harness import run_page

    pdf = str(tmp_path / "t.pdf")
    _pdf_with_text(pdf, ["Same line twice."])
    nodes = [_node("paragraph", "Same line twice."),
             _node("paragraph", "Same line twice.")]
    card = run_page(pdf, 1, nodes, "pipeline2")
    assert card["checks"]["duplicates"]["status"] == "degraded"
