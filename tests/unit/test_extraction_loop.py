"""Extraction loop: bounded attempts, area-scoped repair, ink preservation."""

import pymupdf as fitz
import pytest

from learning_platform.pipeline.document import detect as detect_mod
from learning_platform.pipeline.document import resolve as resolve_mod
from learning_platform.pipeline.document import segment as segment_mod
from learning_platform.pipeline.document.runner import (
    MAX_EXTRACTION_ATTEMPTS,
    _apply_scoped_repairs,
    _page_tokens,
    _repair_plan,
    extract_page_layout,
)
from learning_platform.pipeline.document.verify import (
    count_issues,
)
from learning_platform.pipeline.document.verify import (
    verify_layout as verify_mod_verify_layout,
)


@pytest.fixture
def doc_path(tmp_path):
    pdf = str(tmp_path / "loop.pdf")
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72.0, 72.0), "v_ave = 5 m/s", fontsize=12)
    page.insert_text((72.0, 110.0), "- first", fontsize=12)
    doc.save(pdf)
    doc.close()
    return pdf


def _layout_for(page_no: int, abs_path: str):
    segment_mod.clear_furniture_cache()
    doc = fitz.open(abs_path)
    try:
        page = doc[page_no - 1]
        layout = segment_mod.segment_page(page)
        layout = detect_mod.detect_page(layout, page)
        layout = resolve_mod.resolve_page(layout, page)
        return verify_mod_verify_layout(abs_path, layout)
    finally:
        doc.close()


def test_budget_is_three() -> None:
    assert MAX_EXTRACTION_ATTEMPTS == 3


def test_clean_page_single_attempt(doc_path) -> None:
    doc = fitz.open(doc_path)
    try:
        best, history = extract_page_layout(doc[0], doc_path)
    finally:
        doc.close()
    assert len(history) == 1
    assert history[0]["attempt"] == 1
    assert count_issues(best) == history[0]["issues"]


def test_repair_plan_empty_without_repairable_findings(doc_path) -> None:
    layout = _layout_for(1, doc_path)
    n_repairable = sum(
        1 for f in layout.findings if f.severity in ("degraded", "fail") and f.block_index >= 0
    )
    plan = _repair_plan(layout)
    if not n_repairable:
        assert plan == {}
    else:
        assert plan  # every repairable finding dispatches somewhere


def test_guard_preserves_page_ink(doc_path) -> None:
    layout = _layout_for(1, doc_path)
    plan = _repair_plan(layout) or {"rejoin": {0}}
    before = _page_tokens(layout)
    after, report = _apply_scoped_repairs(layout, plan)
    assert _page_tokens(after) == before
    assert set(report) >= {
        "families",
        "ran",
        "migrated",
        "reverted_splits",
        "rescued",
        "restructured",
    }


def test_best_layout_never_worse(doc_path) -> None:
    doc = fitz.open(doc_path)
    try:
        best, history = extract_page_layout(doc[0], doc_path)
    finally:
        doc.close()
    first = history[0]["issues"]
    assert count_issues(best) <= first


def test_attempt_history_shape(doc_path) -> None:
    doc = fitz.open(doc_path)
    try:
        _, history = extract_page_layout(doc[0], doc_path)
    finally:
        doc.close()
    for h in history:
        assert set(h) >= {
            "attempt",
            "issues",
            "families",
            "blocks",
            "passes",
            "untouched_ok",
            "ink_ok",
            "discarded",
        }
    assert [h["attempt"] for h in history] == list(range(1, len(history) + 1))
    assert len(history) <= MAX_EXTRACTION_ATTEMPTS
