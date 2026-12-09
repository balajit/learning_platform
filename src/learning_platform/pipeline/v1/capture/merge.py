"""Deterministic page-result merge with exact manifest coverage."""

from __future__ import annotations

from collections.abc import Iterable

from learning_platform.pipeline.v1.capture.contracts import PageCaptureResult


def merge_page_results(
    results: Iterable[PageCaptureResult],
    *,
    expected_page_count: int,
) -> tuple[PageCaptureResult, ...]:
    """Return results in physical page order; reject duplicate or missing pages."""
    if expected_page_count < 0:
        raise ValueError("expected_page_count must be non-negative")
    by_index: dict[int, PageCaptureResult] = {}
    for result in results:
        page_index = result.work_item.page_index
        if page_index in by_index:
            raise ValueError(f"duplicate page capture result for physical page index {page_index}")
        if page_index >= expected_page_count:
            raise ValueError(f"page capture result index {page_index} exceeds the manifest")
        by_index[page_index] = result
    expected = set(range(expected_page_count))
    actual = set(by_index)
    missing = sorted(expected - actual)
    if missing:
        raise ValueError(f"page capture merge is missing physical page indexes: {missing}")
    return tuple(by_index[index] for index in range(expected_page_count))
