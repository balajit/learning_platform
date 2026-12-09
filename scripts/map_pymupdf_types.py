#!/usr/bin/env python3
"""PyMuPDF 2.2 native-type spatial & reading-order map + evidence ledger.

This script uses PyMuPDF 2.2's own types and APIs directly—without custom
heuristic grouping or invented labels—so you can inspect what PyMuPDF actually
observes and classifies on each page:

1. PyMuPDF 2.2 Layout (`Document.to_json(use_ocr=False)`):
   - Native `boxes[]` in PyMuPDF's sequence, each with its actual `boxclass`:
     `title`, `section-header`, `text`, `list-item`, `formula`, `table`,
     `picture`, `caption`, `footnote`, `page-header`, `page-footer`.
   - Native `table.cells` grids and `header_level` metadata.
   - `Document.to_chunks()` provenance (`chunks_summary`).
2. Raw Provider Primitives (preserved independently):
   - `page.get_text("dict", sort=False)` blocks (`type=0` text / `type=1` image).
   - `page.get_image_info(xrefs=True)` image occurrences.
   - `page.cluster_drawings(drawings=...)` vector drawing clusters.
   - `page.find_tables()` detected tables.
   - `page.get_texttrace()` and `page.get_bboxlog(layers=True)` counts.

Outputs:
  - `<stem>.layout-map.pdf`: Zoomable vector PDF with coordinate grid & native-type overlays
  - `<stem>_page-XXXX.map.png`: High-DPI PNG map per selected page
  - `<stem>.evidence-ledger.json`: Provenance-preserving ledger of actual PyMuPDF types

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


BBox = tuple[float, float, float, float]


def bbox_center(b: BBox) -> tuple[float, float]:
    return ((b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0)


def bbox_area(b: BBox) -> float:
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def horiz_overlap(a: BBox, b: BBox) -> float:
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0]))


def vert_overlap(a: BBox, b: BBox) -> float:
    return max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


# ---------------------------------------------------------------------------
# Native PyMuPDF 2.2 data structures (no heuristic types)
# ---------------------------------------------------------------------------


@dataclass
class PyMuPDFBox:
    source_identity: str
    sequence: int
    boxclass: str  # native Document.to_json() boxclass
    bbox: BBox
    header_level: int = 0
    max_fontsize: float | None = None
    text_preview: str = ""
    raw_block_indices: list[int] = field(default_factory=list)
    table_cells: list[BBox] = field(default_factory=list)
    table_shape: tuple[int, int] | None = None


@dataclass
class RawDictBlock:
    source_identity: str
    block_number: int
    block_type: int  # 0 = text, 1 = image (PyMuPDF native)
    block_type_name: str
    bbox: BBox
    text_preview: str = ""


@dataclass
class RawImageOccurrence:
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


# ---------------------------------------------------------------------------
# PyMuPDF 2.2 extraction
# ---------------------------------------------------------------------------


def extract_pymupdf2_document_views(
    doc: pymupdf.Document,
    selected_pages: list[int],
) -> tuple[dict[int, list[PyMuPDFBox]], dict[int, list[dict[str, Any]]]]:
    """Extract native Document.to_json() boxes and Document.to_chunks() metadata."""
    boxes_by_page: dict[int, list[PyMuPDFBox]] = {p: [] for p in selected_pages}
    chunks_by_page: dict[int, list[dict[str, Any]]] = {p: [] for p in selected_pages}

    raw_json = doc.to_json(pages=selected_pages, use_ocr=False)
    parsed = json.loads(raw_json)

    for page_obj in parsed.get("pages", []):
        p_idx = int(page_obj.get("page_number", 1)) - 1
        if p_idx not in boxes_by_page:
            continue
        page_boxes: list[PyMuPDFBox] = []
        for b_idx, box in enumerate(page_obj.get("boxes", [])):
            bbox = (
                round(float(box["x0"]), 2),
                round(float(box["y0"]), 2),
                round(float(box["x1"]), 2),
                round(float(box["y1"]), 2),
            )
            # Extract text preview and original dict block indices from textlines
            text_parts: list[str] = []
            raw_blk_nums: set[int] = set()
            for tl in box.get("textlines") or []:
                spans = tl.get("spans") or []
                line_txt = "".join(str(s.get("text", "")) for s in spans).strip()
                if line_txt:
                    text_parts.append(line_txt)
                for s in spans:
                    if isinstance(s.get("block"), int):
                        raw_blk_nums.add(s["block"])

            cells: list[BBox] = []
            tbl_shape: tuple[int, int] | None = None
            tbl = box.get("table")
            if isinstance(tbl, dict):
                r_cnt = tbl.get("row_count")
                c_cnt = tbl.get("col_count")
                if isinstance(r_cnt, int) and isinstance(c_cnt, int):
                    tbl_shape = (r_cnt, c_cnt)
                for row in tbl.get("cells") or []:
                    for cell in row or []:
                        if cell and len(cell) == 4:
                            cells.append(tuple(round(float(v), 2) for v in cell))

            page_boxes.append(
                PyMuPDFBox(
                    source_identity=f"to_json:p{p_idx + 1}:box:{b_idx}",
                    sequence=b_idx + 1,
                    boxclass=str(box.get("boxclass", "unknown")),
                    bbox=bbox,
                    header_level=int(box.get("header_level") or 0),
                    max_fontsize=box.get("max_fontsize"),
                    text_preview=" ".join(text_parts)[:140],
                    raw_block_indices=sorted(raw_blk_nums),
                    table_cells=cells,
                    table_shape=tbl_shape,
                )
            )
        boxes_by_page[p_idx] = page_boxes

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
        pass

    return boxes_by_page, chunks_by_page


def extract_raw_page_observations(page: pymupdf.Page) -> dict[str, Any]:
    """Capture low-level PyMuPDF provider observations for the page."""
    page_rect = tuple(round(v, 2) for v in page.rect)
    text_dict = page.get_text("dict", sort=False)
    blocks_unsorted = page.get_text("blocks", sort=False)
    blocks_sorted = page.get_text("blocks", sort=True)
    text_trace = page.get_texttrace()
    bbox_log = page.get_bboxlog(layers=True)

    raw_blocks: list[RawDictBlock] = []
    for b_idx, block in enumerate(text_dict.get("blocks", [])):
        b_bbox = tuple(round(v, 2) for v in block["bbox"])
        b_type = int(block.get("type", 0))
        b_num = int(block.get("number", b_idx))
        preview = ""
        if b_type == 0:
            lines_txt = [
                "".join(str(s.get("text", "")) for s in line.get("spans", []))
                for line in block.get("lines", [])
            ]
            preview = " ".join(t.strip() for t in lines_txt if t.strip())[:100]
        raw_blocks.append(
            RawDictBlock(
                source_identity=f"dict_block:{b_num}",
                block_number=b_num,
                block_type=b_type,
                block_type_name="text" if b_type == 0 else "image",
                bbox=b_bbox,
                text_preview=preview,
            )
        )

    raw_images: list[RawImageOccurrence] = []
    for i_idx, img in enumerate(page.get_image_info(xrefs=True)):
        raw_images.append(
            RawImageOccurrence(
                source_identity=f"image_occ:{i_idx}",
                image_index=i_idx,
                xref=int(img.get("xref", 0)),
                bbox=tuple(round(v, 2) for v in img["bbox"]),
                width=int(img.get("width", 0)),
                height=int(img.get("height", 0)),
            )
        )

    drawings = page.get_drawings(extended=True)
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
        raw_clusters.append(
            RawDrawingCluster(
                source_identity=f"drawing_cluster:{c_idx}",
                cluster_index=c_idx,
                bbox=c_bbox,
            )
        )

    tables_detected: list[dict[str, Any]] = []
    try:
        finder = page.find_tables()
        for t_idx, tbl in enumerate(getattr(finder, "tables", []) or []):
            tables_detected.append({
                "source_identity": f"table_finder:{t_idx}",
                "bbox": tuple(round(float(v), 2) for v in tbl.bbox),
                "row_count": getattr(tbl, "row_count", None),
                "col_count": getattr(tbl, "col_count", None),
            })
    except Exception:
        pass

    return {
        "page_rect": page_rect,
        "raw_blocks": raw_blocks,
        "blocks_unsorted_count": len(blocks_unsorted),
        "blocks_sorted_count": len(blocks_sorted),
        "text_trace_count": len(text_trace),
        "bbox_log_count": len(bbox_log),
        "raw_images": raw_images,
        "drawings_count": len(drawings),
        "raw_clusters": raw_clusters,
        "tables_detected": tables_detected,
    }


# ---------------------------------------------------------------------------
# Visual Grid & Native-Type Overlay Map Renderer
# ---------------------------------------------------------------------------

BOXCLASS_COLORS: dict[str, tuple[float, float, float]] = {
    "title": (0.05, 0.25, 0.75),          # deep blue
    "section-header": (0.11, 0.36, 0.85), # royal blue
    "text": (0.18, 0.49, 0.96),           # blue
    "list-item": (0.02, 0.52, 0.78),      # sky/cerulean
    "formula": (0.49, 0.23, 0.93),        # purple
    "table": (0.05, 0.58, 0.53),          # teal
    "picture": (0.85, 0.47, 0.02),        # amber
    "caption": (0.63, 0.38, 0.03),        # ochre
    "footnote": (0.42, 0.45, 0.50),       # slate
    "page-header": (0.45, 0.50, 0.55),    # gray-slate
    "page-footer": (0.45, 0.50, 0.55),    # gray-slate
}

UI_COLORS = {
    "grid_minor": (0.85, 0.87, 0.90),
    "grid_major": (0.68, 0.72, 0.78),
    "raw_block": (0.48, 0.53, 0.58),
    "image_occ": (0.92, 0.35, 0.05),
    "drawing_cluster": (0.86, 0.15, 0.47),
    "table_cell": (0.05, 0.65, 0.60),
    "arrow": (0.86, 0.15, 0.15),
    "legend_bg": (0.97, 0.98, 0.99),
}


def render_page_map(
    src_doc: pymupdf.Document,
    page_index: int,
    raw: dict[str, Any],
    layout_boxes: list[PyMuPDFBox],
    out_pdf_doc: pymupdf.Document,
    png_path: Path,
    grid_step: float = 36.0,
    dpi: int = 150,
) -> None:
    """Render coordinate grid + actual PyMuPDF 2.2 boxclass & raw provider overlays."""
    src_page = src_doc[page_index]
    w, h = src_page.rect.width, src_page.rect.height
    banner_h = 38.0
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
    shape.finish(color=(0.75, 0.78, 0.82), fill=UI_COLORS["legend_bg"], width=0.6)
    shape.commit()

    class_counts: dict[str, int] = {}
    for b in layout_boxes:
        class_counts[b.boxclass] = class_counts.get(b.boxclass, 0) + 1
    counts_str = ", ".join(f"{k}:{v}" for k, v in sorted(class_counts.items())) or "none"

    summary = (
        f"Page {page_index + 1} (PyMuPDF {pymupdf.__version__})  |  "
        f"to_json() boxes: {len(layout_boxes)} [{counts_str}]  |  "
        f"dict blocks: {len(raw['raw_blocks'])}  |  img_occ: {len(raw['raw_images'])}  |  "
        f"draw_clusters: {len(raw['raw_clusters'])}"
    )
    out_page.insert_text(pymupdf.Point(10, 13), summary, fontsize=7.0, color=(0.1, 0.12, 0.16))
    legend = (
        "boxclass: [Blue] text/title/section-header/list-item  [Purple] formula  [Teal] table  "
        "[Amber] picture  |  [Magenta Dash] cluster_drawings()  [Gray Dash] dict block  [Red] box order"
    )
    out_page.insert_text(pymupdf.Point(10, 28), legend, fontsize=6.4, color=(0.25, 0.28, 0.34))

    # 2. Coordinate grid
    shape = out_page.new_shape()
    x = 0.0
    step_idx = 0
    while x <= w + 0.1:
        is_major = (step_idx % 2 == 0)
        shape.draw_line(_pt(x, 0), _pt(x, h))
        shape.finish(
            color=UI_COLORS["grid_major"] if is_major else UI_COLORS["grid_minor"],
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
            color=UI_COLORS["grid_major"] if is_major else UI_COLORS["grid_minor"],
            width=0.45 if is_major else 0.25,
            dashes=None if is_major else "[2 2]",
        )
        if is_major and y > 0:
            out_page.insert_text(_pt(2, y - 2), f"{int(y)}", fontsize=5.5, color=(0.45, 0.48, 0.54))
        y += grid_step
        step_idx += 1

    # 3. Raw dict blocks (dashed gray)
    for rb in raw["raw_blocks"]:
        shape.draw_rect(_rect(rb.bbox))
        shape.finish(color=UI_COLORS["raw_block"], width=0.45, dashes="[3 2]")

    # 4. Raw cluster_drawings() (dashed magenta)
    for cl in raw["raw_clusters"]:
        shape.draw_rect(_rect(cl.bbox))
        shape.finish(color=UI_COLORS["drawing_cluster"], width=0.55, dashes="[4 2]")

    # 5. Raw get_image_info() occurrences (dotted orange)
    for img in raw["raw_images"]:
        shape.draw_rect(_rect(img.bbox))
        shape.finish(color=UI_COLORS["image_occ"], width=0.65, dashes="[2 2]")

    # 6. PyMuPDF 2.2 Document.to_json() boxes colored by actual boxclass
    for box in layout_boxes:
        col = BOXCLASS_COLORS.get(box.boxclass, (0.2, 0.2, 0.2))
        shape.draw_rect(_rect(box.bbox))
        shape.finish(color=col, width=1.05, fill=col, fill_opacity=0.07)
        for cell in box.table_cells:
            shape.draw_rect(_rect(cell))
            shape.finish(color=UI_COLORS["table_cell"], width=0.35, dashes="[1 2]")

    # 7. Reading-order arrows following PyMuPDF 2.2's box sequence
    for prev_b, curr_b in zip(layout_boxes, layout_boxes[1:]):
        p1 = _pt(*bbox_center(prev_b.bbox))
        p2 = _pt(*bbox_center(curr_b.bbox))
        shape.draw_line(p1, p2)
        shape.finish(color=UI_COLORS["arrow"], width=0.7, stroke_opacity=0.55)

    shape.commit()

    # Labels
    for rb in raw["raw_blocks"]:
        out_page.insert_text(
            _pt(max(1.0, rb.bbox[2] - 24.0), min(h - 2, rb.bbox[3] - 2.0)),
            f"B{rb.block_number}:{rb.block_type_name[0].upper()}",
            fontsize=5.0,
            color=UI_COLORS["raw_block"],
        )

    for box in layout_boxes:
        col = BOXCLASS_COLORS.get(box.boxclass, (0.2, 0.2, 0.2))
        label = f"[{box.sequence}] {box.boxclass}"
        if box.header_level:
            label += f" (h{box.header_level})"
        if box.table_shape:
            label += f" {box.table_shape[0]}x{box.table_shape[1]}"
        out_page.insert_text(
            _pt(max(1.0, box.bbox[0] + 1), max(8.0, box.bbox[1] + 7)),
            label,
            fontsize=6.3,
            color=col,
        )

    pix = out_page.get_pixmap(dpi=dpi, alpha=False)
    png_path.parent.mkdir(parents=True, exist_ok=True)
    pix.save(str(png_path))


# ---------------------------------------------------------------------------
# Evidence Ledger & CLI
# ---------------------------------------------------------------------------


def build_page_ledger(
    page_num_1based: int,
    raw: dict[str, Any],
    layout_boxes: list[PyMuPDFBox],
    chunks_summary: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "page": page_num_1based,
        "page_rect": raw["page_rect"],
        "summary": {
            "to_json_boxes": len(layout_boxes),
            "boxclass_counts": {
                bc: sum(1 for b in layout_boxes if b.boxclass == bc)
                for bc in sorted({b.boxclass for b in layout_boxes})
            },
            "to_chunks_count": len(chunks_summary),
            "dict_blocks": len(raw["raw_blocks"]),
            "blocks_unsorted": raw["blocks_unsorted_count"],
            "blocks_sorted": raw["blocks_sorted_count"],
            "image_occurrences": len(raw["raw_images"]),
            "drawings_count": raw["drawings_count"],
            "drawing_clusters": len(raw["raw_clusters"]),
            "find_tables_count": len(raw["tables_detected"]),
            "text_trace_entries": raw["text_trace_count"],
            "bbox_log_entries": raw["bbox_log_count"],
        },
        "pymupdf2_boxes": [asdict(b) for b in layout_boxes],
        "pymupdf2_chunks": chunks_summary,
        "raw_dict_blocks": [asdict(rb) for rb in raw["raw_blocks"]],
        "raw_image_occurrences": [asdict(ri) for ri in raw["raw_images"]],
        "raw_drawing_clusters": [asdict(rc) for rc in raw["raw_clusters"]],
        "raw_find_tables": raw["tables_detected"],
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
        description="Map actual PyMuPDF 2.2 types (boxclass, dict blocks, images, drawing clusters) onto a coordinate grid."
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
    args = parser.parse_args()

    if not args.pdf.is_file():
        print(f"File not found: {args.pdf}", file=sys.stderr)
        return 2

    if hasattr(pymupdf, "use_layout"):
        pymupdf.use_layout(True)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    out_pdf = pymupdf.open()
    ledger_pages: list[dict[str, Any]] = []

    with pymupdf.open(args.pdf) as doc:
        selected = (
            parse_pages(args.pages, doc.page_count)
            if args.pages.strip()
            else list(range(doc.page_count))
        )
        boxes_by_page, chunks_by_page = extract_pymupdf2_document_views(doc, selected)

        for p_idx in selected:
            page = doc[p_idx]
            raw = extract_raw_page_observations(page)
            layout_boxes = boxes_by_page.get(p_idx, [])

            png_path = args.output_dir / f"{args.pdf.stem}_page-{p_idx + 1:04d}.map.png"
            render_page_map(
                doc,
                p_idx,
                raw,
                layout_boxes,
                out_pdf,
                png_path,
                grid_step=args.grid_step,
                dpi=args.dpi,
            )
            ledger_pages.append(
                build_page_ledger(
                    p_idx + 1,
                    raw,
                    layout_boxes,
                    chunks_by_page.get(p_idx, []),
                )
            )
            print(
                f"Page {p_idx + 1}: {len(layout_boxes)} PyMuPDF boxclass regions, "
                f"{len(raw['raw_blocks'])} dict blocks, {len(raw['raw_images'])} images, "
                f"{len(raw['raw_clusters'])} drawing clusters -> {png_path.name}"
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