"""Tests for shared division (prescan + unit planning) — PyMuPDF only."""

from __future__ import annotations

import pymupdf


def _make_pdf(path, *, pages: int, toc: list | None = None, headings: bool = False) -> str:
    doc = pymupdf.open()
    for i in range(pages):
        page = doc.new_page()
        page.insert_text((72, 72), f"Body text on page {i + 1} " * 20, fontsize=11)
        if headings and i % 5 == 0:
            page.insert_text((72, 130), f"Chapter {i // 5 + 1} Title", fontsize=20)
    if toc:
        doc.set_toc(toc)
    doc.save(path)
    doc.close()
    return path


def test_small_doc_is_single_unit(tmp_path) -> None:
    from learning_platform.stages.division import plan_from_document

    pdf = _make_pdf(str(tmp_path / "small.pdf"), pages=5)
    plans, signals, count = plan_from_document(pdf)
    assert count == 5
    assert len(plans) == 1 and plans[0].kind == "single"
    assert all(s.text_chars > 0 and not s.needs_ocr for s in signals)


def test_outline_drives_chapters(tmp_path) -> None:
    from learning_platform.stages.division import plan_from_document

    toc = [[1, "Atomic Structure", 1], [1, "Stoichiometry", 8], [1, "Gases", 15]]
    pdf = _make_pdf(str(tmp_path / "toc.pdf"), pages=20, toc=toc)
    plans, _, _ = plan_from_document(pdf)
    assert [p.kind for p in plans] == ["chapter"] * 3
    assert plans[0].page_start == 1 and plans[0].page_end == 7
    assert plans[1].page_start == 8 and plans[2].page_end == 20


def test_numbered_headings_without_outline(tmp_path) -> None:
    from learning_platform.stages.division import plan_from_document

    pdf = _make_pdf(str(tmp_path / "num.pdf"), pages=12, headings=True)
    plans, _, _ = plan_from_document(pdf)
    kinds = {p.kind for p in plans}
    assert kinds <= {"chapter", "lesson", "unit", "section"}
    assert len(plans) >= 2


def test_needs_catalog_flags(tmp_path) -> None:
    from learning_platform.stages.division import prescan

    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "plain prose " * 30, fontsize=11)
    # vector rectangle -> drawing signal
    page.draw_rect(pymupdf.Rect(72, 200, 400, 300))
    doc.save(str(tmp_path / "sig.pdf"))
    doc.close()
    signals, _, count = prescan(str(tmp_path / "sig.pdf"))
    assert count == 1
    assert signals[0].has_vector_drawings is True
    assert signals[0].needs_ocr is False


def test_albert_50p_plans(tmp_path) -> None:
    """Real-doc check: 50 pages divide into multiple units (skipped if absent)."""
    import shutil

    from learning_platform.stages.division import plan_from_document

    src = "tests/unit/fixtures/pdfs/albert_50p.pdf"
    try:
        shutil.copy(src, tmp_path / "albert.pdf")
    except FileNotFoundError:
        import pytest

        pytest.skip("tests/unit/fixtures/pdfs/albert_50p.pdf fixture not present")
    plans, _, count = plan_from_document(str(tmp_path / "albert.pdf"))
    assert count == 50
    assert len(plans) >= 2
    assert sum(p.page_end - p.page_start + 1 for p in plans) == 50
