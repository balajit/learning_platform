#!/usr/bin/env python3
"""Spatial, structural, and reading-order mapper + visual grid overlay for PyMuPDF 2.2+.

This script builds on the raw observations captured by `explore_pymupdf_document.py`
without modifying or discarding provider evidence. It pairs PyMuPDF 2.2's built-in
layout engine (`Document.to_json()`, `Document.to_chunks()`, `pymupdf.use_layout()`)
with deterministic geometric reconstruction so you can visually compare all three
layers on a single coordinate-grid map:

1. Raw provider observations (`get_text("dict")`, `get_text("blocks")`,
   `get_image_info(xrefs=True)`, `get_drawings(extended=True)`,
   `cluster_drawings()`, `find_tables()`, `get_texttrace()`, `get_bboxlog(layers=True)`).
2. PyMuPDF 2.2 built-in layout observations (`Document.to_json(use_ocr=False)`
   `boxes[]` with `boxclass`, `header_level`, and `table.cells`, plus
   `Document.to_chunks()` provenance).
3. Empirical geometric reconstruction (merging stacked fraction/equation
   fragments, grouping aligned prose lines, isolating vector container boxes
   and whitespace gutters, linking side-by-side visuals, and assigning reading
   order with explicit ambiguity flags).

Outputs:
  - `<stem>.layout-map.pdf`: Zoomable vector PDF with coordinate grid & overlays
  - `<stem>_page-XXXX.map.png`: High-DPI PNG map per selected page
  - `<stem>.evidence-ledger.json`: Provenance-preserving Evidence Ledger

Example:
  uv run python map_pymupdf_layout.py \\
    tests/unit/fixtures/pdfs/AP_Physics_1_Review2.pdf \\
    --pages 3,6,10,15,16 \\
    --output-dir artifacts/pymupdf-layout-map
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import pymupdf


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------

BBox = tuple[float, float, float, float]


def bbox_width(b: BBox) -> float:
    return max(0.0, b[2] - b[0])


def bbox_height(b: BBox) -> float:
    return max(0.0, b[3] - b[1])


def bbox_area(b: BBox) -> float:
    return bbox_width(b) * bbox_height(b)


def bbox_center(b: BBox) -> tuple[float, float]:
    return ((b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0)


def bbox_union(boxes: list[BBox]) -> BBox:
    return (
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )


def horiz_overlap(a: BBox, b: BBox) -> float:
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0]))


def vert_overlap(a: BBox, b: BBox) -> float:
    return max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def vert_overlap_ratio(a: BBox, b: BBox) -> float:
    ov = vert_overlap(a, b)
    denom = min(bbox_height(a), bbox_height(b))
    return (ov / denom) if denom > 0 else 0.0


def iou_bbox(a: BBox, b: BBox) -> float:
    inter = horiz_overlap(a, b) * vert_overlap(a, b)
    if inter <= 0:
        return 0.0
    union = bbox_area(a) + bbox_area(b) - inter
    return inter / union if union > 0 else 0.0


def contains_bbox(outer: BBox, inner: BBox, tol: float = 3.0) -> bool:
    cx, cy = bbox_center(inner)
    return (
        outer[0] - tol <= cx <= outer[2] + tol
        and outer[1] - tol <= cy <= outer[3] + tol
        and bbox_area(outer) > bbox_area(inner)
    )


# ---------------------------------------------------------------------------
# Data models (preserving provenance separately from reconstruction)
# ---------------------------------------------------------------------------


@dataclass
class RawTextLine:
    source_identity: str
    block_index: int
    line_index: int
    bbox: BBox
    text: str
    font: str
    font_size: float
    is_bold: bool
    span_count: int
    paint_seq: int | None = None


@dataclass
class RawImage:
    source_identity: str
    image_index: int
    xref: int
    bbox: BBox
    width: int
    height: int


@dataclass
class RawDrawingCluster:
    source_identity: str
    cluster_index: int
    bbox: BBox
    is_container_box: bool = False


@dataclass
class Layout2Box:
    source_identity: str
    layout_index: int
    boxclass: str
    bbox: BBox
    header_level: int = 0
    max_fontsize: float | None = None
    table_cells: list[BBox] = field(default_factory=list)


@dataclass
class StructuralUnit:
    unit_id: str
    unit_type: str  # heading, paragraph, equation_group, image, drawing_cluster, page_number
    bbox: BBox
    source_identities: list[str]
    primitive_types: list[str]
    text_preview: str = ""
    region_id: str = ""
    sequence: int = 0
    related_units: list[str] = field(default_factory=list)
    layout2_matches: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
    ambiguity: list[str] = field(default_factory=list)


@dataclass
class PageRegion:
    region_id: str
    region_type: str  # container_box, text_column, side_visual, primary_visual, header_footer, body_flow
    bbox: BBox
    unit_ids: list[str] = field(default_factory=list)
    sequence: int = 0
    evidence: list[str] = field(default_factory=list)
    ambiguity: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Layer 1: Raw PyMuPDF 2.2 observation extraction
# ---------------------------------------------------------------------------


def extract_pymupdf2_document_views(
    doc: pymupdf.Document,
    selected_pages: list[int],
    use_layout_engine: bool,
) -> tuple[dict[int, list[Layout2Box]], dict[int, list[dict[str, Any]]]]:
    """Capture PyMuPDF 2.2 Document.to_json() boxes and Document.to_chunks() views."""
    layout_by_page: dict[int, list[Layout2Box]] = {p: [] for p in selected_pages}
    chunks_by_page: dict[int, list[dict[str, Any]]] = {p: [] for p in selected_pages}

    if not use_layout_engine:
        return layout_by_page, chunks_by_page

    # 1. Document.to_json() — built-in layout boxes (text, picture, table, formula, etc.)
    try:
        raw_json = doc.to_json(pages=selected_pages, use_ocr=False)
        parsed = json.loads(raw_json)
        for page_obj in parsed.get("pages", []):
            p_idx = int(page_obj.get("page_number", 1)) - 1
            if p_idx not in layout_by_page:
                continue
            boxes_out: list[Layout2Box] = []
            for b_idx, box in enumerate(page_obj.get("boxes", [])):
                bbox = (
                    round(float(box["x0"]), 2),
                    round(float(box["y0"]), 2),
                    round(float(box["x1"]), 2),
                    round(float(box["y1"]), 2),
                )
                cells: list[BBox] = []
                tbl = box.get("table")
                if isinstance(tbl, dict):
                    for row in tbl.get("cells") or []:
                        for cell in row or []:
                            if cell and len(cell) == 4:
                                cells.append(tuple(round(float(v), 2) for v in cell))
                boxes_out.append(
                    Layout2Box(
                        source_identity=f"to_json:p{p_idx + 1}:box:{b_idx}",
                        layout_index=b_idx,
                        boxclass=str(box.get("boxclass", "unknown")),
                        bbox=bbox,
                        header_level=int(box.get("header_level") or 0),
                        max_fontsize=box.get("max_fontsize"),
                        table_cells=cells,
                    )
                )
            layout_by_page[p_idx] = boxes_out
    except Exception as exc:
        print(f"Warning: Document.to_json() skipped ({type(exc).__name__}: {exc})", file=sys.stderr)

    # 2. Document.to_chunks() — retrieval chunks with page/box provenance
    try:
        chunked = doc.to_chunks(pages=selected_pages, header_footer_mode="include")
        for ch in chunked.to_dicts():
            meta = ch.get("metadata") or {}
            p_num = meta.get("page_number") or meta.get("page")
            if isinstance(p_num, int):
                p_idx = p_num - 1 if p_num >= 1 else p_num
                if p_idx in chunks_by_page:
                    chunks_by_page[p_idx].append({
                        "chunk_id": ch.get("id") or meta.get("id"),
                        "boxes": meta.get("boxes"),
                        "text_length": len(ch.get("text", "")),
                    })
    except Exception:
        # Chunking is auxiliary; never block primary spatial mapping
        pass

    return layout_by_page, chunks_by_page


def extract_raw_observations(page: pymupdf.Page) -> dict[str, Any]:
    """Capture low-level PyMuPDF page observations without altering provider records."""
    page_rect = tuple(round(v, 2) for v in page.rect)
    text_dict = page.get_text("dict", sort=False)
    blocks_unsorted = page.get_text("blocks", sort=False)
    blocks_sorted = page.get_text("blocks", sort=True)
    text_trace = page.get_texttrace()
    bbox_log = page.get_bboxlog(layers=True)

    trace_index_by_bbox: list[tuple[BBox, int]] = []
    for idx, tr in enumerate(text_trace):
        bbox = tr.get("bbox")
        if bbox:
            trace_index_by_bbox.append((tuple(bbox), idx))

    raw_lines: list[RawTextLine] = []
    raw_blocks: list[dict[str, Any]] = []

    for b_idx, block in enumerate(text_dict.get("blocks", [])):
        b_bbox = tuple(round(v, 2) for v in block["bbox"])
        b_type = block.get("type", 0)
        raw_blocks.append({
            "source_identity": f"dict_block:{b_idx}",
            "block_index": b_idx,
            "type": "text" if b_type == 0 else "image",
            "bbox": b_bbox,
        })
        if b_type != 0:
            continue

        for l_idx, line in enumerate(block.get("lines", [])):
            spans = line.get("spans", [])
            text = "".join(s.get("text", "") for s in spans).strip()
            if not text:
                continue
            l_bbox = tuple(round(v, 2) for v in line["bbox"])
            dominant = max(spans, key=lambda s: len(s.get("text", ""))) if spans else {}
            font_name = str(dominant.get("font", ""))
            font_size = round(float(dominant.get("size", 0.0)), 2)
            flags = int(dominant.get("flags", 0))
            is_bold = bool(flags & 16) or ("Bold" in font_name)

            paint_seq = None
            for t_bbox, t_idx in trace_index_by_bbox:
                if horiz_overlap(l_bbox, t_bbox) > 0 and vert_overlap(l_bbox, t_bbox) > 0:
                    paint_seq = t_idx
                    break

            raw_lines.append(
                RawTextLine(
                    source_identity=f"dict_block:{b_idx}:line:{l_idx}",
                    block_index=b_idx,
                    line_index=l_idx,
                    bbox=l_bbox,
                    text=text,
                    font=font_name,
                    font_size=font_size,
                    is_bold=is_bold,
                    span_count=len(spans),
                    paint_seq=paint_seq,
                )
            )

    raw_images: list[RawImage] = []
    for i_idx, img in enumerate(page.get_image_info(xrefs=True)):
        i_bbox = tuple(round(v, 2) for v in img["bbox"])
        raw_images.append(
            RawImage(
                source_identity=f"image_occ:{i_idx}",
                image_index=i_idx,
                xref=int(img.get("xref", 0)),
                bbox=i_bbox,
                width=int(img.get("width", 0)),
                height=int(img.get("height", 0)),
            )
        )

    drawings = page.get_drawings(extended=True)
    fraction_bars: list[BBox] = []
    container_boxes: list[BBox] = []
    page_w = bbox_width(page_rect)
    page_h = bbox_height(page_rect)

    for d in drawings:
        rect = d.get("rect")
        if not rect:
            continue
        r = tuple(round(float(v), 2) for v in rect)
        rw, rh = bbox_width(r), bbox_height(r)
        if 6.0 <= rw <= 140.0 and rh <= 3.5:
            fraction_bars.append(r)
        if rw >= page_w * 0.35 and rh >= 55.0 and rw <= page_w * 0.96 and rh <= page_h * 0.92:
            if d.get("color") is not None or d.get("fill") is not None:
                container_boxes.append(r)

    container_boxes = _dedupe_boxes(container_boxes)

    raw_clusters: list[RawDrawingCluster] = []
    try:
        clustered = page.cluster_drawings(drawings=drawings)
    except TypeError:
        clustered = page.cluster_drawings()
    except Exception:
        clustered = []

    for c_idx, c_rect in enumerate(clustered):
        c_bbox = tuple(round(float(v), 2) for v in c_rect)
        if bbox_area(c_bbox) < 4.0:
            continue
        is_box = any(
            abs(c_bbox[0] - cb[0]) < 6 and abs(c_bbox[2] - cb[2]) < 6 and abs(c_bbox[1] - cb[1]) < 6
            for cb in container_boxes
        )
        raw_clusters.append(
            RawDrawingCluster(
                source_identity=f"drawing_cluster:{c_idx}",
                cluster_index=c_idx,
                bbox=c_bbox,
                is_container_box=is_box,
            )
        )

    tables_detected = []
    try:
        finder = page.find_tables()
        for t_idx, tbl in enumerate(getattr(finder, "tables", []) or []):
            tables_detected.append({
                "source_identity": f"table_finder:{t_idx}",
                "bbox": tuple(round(float(v), 2) for v in tbl.bbox),
                "cells": [
                    tuple(round(float(v), 2) for v in c)
                    for row in getattr(tbl, "rows", []) or []
                    for c in (getattr(row, "cells", []) or [])
                    if c
                ],
            })
    except Exception:
        pass

    return {
        "page_rect": page_rect,
        "raw_blocks": raw_blocks,
        "blocks_unsorted_count": len(blocks_unsorted),
        "blocks_sorted_count": len(blocks_sorted),
        "bbox_log_count": len(bbox_log),
        "raw_lines": raw_lines,
        "raw_images": raw_images,
        "drawings_count": len(drawings),
        "fraction_bars": fraction_bars,
        "container_boxes": container_boxes,
        "raw_clusters": raw_clusters,
        "tables_detected": tables_detected,
    }


def _dedupe_boxes(boxes: list[BBox], tol: float = 8.0) -> list[BBox]:
    kept: list[BBox] = []
    for b in sorted(boxes, key=bbox_area, reverse=True):
        if any(
            abs(b[0] - k[0]) < tol
            and abs(b[1] - k[1]) < tol
            and abs(b[2] - k[2]) < tol
            and abs(b[3] - k[3]) < tol
            for k in kept
        ):
            continue
        kept.append(b)
    return kept


# ---------------------------------------------------------------------------
# Layer 2: Structural grouping (equation fragments + paragraphs)
# ---------------------------------------------------------------------------


def reconstruct_text_units(
    raw_lines: list[RawTextLine],
    fraction_bars: list[BBox],
    container_boxes: list[BBox],
    page_rect: BBox,
) -> list[StructuralUnit]:
    """Group fragmented equation lines and aligned prose lines into structural units."""
    page_h = bbox_height(page_rect)
    used: set[int] = set()
    units: list[StructuralUnit] = []
    unit_counter = 1

    # 1. Isolate page numbers in top/bottom 8% margin
    for idx, line in enumerate(raw_lines):
        cy = bbox_center(line.bbox)[1]
        if (cy < page_h * 0.08 or cy > page_h * 0.92) and line.text.isdigit() and len(line.text) <= 3:
            used.add(idx)
            units.append(
                StructuralUnit(
                    unit_id=f"U{unit_counter}",
                    unit_type="page_number",
                    bbox=line.bbox,
                    source_identities=[line.source_identity],
                    primitive_types=["text"],
                    text_preview=line.text,
                    evidence=["isolated numeric token in top/bottom 8% margin"],
                )
            )
            unit_counter += 1

    # 2. Detect stacked equation / fraction groups (e.g. Page 6 v = Δx/Δt, Page 17 ρ = m/V)
    for f_idx, bar in enumerate(fraction_bars):
        bar_cx, bar_cy = bbox_center(bar)
        num_cands: list[int] = []
        den_cands: list[int] = []
        prefix_cands: list[int] = []

        for idx, line in enumerate(raw_lines):
            if idx in used:
                continue
            lb = line.bbox
            lcx, lcy = bbox_center(lb)
            if (
                horiz_overlap(lb, bar) > 2.0 or abs(lcx - bar_cx) < 25.0
            ) and 0 <= (bar[1] - lb[3]) <= 12.0 and bbox_width(lb) <= 130.0:
                num_cands.append(idx)
            elif (
                horiz_overlap(lb, bar) > 2.0 or abs(lcx - bar_cx) < 25.0
            ) and 0 <= (lb[1] - bar[3]) <= 12.0 and bbox_width(lb) <= 130.0:
                den_cands.append(idx)
            elif abs(lcy - bar_cy) <= 14.0 and lb[2] <= bar[0] + 6.0 and (bar[0] - lb[2]) <= 40.0:
                prefix_cands.append(idx)

        if num_cands and den_cands:
            member_idxs = sorted(set(prefix_cands + num_cands + den_cands))
            boxes = [raw_lines[i].bbox for i in member_idxs] + [bar]
            merged_bbox = bbox_union(boxes)
            for idx, line in enumerate(raw_lines):
                if idx in used or idx in member_idxs:
                    continue
                lcy = bbox_center(line.bbox)[1]
                if abs(lcy - bar_cy) <= 10.0 and 0 <= (line.bbox[0] - merged_bbox[2]) <= 25.0:
                    if bbox_width(line.bbox) < 160.0:
                        member_idxs.append(idx)
                        merged_bbox = bbox_union([merged_bbox, line.bbox])

            for i in member_idxs:
                used.add(i)

            ordered_members = sorted(member_idxs, key=lambda i: (raw_lines[i].bbox[0], raw_lines[i].bbox[1]))
            units.append(
                StructuralUnit(
                    unit_id=f"U{unit_counter}",
                    unit_type="equation_group",
                    bbox=merged_bbox,
                    source_identities=[raw_lines[i].source_identity for i in ordered_members]
                    + [f"fraction_bar:{f_idx}"],
                    primitive_types=["text", "drawing"],
                    text_preview=" | ".join(raw_lines[i].text for i in ordered_members)[:120],
                    evidence=[
                        "stacked numerator/denominator aligned around horizontal fraction bar",
                        f"merged {len(ordered_members)} text lines from blocks "
                        f"{sorted({raw_lines[i].block_index for i in ordered_members})}",
                    ],
                )
            )
            unit_counter += 1

    # 3. Group remaining text lines into paragraphs / headings
    remaining = [i for i in range(len(raw_lines)) if i not in used]
    remaining.sort(key=lambda i: (round(raw_lines[i].bbox[1] / 4.0), raw_lines[i].bbox[0]))

    def _container_of(b: BBox) -> int | None:
        for c_i, cb in enumerate(container_boxes):
            if contains_bbox(cb, b):
                return c_i
        return None

    while remaining:
        seed = remaining.pop(0)
        if seed in used:
            continue
        used.add(seed)
        group = [seed]
        seed_line = raw_lines[seed]
        seed_container = _container_of(seed_line.bbox)

        changed = True
        while changed:
            changed = False
            last = raw_lines[group[-1]]
            group_bbox = bbox_union([raw_lines[g].bbox for g in group])
            for cand in list(remaining):
                cl = raw_lines[cand]
                if _container_of(cl.bbox) != seed_container:
                    continue
                same_band = vert_overlap_ratio(last.bbox, cl.bbox) >= 0.5
                if same_band and 0 <= (cl.bbox[0] - last.bbox[2]) <= 18.0:
                    group.append(cand)
                    remaining.remove(cand)
                    used.add(cand)
                    changed = True
                    break
                dy = cl.bbox[1] - group_bbox[3]
                line_h = max(8.0, last.font_size * 1.15)
                left_aligned = (
                    abs(cl.bbox[0] - group_bbox[0]) <= 18.0
                    or (cl.bbox[0] >= group_bbox[0] - 4.0 and cl.bbox[0] <= group_bbox[0] + 28.0)
                )
                starts_bullet = cl.text[:1] in {"•", "o", "▪", "-", "–"} and abs(cl.bbox[0] - group_bbox[0]) <= 24.0
                similar_size = abs(cl.font_size - last.font_size) <= 1.5
                if 0 <= dy <= line_h * 0.85 and left_aligned and similar_size and not starts_bullet:
                    if horiz_overlap(group_bbox, cl.bbox) > 0:
                        group.append(cand)
                        remaining.remove(cand)
                        used.add(cand)
                        changed = True
                        break

        g_bbox = bbox_union([raw_lines[g].bbox for g in group])
        first_line = raw_lines[group[0]]
        is_heading = (
            len(group) == 1
            and (first_line.is_bold or first_line.font_size >= 12.5)
            and len(first_line.text) < 90
        )
        u_type = "heading" if is_heading else "paragraph"
        src_blocks = sorted({raw_lines[g].block_index for g in group})
        ev = [
            f"grouped {len(group)} line(s) from dict_block(s) {src_blocks} by vertical proximity & alignment"
        ]
        if len(src_blocks) > 1:
            ev.append("merged across multiple provider blocks")

        units.append(
            StructuralUnit(
                unit_id=f"U{unit_counter}",
                unit_type=u_type,
                bbox=g_bbox,
                source_identities=[raw_lines[g].source_identity for g in group],
                primitive_types=["text"],
                text_preview=" ".join(raw_lines[g].text for g in group)[:120],
                evidence=ev,
            )
        )
        unit_counter += 1

    return units


# ---------------------------------------------------------------------------
# Layer 3: Region segmentation, visual association & PyMuPDF 2.2 cross-check
# ---------------------------------------------------------------------------


def build_regions_and_order(
    raw: dict[str, Any],
    text_units: list[StructuralUnit],
    layout2_boxes: list[Layout2Box],
) -> tuple[list[PageRegion], list[StructuralUnit]]:
    """Segment page into spatial regions, cross-check PyMuPDF 2.2 layout, and assign order."""
    page_rect: BBox = raw["page_rect"]
    container_boxes: list[BBox] = raw["container_boxes"]
    raw_images: list[RawImage] = raw["raw_images"]
    raw_clusters: list[RawDrawingCluster] = raw["raw_clusters"]

    all_units: list[StructuralUnit] = list(text_units)
    next_uid = len(all_units) + 1

    for img in raw_images:
        all_units.append(
            StructuralUnit(
                unit_id=f"U{next_uid}",
                unit_type="image",
                bbox=img.bbox,
                source_identities=[img.source_identity],
                primitive_types=["image"],
                text_preview=f"[Image xref={img.xref} {img.width}x{img.height}]",
                evidence=["PyMuPDF get_image_info occurrence"],
            )
        )
        next_uid += 1

    for cl in raw_clusters:
        if cl.is_container_box or bbox_area(cl.bbox) < 120.0:
            continue
        if any(contains_bbox(img.bbox, cl.bbox, tol=4.0) for img in raw_images):
            continue
        covers_text = sum(
            1 for u in text_units if horiz_overlap(cl.bbox, u.bbox) > 10 and vert_overlap(cl.bbox, u.bbox) > 10
        )
        if covers_text > 3 and bbox_width(cl.bbox) > bbox_width(page_rect) * 0.5:
            continue
        all_units.append(
            StructuralUnit(
                unit_id=f"U{next_uid}",
                unit_type="drawing_cluster",
                bbox=cl.bbox,
                source_identities=[cl.source_identity],
                primitive_types=["drawing"],
                text_preview=f"[Vector diagram cluster #{cl.cluster_index}]",
                evidence=["PyMuPDF cluster_drawings() spatial group"],
            )
        )
        next_uid += 1

    # Cross-reference each unit with PyMuPDF 2.2's Document.to_json() layout boxes
    for u in all_units:
        for lbox in layout2_boxes:
            if iou_bbox(u.bbox, lbox.bbox) >= 0.15 or contains_bbox(lbox.bbox, u.bbox) or contains_bbox(u.bbox, lbox.bbox):
                u.layout2_matches.append(f"{lbox.source_identity} ({lbox.boxclass})")
        if u.layout2_matches:
            u.evidence.append(f"PyMuPDF 2.2 layout match: {', '.join(u.layout2_matches[:2])}")

    regions: list[PageRegion] = []
    assigned_units: set[str] = set()
    reg_counter = 1

    for cb_idx, cb in enumerate(sorted(container_boxes, key=lambda b: (b[1], b[0]))):
        members = [
            u for u in all_units
            if u.unit_id not in assigned_units and contains_bbox(cb, u.bbox, tol=6.0)
        ]
        if not members:
            continue
        for m in members:
            assigned_units.add(m.unit_id)
            m.region_id = f"R{reg_counter}"
        regions.append(
            PageRegion(
                region_id=f"R{reg_counter}",
                region_type="container_box",
                bbox=cb,
                unit_ids=[m.unit_id for m in members],
                evidence=[f"enclosed by vector container rectangle #{cb_idx}"],
            )
        )
        reg_counter += 1

    pn_units = [u for u in all_units if u.unit_id not in assigned_units and u.unit_type == "page_number"]
    for u in pn_units:
        assigned_units.add(u.unit_id)
        u.region_id = f"R{reg_counter}"
        regions.append(
            PageRegion(
                region_id=f"R{reg_counter}",
                region_type="header_footer",
                bbox=u.bbox,
                unit_ids=[u.unit_id],
                evidence=["margin page-number region"],
            )
        )
        reg_counter += 1

    unassigned = [u for u in all_units if u.unit_id not in assigned_units]
    unassigned.sort(key=lambda u: (u.bbox[1], u.bbox[0]))

    bands: list[list[StructuralUnit]] = []
    for u in unassigned:
        placed = False
        for band in bands:
            band_y0 = min(x.bbox[1] for x in band)
            band_y1 = max(x.bbox[3] for x in band)
            if min(u.bbox[3], band_y1) - max(u.bbox[1], band_y0) > 4.0:
                band.append(u)
                placed = True
                break
        if not placed:
            bands.append([u])

    page_w = bbox_width(page_rect)
    for band in bands:
        band_sorted = sorted(band, key=lambda u: u.bbox[0])
        sub_cols: list[list[StructuralUnit]] = [[band_sorted[0]]]
        for u in band_sorted[1:]:
            prev_box = bbox_union([x.bbox for x in sub_cols[-1]])
            if u.bbox[0] - prev_box[2] >= 18.0:
                sub_cols.append([u])
            else:
                sub_cols[-1].append(u)

        for col in sub_cols:
            col_box = bbox_union([u.bbox for u in col])
            has_text = any(u.unit_type in {"heading", "paragraph", "equation_group"} for u in col)
            has_visual = any(u.unit_type in {"image", "drawing_cluster"} for u in col)

            if has_visual and not has_text:
                if bbox_width(col_box) > page_w * 0.45:
                    rtype = "primary_visual"
                    ev = ["image/diagram region with no extractable body text"]
                else:
                    rtype = "side_visual"
                    ev = ["side-by-side visual region separated by horizontal gutter"]
            elif len(sub_cols) > 1 and has_text:
                rtype = "text_column"
                ev = ["columnar text region separated by >=18pt vertical gutter"]
            else:
                rtype = "body_flow"
                ev = ["contiguous vertical flow region"]

            for u in col:
                u.region_id = f"R{reg_counter}"
                assigned_units.add(u.unit_id)

            regions.append(
                PageRegion(
                    region_id=f"R{reg_counter}",
                    region_type=rtype,
                    bbox=col_box,
                    unit_ids=[u.unit_id for u in col],
                    evidence=ev,
                )
            )
            reg_counter += 1

    for r in regions:
        if r.region_type == "side_visual":
            best_text_reg = None
            best_ov = 0.0
            for other in regions:
                if other.region_id == r.region_id or other.region_type in {"header_footer", "side_visual"}:
                    continue
                ov = vert_overlap(r.bbox, other.bbox)
                if ov > best_ov:
                    best_ov = ov
                    best_text_reg = other
            if best_text_reg and best_ov > 15.0:
                r.ambiguity.append(
                    f"side-by-side with {best_text_reg.region_id}; reading order between text and diagram is contextual"
                )
                for uid in r.unit_ids:
                    u = next(x for x in all_units if x.unit_id == uid)
                    u.related_units.extend(best_text_reg.unit_ids[:2])
                    u.ambiguity.append(f"illustrates adjacent region {best_text_reg.region_id}")

    def _region_sort_key(r: PageRegion) -> tuple[int, float, float]:
        is_hf = 1 if r.region_type == "header_footer" else 0
        return (is_hf, round(r.bbox[1] / 18.0), r.bbox[0])

    regions.sort(key=_region_sort_key)

    unit_map = {u.unit_id: u for u in all_units}
    seq = 1
    for r_seq, r in enumerate(regions, start=1):
        r.sequence = r_seq
        if r.region_type == "primary_visual":
            r.ambiguity.append("image-only or vector-only region; internal sub-order not observable from text APIs")

        members = [unit_map[uid] for uid in r.unit_ids]
        members.sort(key=lambda u: (round(u.bbox[1] / 10.0), u.bbox[0]))
        r.unit_ids = [m.unit_id for m in members]
        for m in members:
            m.sequence = seq
            seq += 1

    ordered_units = sorted(all_units, key=lambda u: u.sequence)
    return regions, ordered_units


# ---------------------------------------------------------------------------
# Layer 4: Visual Grid & Overlay Map Renderer (PyMuPDF 2.2)
# ---------------------------------------------------------------------------

COLORS = {
    "grid_minor": (0.85, 0.87, 0.90),
    "grid_major": (0.68, 0.72, 0.78),
    "raw_block": (0.45, 0.50, 0.56),
    "layout2_box": (0.13, 0.55, 0.13),     # forest green (PyMuPDF 2.2 to_json boxes)
    "table_cell": (0.05, 0.58, 0.65),      # cyan
    "region_box": (0.06, 0.46, 0.43),      # teal
    "heading": (0.11, 0.31, 0.85),         # royal blue
    "paragraph": (0.15, 0.39, 0.92),       # blue
    "equation_group": (0.49, 0.23, 0.93),  # purple
    "image": (0.85, 0.47, 0.02),           # amber
    "drawing_cluster": (0.86, 0.15, 0.47), # magenta
    "page_number": (0.40, 0.45, 0.50),     # slate
    "arrow": (0.86, 0.15, 0.15),           # crimson
    "legend_bg": (0.97, 0.98, 0.99),
}


def render_page_map(
    src_doc: pymupdf.Document,
    page_index: int,
    raw: dict[str, Any],
    layout2_boxes: list[Layout2Box],
    regions: list[PageRegion],
    units: list[StructuralUnit],
    out_pdf_doc: pymupdf.Document,
    png_path: Path,
    grid_step: float = 36.0,
    dpi: int = 150,
) -> None:
    """Render an annotated PDF page + PNG with coordinate grid and 3-layer overlays."""
    src_page = src_doc[page_index]
    w, h = src_page.rect.width, src_page.rect.height
    banner_h = 36.0
    out_page = out_pdf_doc.new_page(width=w, height=h + banner_h)

    target_rect = pymupdf.Rect(0, banner_h, w, h + banner_h)
    out_page.show_pdf_page(target_rect, src_doc, page_index)

    shape = out_page.new_shape()

    def _pt(x: float, y: float) -> pymupdf.Point:
        return pymupdf.Point(x, y + banner_h)

    def _rect(b: BBox) -> pymupdf.Rect:
        return pymupdf.Rect(b[0], b[1] + banner_h, b[2], b[3] + banner_h)

    # 1. Top legend banner
    shape.draw_rect(pymupdf.Rect(0, 0, w, banner_h))
    shape.finish(color=(0.75, 0.78, 0.82), fill=COLORS["legend_bg"], width=0.6)
    shape.commit()

    summary = (
        f"Page {page_index + 1} Map (PyMuPDF {pymupdf.__version__})  |  "
        f"Raw blocks: {raw['blocks_unsorted_count']}  |  "
        f"2.2 Layout boxes: {len(layout2_boxes)}  |  "
        f"Units: {len(units)} (Eq: {sum(1 for u in units if u.unit_type == 'equation_group')})  |  "
        f"Imgs: {len(raw['raw_images'])}  |  DrawClusters: {len(raw['raw_clusters'])}"
    )
    out_page.insert_text(pymupdf.Point(10, 13), summary, fontsize=7.5, color=(0.1, 0.12, 0.16))
    legend = (
        "Legend:  [Teal] Region   [Blue] Text   [Purple] Eq   [Amber] Img   "
        "[Magenta] DrawCluster   [Green Dash] 2.2 to_json()   [Gray Dash] Raw Block   [Red] Order"
    )
    out_page.insert_text(pymupdf.Point(10, 27), legend, fontsize=6.6, color=(0.25, 0.28, 0.34))

    # 2. Coordinate grid
    shape = out_page.new_shape()
    x = 0.0
    step_idx = 0
    while x <= w + 0.1:
        is_major = (step_idx % 2 == 0)
        shape.draw_line(_pt(x, 0), _pt(x, h))
        shape.finish(
            color=COLORS["grid_major"] if is_major else COLORS["grid_minor"],
            width=0.45 if is_major else 0.25,
            dashes=None if is_major else "[2 2]",
        )
        if is_major and x > 0:
            out_page.insert_text(_pt(x + 2, 8), f"{int(x)}", fontsize=5.5, color=(0.45, 0.48, 0.54))
        x += grid_step
        step_idx += 1

    y = 0.0
    step_idx = 0
    while y <= h + 0.1:
        is_major = (step_idx % 2 == 0)
        shape.draw_line(_pt(0, y), _pt(w, y))
        shape.finish(
            color=COLORS["grid_major"] if is_major else COLORS["grid_minor"],
            width=0.45 if is_major else 0.25,
            dashes=None if is_major else "[2 2]",
        )
        if is_major and y > 0:
            out_page.insert_text(_pt(2, y - 2), f"{int(y)}", fontsize=5.5, color=(0.45, 0.48, 0.54))
        y += grid_step
        step_idx += 1

    # 3. Raw provider blocks (dashed gray)
    for rb in raw["raw_blocks"]:
        shape.draw_rect(_rect(rb["bbox"]))
        shape.finish(color=COLORS["raw_block"], width=0.45, dashes="[3 2]")

    # 4. PyMuPDF 2.2 Document.to_json() layout boxes (dashed green) + table cells (dotted cyan)
    for lbox in layout2_boxes:
        shape.draw_rect(_rect(lbox.bbox))
        shape.finish(color=COLORS["layout2_box"], width=0.75, dashes="[5 2]")
        for cell in lbox.table_cells:
            shape.draw_rect(_rect(cell))
            shape.finish(color=COLORS["table_cell"], width=0.35, dashes="[1 2]")

    # 5. Reconstructed Regions (teal outer frame)
    for reg in regions:
        shape.draw_rect(_rect(reg.bbox))
        shape.finish(color=COLORS["region_box"], width=1.1, fill=COLORS["region_box"], fill_opacity=0.03)

    # 6. Structural Units (solid colored boxes)
    for u in units:
        col = COLORS.get(u.unit_type, COLORS["paragraph"])
        shape.draw_rect(_rect(u.bbox))
        shape.finish(color=col, width=0.95, fill=col, fill_opacity=0.07)

    # 7. Reading-order arrows between consecutive units
    for prev_u, curr_u in zip(units, units[1:]):
        if curr_u.unit_type == "page_number":
            continue
        p1 = _pt(*bbox_center(prev_u.bbox))
        p2 = _pt(*bbox_center(curr_u.bbox))
        shape.draw_line(p1, p2)
        shape.finish(color=COLORS["arrow"], width=0.7, stroke_opacity=0.55)

    shape.commit()

    # Badges & labels
    for lbox in layout2_boxes:
        out_page.insert_text(
            _pt(max(1.0, lbox.bbox[2] - 55.0), max(8.0, lbox.bbox[1] + 7.0)),
            f"L{lbox.layout_index}:{lbox.boxclass}",
            fontsize=5.5,
            color=COLORS["layout2_box"],
        )

    for reg in regions:
        out_page.insert_text(
            _pt(reg.bbox[0] + 2, max(8.0, reg.bbox[1] - 2)),
            f"{reg.region_id} ({reg.region_type})",
            fontsize=6.0,
            color=COLORS["region_box"],
        )

    for u in units:
        col = COLORS.get(u.unit_type, COLORS["paragraph"])
        tag = f"[{u.sequence}]"
        if u.unit_type == "equation_group":
            tag += " EQ"
        elif u.unit_type == "image":
            tag += " IMG"
        elif u.unit_type == "drawing_cluster":
            tag += " DRW"
        out_page.insert_text(
            _pt(max(1.0, u.bbox[0] - 1), min(h - 2, u.bbox[1] + 7)),
            tag,
            fontsize=6.5,
            color=col,
        )

    pix = out_page.get_pixmap(dpi=dpi, alpha=False)
    png_path.parent.mkdir(parents=True, exist_ok=True)
    pix.save(str(png_path))


# ---------------------------------------------------------------------------
# Layer 5: Evidence Ledger builder & CLI
# ---------------------------------------------------------------------------


def build_page_ledger(
    page_num_1based: int,
    raw: dict[str, Any],
    layout2_boxes: list[Layout2Box],
    chunks_summary: list[dict[str, Any]],
    regions: list[PageRegion],
    units: list[StructuralUnit],
) -> dict[str, Any]:
    return {
        "page": page_num_1based,
        "page_rect": raw["page_rect"],
        "summary": {
            "raw_blocks_unsorted": raw["blocks_unsorted_count"],
            "raw_lines": len(raw["raw_lines"]),
            "raw_images": len(raw["raw_images"]),
            "raw_drawings": raw["drawings_count"],
            "drawing_clusters": len(raw["raw_clusters"]),
            "bbox_log_entries": raw["bbox_log_count"],
            "tables_detected_find_tables": len(raw["tables_detected"]),
            "pymupdf2_layout_boxes": len(layout2_boxes),
            "pymupdf2_chunks": len(chunks_summary),
            "reconstructed_regions": len(regions),
            "reconstructed_units": len(units),
            "equation_groups": sum(1 for u in units if u.unit_type == "equation_group"),
        },
        "pymupdf2_layout_boxes": [asdict(b) for b in layout2_boxes],
        "pymupdf2_chunks_summary": chunks_summary,
        "regions": [asdict(r) for r in regions],
        "evidence_ledger": [
            {
                "unit_id": u.unit_id,
                "source_identity": u.source_identities,
                "bbox": u.bbox,
                "primitive_type": u.primitive_types,
                "unit_type": u.unit_type,
                "group_membership": u.region_id,
                "sequence": u.sequence,
                "related_units": u.related_units,
                "pymupdf2_layout_matches": u.layout2_matches,
                "text_preview": u.text_preview,
                "evidence": u.evidence,
                "ambiguity": u.ambiguity,
            }
            for u in units
        ],
    }


def parse_pages(value: str, page_count: int) -> list[int]:
    selected: list[int] = []
    for token in value.split(","):
        token = token.strip()
        if "-" in token:
            first, last = map(int, token.split("-", 1))
            selected.extend(range(first - 1, last))
        else:
            selected.append(int(token) - 1)
    valid = [p for p in dict.fromkeys(selected) if 0 <= p < page_count]
    if not valid:
        raise ValueError(f"No valid pages in '{value}' for {page_count}-page PDF")
    return valid


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Reconstruct spatial/reading order and draw PyMuPDF 2.2 grid overlay maps."
    )
    parser.add_argument("pdf", type=Path, help="Input PDF file")
    parser.add_argument("--pages", type=str, default="", help="1-based page list, e.g. 3,6,10,15,16")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("artifacts/pymupdf-layout-map"),
        help="Directory for annotated PDF, PNG overlays, and evidence-ledger.json",
    )
    parser.add_argument("--grid-step", type=float, default=36.0, help="Grid spacing in PDF points")
    parser.add_argument("--dpi", type=int, default=150, help="PNG render DPI")
    parser.add_argument(
        "--no-layout",
        action="store_true",
        help="Disable PyMuPDF 2.2 ML layout engine (calls pymupdf.use_layout(False))",
    )
    args = parser.parse_args()

    if not args.pdf.is_file():
        print(f"File not found: {args.pdf}", file=sys.stderr)
        return 2

    use_layout_engine = not args.no_layout
    if hasattr(pymupdf, "use_layout"):
        pymupdf.use_layout(use_layout_engine)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    out_pdf = pymupdf.open()
    ledger_pages: list[dict[str, Any]] = []

    with pymupdf.open(args.pdf) as doc:
        selected = (
            parse_pages(args.pages, doc.page_count)
            if args.pages.strip()
            else list(range(doc.page_count))
        )
        layout2_by_page, chunks_by_page = extract_pymupdf2_document_views(
            doc, selected, use_layout_engine
        )

        for p_idx in selected:
            page = doc[p_idx]
            raw = extract_raw_observations(page)
            layout2_boxes = layout2_by_page.get(p_idx, [])
            text_units = reconstruct_text_units(
                raw["raw_lines"],
                raw["fraction_bars"],
                raw["container_boxes"],
                raw["page_rect"],
            )
            regions, ordered_units = build_regions_and_order(raw, text_units, layout2_boxes)

            png_path = args.output_dir / f"{args.pdf.stem}_page-{p_idx + 1:04d}.map.png"
            render_page_map(
                doc,
                p_idx,
                raw,
                layout2_boxes,
                regions,
                ordered_units,
                out_pdf,
                png_path,
                grid_step=args.grid_step,
                dpi=args.dpi,
            )
            ledger_pages.append(
                build_page_ledger(
                    p_idx + 1,
                    raw,
                    layout2_boxes,
                    chunks_by_page.get(p_idx, []),
                    regions,
                    ordered_units,
                )
            )
            print(
                f"Page {p_idx + 1}: {raw['blocks_unsorted_count']} raw blocks, "
                f"{len(layout2_boxes)} 2.2 layout boxes -> "
                f"{len(ordered_units)} units in {len(regions)} regions -> {png_path.name}"
            )

    map_pdf_path = args.output_dir / f"{args.pdf.stem}.layout-map.pdf"
    out_pdf.save(str(map_pdf_path))
    out_pdf.close()

    ledger_path = args.output_dir / f"{args.pdf.stem}.evidence-ledger.json"
    ledger_path.write_text(
        json.dumps(
            {
                "source_pdf": str(args.pdf),
                "pymupdf_version": str(getattr(pymupdf, "__version__", "unknown")),
                "use_layout": use_layout_engine,
                "pages": ledger_pages,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"Saved map PDF: {map_pdf_path}")
    print(f"Saved evidence ledger: {ledger_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())