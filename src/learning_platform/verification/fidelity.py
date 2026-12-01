"""Deterministic document-level source-to-canonical fidelity comparison.

This module is deliberately outside reconstruction. It compares immutable
native observations with emitted canonical nodes and reports unavailable
visual evidence as blocked instead of inferring a pass from semantic scores.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from learning_platform.verification.ground_truth import extract_page_view


def _norm(value: object) -> str:
    text = str(value or "")
    text = re.sub(r"\\[A-Za-z]+", "", text)
    text = re.sub(r"[{}_^]", "", text)
    text = text.replace("\u2013", "-").replace("\u2014", "-")
    return " ".join(text.split()).strip().casefold()


def _box(node: dict[str, Any]) -> tuple[float, float, float, float] | None:
    value = node.get("bbox")
    if isinstance(value, (list, tuple)) and len(value) == 4:
        try:
            return tuple(float(item) for item in value)  # type: ignore[return-value]
        except (TypeError, ValueError):
            return None
    if isinstance(value, dict):
        try:
            x, y = float(value.get("x", 0)), float(value.get("y", 0))
            width, height = float(value.get("width", 0)), float(value.get("height", 0))
        except (TypeError, ValueError):
            return None
        return (x, y, x + width, y + height)
    return None


def _node_text(node: dict[str, Any]) -> str:
    content = node.get("content") or {}
    kind = content.get("type")
    if kind == "equation":
        return str(content.get("latex") or "")
    if kind == "table":
        values = [str(value or "") for value in content.get("headers", []) or []]
        for row in content.get("rows", []) or []:
            for cell in row.get("cells", []) if isinstance(row, dict) else []:
                for run in cell.get("content", []) if isinstance(cell, dict) else []:
                    if isinstance(run, dict):
                        values.append(str(run.get("text") or ""))
        return " ".join(values)
    text = content.get("text")
    if isinstance(text, str):
        return text
    if isinstance(text, dict):
        return " ".join(
            str(run.get("text") or "")
            for run in text.get("runs", []) or []
            if isinstance(run, dict)
        )
    return ""


def _nodes_for_page(nodes: dict[int, list[dict[str, Any]]], page: int) -> list[dict[str, Any]]:
    return [node for node in nodes.get(page, []) if isinstance(node, dict)]


def _table_facts(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    facts = []
    for node in nodes:
        content = node.get("content") or {}
        if content.get("type") != "table":
            continue
        rows = content.get("rows", []) or []
        cells = [
            cell
            for row in rows
            for cell in (row.get("cells", []) if isinstance(row, dict) else [])
            if isinstance(cell, dict)
        ]
        facts.append(
            {
                "bbox": _box(node),
                "columns": int(content.get("column_count", 0) or 0),
                "rows": len(rows),
                "headers": [_norm(value) for value in content.get("headers", []) or []],
                "cells": [
                    _norm(_node_text({"content": {"type": "table", "rows": [{"cells": [cell]}]}}))
                    for cell in cells
                ],
                "spans": sorted(
                    (int(cell.get("row_span", 1) or 1), int(cell.get("col_span", 1) or 1))
                    for cell in cells
                ),
            }
        )
    return facts


def _math_facts(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    facts = []
    for node in nodes:
        content = node.get("content") or {}
        if content.get("type") == "equation":
            facts.append(
                {
                    "bbox": _box(node),
                    "latex": str(content.get("latex") or ""),
                    "metadata": content.get("metadata") or {},
                }
            )
        for row in content.get("rows", []) or [] if content.get("type") == "table" else []:
            for cell in row.get("cells", []) if isinstance(row, dict) else []:
                metadata = cell.get("metadata") or {}
                reconstruction = metadata.get("math_reconstruction")
                if reconstruction:
                    facts.append(
                        {
                            "bbox": _box(node),
                            "latex": str(
                                reconstruction.get("latex") or metadata.get("latex") or ""
                            ),
                            "metadata": reconstruction,
                        }
                    )
    return facts


def _source_math_count(page_view) -> int:
    return len(page_view.of_kind("math-run"))


def compare_document(
    source_path: str,
    pages_nodes: dict[int, list[dict[str, Any]]],
    *,
    visual_evidence: dict[str, Any] | None = None,
    pipeline: str = "production",
) -> dict[str, Any]:
    """Compare production canonical page nodes against native source views."""
    path = Path(source_path)
    import pymupdf

    with pymupdf.open(source_path) as document:
        source_pages = len(document)
    canonical_pages = sorted(pages_nodes)
    page_rows: dict[str, Any] = {}
    discrepancies: list[dict[str, Any]] = []
    for page_number in range(1, source_pages + 1):
        view = extract_page_view(source_path, page_number)
        nodes = _nodes_for_page(pages_nodes, page_number)
        canonical_text = _norm(" ".join(_node_text(node) for node in nodes))
        source_text = _norm(view.native_text)
        page_discrepancies = []
        if page_number not in pages_nodes:
            page_discrepancies.append(
                {
                    "dimension": "page",
                    "stage": "extraction",
                    "reason": "source page has no canonical output",
                }
            )
        elif not canonical_text:
            page_discrepancies.append(
                {
                    "dimension": "content",
                    "stage": "projection",
                    "reason": "canonical page contains no comparable text",
                }
            )
        elif (
            source_text and canonical_text not in source_text and source_text not in canonical_text
        ):
            page_discrepancies.append(
                {
                    "dimension": "content",
                    "stage": "extraction_or_reconstruction",
                    "reason": "normalized source and canonical page text differ",
                }
            )

        tables = _table_facts(nodes)
        if tables and not view.of_kind("table-grid"):
            page_discrepancies.append(
                {
                    "dimension": "table",
                    "stage": "comparison",
                    "reason": "canonical table has no independently classified native table region",
                }
            )
        math = _math_facts(nodes)
        if math and _source_math_count(view) == 0:
            page_discrepancies.append(
                {
                    "dimension": "math",
                    "stage": "comparison",
                    "reason": "canonical math has no independently classified native math region",
                }
            )
        discrepancies.extend({"page": page_number, **item} for item in page_discrepancies)
        page_rows[str(page_number)] = {
            "source_text_length": len(source_text),
            "canonical_text_length": len(canonical_text),
            "source_regions": len(view.regions),
            "canonical_nodes": len(nodes),
            "tables": tables,
            "math": math,
            "status": "pass" if not page_discrepancies else "fail",
            "discrepancies": page_discrepancies,
        }

    missing_pages = sorted(set(range(1, source_pages + 1)) - set(canonical_pages))
    if missing_pages:
        discrepancies.append(
            {
                "dimension": "page",
                "stage": "extraction",
                "reason": "canonical page set is incomplete",
                "pages": missing_pages,
            }
        )
    if canonical_pages and max(canonical_pages) > source_pages:
        discrepancies.append(
            {
                "dimension": "page",
                "stage": "projection",
                "reason": "canonical output contains pages outside source bounds",
            }
        )

    visual = {
        "status": "blocked",
        "reason": "no independent source-to-rendered-canonical comparison supplied",
    }
    if visual_evidence is not None:
        visual = dict(visual_evidence)
        visual.setdefault("status", "unknown")

    semantic_status = "pass" if not discrepancies else "fail"
    return {
        "schema_version": "1",
        "document": path.name,
        "source": {"path": str(path), "pages": source_pages},
        "canonical": {"pages": canonical_pages, "pipeline": pipeline},
        "dimensions": {
            "semantic": semantic_status,
            "visual": visual,
            "page": "pass" if not missing_pages else "fail",
            "table": "pass"
            if not any(item["dimension"] == "table" for item in discrepancies)
            else "fail",
            "math": "pass"
            if not any(item["dimension"] == "math" for item in discrepancies)
            else "fail",
            "content": "pass"
            if not any(item["dimension"] == "content" for item in discrepancies)
            else "fail",
        },
        "discrepancies": discrepancies,
        "pages": page_rows,
        "verdict": (
            "fail"
            if semantic_status != "pass" or visual["status"] == "fail"
            else "blocked"
            if visual["status"] == "blocked"
            else "pass"
        ),
    }


def write_report(report: dict[str, Any], output_path: str | Path) -> None:
    """Write a canonical, deterministic Phase 5 report."""
    Path(output_path).write_text(
        json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )


__all__ = ["compare_document", "write_report"]
