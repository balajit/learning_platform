#!/usr/bin/env python3
"""Raw PyMuPDF 2.2 extraction adapter, spatial grid mapper & HTML reconstructor.

Separates three responsibilities (zero semantic inference):
  1. Extraction Manifest (`*.layout-manifest.json`):
     - Immutable raw PyMuPDF 2.2 observations (`RawItem`) with unrounded
       `observed_bbox` and `normalized_bbox`, deterministic `observation_id` +
       `uuid` (UUID5), execution `run_id` (UUID4), `extraction_mode`,
       `ocr_applied`, and `api_sequence`.
     - Explicit `ExtractionDiagnostic` records for every PyMuPDF API call
       (failures and fallbacks are never silently swallowed).
  2. Spatial Representation (`*.spatial-grid.json`):
     - Derived CSS-Grid tracks (`col_tracks_pct`, `row_tracks_pct`) and per-item
       `GridPosition` (keyed by `observation_id`), including `quantized_bbox`,
       `containment_valid`, and `max_edge_delta_pt` geometry validation.
     - Cross-source `ObservationGroup` associations (geometric IoU / containment
       across distinct PyMuPDF APIs; non-destructive, retains all observations).
  3. Visual Artifacts (`*.reconstructed.html` + optional `*_clips/*.png`):
     - Rendered on demand from the extraction manifest + spatial grid without
       bloating the JSON manifest with base64 image payloads.

Example:
  uv run python pymupdf_layout_wrapper.py \\
    tests/unit/fixtures/pdfs/AP_Physics_1_Review2.pdf \\
    --pages 3,6,10,15,16 \\
    --output-dir artifacts/pymupdf-wrapper-out \\
    --emit-html
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import sys
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import pymupdf


BBox = tuple[float, float, float, float]


@dataclass
class ExtractionDiagnostic:
    operation: str
    status: str  # "success" | "fallback" | "failed" | "skipped"
    items_detected: int
    error: str | None = None


@dataclass
class GridPosition:
    grid_column: str
    grid_row: str
    col_start: int
    col_end: int
    row_start: int
    row_end: int
    quantized_bbox: BBox
    containment_valid: bool
    max_edge_delta_pt: float


@dataclass
class ObservationGroup:
    group_id: str
    association_rule: str
    observations: list[dict[str, Any]]


@dataclass
class RawItem:
    observation_id: str
    uuid: str
    source_identity: str
    pymupdf_api: str
    pymupdf_type: str  # native boxclass or native primitive (text, image, drawing_cluster, table)
    extraction_mode: str  # native_layout | ocr_or_native_layout | native_pdf_text | native_image | native_vector_drawing | native_table_finder
    ocr_applied: bool
    observed_bbox: BBox
    normalized_bbox: BBox
    api_sequence: int  # 1-based order local to this PyMuPDF API
    text: str = ""
    raw_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class PageExtractionResult:
    page_number: int
    width: float
    height: float
    to_json_boxes: list[RawItem]
    dict_blocks: list[RawItem]
    image_occurrences: list[RawItem]
    drawing_clusters: list[RawItem]
    tables_found: list[RawItem]
    diagnostics: list[ExtractionDiagnostic] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)


@dataclass
class PageSpatialMap:
    page_number: int
    width: float
    height: float
    grid_snap_tol: float
    table_snap_tol: float
    col_tracks_pct: list[float]
    row_tracks_pct: list[float]
    item_grid_positions: dict[str, GridPosition]
    table_grids: dict[str, dict[str, Any]]
    observation_groups: list[ObservationGroup]
    geometry_validation: dict[str, Any]


def compute_file_sha256_prefix(path: Path, length: int = 16) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()[:length]


def make_deterministic_ids(
    document_version: str,
    page_number: int,
    source_identity: str,
) -> tuple[str, str]:
    obs_id = f"{document_version}:p{page_number}:{source_identity}"
    det_uuid = str(uuid.uuid5(uuid.NAMESPACE_URL, obs_id))
    return obs_id, det_uuid


def configure_pymupdf_layout_at_worker_boundary(use_layout: bool) -> dict[str, Any]:
    """Centralize process-wide PyMuPDF layout configuration at the worker boundary."""
    available = hasattr(pymupdf, "use_layout")
    applied = False
    error: str | None = None
    if available:
        try:
            pymupdf.use_layout(use_layout)
            applied = True
        except Exception as exc:
            error = repr(exc)
    return {
        "requested_use_layout": use_layout,
        "use_layout_api_available": available,
        "applied_at_worker_boundary": applied,
        "error": error,
        "process_isolation_note": "pymupdf.use_layout() is module-global; use separate processes for concurrent mixed configs.",
    }


def _bbox_iou_and_containment(a: BBox, b: BBox) -> tuple[float, float]:
    ix0 = max(a[0], b[0])
    iy0 = max(a[1], b[1])
    ix1 = min(a[2], b[2])
    iy1 = min(a[3], b[3])
    iw = max(0.0, ix1 - ix0)
    ih = max(0.0, iy1 - iy0)
    inter = iw * ih
    if inter <= 0.0:
        return 0.0, 0.0
    area_a = max(0.0, (a[2] - a[0]) * (a[3] - a[1]))
    area_b = max(0.0, (b[2] - b[0]) * (b[3] - b[1]))
    union = area_a + area_b - inter
    iou = inter / union if union > 0.0 else 0.0
    min_area = min(area_a, area_b)
    containment = inter / min_area if min_area > 0.0 else 0.0
    return iou, containment


class PyMuPDFRawGridWrapper:
    """Zero-inference PyMuPDF 2.2 extraction adapter + derived spatial mapper."""

    def __init__(
        self,
        *,
        use_layout: bool = True,
        use_ocr: bool = False,
        grid_snap_tol: float = 6.0,
        table_snap_tol: float = 2.0,
        containment_eps: float = 1e-4,
    ) -> None:
        self.use_layout = use_layout
        self.use_ocr = use_ocr
        self.grid_snap_tol = grid_snap_tol
        self.table_snap_tol = table_snap_tol
        self.containment_eps = containment_eps

    @staticmethod
    def validate_selected_pages(pages: list[int] | None, total_pages: int) -> list[int]:
        if pages is None:
            return list(range(total_pages))
        deduped = list(dict.fromkeys(pages))
        invalid = [p for p in deduped if p < 0 or p >= total_pages]
        if invalid:
            raise ValueError(
                f"Invalid 0-based page indices {invalid} for PDF with {total_pages} pages."
            )
        if not deduped:
            raise ValueError("Selected page list cannot be empty.")
        return deduped

    def extract_document(
        self,
        pdf_path: Path,
        pages: list[int] | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        run_id = str(uuid.uuid4())
        document_version = compute_file_sha256_prefix(pdf_path)
        layout_capability = configure_pymupdf_layout_at_worker_boundary(self.use_layout)
        doc_diagnostics: list[ExtractionDiagnostic] = []

        with pymupdf.open(pdf_path) as doc:
            source_page_count = doc.page_count
            selected = self.validate_selected_pages(pages, source_page_count)
            to_json_by_page, to_json_diag = self._get_to_json_by_page(
                doc, selected, layout_capability
            )
            doc_diagnostics.append(to_json_diag)

            page_extractions: list[PageExtractionResult] = []
            page_spatials: list[PageSpatialMap] = []
            for p_idx in selected:
                ext, sp = self.extract_page(
                    doc=doc,
                    page_index=p_idx,
                    document_version=document_version,
                    to_json_page=to_json_by_page.get(p_idx, {}),
                )
                page_extractions.append(ext)
                page_spatials.append(sp)

        manifest = {
            "schema_layer": "extraction_manifest",
            "run_id": run_id,
            "document_version": document_version,
            "source_pdf": str(pdf_path),
            "pymupdf_version": str(getattr(pymupdf, "__version__", "unknown")),
            "layout_capability": layout_capability,
            "use_ocr": self.use_ocr,
            "source_page_count": source_page_count,
            "selected_page_count": len(selected),
            "selected_pages": [p + 1 for p in selected],
            "diagnostics": [asdict(d) for d in doc_diagnostics],
            "pages": [asdict(pe) for pe in page_extractions],
        }

        spatial_map = {
            "schema_layer": "spatial_representation",
            "run_id": run_id,
            "document_version": document_version,
            "source_pdf": str(pdf_path),
            "grid_snap_tol": self.grid_snap_tol,
            "table_snap_tol": self.table_snap_tol,
            "containment_eps": self.containment_eps,
            "pages": [asdict(ps) for ps in page_spatials],
        }
        return manifest, spatial_map

    def _get_to_json_by_page(
        self,
        doc: pymupdf.Document,
        selected: list[int],
        layout_capability: dict[str, Any],
    ) -> tuple[dict[int, dict[str, Any]], ExtractionDiagnostic]:
        if not self.use_layout:
            return {}, ExtractionDiagnostic(
                operation="Document.to_json",
                status="skipped",
                items_detected=0,
                error="use_layout=False",
            )
        if not layout_capability.get("applied_at_worker_boundary"):
            return {}, ExtractionDiagnostic(
                operation="Document.to_json",
                status="failed",
                items_detected=0,
                error=layout_capability.get("error") or "pymupdf.use_layout() unavailable",
            )
        try:
            parsed = json.loads(doc.to_json(pages=selected, use_ocr=self.use_ocr))
            pages_list = parsed.get("pages", [])
            by_page = {int(p.get("page_number", 1)) - 1: p for p in pages_list}
            total_boxes = sum(len(p.get("boxes", [])) for p in pages_list)
            return by_page, ExtractionDiagnostic(
                operation="Document.to_json",
                status="success",
                items_detected=total_boxes,
            )
        except Exception as exc:
            return {}, ExtractionDiagnostic(
                operation="Document.to_json",
                status="failed",
                items_detected=0,
                error=repr(exc),
            )

    def extract_page(
        self,
        doc: pymupdf.Document,
        page_index: int,
        document_version: str,
        to_json_page: dict[str, Any] | None = None,
    ) -> tuple[PageExtractionResult, PageSpatialMap]:
        page = doc[page_index]
        page_num = page_index + 1
        page_w = float(page.rect.width)
        page_h = float(page.rect.height)
        to_json_page = to_json_page or {}
        diagnostics: list[ExtractionDiagnostic] = []

        def _norm(b: BBox) -> BBox:
            return (
                b[0] / page_w if page_w else 0.0,
                b[1] / page_h if page_h else 0.0,
                b[2] / page_w if page_w else 0.0,
                b[3] / page_h if page_h else 0.0,
            )

        # 1. PyMuPDF 2.2 Document.to_json() boxes
        to_json_items: list[RawItem] = []
        table_grids: dict[str, dict[str, Any]] = {}
        to_json_mode = "ocr_or_native_layout" if self.use_ocr else "native_layout"

        for b_idx, box in enumerate(to_json_page.get("boxes", [])):
            bbox: BBox = (
                float(box["x0"]),
                float(box["y0"]),
                float(box["x1"]),
                float(box["y1"]),
            )
            boxclass = str(box.get("boxclass", "unknown"))
            src_id = f"to_json:p{page_num}:box:{b_idx}"
            obs_id, det_uuid = make_deterministic_ids(document_version, page_num, src_id)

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
                        float(tbl_bbox_raw[0]),
                        float(tbl_bbox_raw[1]),
                        float(tbl_bbox_raw[2]),
                        float(tbl_bbox_raw[3]),
                    )
                    if isinstance(tbl_bbox_raw, (list, tuple)) and len(tbl_bbox_raw) == 4
                    else bbox
                )
                cells_2d = tbl.get("cells") or []
                extract_2d = tbl.get("extract") or []
                raw_cells, tbl_spatial, align_warn = self._extract_table_cells(
                    cells_2d=cells_2d,
                    extract_2d=extract_2d,
                    table_bbox=tbl_bbox,
                    document_version=document_version,
                    page_num=page_num,
                    source_prefix=src_id,
                    page_w=page_w,
                    page_h=page_h,
                    snap_tol=self.table_snap_tol,
                    containment_eps=self.containment_eps,
                )
                if align_warn:
                    diagnostics.append(
                        ExtractionDiagnostic(
                            operation=f"Document.to_json.table:{src_id}",
                            status="fallback",
                            items_detected=len(raw_cells),
                            error=align_warn,
                        )
                    )
                table_meta = {
                    "table_row_count": tbl.get("row_count"),
                    "table_col_count": tbl.get("col_count"),
                    "table_cells": raw_cells,
                    "table_extract": extract_2d,
                }
                table_grids[obs_id] = tbl_spatial
            else:
                text_val = " ".join(lines_txt)

            to_json_items.append(
                RawItem(
                    observation_id=obs_id,
                    uuid=det_uuid,
                    source_identity=src_id,
                    pymupdf_api="Document.to_json",
                    pymupdf_type=boxclass,
                    extraction_mode=to_json_mode,
                    ocr_applied=self.use_ocr,
                    observed_bbox=bbox,
                    normalized_bbox=_norm(bbox),
                    api_sequence=b_idx + 1,
                    text=text_val,
                    raw_metadata={
                        "header_level": box.get("header_level"),
                        "max_fontsize": box.get("max_fontsize"),
                        **table_meta,
                    },
                )
            )

        # 2. page.get_text("dict", sort=False) blocks
        dict_items: list[RawItem] = []
        try:
            text_dict = page.get_text("dict", sort=False)
            for b_idx, blk in enumerate(text_dict.get("blocks", [])):
                bbox = tuple(float(v) for v in blk["bbox"])
                b_type = int(blk.get("type", 0))
                b_num = int(blk.get("number", b_idx))
                b_type_name = "text" if b_type == 0 else "image"
                ext_mode = "native_pdf_text" if b_type == 0 else "native_image"
                src_id = f"dict_block:{b_num}"
                obs_id, det_uuid = make_deterministic_ids(document_version, page_num, src_id)
                txt = ""
                if b_type == 0:
                    txt = " ".join(
                        "".join(str(s.get("text", "")) for s in ln.get("spans", [])).strip()
                        for ln in blk.get("lines", [])
                    ).strip()
                dict_items.append(
                    RawItem(
                        observation_id=obs_id,
                        uuid=det_uuid,
                        source_identity=src_id,
                        pymupdf_api='page.get_text("dict", sort=False)',
                        pymupdf_type=b_type_name,
                        extraction_mode=ext_mode,
                        ocr_applied=False,
                        observed_bbox=bbox,
                        normalized_bbox=_norm(bbox),
                        api_sequence=b_idx + 1,
                        text=txt,
                        raw_metadata={
                            "block_number": b_num,
                            "block_type_int": b_type,
                            "line_count": len(blk.get("lines", [])) if b_type == 0 else 0,
                        },
                    )
                )
            diagnostics.append(
                ExtractionDiagnostic(
                    operation='page.get_text("dict", sort=False)',
                    status="success",
                    items_detected=len(dict_items),
                )
            )
        except Exception as exc:
            diagnostics.append(
                ExtractionDiagnostic(
                    operation='page.get_text("dict", sort=False)',
                    status="failed",
                    items_detected=0,
                    error=repr(exc),
                )
            )

        # 3. page.get_image_info(xrefs=True)
        image_items: list[RawItem] = []
        try:
            for i_idx, img in enumerate(page.get_image_info(xrefs=True)):
                bbox = tuple(float(v) for v in img["bbox"])
                src_id = f"image_occ:{i_idx}"
                obs_id, det_uuid = make_deterministic_ids(document_version, page_num, src_id)
                image_items.append(
                    RawItem(
                        observation_id=obs_id,
                        uuid=det_uuid,
                        source_identity=src_id,
                        pymupdf_api="page.get_image_info(xrefs=True)",
                        pymupdf_type="image",
                        extraction_mode="native_image",
                        ocr_applied=False,
                        observed_bbox=bbox,
                        normalized_bbox=_norm(bbox),
                        api_sequence=i_idx + 1,
                        raw_metadata={
                            "xref": int(img.get("xref", 0)),
                            "width": int(img.get("width", 0)),
                            "height": int(img.get("height", 0)),
                        },
                    )
                )
            diagnostics.append(
                ExtractionDiagnostic(
                    operation="page.get_image_info(xrefs=True)",
                    status="success",
                    items_detected=len(image_items),
                )
            )
        except Exception as exc:
            diagnostics.append(
                ExtractionDiagnostic(
                    operation="page.get_image_info(xrefs=True)",
                    status="failed",
                    items_detected=0,
                    error=repr(exc),
                )
            )

        # 4. page.cluster_drawings()
        drawings: list[Any] = []
        cluster_items: list[RawItem] = []
        try:
            drawings = page.get_drawings(extended=True)
            try:
                clustered = page.cluster_drawings(drawings=drawings)
                cluster_status = "success"
                cluster_err = None
            except TypeError as exc:
                clustered = page.cluster_drawings()
                cluster_status = "fallback"
                cluster_err = f"cluster_drawings(drawings=...) unsupported, fell back to no-arg: {exc!r}"

            for c_idx, rect in enumerate(clustered):
                bbox = tuple(float(v) for v in rect)
                src_id = f"drawing_cluster:{c_idx}"
                obs_id, det_uuid = make_deterministic_ids(document_version, page_num, src_id)
                cluster_items.append(
                    RawItem(
                        observation_id=obs_id,
                        uuid=det_uuid,
                        source_identity=src_id,
                        pymupdf_api="page.cluster_drawings",
                        pymupdf_type="drawing_cluster",
                        extraction_mode="native_vector_drawing",
                        ocr_applied=False,
                        observed_bbox=bbox,
                        normalized_bbox=_norm(bbox),
                        api_sequence=c_idx + 1,
                    )
                )
            diagnostics.append(
                ExtractionDiagnostic(
                    operation="page.cluster_drawings",
                    status=cluster_status,
                    items_detected=len(cluster_items),
                    error=cluster_err,
                )
            )
        except Exception as exc:
            diagnostics.append(
                ExtractionDiagnostic(
                    operation="page.cluster_drawings",
                    status="failed",
                    items_detected=0,
                    error=repr(exc),
                )
            )

        # 5. page.find_tables()
        table_items: list[RawItem] = []
        try:
            finder = page.find_tables()
            for t_idx, tbl in enumerate(getattr(finder, "tables", []) or []):
                bbox = tuple(float(v) for v in tbl.bbox)
                src_id = f"table_finder:{t_idx}"
                obs_id, det_uuid = make_deterministic_ids(document_version, page_num, src_id)
                cells_2d = [list(getattr(r, "cells", []) or []) for r in (getattr(tbl, "rows", []) or [])]
                try:
                    extract_2d = tbl.extract() or []
                except Exception as exc:
                    extract_2d = []
                    diagnostics.append(
                        ExtractionDiagnostic(
                            operation=f"page.find_tables.extract:{src_id}",
                            status="failed",
                            items_detected=0,
                            error=repr(exc),
                        )
                    )
                raw_cells, tbl_spatial, align_warn = self._extract_table_cells(
                    cells_2d=cells_2d,
                    extract_2d=extract_2d,
                    table_bbox=bbox,
                    document_version=document_version,
                    page_num=page_num,
                    source_prefix=src_id,
                    page_w=page_w,
                    page_h=page_h,
                    snap_tol=self.table_snap_tol,
                    containment_eps=self.containment_eps,
                )
                if align_warn:
                    diagnostics.append(
                        ExtractionDiagnostic(
                            operation=f"page.find_tables.align:{src_id}",
                            status="fallback",
                            items_detected=len(raw_cells),
                            error=align_warn,
                        )
                    )
                table_items.append(
                    RawItem(
                        observation_id=obs_id,
                        uuid=det_uuid,
                        source_identity=src_id,
                        pymupdf_api="page.find_tables",
                        pymupdf_type="table",
                        extraction_mode="native_table_finder",
                        ocr_applied=False,
                        observed_bbox=bbox,
                        normalized_bbox=_norm(bbox),
                        api_sequence=t_idx + 1,
                        raw_metadata={
                            "row_count": getattr(tbl, "row_count", None),
                            "col_count": getattr(tbl, "col_count", None),
                            "table_cells": raw_cells,
                            "table_extract": extract_2d,
                        },
                    )
                )
                table_grids[obs_id] = tbl_spatial
            diagnostics.append(
                ExtractionDiagnostic(
                    operation="page.find_tables",
                    status="success",
                    items_detected=len(table_items),
                )
            )
        except Exception as exc:
            diagnostics.append(
                ExtractionDiagnostic(
                    operation="page.find_tables",
                    status="failed",
                    items_detected=0,
                    error=repr(exc),
                )
            )

        # Auxiliary counts with diagnostics
        text_trace_count = self._safe_count("page.get_texttrace", lambda: len(page.get_texttrace()), diagnostics)
        bbox_log_count = self._safe_count("page.get_bboxlog", lambda: len(page.get_bboxlog(layers=True)), diagnostics)

        # Derived Spatial Layer
        primary_items = to_json_items if to_json_items else (dict_items + image_items + cluster_items + table_items)
        all_items = to_json_items + dict_items + image_items + cluster_items + table_items
        col_tracks, row_tracks, item_grid_positions, geom_validation = self._assign_grid_positions(
            primary_items,
            all_items,
            page_w,
            page_h,
            self.grid_snap_tol,
            self.containment_eps,
        )
        obs_groups = self._build_observation_groups(
            all_items=all_items,
            document_version=document_version,
            page_num=page_num,
        )

        failed_ops = sum(1 for d in diagnostics if d.status == "failed")
        fallback_ops = sum(1 for d in diagnostics if d.status == "fallback")
        counts = {
            "to_json_boxes": len(to_json_items),
            "dict_blocks": len(dict_items),
            "image_occurrences": len(image_items),
            "drawings_raw": len(drawings),
            "drawing_clusters": len(cluster_items),
            "find_tables": len(table_items),
            "text_trace": text_trace_count,
            "bbox_log": bbox_log_count,
            "observation_groups": len(obs_groups),
            "diagnostics_failed": failed_ops,
            "diagnostics_fallback": fallback_ops,
            "geometry_validation_failures": geom_validation["failed_count"],
        }

        extraction_result = PageExtractionResult(
            page_number=page_num,
            width=page_w,
            height=page_h,
            to_json_boxes=to_json_items,
            dict_blocks=dict_items,
            image_occurrences=image_items,
            drawing_clusters=cluster_items,
            tables_found=table_items,
            diagnostics=diagnostics,
            counts=counts,
        )
        spatial_map = PageSpatialMap(
            page_number=page_num,
            width=page_w,
            height=page_h,
            grid_snap_tol=self.grid_snap_tol,
            table_snap_tol=self.table_snap_tol,
            col_tracks_pct=col_tracks,
            row_tracks_pct=row_tracks,
            item_grid_positions=item_grid_positions,
            table_grids=table_grids,
            observation_groups=obs_groups,
            geometry_validation=geom_validation,
        )
        return extraction_result, spatial_map

    @staticmethod
    def _safe_count(
        op_name: str,
        fn: Any,
        diagnostics: list[ExtractionDiagnostic],
    ) -> int:
        try:
            count = int(fn())
            diagnostics.append(ExtractionDiagnostic(operation=op_name, status="success", items_detected=count))
            return count
        except Exception as exc:
            diagnostics.append(ExtractionDiagnostic(operation=op_name, status="failed", items_detected=0, error=repr(exc)))
            return 0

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
    def _compute_containing_span(
        edges: list[float],
        v0: float,
        v1: float,
        snap_tol: float,
    ) -> tuple[int, int]:
        """Map [v0, v1] onto grid tracks while preferring containment over blind nearest-edge shrink."""
        # Start line: largest edge index <= v0 + snap_tol (or nearest if none)
        candidates_s = [i for i in range(len(edges) - 1) if edges[i] <= v0 + snap_tol]
        s_idx = candidates_s[-1] if candidates_s else min(range(len(edges) - 1), key=lambda i: abs(edges[i] - v0))
        # End line: smallest edge index > s_idx and >= v1 - snap_tol (or nearest)
        candidates_e = [i for i in range(s_idx + 1, len(edges)) if edges[i] >= v1 - snap_tol]
        e_idx = candidates_e[0] if candidates_e else min(range(s_idx + 1, len(edges)), key=lambda i: abs(edges[i] - v1))
        return s_idx + 1, e_idx + 1

    @classmethod
    def _make_grid_position(
        cls,
        x_edges: list[float],
        y_edges: list[float],
        bbox: BBox,
        snap_tol: float,
        containment_eps: float,
    ) -> GridPosition:
        cs, ce = cls._compute_containing_span(x_edges, bbox[0], bbox[2], snap_tol)
        rs, re_ = cls._compute_containing_span(y_edges, bbox[1], bbox[3], snap_tol)
        q_bbox: BBox = (x_edges[cs - 1], y_edges[rs - 1], x_edges[ce - 1], y_edges[re_ - 1])
        deltas = (
            max(0.0, bbox[0] - q_bbox[0]),
            max(0.0, bbox[1] - q_bbox[1]),
            max(0.0, q_bbox[2] - bbox[2]),
            max(0.0, q_bbox[3] - bbox[3]),
        )
        # Containment failure means observed_bbox extends outside quantized_bbox beyond eps
        outside_overflow = (
            max(0.0, q_bbox[0] - bbox[0]),
            max(0.0, q_bbox[1] - bbox[1]),
            max(0.0, bbox[2] - q_bbox[2]),
            max(0.0, bbox[3] - q_bbox[3]),
        )
        containment_valid = max(outside_overflow) <= containment_eps
        max_delta = max(*deltas, *outside_overflow)
        return GridPosition(
            grid_column=f"{cs} / {ce}",
            grid_row=f"{rs} / {re_}",
            col_start=cs,
            col_end=ce,
            row_start=rs,
            row_end=re_,
            quantized_bbox=q_bbox,
            containment_valid=containment_valid,
            max_edge_delta_pt=round(max_delta, 4),
        )

    @classmethod
    def _extract_table_cells(
        cls,
        *,
        cells_2d: list[list[Any]],
        extract_2d: list[list[Any]],
        table_bbox: BBox,
        document_version: str,
        page_num: int,
        source_prefix: str,
        page_w: float,
        page_h: float,
        snap_tol: float,
        containment_eps: float,
    ) -> tuple[list[dict[str, Any]], dict[str, Any], str | None]:
        raw_cells: list[tuple[int, int, BBox, str]] = []
        align_warnings: list[str] = []
        if extract_2d and len(extract_2d) != len(cells_2d):
            align_warnings.append(f"extract row count ({len(extract_2d)}) != cells row count ({len(cells_2d)})")

        for r_idx, row in enumerate(cells_2d):
            if not isinstance(row, (list, tuple)):
                continue
            ext_row = extract_2d[r_idx] if r_idx < len(extract_2d) and isinstance(extract_2d[r_idx], (list, tuple)) else []
            if ext_row and len(ext_row) != len(row):
                align_warnings.append(f"row {r_idx}: extract cols ({len(ext_row)}) != cell cols ({len(row)})")
            for c_idx, rect in enumerate(row):
                if rect is None or not isinstance(rect, (list, tuple)) or len(rect) != 4:
                    continue
                cb: BBox = (float(rect[0]), float(rect[1]), float(rect[2]), float(rect[3]))
                txt_raw = ext_row[c_idx] if c_idx < len(ext_row) else None
                txt = str(txt_raw).strip() if txt_raw is not None else ""
                raw_cells.append((r_idx, c_idx, cb, txt))

        align_msg = "; ".join(align_warnings) if align_warnings else None
        if not raw_cells:
            return [], {"col_tracks_pct": [100.0], "row_tracks_pct": [100.0], "cell_grid_positions": {}}, align_msg

        tx0, ty0, tx1, ty1 = table_bbox
        tw = max(tx1 - tx0, 1.0)
        th = max(ty1 - ty0, 1.0)
        x_edges = cls._quantize_edges([cb[0] for _, _, cb, _ in raw_cells] + [cb[2] for _, _, cb, _ in raw_cells], tx0, tx1, snap_tol)
        y_edges = cls._quantize_edges([cb[1] for _, _, cb, _ in raw_cells] + [cb[3] for _, _, cb, _ in raw_cells], ty0, ty1, snap_tol)

        col_tracks = [round((x_edges[i + 1] - x_edges[i]) / tw * 100.0, 2) for i in range(len(x_edges) - 1)]
        row_tracks = [round((y_edges[i + 1] - y_edges[i]) / th * 100.0, 2) for i in range(len(y_edges) - 1)]

        cell_items: list[dict[str, Any]] = []
        cell_grid_positions: dict[str, dict[str, Any]] = {}
        for r_idx, c_idx, cb, txt in raw_cells:
            src_id = f"{source_prefix}:cell:{r_idx}:{c_idx}"
            obs_id, det_uuid = make_deterministic_ids(document_version, page_num, src_id)
            cell_items.append(
                {
                    "observation_id": obs_id,
                    "uuid": det_uuid,
                    "source_identity": src_id,
                    "row_index": r_idx,
                    "col_index": c_idx,
                    "observed_bbox": cb,
                    "normalized_bbox": (
                        cb[0] / page_w if page_w else 0.0,
                        cb[1] / page_h if page_h else 0.0,
                        cb[2] / page_w if page_w else 0.0,
                        cb[3] / page_h if page_h else 0.0,
                    ),
                    "text": txt,
                }
            )
            gp = cls._make_grid_position(x_edges, y_edges, cb, snap_tol, containment_eps)
            cell_grid_positions[obs_id] = asdict(gp)

        return cell_items, {
            "col_tracks_pct": col_tracks,
            "row_tracks_pct": row_tracks,
            "cell_grid_positions": cell_grid_positions,
        }, align_msg

    @classmethod
    def _assign_grid_positions(
        cls,
        track_source_items: list[RawItem],
        all_items: list[RawItem],
        page_w: float,
        page_h: float,
        snap_tol: float,
        containment_eps: float,
    ) -> tuple[list[float], list[float], dict[str, GridPosition], dict[str, Any]]:
        if not track_source_items:
            return [100.0], [100.0], {}, {"total_checked": 0, "failed_count": 0, "failed_observation_ids": []}

        x_edges = cls._quantize_edges(
            [it.observed_bbox[0] for it in track_source_items] + [it.observed_bbox[2] for it in track_source_items],
            0.0,
            page_w,
            snap_tol,
        )
        y_edges = cls._quantize_edges(
            [it.observed_bbox[1] for it in track_source_items] + [it.observed_bbox[3] for it in track_source_items],
            0.0,
            page_h,
            snap_tol,
        )

        positions: dict[str, GridPosition] = {}
        failed_ids: list[str] = []
        for it in all_items:
            gp = cls._make_grid_position(x_edges, y_edges, it.observed_bbox, snap_tol, containment_eps)
            positions[it.observation_id] = gp
            if not gp.containment_valid:
                failed_ids.append(it.observation_id)

        col_tracks = [round((x_edges[i + 1] - x_edges[i]) / page_w * 100.0, 2) for i in range(len(x_edges) - 1)]
        row_tracks = [round((y_edges[i + 1] - y_edges[i]) / page_h * 100.0, 2) for i in range(len(y_edges) - 1)]
        validation = {
            "total_checked": len(all_items),
            "failed_count": len(failed_ids),
            "failed_observation_ids": failed_ids,
        }
        return col_tracks, row_tracks, positions, validation

    @staticmethod
    def _build_observation_groups(
        *,
        all_items: list[RawItem],
        document_version: str,
        page_num: int,
        iou_threshold: float = 0.5,
        containment_threshold: float = 0.85,
    ) -> list[ObservationGroup]:
        """Non-destructive cross-source spatial association across distinct PyMuPDF APIs."""
        n = len(all_items)
        if n < 2:
            return []

        parent = list(range(n))

        def find(x: int) -> int:
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def union(a: int, b: int) -> None:
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra

        for i in range(n):
            for j in range(i + 1, n):
                if all_items[i].pymupdf_api == all_items[j].pymupdf_api:
                    continue
                iou, contain = _bbox_iou_and_containment(all_items[i].observed_bbox, all_items[j].observed_bbox)
                if iou >= iou_threshold or contain >= containment_threshold:
                    union(i, j)

        clusters: dict[int, list[RawItem]] = {}
        for idx, item in enumerate(all_items):
            clusters.setdefault(find(idx), []).append(item)

        groups: list[ObservationGroup] = []
        g_idx = 0
        for members in clusters.values():
            apis = {m.pymupdf_api for m in members}
            if len(members) < 2 or len(apis) < 2:
                continue
            groups.append(
                ObservationGroup(
                    group_id=f"{document_version}:p{page_num}:group:{g_idx}",
                    association_rule=f"cross_api_iou>={iou_threshold}_or_containment>={containment_threshold}",
                    observations=[
                        {
                            "observation_id": m.observation_id,
                            "source_identity": m.source_identity,
                            "pymupdf_api": m.pymupdf_api,
                            "pymupdf_type": m.pymupdf_type,
                            "observed_bbox": m.observed_bbox,
                        }
                        for m in members
                    ],
                )
            )
            g_idx += 1
        return groups


# ---------------------------------------------------------------------------
# Visual Artifact Renderer (HTML + separate PNG clips; keeps JSON lightweight)
# ---------------------------------------------------------------------------


def render_reconstructed_html(
    manifest: dict[str, Any],
    spatial_map: dict[str, Any],
    pdf_path: Path,
    out_html: Path,
) -> None:
    clips_dir = out_html.parent / f"{out_html.stem}_clips"
    clips_dir.mkdir(parents=True, exist_ok=True)

    spatial_by_page = {p["page_number"]: p for p in spatial_map["pages"]}
    sections: list[str] = []

    with pymupdf.open(pdf_path) as doc:
        for page in manifest["pages"]:
            p_num = page["page_number"]
            sp = spatial_by_page[p_num]
            pdf_page = doc[p_num - 1]
            cols_css = " ".join(f"{w}fr" for w in sp["col_tracks_pct"])
            rows_css = " ".join(f"minmax({round(h * 7.5, 1)}px, auto)" for h in sp["row_tracks_pct"])

            items = page["to_json_boxes"] or (
                page["dict_blocks"]
                + page["image_occurrences"]
                + page["drawing_clusters"]
                + page["tables_found"]
            )
            item_gps = sp["item_grid_positions"]
            table_grids = sp["table_grids"]
            cards: list[str] = []

            for it in items:
                obs_id = it["observation_id"]
                gp = item_gps[obs_id]
                ptype = it["pymupdf_type"]
                meta = it.get("raw_metadata") or {}
                table_cells = meta.get("table_cells") or []

                if ptype in {"picture", "image", "formula", "drawing_cluster"}:
                    clip_name = f"p{p_num}_{it['source_identity'].replace(':', '_')}.png"
                    clip_path = clips_dir / clip_name
                    pix = pdf_page.get_pixmap(clip=pymupdf.Rect(*it["observed_bbox"]), dpi=144, alpha=False)
                    pix.save(str(clip_path))
                    rel_src = f"{clips_dir.name}/{clip_name}"
                    body = f'<img class="visual-clip" src="{html.escape(rel_src)}" alt="{html.escape(ptype)}" />'
                elif ptype == "table" and table_cells and obs_id in table_grids:
                    tg = table_grids[obs_id]
                    t_cols_css = " ".join(f"{w}fr" for w in (tg.get("col_tracks_pct") or [100.0]))
                    t_rows_css = " ".join("auto" for _ in (tg.get("row_tracks_pct") or [100.0]))
                    seen_bboxes: set[tuple[float, ...]] = set()
                    cell_divs: list[str] = []
                    for cell in table_cells:
                        cb_key = tuple(round(v, 2) for v in cell["observed_bbox"])
                        if cb_key in seen_bboxes:
                            continue
                        seen_bboxes.add(cb_key)
                        c_obs_id = cell["observation_id"]
                        cgp = tg["cell_grid_positions"][c_obs_id]
                        cell_text = html.escape(cell.get("text") or "")
                        cell_divs.append(
                            f'<div class="table-cell" '
                            f'data-observation-id="{html.escape(c_obs_id)}" '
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
                    f'data-observation-id="{html.escape(obs_id)}" '
                    f'data-uuid="{it["uuid"]}" '
                    f'data-seq="{it["api_sequence"]}" '
                    f'data-pymupdf-type="{html.escape(ptype)}" '
                    f'data-source="{html.escape(it["source_identity"])}" '
                    f'style="grid-column: {gp["grid_column"]}; grid-row: {gp["grid_row"]};">'
                    f'<span class="badge">#{it["api_sequence"]} · {html.escape(ptype)} · {html.escape(it["source_identity"])}</span>'
                    f'{body}'
                    f'</div>'
                )

            sections.append(
                f'<section class="pdf-page" data-page="{p_num}">'
                f'<h2>Page {p_num} ({len(items)} PyMuPDF items · {len(sp["observation_groups"])} cross-API groups)</h2>'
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
  .type-picture, .type-image, .type-drawing_cluster {{ background: #fffbeb; border-color: #fcd34d; padding: 3px; }}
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
    return PyMuPDFRawGridWrapper.validate_selected_pages(selected, page_count)


def main() -> int:
    parser = argparse.ArgumentParser(description="Raw PyMuPDF 2.2 extraction & spatial grid mapper (zero inference).")
    parser.add_argument("pdf", type=Path, help="Input PDF path")
    parser.add_argument("--pages", type=str, default="", help="1-based page list, e.g. 3,6,10,15,16")
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts/pymupdf-wrapper-out"))
    parser.add_argument("--no-layout", action="store_true", help="Disable PyMuPDF 2.2 ML layout")
    parser.add_argument("--use-ocr", action="store_true", help="Enable OCR in Document.to_json()")
    parser.add_argument("--emit-html", action="store_true", help="Write reconstructed CSS-Grid HTML + PNG clips")
    args = parser.parse_args()

    if not args.pdf.is_file():
        print(f"File not found: {args.pdf}", file=sys.stderr)
        return 2

    with pymupdf.open(args.pdf) as doc:
        selected = parse_pages(args.pages, doc.page_count) if args.pages.strip() else None

    wrapper = PyMuPDFRawGridWrapper(
        use_layout=not args.no_layout,
        use_ocr=args.use_ocr,
    )
    manifest, spatial_map = wrapper.extract_document(args.pdf, pages=selected)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = args.output_dir / f"{args.pdf.stem}.layout-manifest.json"
    spatial_path = args.output_dir / f"{args.pdf.stem}.spatial-grid.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    spatial_path.write_text(json.dumps(spatial_map, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Saved manifest: {manifest_path}")
    print(f"Saved spatial grid: {spatial_path}")

    if args.emit_html:
        html_path = args.output_dir / f"{args.pdf.stem}.reconstructed.html"
        render_reconstructed_html(manifest, spatial_map, args.pdf, html_path)
        print(f"Saved HTML: {html_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())