#!/usr/bin/env python3
"""
Explore PyMuPDF's native table-detection and extraction capabilities.

This is an investigation tool, not a production table detector and not part of
the learning_platform processing pipeline. It runs a bounded set of documented
find_tables() API strategy and option combinations and preserves each result independently.

Example:
    uv run python scripts/explore_pymupdf_tables.py path/to/document.pdf
    uv run python scripts/explore_pymupdf_tables.py document.pdf --pages 9,12-14
    uv run python scripts/explore_pymupdf_tables.py docs/chatgpt/testdata --recursive --profile full
    uv run python scripts/explore_pymupdf_tables.py document.pdf --output-dir /tmp/table-probes

The existing export_pymupdf_observations.py script remains the source-observation
capture. Run it alongside this script when detailed character, text, drawing,
and image evidence is needed. This script records lightweight source counts
plus the complete native table results, including refined structure projections.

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
FORMAT_VERSION = 5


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


def materialize_span_cell(cell: Any) -> dict[str, Any]:
    """Serialize a native refined placement without relying on object repr()."""
    if cell is None:
        return {"status": "EMPTY_SLOT"}
    fields = ("bbox", "text", "colspan", "rowspan", "tag")
    result: dict[str, Any] = {"status": "AVAILABLE"}
    for field in fields:
        result[field] = safe_attribute(cell, field)
    return result


def materialize_placements(table: Any) -> dict[str, Any]:
    """Preserve the row-major SpanCell grid, including None slots and spans."""
    try:
        placements = table.placements
    except AttributeError:
        return {"status": "UNAVAILABLE"}
    except Exception as exc:
        return {"status": "FAILED", "error": f"{type(exc).__name__}: {exc}"}
    if placements is None:
        return {"status": "NOT_POPULATED"}
    try:
        return {
            "status": "AVAILABLE",
            "row_count": len(placements),
            "row_widths": [len(row) for row in placements],
            "rows": [
                [materialize_span_cell(cell) for cell in row]
                for row in placements
            ],
        }
    except Exception as exc:
        return {"status": "FAILED", "error": f"{type(exc).__name__}: {exc}"}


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
        # Refine-derived structural projections exposed by the active 2.2 table API.
        "placements": materialize_placements(table),
        "header_rows": safe_attribute(table, "header_rows"),
        "section_rows": safe_attribute(table, "section_rows"),
        "to_html": safe_method(table, "to_html"),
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


def build_attempts(
    add_lines: list[Any] | None,
    add_boxes: list[Any] | None,
    vertical_lines: list[Any] | None,
    horizontal_lines: list[Any] | None,
    clip: list[Any] | None,
    profile: str = "full",
) -> list[dict[str, Any]]:
    """Build the focused comparison or complete documented-API probe matrix."""
    attempts: list[dict[str, Any]] = []

    def add(name: str, kwargs: dict[str, Any], skip_reason: str | None = None) -> None:
        item: dict[str, Any] = {"name": name, "kwargs": kwargs}
        if skip_reason:
            item.update({"status": "SKIPPED_INPUT_REQUIRED", "skip_reason": skip_reason})
        attempts.append(item)

    if profile == "focused":
        # Compare the 2.2 layout-gated detector with pure native line detection.
        # union requires layout analysis; refine is a derived structural view.
        add("default_api_layout_enabled", {})
        add("lines_layout_enabled", {"strategy": "lines", "use_layout": True})
        add("lines_layout_disabled", {"strategy": "lines", "use_layout": False})
        add("lines_layout_disabled_refined",
            {"strategy": "lines", "use_layout": False, "refine": True})
        add("layout_line_union", {"union": True, "use_layout": True})
        add("layout_line_union_refined",
            {"union": True, "use_layout": True, "refine": True})
        return attempts
    if profile != "full":
        raise ValueError(f"Unsupported execution profile: {profile}")

    # Compare layout-gated and pure detector behavior for every documented
    # strategy. In 2.2, "explicit" is not a strategy: caller-supplied line
    # coordinates are independent constraints passed with a real strategy.
    add("default_api_layout_enabled", {})
    for strategy in ("lines", "lines_strict", "text"):
        add(f"strategy_alias_{strategy}_layout_enabled",
            {"strategy": strategy, "use_layout": True})
        add(f"strategy_alias_{strategy}_layout_disabled",
            {"strategy": strategy, "use_layout": False})
        add(f"strategy_alias_{strategy}_layout_disabled_refined",
            {"strategy": strategy, "use_layout": False, "refine": True})
    add("layout_line_union", {"union": True, "use_layout": True})
    add("layout_line_union_refined",
        {"union": True, "use_layout": True, "refine": True})

    # Full independent horizontal / vertical strategy matrix. Explicit line
    # coordinates constrain a dimension; they are not strategy values.
    strategies = ("lines", "lines_strict", "text")
    for vertical in strategies:
        for horizontal in strategies:
            missing = []
            if vertical == "explicit" and (not vertical_lines or len(vertical_lines) < 2):
                missing.append("at least two --vertical-lines-json coordinates")
            if horizontal == "explicit" and (not horizontal_lines or len(horizontal_lines) < 2):
                missing.append("at least two --horizontal-lines-json coordinates")
            kwargs: dict[str, Any] = {
                "vertical_strategy": vertical,
                "horizontal_strategy": horizontal,
                "use_layout": False,
            }
            if vertical_lines is not None:
                kwargs["vertical_lines"] = vertical_lines
            if horizontal_lines is not None:
                kwargs["horizontal_lines"] = horizontal_lines
            suffix = f"vertical_{vertical}_horizontal_{horizontal}"
            if missing:
                add(suffix, kwargs, "; ".join(missing))
            else:
                add(suffix, kwargs)
                add(f"{suffix}_refined", {**kwargs, "refine": True})

    # Exercise the documented scalar tolerance parameters at their documented
    # defaults, then exercise the independent X/Y overrides. No invented values
    # or corpus-tuned tolerance sweeps are introduced.
    documented_defaults = {
        "snap_tolerance": 3,
        "join_tolerance": 3,
        "edge_min_length": 3,
        "min_words_vertical": 3,
        "min_words_horizontal": 1,
        "intersection_tolerance": 3,
        "text_tolerance": 3,
    }
    add("all_scalar_tolerances_explicit_defaults",
        {"use_layout": False, **documented_defaults})
    axis_defaults = {
        "snap_x_tolerance": 3, "snap_y_tolerance": 3,
        "join_x_tolerance": 3, "join_y_tolerance": 3,
        "intersection_x_tolerance": 3, "intersection_y_tolerance": 3,
        "text_x_tolerance": 3, "text_y_tolerance": 3,
    }
    add("all_axis_tolerances_explicit_defaults",
        {"use_layout": False, **documented_defaults, **axis_defaults})

    # Isolate each public tolerance argument at its documented default. These
    # are parameter-presence controls, not sensitivity sweeps; controlled
    # non-default values require a caller-supplied follow-up experiment.
    tolerance_defaults = {
        **documented_defaults,
        **axis_defaults,
    }
    for parameter, value in tolerance_defaults.items():
        add(f"tolerance_{parameter}_explicit_default",
            {"use_layout": False, parameter: value})

    # A page-sized clip is a no-op control; a caller-supplied clip tests the
    # actual clip argument. Preserve both ordinary and refined outcomes.
    if clip is not None:
        add("caller_supplied_clip", {"clip": clip, "use_layout": False})
        add("caller_supplied_clip_refined",
            {"clip": clip, "use_layout": False, "refine": True})
    if vertical_lines is not None or horizontal_lines is not None:
        kwargs = {
            "vertical_strategy": "lines",
            "horizontal_strategy": "lines",
            "use_layout": False,
        }
        if vertical_lines is not None:
            kwargs["vertical_lines"] = vertical_lines
        if horizontal_lines is not None:
            kwargs["horizontal_lines"] = horizontal_lines
        add("caller_supplied_line_coordinate_constraints", kwargs)
        add("caller_supplied_line_coordinate_constraints_refined",
            {**kwargs, "refine": True})
    if add_lines is not None:
        add("caller_supplied_add_lines", {"add_lines": add_lines, "use_layout": False})
        add("caller_supplied_add_lines_refined",
            {"add_lines": add_lines, "use_layout": False, "refine": True})
    if add_boxes is not None:
        add("caller_supplied_add_boxes", {"add_boxes": add_boxes, "use_layout": False})
        add("caller_supplied_add_boxes_refined",
            {"add_boxes": add_boxes, "use_layout": False, "refine": True})

    # Reuse the exact Page.get_drawings() result rather than extracting paths
    # again. This is an input-reuse probe, not a different detection strategy.
    add("paths_reuse", {"_use_paths": True, "use_layout": False})
    add("paths_reuse_refined",
        {"_use_paths": True, "use_layout": False, "refine": True})

    # In 2.2 union fuses layout table grids with line-based candidates. Keep
    # it isolated from strategy/tolerance probes so its distinct provenance is
    # visible in the output.
    add("layout_line_union", {"union": True, "use_layout": True})
    add("layout_line_union_refined",
        {"union": True, "use_layout": True, "refine": True})

    return attempts


def capture_layout_analysis(document: fitz.Document, page_numbers: list[int]) -> dict[str, Any]:
    """Capture PyMuPDF 2.2 layout JSON and Markdown page-box projections."""
    result: dict[str, Any] = {
        "status": "AVAILABLE",
        "pages_requested_zero_based": page_numbers,
        "interpretation": (
            "Derived layout-analysis output; candidate classes, reading order, "
            "and geometry are not independent source observations or semantic proof."
        ),
    }

    try:
        serialized = document.to_json(
            pages=page_numbers,
            use_ocr=False,
            show_progress=False,
        )
        result["json"] = {
            "status": "AVAILABLE",
            "value": json.loads(serialized),
        }
    except Exception as exc:
        result["json"] = {
            "status": "FAILED",
            "error": f"{type(exc).__name__}: {exc}",
            "traceback": traceback.format_exc(),
        }

    try:
        page_chunks = document.to_markdown(
            pages=page_numbers,
            page_chunks=True,
            show_progress=False,
            use_ocr=False,
            write_images=False,
            table_output="html",
        )
        result["markdown_page_chunks"] = {
            "status": "AVAILABLE",
            "value": json_safe(page_chunks),
        }
    except Exception as exc:
        result["markdown_page_chunks"] = {
            "status": "FAILED",
            "error": f"{type(exc).__name__}: {exc}",
            "traceback": traceback.format_exc(),
        }

    result["status"] = (
        "AVAILABLE"
        if any(
            item["status"] == "AVAILABLE"
            for item in (result["json"], result["markdown_page_chunks"])
        )
        else "FAILED"
    )
    return result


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
    declared_status = attempt.get("status")
    result: dict[str, Any] = {
        "name": name,
        "requested_kwargs": json_safe(kwargs),
        "status": declared_status or "NOT_RUN",
    }
    if declared_status == "SKIPPED_INPUT_REQUIRED":
        result["skip_reason"] = attempt["skip_reason"]
        return result

    if kwargs.pop("_use_paths", False):
        kwargs["paths"] = drawings
    result["kwargs_passed"] = json_safe(kwargs)

    try:
        finder = page.find_tables(**kwargs)
        if finder is None:
            # Preserve None as a distinct outcome: it is not a successful
            # zero-table result and may be accompanied by native diagnostics.
            result["status"] = "NO_RESULT_OBJECT"
            result["note"] = (
                "find_tables returned None; inspect PyMuPDF stderr/log output. "
                "This is not equivalent to a successful zero-table result."
            )
            return result
        result["status"] = "SUCCEEDED"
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
    vertical_lines: list[Any] | None,
    horizontal_lines: list[Any] | None,
    clip: list[Any] | None,
    profile: str,
    selected_pages: list[int] | None,
) -> dict[str, Any]:
    document = fitz.open(pdf_path)
    try:
        pymupdf_version = str(getattr(fitz, "VersionBind", "unknown"))
        if not pymupdf_version.startswith("2.2"):
            raise RuntimeError(
                "This probe targets PyMuPDF 2.2.x; "
                f"the active binding is {pymupdf_version!r}"
            )
        find_tables = document[0].find_tables if document.page_count else None
        try:
            signature = str(inspect.signature(find_tables)) if find_tables else None
            signature_inspection_error = None
        except (TypeError, ValueError) as exc:
            signature = None
            signature_inspection_error = f"{type(exc).__name__}: {exc}"

        if selected_pages is None:
            page_numbers = list(range(document.page_count))
        else:
            invalid_pages = [
                page_number + 1
                for page_number in selected_pages
                if page_number < 0 or page_number >= document.page_count
            ]
            if invalid_pages:
                raise ValueError(
                    f"Requested page(s) {invalid_pages} are outside "
                    f"the valid 1-{document.page_count} range for {pdf_path.name}"
                )
            page_numbers = selected_pages

        document_result: dict[str, Any] = {
            "format": FORMAT_NAME,
            "format_version": FORMAT_VERSION,
            "captured_at": datetime.now(timezone.utc).isoformat(),
            "execution": {
                "profile": profile,
                "selected_pages_one_based": [number + 1 for number in page_numbers],
                "page_selection": "all" if selected_pages is None else "explicit",
            },
            "source": {
                "path": str(pdf_path.resolve()),
                "name": pdf_path.name,
                "page_count": document.page_count,
                "metadata": json_safe(document.metadata),
            },
            "runtime": {
                "python": sys.version,
                "platform": platform.platform(),
                "pymupdf_version": pymupdf_version,
                "mupdf_version": getattr(fitz, "VersionFitz", None),
                "find_tables_signature": signature,
                "signature_inspection_error": signature_inspection_error,
                "probe_policy": {
                    "api_reference": "PyMuPDF 2.2 documentation and implementation",
                    "find_tables_public_arguments_audited": True,
                    "refined_placement_serialization": "row-major SpanCell attributes; None slots preserved when exposed",
                    "signature_introspection_used_for_gating": False,
                    "numeric_tolerance_policy": "documented defaults only; no arbitrary sweeps",
                    "strategy_matrix": ["lines", "lines_strict", "text"],
                    "explicit_coordinate_policy": "line coordinates are constraints, not strategy values",
                    "layout_analysis_apis": ["Document.to_json", "Document.to_markdown"],
                    "layout_json_ocr": False,
                    "layout_union_isolated": True,
                    "candidate_provenance": (
                        "find_tables and Document.to_json are derived algorithmic "
                        "outputs, not independent source observations"
                    ),
                },
            },
            "layout_analysis": capture_layout_analysis(document, page_numbers),
            "pages": [],
        }

        for page_number in page_numbers:
            page = document[page_number]
            drawings: list[Any] = []
            drawing_error = None
            try:
                drawings = page.get_drawings()
            except Exception as exc:
                drawing_error = f"{type(exc).__name__}: {exc}"

            attempts = build_attempts(
                add_lines, add_boxes, vertical_lines, horizontal_lines, clip, profile
            )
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


def parse_page_selection(value: str) -> list[int]:
    """Parse one-based page numbers/ranges and return unique zero-based indexes."""
    if not value.strip():
        raise argparse.ArgumentTypeError("--pages must not be empty")

    selected: list[int] = []
    try:
        for part in value.split(","):
            token = part.strip()
            if not token:
                raise ValueError("empty page selector")
            if "-" in token:
                if token.count("-") != 1:
                    raise ValueError(f"invalid page range: {token}")
                first_text, last_text = token.split("-", 1)
                first, last = int(first_text), int(last_text)
                if first < 1 or last < first:
                    raise ValueError(f"invalid one-based page range: {token}")
                selected.extend(range(first - 1, last))
            else:
                page_number = int(token)
                if page_number < 1:
                    raise ValueError(f"page numbers must be >= 1: {token}")
                selected.append(page_number - 1)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc

    # Preserve caller order while removing duplicates.
    return list(dict.fromkeys(selected))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Capture PyMuPDF 2.2 table candidates and layout-analysis outputs."
    )
    parser.add_argument("input", type=Path, help="PDF file or directory containing PDFs")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("artifacts/pymupdf-table-exploration-v4"),
        help="Directory for one JSON result per PDF (default: %(default)s)",
    )
    parser.add_argument(
        "--profile",
        choices=("focused", "full"),
        default="focused",
        help="Probe set to execute (default: focused; use full for the exhaustive matrix)",
    )
    parser.add_argument(
        "--pages",
        type=parse_page_selection,
        metavar="PAGES",
        help="One-based page numbers/ranges, e.g. 9,12-14; omit to process all pages",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace an existing output file (default: refuse to overwrite)",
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
    parser.add_argument(
        "--vertical-lines-json",
        type=Path,
        help="Optional JSON list of at least two X coordinates for vertical_lines constraints",
    )
    parser.add_argument(
        "--horizontal-lines-json",
        type=Path,
        help="Optional JSON list of at least two Y coordinates for horizontal_lines constraints",
    )
    parser.add_argument(
        "--clip-json",
        type=Path,
        help="Optional JSON rectangle [x0, y0, x1, y1] for the find_tables clip argument",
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
    vertical_lines = load_json_list(args.vertical_lines_json, "vertical_lines")
    horizontal_lines = load_json_list(args.horizontal_lines_json, "horizontal_lines")
    clip = load_json_list(args.clip_json, "clip")
    if clip is not None and len(clip) != 4:
        raise ValueError("--clip-json must contain [x0, y0, x1, y1]")
    args.output_dir.mkdir(parents=True, exist_ok=True)

    failures = 0
    for pdf_path in inputs:
        try:
            result = explore_document(
                pdf_path,
                include_pandas=args.include_pandas,
                add_lines=add_lines,
                add_boxes=add_boxes,
                vertical_lines=vertical_lines,
                horizontal_lines=horizontal_lines,
                clip=clip,
                profile=args.profile,
                selected_pages=args.pages,
            )
            if args.input.is_dir():
                relative = pdf_path.relative_to(args.input)
                output_path = args.output_dir / relative.parent / f"{pdf_path.stem}.{args.profile}.pymupdf-tables.json"
            else:
                output_path = args.output_dir / f"{pdf_path.stem}.{args.profile}.pymupdf-tables.json"
            if args.pages is not None:
                page_suffix = "pages-" + "-".join(
                    str(page_number + 1) for page_number in args.pages
                )
                output_path = output_path.with_name(
                    f"{output_path.stem}.{page_suffix}{output_path.suffix}"
                )
            output_path.parent.mkdir(parents=True, exist_ok=True)
            if output_path.exists() and not args.overwrite:
                raise FileExistsError(
                    f"Refusing to overwrite existing artifact: {output_path}; "
                    "pass --overwrite to replace it"
                )
            output_path.write_text(
                json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            attempt_count = sum(
                len(page["attempts"]) for page in result["pages"]
            )
            failed_attempts = sum(
                attempt["status"] in {"FAILED", "NO_RESULT_OBJECT"}
                for page in result["pages"]
                for attempt in page["attempts"]
            )
            skipped_attempts = sum(
                attempt["status"] == "SKIPPED_INPUT_REQUIRED"
                for page in result["pages"]
                for attempt in page["attempts"]
            )
            print(
                f"{pdf_path}: wrote {output_path} "
                f"({len(result['pages'])} pages, {attempt_count} probes, "
                f"{failed_attempts} failed/no-result, {skipped_attempts} skipped)"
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
