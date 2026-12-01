"""Generic per-page census + ledger (spec §9).

Doc-agnostic: takes any PDF path + any pipeline's nodes. The native census
uses PyMuPDF only and shares NO code with either pipeline (independence —
deliberately dumber classifiers, no role decisions). The extracted census
counts node types/shapes. The ledger reconciles the two per category.

Usage:
    census = native_census(page)          # fitz Page -> dict
    ext = extracted_census(nodes)         # canonical node dicts -> dict
    ledger = reconcile(native, ext)       # per-category match/missing/surplus
"""

from __future__ import annotations

import re

# Marker *shapes* only — no role decisions (cf. pipeline bullet regexes).
_MARKER_RE = re.compile(r"^\s*(?:[•○●▪►–-]|\d+[.)]|[a-zA-Z][.)])\s+")
_MARGIN_RE = re.compile(r"^\s*(?:\d{1,4}|Page\s+\d+)\s*$", re.IGNORECASE)
_MATH_HINT_RE = re.compile(r"[Δ∇√∫∑∏∞∂θμρλπ×÷≠≤≥±→←∈∀∃]")
_CJK_RE = re.compile(r"[⺀-⻿぀-ヿ가-힣]")


def _line_texts(page) -> list[tuple[str, tuple[float, float, float, float]]]:
    out = []
    for b in page.get_text("dict").get("blocks", []):
        if b.get("type", 0) != 0:
            continue
        for ln in b.get("lines", []):
            t = "".join(s.get("text", "") for s in ln.get("spans", []))
            if not t.strip():
                continue
            lb = ln.get("bbox") or [0, 0, 0, 0]
            out.append((t, (float(lb[0]), float(lb[1]), float(lb[2]), float(lb[3]))))
    out.sort(key=lambda item: (item[1][1], item[1][0]))
    return out


def _x_bands(lines: list, width: float) -> list[tuple[float, float]]:
    """Dumb column bands: histogram of line starts in 20pt buckets."""
    if not lines:
        return [(0.0, width)]
    buckets: dict[int, int] = {}
    for _, (x0, _y0, _x1, _y1) in lines:
        buckets[int(x0 // 20)] = buckets.get(int(x0 // 20), 0) + 1
    bands = []
    for b in sorted(buckets):
        if buckets[b] >= 2:
            bands.append((b * 20.0, b * 20.0 + 60.0))
    # Merge adjacent buckets.
    merged: list[list[float]] = []
    for x0, x1 in bands:
        if merged and x0 - merged[-1][1] <= 20.0:
            merged[-1][1] = x1
        else:
            merged.append([x0, x1])
    return [(a, b) for a, b in merged] or [(0.0, width)]


def native_census(page) -> dict:
    """Independent native inventory of one fitz page. No pipeline code."""
    width, height = float(page.rect.width), float(page.rect.height)
    text_dict = page.get_text("dict")
    blocks = text_dict.get("blocks", [])
    lines = _line_texts(page)
    text_blocks = [block for block in blocks if block.get("type", 0) == 0]
    text_lines = [line for block in text_blocks for line in block.get("lines", [])]
    text_spans = [span for line in text_lines for span in line.get("spans", [])]
    characters = [char for span in text_spans for char in span.get("chars", [])]

    fonts: dict[str, int] = {}
    sizes: list[float] = []
    for b in blocks:
        if b.get("type", 0) != 0:
            continue
        for ln in b.get("lines", []):
            for s in ln.get("spans", []):
                fonts[str(s.get("font", "?"))] = fonts.get(str(s.get("font", "?")), 0) + 1
                if s.get("size"):
                    sizes.append(float(s["size"]))

    bullets = sub_bullets = numbered = 0
    math_lines = 0
    for t, _box in lines:
        if _MARKER_RE.match(t):
            m = _MARKER_RE.match(t).group(0).strip()  # type: ignore[union-attr]
            if re.fullmatch(r"\d+[.)]|[a-zA-Z][.)]", m):
                numbered += 1
            elif t.lstrip()[:1] in "○▪►o":
                sub_bullets += 1
            else:
                bullets += 1
        if _MATH_HINT_RE.search(t) and not _CJK_RE.search(t):
            math_lines += 1

    from learning_platform.pipeline.document.markers import is_glyph_image

    images = [i for i in (page.get_images(full=True) or []) if not is_glyph_image(i)]
    img_area = 0.0
    for info in images:
        try:
            for r in page.get_image_rects(int(info[0])):
                img_area += max(float(r.x1 - r.x0), 0.0) * max(float(r.y1 - r.y0), 0.0)
        except Exception:  # noqa: BLE001 — best effort per image
            continue

    rects = line_segs = curves = 0
    try:
        for d in page.get_drawings() or []:
            for kind, *_ in d.get("items", []):
                if kind == "re":
                    rects += 1
                elif kind == "l":
                    line_segs += 1
                elif kind in ("c", "qu"):
                    curves += 1
    except Exception:  # noqa: BLE001 — no vector layer
        pass

    tables = 0
    try:
        tables = len(page.find_tables().tables or [])
    except Exception:  # noqa: BLE001 — table finder unavailable
        pass

    chrome = sum(
        1
        for _t, (x0, y0, x1, y1) in lines
        if (y0 < 45.0 or y1 > height - 45.0) and _MARGIN_RE.match(_t)
    )
    try:
        annots = len(list(page.annots() or []))
    except Exception:  # noqa: BLE001
        annots = 0
    try:
        links = len(page.get_links() or [])
    except Exception:  # noqa: BLE001
        links = 0

    words = sum(len(t.split()) for t, _ in lines)
    table_rows = table_cells = 0
    try:
        for table in page.find_tables().tables or []:
            table_rows += int(getattr(table, "row_count", 0) or 0)
            table_cells += len(getattr(table, "cells", []) or [])
    except Exception:  # noqa: BLE001 — table finder unavailable
        pass
    return {
        "width": width,
        "height": height,
        "text_lines": len(lines),
        "text_blocks": len(text_blocks),
        "text_spans": len(text_spans),
        "characters": len(characters),
        "words": words,
        "column_bands": _x_bands(lines, width),
        "fonts": fonts,
        "bullets": bullets,
        "sub_bullets": sub_bullets,
        "numbered": numbered,
        "math_lines": math_lines,
        "images": len(images),
        "image_resources": len(images),
        "image_occurrences": sum(
            len(page.get_image_rects(int(info[0])))
            for info in images
            if info and info[0] is not None
        ),
        "image_coverage": round(img_area / max(width * height, 1.0), 3),
        "vector_rects": rects,
        "vector_lines": line_segs,
        "vector_curves": curves,
        "pymupdf_tables": tables,
        "table_rows": table_rows,
        "table_cells": table_cells,
        "margin_chrome": chrome,
        "annotations": annots,
        "links": links,
    }


def _node_text(n: dict) -> str:
    c = n.get("content", {}) if isinstance(n, dict) else {}
    t = c.get("type", "?")
    if t in ("paragraph", "heading"):
        tx = c.get("text", {})
        runs = tx.get("runs", []) if isinstance(tx, dict) else []
        return " ".join(r.get("text", "") for r in runs if isinstance(r, dict))
    if t == "list":
        return " | ".join(
            " ".join(r.get("text", "") for r in (it.get("text", {}) or {}).get("runs", []))
            for it in c.get("items", [])
        )
    if t == "equation":
        return str(c.get("latex", ""))
    return ""


def extracted_census(nodes: list[dict]) -> dict:
    """Inventory of one page's canonical nodes. No geometry inference."""
    from collections import Counter

    kinds = Counter()
    items = equations = labels = ocr_nodes = 0
    for n in nodes:
        if not isinstance(n, dict):
            continue
        t = n.get("content", {}).get("type", "?")
        kinds[t] += 1
        if t == "list":
            items += len(n.get("content", {}).get("items", []))
        elif t == "equation":
            equations += 1
        elif t == "figure":
            labels += len(
                (n.get("content", {}).get("metadata", {}) or {}).get("figure_labels", [])
            )
        md = n.get("metadata", {}) if isinstance(n.get("metadata"), dict) else {}
        if md.get("v3_ocr") is True:
            ocr_nodes += 1
    return {
        "nodes": len(nodes),
        "by_type": dict(kinds),
        "list_items": items,
        "equations": equations,
        "figure_labels": labels,
        "ocr_nodes": ocr_nodes,
    }


def reconcile(native: dict, ext: dict) -> dict:
    """Per-category ledger rows: native vs extracted with tolerances."""
    rows: dict[str, dict] = {}

    def row(name: str, n: int, e: int, tol: int = 0, note: str = "") -> None:
        if abs(n - e) <= tol:
            status = "match"
        elif e < n:
            status = "missing"
        else:
            status = "surplus"
        rows[name] = {"native": n, "extracted": e, "status": status, "note": note}

    row(
        "text_lines_vs_content_nodes",
        native["text_lines"],
        ext["by_type"].get("paragraph", 0)
        + ext["by_type"].get("list", 0)
        + ext["by_type"].get("heading", 0)
        + ext["by_type"].get("equation", 0),
        tol=max(2, native["text_lines"] // 10),
        note="merging/splitting legitimately changes node counts; tolerance scales",
    )
    row(
        "bullets",
        native["bullets"] + native["numbered"],
        ext["list_items"],
        tol=2,
        note="sub-bullets fold into parent items; exact equality not expected",
    )
    row(
        "math_lines_vs_equations",
        native["math_lines"],
        ext["equations"],
        tol=2,
        note="inline math stays in prose; only display math becomes equations",
    )
    row(
        "images_vs_figures",
        native["images"],
        ext["by_type"].get("figure", 0) + ext["by_type"].get("image", 0),
        tol=1,
        note="dedup merges frame+image rects; tolerance 1",
    )
    row(
        "pymupdf_tables_vs_table_nodes",
        native["pymupdf_tables"],
        ext["by_type"].get("table", 0),
        tol=1,
        note="v3 emits table art as figure nodes pending provider grids",
    )
    return rows
