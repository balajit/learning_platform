#!/usr/bin/env python3
"""Raw PyMuPDF 2.2 extractor + UUID & CSS-Grid position mapper (zero inference).

Extracts raw PyMuPDF 2.2 observations untouched, assigns a UUID to every item
across each PyMuPDF type (including individual table cells from `to_json()` and
`find_tables()`), and computes exact CSS-Grid positions (`grid_column`,
`grid_row`, `normalized_bbox`) directly from the observed bounding boxes.

Raw layers preserved independently:
  1. `to_json_boxes`: PyMuPDF 2.2 `Document.to_json(use_ocr=False)` `boxes[]`
     with native `boxclass`, `header_level`, `max_fontsize`, `table` (including
     cell-level UUIDs, bboxes, text, and table sub-grid tracks), `textlines`.
  2. `dict_blocks`: `page.get_text("dict", sort=False)` blocks/lines/spans
     with native `type` (0=text, 1=image), `number`, `bbox`, `origin`, `font`, `size`.
  3. `blocks_unsorted` / `blocks_sorted`: `page.get_text("blocks", sort=False/True)`.
  4. `image_occurrences`: `page.get_image_info(xrefs=True)`.
  5. `drawing_clusters`: `page.cluster_drawings(drawings=...)` + raw `get_drawings()` count.
  6. `tables_found`: `page.find_tables()` bboxes, cell coords, and cell-level UUIDs.
  7. `text_trace` / `bbox_log`: `page.get_texttrace()` & `page.get_bboxlog(layers=True)` counts.

Example:
  uv run python pymupdf_layout_wrapper.py \\
    tests/unit/fixtures/pdfs/AP_Physics_1_Review2.pdf \\
    --pages 3,6,10,15,16 \\
    --output-dir artifacts/pymupdf-wrapper-out \\
    --emit-html
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import pymupdf


BBox = tuple[float, float, float, float]


@dataclass
class GridPosition:
    grid_column: str
    grid_row: str
    col_start: int
    col_end: int
    row_start: int
    row_end: int


@dataclass
class RawItem:
    uuid: str
    source_identity: str
    pymupdf_api: str
    pymupdf_type: str  # native boxclass or native primitive (text, image, drawing_cluster, table)
    bbox: BBox
    normalized_bbox: tuple[float, float, float, float]
    sequence: int  # native order returned by PyMuPDF
    grid_position: GridPosition | None = None
    text: str = ""
    image_data_uri: str | None = None
    raw_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class PageRawGridMap:
    page_number: int
    width: float
    height: float
    col_tracks_pct: list[float]
    row_tracks_pct: list[float]
    to_json_boxes: list[RawItem]
    dict_blocks: list[RawItem]
    image_occurrences: list[RawItem]
    drawing_clusters: list[RawItem]
    tables_found: list[RawItem]
    counts: dict[str, int] = field(default_factory=dict)


class PyMuPDFRawGridWrapper:
    """Zero-inference wrapper: extracts raw PyMuPDF 2.2 items + exact grid positions."""

    def __init__(
        self,
        *,
        use_layout: bool = True,
        use_ocr: bool = False,
        embed_visual_clips: bool = False,
        grid_snap_tol: float = 6.0,
        table_snap_tol: float = 2.0,
    ) -> None:
        self.use_layout = use_layout
        self.use_ocr = use_ocr
        self.embed_visual_clips = embed_visual_clips
        self.grid_snap_tol = grid_snap_tol
        self.table_snap_tol = table_snap_tol
        if hasattr(pymupdf, "use_layout"):
            pymupdf.use_layout(use_layout)

    def extract_document(
        self,
        pdf_path: Path,
        pages: list[int] | None = None,
    ) -> dict[str, Any]:
        with pymupdf.open(pdf_path) as doc:
            selected = list(range(doc.page_count)) if pages is None else pages
            to_json_by_page = self._get_to_json_by_page(doc, selected)
            page_maps = [
                self.extract_page(doc, p_idx, to_json_by_page.get(p_idx, {}))
                for p_idx in selected
            ]
        return {
            "source_pdf": str(pdf_path),
            "pymupdf_version": str(getattr(pymupdf, "__version__", "unknown")),
            "use_layout": self.use_layout,
            "use_ocr": self.use_ocr,
            "page_count": len(page_maps),
            "pages": [asdict(pm) for pm in page_maps],
        }

    def _get_to_json_by_page(
        self,
        doc: pymupdf.Document,
        selected: list[int],
    ) -> dict[int, dict[str, Any]]:
        if not self.use_layout:
            return {}
        parsed = json.loads(doc.to_json(pages=selected, use_ocr=self.use_ocr))
        return {
            int(p.get("page_number", 1)) - 1: p
            for p in parsed.get("pages", [])
        }

    def extract_page(
        self,
        doc: pymupdf.Document,
        page_index: int,
        to_json_page: dict[str, Any] | None = None,
    ) -> PageRawGridMap:
        page = doc[page_index]
        page_w = round(float(page.rect.width), 2)
        page_h = round(float(page.rect.height), 2)
        to_json_page = to_json_page or {}

        def _norm(b: BBox) -> tuple[float, float, float, float]:
            return (
                round(b[0] / page_w, 4),
                round(b[1] / page_h, 4),
                round(b[2] / page_w, 4),
                round(b[3] / page_h, 4),
            )

        # 1. PyMuPDF 2.2 Document.to_json() boxes
        to_json_items: list[RawItem] = []
        for b_idx, box in enumerate(to_json_page.get("boxes", [])):
            bbox: BBox = (
                round(float(box["x0"]), 2),
                round(float(box["y0"]), 2),
                round(float(box["x1"]), 2),
                round(float(box["y1"]), 2),
            )
            boxclass = str(box.get("boxclass", "unknown"))
            lines_txt = []
            for tl in box.get("textlines") or []:
                txt = "".join(str(s.get("text", "")) for s in (tl.get("spans") or [])).strip()
                if txt:
                    lines_txt.append(txt)

            tbl = box.get("table")
            table_meta: dict[str, Any] = {}
            if isinstance(tbl, dict):
                text_val = str(tbl.get("markdown") or "").strip()
                tbl_bbox_raw = tbl.get("bbox")
                tbl_bbox: BBox = (
                    (
                        round(float(tbl_bbox_raw[0]), 2),
                        round(float(tbl_bbox_raw[1]), 2),
                        round(float(tbl_bbox_raw[2]), 2),
                        round(float(tbl_bbox_raw[3]), 2),
                    )
                    if isinstance(tbl_bbox_raw, (list, tuple)) and len(tbl_bbox_raw) == 4
                    else bbox
                )
                cells_2d = tbl.get("cells") or []
                extract_2d = tbl.get("extract") or []
                t_cols, t_rows, t_cells = self._extract_table_cells(
                    cells_2d=cells_2d,
                    extract_2d=extract_2d,
                    table_bbox=tbl_bbox,
                    source_prefix=f"to_json:p{page_index + 1}:box:{b_idx}",
                    page_w=page_w,
                    page_h=page_h,
                    snap_tol=self.table_snap_tol,
                )
                table_meta = {
                    "table_row_count": tbl.get("row_count"),
                    "table_col_count": tbl.get("col_count"),
                    "table_col_tracks_pct": t_cols,
                    "table_row_tracks_pct": t_rows,
                    "table_cells": t_cells,
                    "table_extract": extract_2d,
                }
            else:
                text_val = " ".join(lines_txt)

            clip_uri = None
            if self.embed_visual_clips and boxclass in {"picture", "formula"}:
                pix = page.get_pixmap(clip=pymupdf.Rect(*bbox), dpi=144, alpha=False)
                clip_uri = "data:image/png;base64," + base64.b64encode(pix.tobytes("png")).decode("ascii")

            to_json_items.append(
                RawItem(
                    uuid=str(uuid.uuid4()),
                    source_identity=f"to_json:p{page_index + 1}:box:{b_idx}",
                    pymupdf_api="Document.to_json",
                    pymupdf_type=boxclass,
                    bbox=bbox,
                    normalized_bbox=_norm(bbox),
                    sequence=b_idx + 1,
                    text=text_val,
                    image_data_uri=clip_uri,
                    raw_metadata={
                        "header_level": box.get("header_level"),
                        "max_fontsize": box.get("max_fontsize"),
                        **table_meta,
                    },
                )
            )

        # 2. page.get_text("dict", sort=False) blocks
        text_dict = page.get_text("dict", sort=False)
        dict_items: list[RawItem] = []
        for b_idx, blk in enumerate(text_dict.get("blocks", [])):
            bbox = tuple(round(float(v), 2) for v in blk["bbox"])
            b_type = int(blk.get("type", 0))
            b_num = int(blk.get("number", b_idx))
            b_type_name = "text" if b_type == 0 else "image"
            txt = ""
            if b_type == 0:
                txt = " ".join(
                    "".join(str(s.get("text", "")) for s in ln.get("spans", [])).strip()
                    for ln in blk.get("lines", [])
                ).strip()
            dict_items.append(
                RawItem(
                    uuid=str(uuid.uuid4()),
                    source_identity=f"dict_block:{b_num}",
                    pymupdf_api='page.get_text("dict", sort=False)',
                    pymupdf_type=b_type_name,
                    bbox=bbox,
                    normalized_bbox=_norm(bbox),
                    sequence=b_idx + 1,
                    text=txt,
                    raw_metadata={
                        "block_number": b_num,
                        "block_type_int": b_type,
                        "line_count": len(blk.get("lines", [])) if b_type == 0 else 0,
                    },
                )
            )

        # 3. page.get_image_info(xrefs=True)
        image_items: list[RawItem] = []
        for i_idx, img in enumerate(page.get_image_info(xrefs=True)):
            bbox = tuple(round(float(v), 2) for v in img["bbox"])
            clip_uri = None
            if self.embed_visual_clips:
                pix = page.get_pixmap(clip=pymupdf.Rect(*bbox), dpi=144, alpha=False)
                clip_uri = "data:image/png;base64," + base64.b64encode(pix.tobytes("png")).decode("ascii")
            image_items.append(
                RawItem(
                    uuid=str(uuid.uuid4()),
                    source_identity=f"image_occ:{i_idx}",
                    pymupdf_api="page.get_image_info(xrefs=True)",
                    pymupdf_type="image",
                    bbox=bbox,
                    normalized_bbox=_norm(bbox),
                    sequence=i_idx + 1,
                    image_data_uri=clip_uri,
                    raw_metadata={
                        "xref": int(img.get("xref", 0)),
                        "width": int(img.get("width", 0)),
                        "height": int(img.get("height", 0)),
                    },
                )
            )

        # 4. page.cluster_drawings()
        drawings = page.get_drawings(extended=True)
        try:
            clustered = page.cluster_drawings(drawings=drawings)
        except TypeError:
            clustered = page.cluster_drawings()
        except Exception:
            clustered = []

        cluster_items: list[RawItem] = []
        for c_idx, rect in enumerate(clustered):
            bbox = tuple(round(float(v), 2) for v in rect)
            cluster_items.append(
                RawItem(
                    uuid=str(uuid.uuid4()),
                    source_identity=f"drawing_cluster:{c_idx}",
                    pymupdf_api="page.cluster_drawings",
                    pymupdf_type="drawing_cluster",
                    bbox=bbox,
                    normalized_bbox=_norm(bbox),
                    sequence=c_idx + 1,
                )
            )

        # 5. page.find_tables()
        table_items: list[RawItem] = []
        try:
            finder = page.find_tables()
            for t_idx, tbl in enumerate(getattr(finder, "tables", []) or []):
                bbox = tuple(round(float(v), 2) for v in tbl.bbox)
                cells_2d = [list(getattr(r, "cells", []) or []) for r in (getattr(tbl, "rows", []) or [])]
                try:
                    extract_2d = tbl.extract() or []
                except Exception:
                    extract_2d = []
                t_cols, t_rows, t_cells = self._extract_table_cells(
                    cells_2d=cells_2d,
                    extract_2d=extract_2d,
                    table_bbox=bbox,
                    source_prefix=f"table_finder:{t_idx}",
                    page_w=page_w,
                    page_h=page_h,
                    snap_tol=self.table_snap_tol,
                )
                table_items.append(
                    RawItem(
                        uuid=str(uuid.uuid4()),
                        source_identity=f"table_finder:{t_idx}",
                        pymupdf_api="page.find_tables",
                        pymupdf_type="table",
                        bbox=bbox,
                        normalized_bbox=_norm(bbox),
                        sequence=t_idx + 1,
                        raw_metadata={
                            "row_count": getattr(tbl, "row_count", None),
                            "col_count": getattr(tbl, "col_count", None),
                            "table_col_tracks_pct": t_cols,
                            "table_row_tracks_pct": t_rows,
                            "table_cells": t_cells,
                            "table_extract": extract_2d,
                        },
                    )
                )
        except Exception:
            pass

        # Compute exact CSS-Grid tracks & positions from the active layout items
        primary_items = to_json_items if to_json_items else (dict_items + image_items)
        all_grid_targets = to_json_items + dict_items + image_items + cluster_items + table_items
        col_tracks, row_tracks = self._assign_grid_positions(
            primary_items, all_grid_targets, page_w, page_h, self.grid_snap_tol
        )

        counts = {
            "to_json_boxes": len(to_json_items),
            "dict_blocks": len(dict_items),
            "blocks_unsorted": len(page.get_text("blocks", sort=False)),
            "blocks_sorted": len(page.get_text("blocks", sort=True)),
            "image_occurrences": len(image_items),
            "drawings_raw": len(drawings),
            "drawing_clusters": len(cluster_items),
            "find_tables": len(table_items),
            "text_trace": len(page.get_texttrace()),
            "bbox_log": len(page.get_bboxlog(layers=True)),
        }

        return PageRawGridMap(
            page_number=page_index + 1,
            width=page_w,
            height=page_h,
            col_tracks_pct=col_tracks,
            row_tracks_pct=row_tracks,
            to_json_boxes=to_json_items,
            dict_blocks=dict_items,
            image_occurrences=image_items,
            drawing_clusters=cluster_items,
            tables_found=table_items,
            counts=counts,
        )

    @staticmethod
    def _quantize_edges(vals: list[float], lower: float, upper: float, snap_tol: float) -> list[float]:
        if upper <= lower:
            return [lower, lower + 1.0]
        pts = sorted(set([lower, upper] + [max(lower, min(upper, v)) for v in vals]))
        merged: list[float] = [pts[0]]
        for p in pts[1:]:
            if p - merged[-1] < snap_tol and p < upper:
                continue
            if upper - p < snap_tol and p < upper:
                continue
            merged.append(p)
        if merged[-1] != upper:
            merged.append(upper)
        return merged

    @staticmethod
    def _compute_span(edges: list[float], v0: float, v1: float) -> tuple[int, int]:
        s = min(range(len(edges) - 1), key=lambda i: abs(edges[i] - v0)) + 1
        e = min(range(1, len(edges)), key=lambda i: abs(edges[i] - v1)) + 1
        if e <= s:
            e = min(len(edges), s + 1)
        return s, e

    @classmethod
    def _extract_table_cells(
        cls,
        *,
        cells_2d: list[list[Any]],
        extract_2d: list[list[Any]],
        table_bbox: BBox,
        source_prefix: str,
        page_w: float,
        page_h: float,
        snap_tol: float,
    ) -> tuple[list[float], list[float], list[dict[str, Any]]]:
        raw_cells: list[tuple[int, int, BBox, str]] = []
        for r_idx, row in enumerate(cells_2d):
            if not isinstance(row, (list, tuple)):
                continue
            ext_row = extract_2d[r_idx] if r_idx < len(extract_2d) and isinstance(extract_2d[r_idx], (list, tuple)) else []
            for c_idx, rect in enumerate(row):
                if rect is None or not isinstance(rect, (list, tuple)) or len(rect) != 4:
                    continue
                cb: BBox = (
                    round(float(rect[0]), 2),
                    round(float(rect[1]), 2),
                    round(float(rect[2]), 2),
                    round(float(rect[3]), 2),
                )
                txt_raw = ext_row[c_idx] if c_idx < len(ext_row) else None
                txt = str(txt_raw).strip() if txt_raw is not None else ""
                raw_cells.append((r_idx, c_idx, cb, txt))

        if not raw_cells:
            return [100.0], [100.0], []

        tx0, ty0, tx1, ty1 = table_bbox
        tw = max(tx1 - tx0, 1.0)
        th = max(ty1 - ty0, 1.0)
        x_edges = cls._quantize_edges([cb[0] for _, _, cb, _ in raw_cells] + [cb[2] for _, _, cb, _ in raw_cells], tx0, tx1, snap_tol)
        y_edges = cls._quantize_edges([cb[1] for _, _, cb, _ in raw_cells] + [cb[3] for _, _, cb, _ in raw_cells], ty0, ty1, snap_tol)

        col_tracks = [round((x_edges[i + 1] - x_edges[i]) / tw * 100.0, 2) for i in range(len(x_edges) - 1)]
        row_tracks = [round((y_edges[i + 1] - y_edges[i]) / th * 100.0, 2) for i in range(len(y_edges) - 1)]

        cell_items: list[dict[str, Any]] = []
        for r_idx, c_idx, cb, txt in raw_cells:
            cs, ce = cls._compute_span(x_edges, cb[0], cb[2])
            rs, re_ = cls._compute_span(y_edges, cb[1], cb[3])
            gp = GridPosition(
                grid_column=f"{cs} / {ce}",
                grid_row=f"{rs} / {re_}",
                col_start=cs,
                col_end=ce,
                row_start=rs,
                row_end=re_,
            )
            cell_items.append(
                {
                    "uuid": str(uuid.uuid4()),
                    "source_identity": f"{source_prefix}:cell:{r_idx}:{c_idx}",
                    "row_index": r_idx,
                    "col_index": c_idx,
                    "bbox": cb,
                    "normalized_bbox": (
                        round(cb[0] / page_w, 4),
                        round(cb[1] / page_h, 4),
                        round(cb[2] / page_w, 4),
                        round(cb[3] / page_h, 4),
                    ),
                    "text": txt,
                    "grid_position": asdict(gp),
                }
            )
        return col_tracks, row_tracks, cell_items

    @classmethod
    def _assign_grid_positions(
        cls,
        track_source_items: list[RawItem],
        all_items: list[RawItem],
        page_w: float,
        page_h: float,
        snap_tol: float,
    ) -> tuple[list[float], list[float]]:
        if not track_source_items:
            return [100.0], [100.0]

        x_edges = cls._quantize_edges(
            [it.bbox[0] for it in track_source_items] + [it.bbox[2] for it in track_source_items],
            0.0,
            page_w,
            snap_tol,
        )
        y_edges = cls._quantize_edges(
            [it.bbox[1] for it in track_source_items] + [it.bbox[3] for it in track_source_items],
            0.0,
            page_h,
            snap_tol,
        )

        for it in all_items:
            cs, ce = cls._compute_span(x_edges, it.bbox[0], it.bbox[2])
            rs, re_ = cls._compute_span(y_edges, it.bbox[1], it.bbox[3])
            it.grid_position = GridPosition(
                grid_column=f"{cs} / {ce}",
                grid_row=f"{rs} / {re_}",
                col_start=cs,
                col_end=ce,
                row_start=rs,
                row_end=re_,
            )

        col_tracks = [round((x_edges[i + 1] - x_edges[i]) / page_w * 100.0, 2) for i in range(len(x_edges) - 1)]
        row_tracks = [round((y_edges[i + 1] - y_edges[i]) / page_h * 100.0, 2) for i in range(len(y_edges) - 1)]
        return col_tracks, row_tracks


# ---------------------------------------------------------------------------
# CSS-Grid HTML Reconstructor (from raw PyMuPDF items + grid positions)
# ---------------------------------------------------------------------------


def render_reconstructed_html(manifest: dict[str, Any], out_html: Path) -> None:
    import html

    sections: list[str] = []
    for page in manifest["pages"]:
        cols_css = " ".join(f"{w}fr" for w in page["col_tracks_pct"])
        rows_css = " ".join(f"minmax({round(h * 7.5, 1)}px, auto)" for h in page["row_tracks_pct"])
        items = page["to_json_boxes"] or (page["dict_blocks"] + page["image_occurrences"])
        cards: list[str] = []
        for it in items:
            gp = it["grid_position"]
            ptype = it["pymupdf_type"]
            meta = it.get("raw_metadata") or {}
            table_cells = meta.get("table_cells") or []

            if it.get("image_data_uri"):
                body = f'<img class="visual-clip" src="{it["image_data_uri"]}" alt="{html.escape(ptype)}" />'
            elif ptype == "table" and table_cells:
                t_cols_css = " ".join(f"{w}fr" for w in (meta.get("table_col_tracks_pct") or [100.0]))
                t_rows_css = " ".join("auto" for _ in (meta.get("table_row_tracks_pct") or [100.0]))
                seen_bboxes: set[tuple[float, ...]] = set()
                cell_divs: list[str] = []
                for cell in table_cells:
                    cb_key = tuple(cell["bbox"])
                    if cb_key in seen_bboxes:
                        continue
                    seen_bboxes.add(cb_key)
                    cgp = cell["grid_position"]
                    cell_text = html.escape(cell.get("text") or "")
                    cell_divs.append(
                        f'<div class="table-cell" '
                        f'data-uuid="{cell["uuid"]}" '
                        f'data-row="{cell["row_index"]}" '
                        f'data-col="{cell["col_index"]}" '
                        f'data-source="{html.escape(cell["source_identity"])}" '
                        f'style="grid-column: {cgp["grid_column"]}; grid-row: {cgp["grid_row"]};">'
                        f'{cell_text}</div>'
                    )
                body = (
                    f'<div class="table-grid" '
                    f'style="grid-template-columns: {t_cols_css}; grid-template-rows: {t_rows_css};">'
                    + "".join(cell_divs)
                    + "</div>"
                )
            else:
                body = f'<div class="content">{html.escape(it["text"] or f"[{ptype}]")}</div>'

            cards.append(
                f'<div class="node type-{html.escape(ptype)}" '
                f'data-uuid="{it["uuid"]}" '
                f'data-seq="{it["sequence"]}" '
                f'data-pymupdf-type="{html.escape(ptype)}" '
                f'data-source="{html.escape(it["source_identity"])}" '
                f'style="grid-column: {gp["grid_column"]}; grid-row: {gp["grid_row"]};">'
                f'<span class="badge">#{it["sequence"]} · {html.escape(ptype)} · {html.escape(it["source_identity"])}</span>'
                f'{body}'
                f'</div>'
            )
        sections.append(
            f'<section class="pdf-page" data-page="{page["page_number"]}">'
            f'<h2>Page {page["page_number"]} ({len(items)} PyMuPDF items)</h2>'
            f'<div class="page-grid" style="grid-template-columns: {cols_css}; grid-template-rows: {rows_css};">'
            + "\n".join(cards)
            + "</div></section>"
        )

    doc_html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Raw PyMuPDF Grid — {html.escape(Path(manifest["source_pdf"]).name)}</title>
<style>
  body {{ font-family: system-ui, -apple-system, sans-serif; background: #f1f5f9; margin: 24px; color: #0f172a; }}
  .pdf-page {{ background: #fff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 16px; margin-bottom: 28px; max-width: 960px; margin-inline: auto; }}
  .pdf-page h2 {{ margin: 0 0 12px; font-size: 14px; color: #334155; }}
  .page-grid {{ display: grid; gap: 3px; border: 1px dashed #e2e8f0; padding: 6px; }}
  .node {{ border: 1px solid #cbd5e1; border-radius: 4px; padding: 5px 7px; font-size: 12px; background: #f8fafc; overflow-wrap: anywhere; }}
  .type-title, .type-section-header {{ background: #eff6ff; border-color: #93c5fd; font-weight: 600; }}
  .type-formula {{ background: #f5f3ff; border-color: #c4b5fd; font-family: ui-monospace, monospace; }}
  .type-table {{ background: #f0fdfa; border-color: #5eead4; }}
  .table-grid {{ display: grid; gap: 1px; background: #99f6e4; border: 1px solid #5eead4; margin-top: 4px; }}
  .table-cell {{ background: #ffffff; padding: 3px 5px; font-size: 11px; white-space: pre-wrap; overflow-wrap: anywhere; min-height: 1.2em; }}
  .type-picture, .type-image {{ background: #fffbeb; border-color: #fcd34d; padding: 3px; }}
  .visual-clip {{ display: block; width: 100%; height: auto; }}
  .badge {{ display: block; font-size: 10px; color: #64748b; margin-bottom: 2px; }}
</style>
</head>
<body>
{"".join(sections)}
</body>
</html>
"""
    out_html.write_text(doc_html, encoding="utf-8")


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
    parser = argparse.ArgumentParser(description="Raw PyMuPDF 2.2 UUID & CSS-Grid mapper (zero inference).")
    parser.add_argument("pdf", type=Path, help="Input PDF path")
    parser.add_argument("--pages", type=str, default="", help="1-based page list, e.g. 3,6,10,15,16")
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts/pymupdf-wrapper-out"))
    parser.add_argument("--no-layout", action="store_true", help="Disable PyMuPDF 2.2 ML layout")
    parser.add_argument("--use-ocr", action="store_true", help="Enable OCR in Document.to_json()")
    parser.add_argument("--emit-html", action="store_true", help="Write reconstructed CSS-Grid HTML")
    args = parser.parse_args()

    if not args.pdf.is_file():
        print(f"File not found: {args.pdf}", file=sys.stderr)
        return 2

    with pymupdf.open(args.pdf) as doc:
        selected = parse_pages(args.pages, doc.page_count) if args.pages.strip() else None

    wrapper = PyMuPDFRawGridWrapper(
        use_layout=not args.no_layout,
        use_ocr=args.use_ocr,
        embed_visual_clips=args.emit_html,
    )
    manifest = wrapper.extract_document(args.pdf, pages=selected)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = args.output_dir / f"{args.pdf.stem}.layout-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Saved manifest: {manifest_path}")

    if args.emit_html:
        html_path = args.output_dir / f"{args.pdf.stem}.reconstructed.html"
        render_reconstructed_html(manifest, html_path)
        print(f"Saved HTML: {html_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())