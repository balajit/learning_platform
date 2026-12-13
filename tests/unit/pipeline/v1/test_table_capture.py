from __future__ import annotations

from typing import Any

from learning_platform.pipeline.v1.capture.pymupdf.table_capture import (
    TABLE_ATTEMPT_NAMES,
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


def test_capture_table_attempts_defaults_to_one_baseline_pass() -> None:
    page = _Page()
    result = capture_table_attempts(
        page, pymupdf_version="2.2.test", mupdf_version="mupdf.test"
    )
    assert result["status"] == "observed"
    assert result["attempt_count"] == 1
    assert page.calls == [{}]
    table = result["attempts"][0]["tables"][0]
    assert table["cells"]["value"][1] is None
    assert table["rows"]["value"][0]["cells"]["value"][1] is None
    assert table["header"]["external"]["value"] is False
    assert table["extract"]["value"] == [["value", None]]
    assert table["placements"]["status"] == "not_populated"


def test_capture_table_attempts_runs_only_explicitly_requested_alternates() -> None:
    page = _Page()
    names = ("baseline_default", "lines_layout_disabled", "lines_strict_layout_disabled")
    result = capture_table_attempts(
        page, pymupdf_version="2.2.test", mupdf_version="mupdf.test",
        attempt_names=names,
    )
    assert result["attempt_count"] == len(names)
    assert [item["name"] for item in result["attempts"]] == list(names)
    assert page.calls == [
        {}, {"strategy": "lines", "use_layout": False},
        {"strategy": "lines_strict", "use_layout": False},
    ]


def test_capture_table_attempts_rejects_invalid_attempt_policies() -> None:
    page = _Page()
    for names in ((), ("lines_layout_disabled",), ("baseline_default", "unknown")):
        try:
            capture_table_attempts(
                page, pymupdf_version="2.2.test", mupdf_version="mupdf.test",
                attempt_names=names,
            )
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected invalid attempt policy: {names}")


def test_capture_table_attempts_retains_each_failed_attempt() -> None:
    class _FailingPage:
        def find_tables(self, **kwargs: Any) -> Any:
            raise RuntimeError("native detector failed")

    result = capture_table_attempts(
        _FailingPage(), pymupdf_version="2.2.test", mupdf_version="mupdf.test",
        attempt_names=TABLE_ATTEMPT_NAMES,
    )
    assert result["status"] == "capture_failed"
    assert result["attempt_count"] == len(TABLE_ATTEMPT_NAMES)
    assert all(item["status"] == "failed" for item in result["attempts"])
    assert all("RuntimeError" in item["error"] for item in result["attempts"])
