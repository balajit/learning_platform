"""Tests for deterministic, identity-complete page result merge."""

from __future__ import annotations

import pytest

from learning_platform.pipeline.v1.capture.contracts import (
    CapturePageOutcome,
    PageCaptureResult,
    PageWorkItem,
)
from learning_platform.pipeline.v1.capture.merge import merge_page_results


def _result(index: int) -> PageCaptureResult:
    work = PageWorkItem(
        capture_identity="b" * 64,
        source_sha256="a" * 64,
        page_index=index,
        profile_id="native",
        profile_version="1",
    )
    return PageCaptureResult(
        work_item=work,
        outcome=CapturePageOutcome(page_index=index, status="failed", reason="fixture failure"),
    )


def test_merge_is_independent_of_completion_order() -> None:
    merged = merge_page_results(
        [_result(2), _result(0), _result(1)],
        expected_page_count=3,
    )
    assert [item.work_item.page_index for item in merged] == [0, 1, 2]


def test_merge_rejects_duplicate_page_result() -> None:
    with pytest.raises(ValueError, match="duplicate page capture result"):
        merge_page_results([_result(0), _result(0)], expected_page_count=1)


def test_merge_rejects_missing_page_result() -> None:
    with pytest.raises(ValueError, match="missing physical page indexes"):
        merge_page_results([_result(0)], expected_page_count=2)


def test_merge_rejects_result_outside_manifest() -> None:
    with pytest.raises(ValueError, match="exceeds the manifest"):
        merge_page_results([_result(1)], expected_page_count=1)
