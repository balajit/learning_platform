from __future__ import annotations

from typing import Any

from learning_platform.pipeline.v1.capture.pymupdf.table_capture import (
    capture_table_attempts,
)


class _Header:
    bbox = (0, 0, 100, 10)
    cells = [(0, 0, 50, 10), (50, 0, 100, 10)]
    names = ["A", "B"]
    external = False


class _Row:
    bbox = (0, 10, 100, 20)
    cells = [(0, 10, 50, 20), None]


class _Table:
    bbox = (0, 0, 100, 20)
    row_count = 1
    col_count = 2
    cells = [(0, 10, 50, 20), None]
    rows = [_Row()]
    header = _Header()
    placements = None
    header_rows = None
    section_rows = None

    def extract(self) -> list[list[str | None]]:
        return [["value", None]]

    def to_markdown(self) -> str:
        return "| A | B |"


class _Finder:
    cells = [(0, 10, 50, 20), None]
    tables = [_Table()]


class _Page:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def find_tables(self, **kwargs: Any) -> _Finder:
        self.calls.append(kwargs)
        return _Finder()


def test_capture_table_attempts_preserves_independent_attempts_and_none_slots() -> None:
    page = _Page()

    result = capture_table_attempts(
        page, pymupdf_version="2.2.test", mupdf_version="mupdf.test"
    )

    assert result["status"] == "observed"
    assert result["attempt_count"] == 10
    assert len(page.calls) == 10
    assert page.calls[0] == {}
    assert result["attempts"][0]["family"] == "baseline"
    assert result["attempts"][1]["family"] == "alternate"
    assert result["attempts"][3]["family"] == "derived"

    table = result["attempts"][0]["tables"][0]
    assert table["cells"]["value"][1] is None
    assert table["rows"]["value"][0]["cells"]["value"][1] is None
    assert table["header"]["external"]["value"] is False
    assert table["extract"]["value"] == [["value", None]]
    assert table["placements"]["status"] == "not_populated"
    assert result["attempts"][0]["pymupdf_version"] == "2.2.test"


def test_capture_table_attempts_retains_each_failed_attempt() -> None:
    class _FailingPage:
        def find_tables(self, **kwargs: Any) -> Any:
            raise RuntimeError("native detector failed")

    result = capture_table_attempts(
        _FailingPage(), pymupdf_version="2.2.test", mupdf_version="mupdf.test"
    )

    assert result["status"] == "capture_failed"
    assert result["attempt_count"] == 10
    assert all(item["status"] == "failed" for item in result["attempts"])
    assert all("RuntimeError" in item["error"] for item in result["attempts"])
