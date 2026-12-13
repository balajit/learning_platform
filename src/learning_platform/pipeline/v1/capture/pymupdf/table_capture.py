"""Bounded, provenance-preserving PyMuPDF table-attempt capture.

This module only materializes native detector output. It does not select tables,
repair topology, infer content, or promote candidates into canonical elements.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def _json_value(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, float):
        return value if value == value and abs(value) != float("inf") else None
    if isinstance(value, Mapping):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    try:
        return [_json_value(item) for item in value]
    except (TypeError, ValueError):
        return {"unavailable_type": type(value).__name__}


def _read(obj: Any, name: str) -> dict[str, Any]:
    try:
        return {"status": "available", "value": _json_value(getattr(obj, name))}
    except AttributeError:
        return {"status": "unavailable"}
    except Exception as exc:  # Native extension properties may fail independently.
        return {"status": "failed", "error": f"{type(exc).__name__}: {exc}"}


def _call(obj: Any, name: str) -> dict[str, Any]:
    method = getattr(obj, name, None)
    if not callable(method):
        return {"status": "unavailable"}
    try:
        return {"status": "available", "value": _json_value(method())}
    except Exception as exc:
        return {"status": "failed", "error": f"{type(exc).__name__}: {exc}"}


def _materialize_table(table: Any) -> dict[str, Any]:
    rows_value = _read(table, "rows")
    rows: list[dict[str, Any]] = []
    if rows_value["status"] == "available":
        try:
            for row in table.rows:
                rows.append({
                    "bbox": _read(row, "bbox"),
                    "cells": _read(row, "cells"),
                })
        except Exception as exc:
            rows_value = {"status": "failed", "error": f"{type(exc).__name__}: {exc}"}

    header_value = _read(table, "header")
    header: dict[str, Any] | None = None
    if header_value["status"] == "available":
        try:
            native_header = table.header
            header = None if native_header is None else {
                "bbox": _read(native_header, "bbox"),
                "cells": _read(native_header, "cells"),
                "names": _read(native_header, "names"),
                "external": _read(native_header, "external"),
            }
        except Exception as exc:
            header = {"status": "failed", "error": f"{type(exc).__name__}: {exc}"}

    placements: dict[str, Any]
    try:
        native_placements = table.placements
        if native_placements is None:
            placements = {"status": "not_populated"}
        else:
            placements = {
                "status": "available",
                "row_widths": [len(row) for row in native_placements],
                "rows": [[
                    {"status": "empty_slot"} if cell is None else {
                        "status": "available",
                        **{field: _read(cell, field) for field in (
                            "bbox", "text", "colspan", "rowspan", "tag"
                        )},
                    }
                    for cell in row
                ] for row in native_placements],
            }
    except AttributeError:
        placements = {"status": "unavailable"}
    except Exception as exc:
        placements = {"status": "failed", "error": f"{type(exc).__name__}: {exc}"}

    return {
        "bbox": _read(table, "bbox"),
        "row_count": _read(table, "row_count"),
        "col_count": _read(table, "col_count"),
        # This is the native flattened sequence, retained independently from rows.
        "cells": _read(table, "cells"),
        "rows": {"status": rows_value["status"], "value": rows},
        "header": header,
        "extract": _call(table, "extract"),
        "placements": placements,
        "header_rows": _read(table, "header_rows"),
        "section_rows": _read(table, "section_rows"),
        "to_markdown": _call(table, "to_markdown"),
        "to_html": _call(table, "to_html"),
    }


TABLE_ATTEMPT_SPECS: tuple[tuple[str, str, dict[str, Any]], ...] = (
    ("baseline_default", "baseline", {}),
    ("lines_layout_enabled", "alternate", {"strategy": "lines", "use_layout": True}),
    ("lines_layout_disabled", "alternate", {"strategy": "lines", "use_layout": False}),
    ("lines_layout_disabled_refined", "derived", {
        "strategy": "lines", "use_layout": False, "refine": True,
    }),
    ("layout_line_union", "union", {"union": True, "use_layout": True}),
    ("layout_line_union_refined", "derived", {
        "union": True, "use_layout": True, "refine": True,
    }),
    ("lines_strict_layout_disabled", "alternate", {
        "strategy": "lines_strict", "use_layout": False,
    }),
    ("text_layout_disabled", "alternate", {"strategy": "text", "use_layout": False}),
    ("vertical_text_horizontal_lines", "alternate", {
        "vertical_strategy": "text", "horizontal_strategy": "lines",
        "use_layout": False,
    }),
    ("vertical_lines_horizontal_text", "alternate", {
        "vertical_strategy": "lines", "horizontal_strategy": "text",
        "use_layout": False,
    }),
)
TABLE_ATTEMPT_NAMES = tuple(item[0] for item in TABLE_ATTEMPT_SPECS)


def capture_table_attempts(
    page: Any,
    *,
    pymupdf_version: str,
    mupdf_version: str,
    attempt_names: tuple[str, ...] = ("baseline_default",),
) -> dict[str, Any]:
    """Capture the mandatory baseline and only explicitly requested hypotheses."""
    if not attempt_names or attempt_names[0] != "baseline_default":
        raise ValueError("table attempts must include baseline_default first")
    if len(set(attempt_names)) != len(attempt_names):
        raise ValueError("table attempt names must be unique")
    specs = {name: (family, kwargs) for name, family, kwargs in TABLE_ATTEMPT_SPECS}
    unknown = [name for name in attempt_names if name not in specs]
    if unknown:
        raise ValueError(f"unsupported table attempt names: {', '.join(unknown)}")

    records: list[dict[str, Any]] = []
    for name in attempt_names:
        family, kwargs = specs[name]
        record: dict[str, Any] = {
            "attempt_id": f"pymupdf-table:{name}:v1",
            "name": name,
            "family": family,
            "provider": "pymupdf",
            "pymupdf_version": pymupdf_version,
            "mupdf_version": mupdf_version,
            "requested_kwargs": _json_value(kwargs),
            "effective_kwargs": _json_value(kwargs),
            "default_policy": "PyMuPDF 2.2 defaults for omitted arguments",
        }
        try:
            finder = page.find_tables(**kwargs)
            tables = [_materialize_table(table) for table in finder.tables]
            record.update({
                "status": "available",
                "table_count": len(tables),
                "finder_cells": _read(finder, "cells"),
                "tables": tables,
            })
        except Exception as exc:
            record.update({
                "status": "failed",
                "error": f"{type(exc).__name__}: {exc}",
                "table_count": None,
                "tables": [],
            })
        records.append(record)

    successful = [item for item in records if item["status"] == "available"]
    failed_count = len(records) - len(successful)
    if not successful:
        status = "capture_failed"
    elif failed_count:
        status = "partial"
    elif any(item["table_count"] for item in successful):
        status = "observed"
    else:
        status = "checked_absent"
    return {
        "schema_version": "1",
        "status": status,
        "attempt_count": len(records),
        "attempts": records,
    }
