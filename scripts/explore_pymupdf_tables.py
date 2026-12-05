#!/usr/bin/env python3
"""
Explore PyMuPDF's native table-detection and extraction capabilities.

This is an investigation tool, not a production table detector and not part of
the learning_platform processing pipeline. It runs a bounded set of documented
find_tables() configurations and preserves each result independently.

Example:
    uv run python scripts/explore_pymupdf_tables.py path/to/document.pdf
    uv run python scripts/explore_pymupdf_tables.py docs/chatgpt/testdata --recursive
    uv run python scripts/explore_pymupdf_tables.py document.pdf --output-dir /tmp/table-probes

The existing export_pymupdf_observations.py script remains the source-observation
capture. Run it alongside this script when detailed character, text, drawing,
and image evidence is needed. This script records lightweight source counts
plus the complete native table results.

No attempt is made to select a "best" result, regularize grids, infer semantic
table meaning, repair content, or merge results from different attempts.
"""

from __future__ import annotations

import argparse
import inspect
import json
import platform
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import fitz


FORMAT_NAME = "pymupdf-table-exploration"
FORMAT_VERSION = 1


def json_safe(value: Any) -> Any:
    """Convert PyMuPDF extension values into JSON-compatible values."""
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value

    # PyMuPDF Rect, Point, Matrix, Quad, and similar objects are iterable.
    try:
        return [json_safe(item) for item in value]
    except (TypeError, ValueError):
        return str(value)


def safe_attribute(obj: Any, name: str) -> dict[str, Any]:
    """Read one native attribute without allowing a single failure to hide others."""
    try:
        return {"status": "AVAILABLE", "value": json_safe(getattr(obj, name))}
    except AttributeError:
        return {"status": "UNAVAILABLE"}
    except Exception as exc:  # Native objects can fail while computing properties.
        return {
            "status": "FAILED",
            "error": f"{type(exc).__name__}: {exc}",
        }


def safe_method(obj: Any, name: str, **kwargs: Any) -> dict[str, Any]:
    """Call one native method and preserve its independent outcome."""
    method = getattr(obj, name, None)
    if method is None:
        return {"status": "UNAVAILABLE"}

    try:
        result = method(**kwargs)
        if name == "to_pandas":
            # Keep the optional pandas projection JSON-safe without requiring
            # pandas to be a project dependency for this exploration.
            result = {
                "columns": json_safe(list(result.columns)),
                "index": json_safe(list(result.index)),
                "data": json_safe(result.values.tolist()),
            }
        return {"status": "AVAILABLE", "value": json_safe(result)}
    except Exception as exc:
        return {
            "status": "FAILED",
            "error": f"{type(exc).__name__}: {exc}",
            "traceback": traceback.format_exc(),
        }


def materialize_row(row: Any) -> dict[str, Any]:
    return {
        "bbox": safe_attribute(row, "bbox"),
        "cells": safe_attribute(row, "cells"),
    }


def materialize_header(header: Any) -> dict[str, Any] | None:
    if header is None:
        return None
    return {
        "bbox": safe_attribute(header, "bbox"),
        "cells": safe_attribute(header, "cells"),
        "names": safe_attribute(header, "names"),
        "external": safe_attribute(header, "external"),
    }


def materialize_table(table: Any, include_pandas: bool) -> dict[str, Any]:
    """Copy all useful Table data while the owning Page remains alive."""
    rows_result = safe_attribute(table, "rows")
    rows: list[dict[str, Any]] = []
    if rows_result["status"] == "AVAILABLE":
        try:
            rows = [materialize_row(row) for row in table.rows]
        except Exception as exc:
            rows_result = {
                "status": "FAILED",
                "error": f"{type(exc).__name__}: {exc}",
            }

    header_result = safe_attribute(table, "header")
    header = None
    if header_result["status"] == "AVAILABLE":
        try:
            header = materialize_header(table.header)
        except Exception as exc:
            header = {
                "status": "FAILED",
                "error": f"{type(exc).__name__}: {exc}",
            }

    result = {
        "bbox": safe_attribute(table, "bbox"),
        "row_count": safe_attribute(table, "row_count"),
        "col_count": safe_attribute(table, "col_count"),
        "cells": safe_attribute(table, "cells"),
        "rows": {"status": rows_result["status"], "value": rows},
        "header": header,
        "extract": safe_method(table, "extract"),
        "to_markdown": safe_method(table, "to_markdown"),
    }
    if include_pandas:
        result["to_pandas"] = safe_method(table, "to_pandas")
    return result


def materialize_finder(
    finder: Any,
    include_pandas: bool,
) -> dict[str, Any]:
    """Materialize TableFinder and its tables before the Page is closed."""
    tables = []
    try:
        native_tables = finder.tables
        for table in native_tables:
            tables.append(materialize_table(table, include_pandas))
        tables_status = "AVAILABLE"
    except Exception as exc:
        tables_status = "FAILED"
        tables = [{
            "error": f"{type(exc).__name__}: {exc}",
            "traceback": traceback.format_exc(),
        }]

    return {
        "finder_cells": safe_attribute(finder, "cells"),
        "table_count": len(tables) if tables_status == "AVAILABLE" else None,
        "tables_status": tables_status,
        "tables": tables,
    }


def supported_parameters(method: Any) -> tuple[set[str] | None, str | None]:
    try:
        return set(inspect.signature(method).parameters), None
    except (TypeError, ValueError) as exc:
        return None, f"{type(exc).__name__}: {exc}"


def build_attempts(
    supported: set[str] | None,
    add_lines: list[Any] | None,
    add_boxes: list[Any] | None,
) -> list[dict[str, Any]]:
    """Build a small, purposeful probe matrix; do not sweep numeric tolerances."""
    attempts: list[dict[str, Any]] = [
        {"name": "default", "kwargs": {}},
        {"name": "strategy_lines", "kwargs": {"strategy": "lines"}},
        {"name": "strategy_lines_strict", "kwargs": {"strategy": "lines_strict"}},
        {"name": "strategy_text", "kwargs": {"strategy": "text"}},
        {
            "name": "vertical_text_horizontal_lines",
            "kwargs": {
                "vertical_strategy": "text",
                "horizontal_strategy": "lines",
            },
        },
        {
            "name": "vertical_lines_horizontal_text",
            "kwargs": {
                "vertical_strategy": "lines",
                "horizontal_strategy": "text",
            },
        },
        {
            "name": "vertical_text_horizontal_lines_strict",
            "kwargs": {
                "vertical_strategy": "text",
                "horizontal_strategy": "lines_strict",
            },
        },
        {
            "name": "vertical_lines_strict_horizontal_text",
            "kwargs": {
                "vertical_strategy": "lines_strict",
                "horizontal_strategy": "text",
            },
        },
    ]

    if supported is None or "use_layout" in supported:
        attempts.extend([
            {
                "name": "layout_disabled_lines",
                "kwargs": {"strategy": "lines", "use_layout": False},
            },
            {
                "name": "layout_disabled_lines_strict",
                "kwargs": {"strategy": "lines_strict", "use_layout": False},
            },
        ])

    if supported is None or "union" in supported:
        attempts.append({"name": "union", "kwargs": {"union": True}})
    if supported is None or "refine" in supported:
        attempts.append({"name": "refine", "kwargs": {"refine": True}})
    if (
        supported is None
        or {"union", "refine"}.issubset(supported)
    ):
        attempts.append({
            "name": "union_and_refine",
            "kwargs": {"union": True, "refine": True},
        })

    # Reuse the exact Page.get_drawings() result rather than asking find_tables()
    # to extract vector paths again. The actual path data is recorded separately.
    attempts.append({"name": "paths_reuse", "kwargs": {"_use_paths": True}})

    if add_lines is not None:
        attempts.append({
            "name": "caller_supplied_add_lines",
            "kwargs": {"add_lines": add_lines},
        })
    if add_boxes is not None:
        attempts.append({
            "name": "caller_supplied_add_boxes",
            "kwargs": {"add_boxes": add_boxes},
        })

    return attempts


def capture_source_context(page: fitz.Page) -> dict[str, Any]:
    """Record lightweight independent context for interpreting detector output."""
    result: dict[str, Any] = {
        "page_rect": json_safe(page.rect),
        "rotation": page.rotation,
    }

    for name, call in (
        ("rawdict", lambda: page.get_text("rawdict", sort=False)),
        ("words", lambda: page.get_text("words", sort=False)),
        ("drawings", page.get_drawings),
        ("image_info", lambda: page.get_image_info(xrefs=True)),
    ):
        try:
            value = call()
            if name == "rawdict":
                blocks = value.get("blocks", [])
                spans = [
                    span
                    for block in blocks
                    if block.get("type") == 0
                    for line in block.get("lines", [])
                    for span in line.get("spans", [])
                ]
                chars = [
                    char
                    for span in spans
                    for char in span.get("chars", [])
                ]
                result[name] = {
                    "status": "AVAILABLE",
                    "block_count": len(blocks),
                    "span_count": len(spans),
                    "character_count": len(chars),
                }
            else:
                result[name] = {
                    "status": "AVAILABLE",
                    "count": len(value),
                }
        except Exception as exc:
            result[name] = {
                "status": "FAILED",
                "error": f"{type(exc).__name__}: {exc}",
            }

    return result


def run_attempt(
    page: fitz.Page,
    attempt: dict[str, Any],
    drawings: list[Any],
    include_pandas: bool,
) -> dict[str, Any]:
    name = attempt["name"]
    kwargs = dict(attempt["kwargs"])
    if kwargs.pop("_use_paths", False):
        kwargs["paths"] = drawings

    result: dict[str, Any] = {
        "name": name,
        "kwargs": json_safe(kwargs),
    }

    try:
        finder = page.find_tables(**kwargs)
        result["status"] = "AVAILABLE"
        result["result"] = materialize_finder(finder, include_pandas)
    except Exception as exc:
        result["status"] = "FAILED"
        result["error"] = f"{type(exc).__name__}: {exc}"
        result["traceback"] = traceback.format_exc()

    return result


def explore_document(
    pdf_path: Path,
    include_pandas: bool,
    add_lines: list[Any] | None,
    add_boxes: list[Any] | None,
) -> dict[str, Any]:
    document = fitz.open(pdf_path)
    try:
        find_tables = document[0].find_tables if document.page_count else None
        if find_tables is None:
            supported, signature_error = set(), None
            signature = None
        else:
            supported, signature_error = supported_parameters(find_tables)
            signature = str(inspect.signature(find_tables)) if supported is not None else None

        document_result: dict[str, Any] = {
            "format": FORMAT_NAME,
            "format_version": FORMAT_VERSION,
            "captured_at": datetime.now(timezone.utc).isoformat(),
            "source": {
                "path": str(pdf_path.resolve()),
                "name": pdf_path.name,
                "page_count": document.page_count,
                "metadata": json_safe(document.metadata),
            },
            "runtime": {
                "python": sys.version,
                "platform": platform.platform(),
                "pymupdf_version": getattr(fitz, "VersionBind", None),
                "mupdf_version": getattr(fitz, "VersionFitz", None),
                "find_tables_signature": signature,
                "signature_inspection_error": signature_error,
            },
            "pages": [],
        }

        for page in document:
            drawings: list[Any] = []
            drawing_error = None
            try:
                drawings = page.get_drawings()
            except Exception as exc:
                drawing_error = f"{type(exc).__name__}: {exc}"

            attempts = build_attempts(supported, add_lines, add_boxes)
            page_result = {
                "page_number_zero_based": page.number,
                "page_number_one_based": page.number + 1,
                "source_context": capture_source_context(page),
                "drawing_paths_for_reuse": {
                    "status": "AVAILABLE" if drawing_error is None else "FAILED",
                    "count": len(drawings) if drawing_error is None else None,
                    "error": drawing_error,
                },
                "attempts": [
                    run_attempt(page, attempt, drawings, include_pandas)
                    for attempt in attempts
                ],
            }
            document_result["pages"].append(page_result)

        return document_result
    finally:
        document.close()


def load_json_list(path: Path | None, label: str) -> list[Any] | None:
    if path is None:
        return None
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, list):
        raise ValueError(f"{label} JSON must contain a top-level list: {path}")
    return value


def pdf_inputs(path: Path, recursive: bool) -> list[Path]:
    if path.is_file():
        if path.suffix.lower() != ".pdf":
            raise ValueError(f"Input file is not a PDF: {path}")
        return [path]
    if not path.is_dir():
        raise FileNotFoundError(path)

    pattern = "**/*.pdf" if recursive else "*.pdf"
    return sorted(item for item in path.glob(pattern) if item.is_file())


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Capture independent PyMuPDF native table-detection results."
    )
    parser.add_argument("input", type=Path, help="PDF file or directory containing PDFs")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("artifacts/pymupdf-table-exploration"),
        help="Directory for one JSON result per PDF (default: %(default)s)",
    )
    parser.add_argument(
        "--recursive",
        action="store_true",
        help="Search input directories recursively",
    )
    parser.add_argument(
        "--include-pandas",
        action="store_true",
        help="Also call Table.to_pandas(); requires pandas at runtime",
    )
    parser.add_argument(
        "--add-lines-json",
        type=Path,
        help="Optional JSON file containing a list for find_tables(add_lines=...)",
    )
    parser.add_argument(
        "--add-boxes-json",
        type=Path,
        help="Optional JSON file containing a list for find_tables(add_boxes=...)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    inputs = pdf_inputs(args.input, args.recursive)
    if not inputs:
        print(f"No PDF files found under {args.input}", file=sys.stderr)
        return 2

    add_lines = load_json_list(args.add_lines_json, "add_lines")
    add_boxes = load_json_list(args.add_boxes_json, "add_boxes")
    args.output_dir.mkdir(parents=True, exist_ok=True)

    failures = 0
    for pdf_path in inputs:
        try:
            result = explore_document(
                pdf_path,
                include_pandas=args.include_pandas,
                add_lines=add_lines,
                add_boxes=add_boxes,
            )
            output_path = args.output_dir / f"{pdf_path.stem}.pymupdf-tables.json"
            output_path.write_text(
                json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            attempt_count = sum(
                len(page["attempts"]) for page in result["pages"]
            )
            failed_attempts = sum(
                attempt["status"] != "AVAILABLE"
                for page in result["pages"]
                for attempt in page["attempts"]
            )
            print(
                f"{pdf_path}: wrote {output_path} "
                f"({len(result['pages'])} pages, {attempt_count} calls, "
                f"{failed_attempts} failed calls)"
            )
            failures += failed_attempts
        except Exception as exc:
            failures += 1
            print(
                f"FAILED {pdf_path}: {type(exc).__name__}: {exc}",
                file=sys.stderr,
            )

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
