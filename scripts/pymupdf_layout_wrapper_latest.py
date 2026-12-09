#!/usr/bin/env python3
"""Raw PyMuPDF 2.2 extraction adapter, spatial grid mapper & HTML reconstructor.

Architecture (zero semantic inference):
  1. Extraction Manifest (`*.layout-manifest.json`):
     - Normalized observation archive (shallowly frozen `RawItem` records;
       deep-copied at serialization). Preserves untouched unrounded
       `observed_bbox` and `normalized_bbox`, full 64-char SHA-256
       `document_version`, full version-scoped `observation_id` and `uuid`
       (UUID5), fuzzy `geometry_content_fingerprint` (matching hint only,
       not a unique identity), execution `run_id` (UUID4), `extraction_mode`,
       `ocr_requested` / `ocr_provenance`, and API-local `api_sequence`.
       Table cells are first-class `RawItem`s in `table_cells` with explicit
       `parent_table_observation_id`. Pass `--include-raw-payloads` to also
       archive selected JSON-sanitized raw spans, drawings, texttrace, and
       bboxlog (a diagnostic payload bundle, not a byte-complete PDF archive).
     - Explicit `ExtractionDiagnostic` records for every PyMuPDF API call
       (including `"partial"` status for partial page/item results).
  2. Spatial Representation (`*.spatial-grid.json`):
     - Derived CSS-Grid tracks (`col_tracks_pct`, `row_tracks_pct`) and per-item
       `GridPosition` (keyed by `observation_id`). Containment is enforced as a
       hard invariant (`quantized_bbox` always contains `observed_bbox` for
       in-bounds items; out-of-bounds items are flagged `containment_valid=False`).
     - Explicit pairwise `ObservationEdge` associations (`possible_duplicate`,
       `contains`, `contained_by`, `overlaps`) across all observations
       including `table_cells`, computed via a 2D spatial hash index.
  3. Visual Artifacts (`*.reconstructed.html` + `*_clips/*.png`):
     - Supports `--html-mode preferred` (default) and `--html-mode all`.

Worker-level contract: `pymupdf.use_layout()` is process-global. This wrapper
enforces a single configuration per process; do not call `pymupdf.use_layout()`
directly elsewhere in the same process. Use separate processes for mixed configs.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import sys
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import pymupdf


SCHEMA_VERSION = "2.1.0"
BBox = tuple[float, float, float, float]
_ACTIVE_PROCESS_LAYOUT_CONFIG: bool | None = None


@dataclass(frozen=True)
class ExtractionDiagnostic:
    operation: str
    status: str  # "success" | "partial" | "fallback" | "failed" | "skipped"
    items_detected: int
    partial_result: bool = False
    error: str | None = None


@dataclass(frozen=True)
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


@dataclass(frozen=True)
class ObservationEdge:
    edge_id: str
    source_observation_id: str
    target_observation_id: str
    source_api: str
    target_api: str
    relationship: str  # "possible_duplicate" | "contains" | "contained_by" | "overlaps"
    iou: float
    source_in_target_ratio: float
    target_in_source_ratio: float


@dataclass(frozen=True)
class RawItem:
    observation_id: str
    uuid: str
    source_identity: str
    pymupdf_api: str
    pymupdf_type: str  # native boxclass or native primitive (text, image, drawing_cluster, table, table_cell)
    extraction_mode: str
    ocr_requested: bool
    ocr_provenance: str  # "not_requested" | "requested_unverified_per_item" | "native_only_api"
    observed_bbox: BBox
    normalized_bbox: BBox
    api_sequence: int  # 1-based order local to this PyMuPDF API
    geometry_content_fingerprint: str  # fuzzy matching hint only, never a unique identity
    text: str = ""
    raw_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PageExtractionResult:
    page_number: int
    width: float
    height: float
    to_json_boxes: list[RawItem]
    dict_blocks: list[RawItem]
    image_occurrences: list[RawItem]
    drawing_clusters: list[RawItem]
    tables_found: list[RawItem]
    table_cells: list[RawItem]
    diagnostics: list[ExtractionDiagnostic] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)
    raw_streams: dict[str, Any] | None = None


@dataclass(frozen=True)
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
    observation_edges: list[ObservationEdge]
    geometry_validation: dict[str, Any]


def _json_safe(obj: Any) -> Any:
    """Convert PyMuPDF objects (e.g. Rect, Point, bytes) into JSON-serializable primitives."""
    if obj is None or isinstance(obj, (bool, int, str)):
        return obj
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    if isinstance(obj, (bytes, bytearray)):
        return obj.decode("utf-8", errors="replace")
    if hasattr(obj, "__iter__"):
        try:
            return [_json_safe(v) for v in obj]
        except Exception:
            pass
    return repr(obj)


def compute_file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def make_geometry_content_fingerprint(
    pymupdf_type: str,
    bbox: BBox,
    text: str,
) -> str:
    """Fuzzy matching hint only (16-hex SHA-256 of rounded bbox + text); never a unique identity."""
    norm_txt = " ".join(text.split())
    payload = f"{pymupdf_type}|{bbox[0]:.1f},{bbox[1]:.1f},{bbox[2]:.1f},{bbox[3]:.1f}|{norm_txt}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def make_deterministic_ids(
    document_version: str,
    pymupdf_version: str,
    page_number: int,
    source_identity: str,
) -> tuple[str, str]:
    obs_id = (
        f"schema={SCHEMA_VERSION}|pymupdf={pymupdf_version}|"
        f"{document_version}:p{page_number}:{source_identity}"
    )
    det_uuid = str(uuid.uuid5(uuid.NAMESPACE_URL, obs_id))
    return obs_id, det_uuid


def make_edge_id(source_observation_id: str, target_observation_id: str, relationship: str) -> str:
    """Return a deterministic edge ID scoped by the full observation identities."""
    payload = f"{source_observation_id}\\x1f{target_observation_id}\\x1f{relationship}"
    return f"edge:{hashlib.sha256(payload.encode('utf-8')).hexdigest()}"


def configure_pymupdf_layout_at_worker_boundary(use_layout: bool) -> dict[str, Any]:
    """Enforce a single process-global PyMuPDF layout configuration per worker process."""
    global _ACTIVE_PROCESS_LAYOUT_CONFIG
    if _ACTIVE_PROCESS_LAYOUT_CONFIG is not None and _ACTIVE_PROCESS_LAYOUT_CONFIG != use_layout:
        raise RuntimeError(
            f"Conflicting process-global pymupdf.use_layout() configuration: "
            f"already set to {_ACTIVE_PROCESS_LAYOUT_CONFIG}, cannot switch to {use_layout} "
            f"in the same process. Use separate processes for mixed configurations."
        )

    available = hasattr(pymupdf, "use_layout")
    applied = False
    error: str | None = None
    if available:
        try:
            pymupdf.use_layout(use_layout)
            _ACTIVE_PROCESS_LAYOUT_CONFIG = use_layout
            applied = True
        except Exception as exc:
            error = repr(exc)
    return {
        "requested_use_layout": use_layout,
        "use_layout_api_available": available,
        "applied_at_worker_boundary": applied,
        "enforced_single_config_per_process": True,
        "error": error,
    }


def _bbox_metrics(a: BBox, b: BBox) -> tuple[float, float, float, float, float]:
    """Return (iou, a_in_b, b_in_a, area_a, area_b)."""
    ix0 = max(a[0], b[0])
    iy0 = max(a[1], b[1])
    ix1 = min(a[2], b[2])
    iy1 = min(a[3], b[3])
    iw = max(0.0, ix1 - ix0)
    ih = max(0.0, iy1 - iy0)
    inter = iw * ih
    area_a = max(0.0, (a[2] - a[0]) * (a[3] - a[1]))
    area_b = max(0.0, (b[2] - b[0]) * (b[3] - b[1]))
    if inter <= 0.0:
        return 0.0, 0.0, 0.0, area_a, area_b
    union = area_a + area_b - inter
    iou = inter / union if union > 0.0 else 0.0
    a_in_b = inter / area_a if area_a > 0.0 else 0.0
    b_in_a = inter / area_b if area_b > 0.0 else 0.0
    return iou, a_in_b, b_in_a, area_a, area_b


class PyMuPDFRawGridWrapper:
    """Zero-inference PyMuPDF 2.2 extraction adapter + derived spatial mapper."""

    def __init__(
        self,
        *,
        use_layout: bool = True,
        use_ocr: bool = False,
        include_raw_payloads: bool = False,
        grid_snap_tol: float = 6.0,
        table_snap_tol: float = 2.0,
        containment_eps: float = 1e-4,
        association_iou_threshold: float = 0.35,
        association_duplicate_iou_threshold: float = 0.75,
        association_containment_threshold: float = 0.85,
    ) -> None:
        self.use_layout = use_layout
        self.use_ocr = use_ocr
        self.include_raw_payloads = include_raw_payloads
        self.grid_snap_tol = grid_snap_tol
        self.table_snap_tol = table_snap_tol
        self.containment_eps = containment_eps
        self.association_iou_threshold = association_iou_threshold
        self.association_duplicate_iou_threshold = association_duplicate_iou_threshold
        self.association_containment_threshold = association_containment_threshold

    @staticmethod
    def validate_selected_pages(pages: list[int] | None, total_pages: int) -> list[int]:
        if pages is None:
            if total_pages <= 0:
                raise ValueError("PDF has zero pages.")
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
        document_version = compute_file_sha256(pdf_path)
        pymupdf_version = str(getattr(pymupdf, "__version__", "unknown"))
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
                    pymupdf_version=pymupdf_version,
                    to_json_page=to_json_by_page.get(p_idx, {}),
                )
                page_extractions.append(ext)
                page_spatials.append(sp)

        manifest = {
            "schema_layer": "extraction_manifest",
            "schema_version": SCHEMA_VERSION,
            "manifest_mode": "selected_raw_payloads" if self.include_raw_payloads else "normalized_observations",
            "raw_payload_scope": (
                ["Document.to_json boxes", "page.get_text(dict) blocks",
                 "page.get_drawings", "page.get_texttrace", "page.get_bboxlog"]
                if self.include_raw_payloads else []
            ),
            "immutability_contract": "shallow_frozen_dataclasses_deep_copied_on_serialization",
            "run_id": run_id,
            "document_version": document_version,
            "source_pdf": str(pdf_path),
            "pymupdf_version": pymupdf_version,
            "layout_capability": layout_capability,
            "ocr_requested": self.use_ocr,
            "source_page_count": source_page_count,
            "selected_page_count": len(selected),
            "selected_pages": [p + 1 for p in selected],
            "diagnostics": [asdict(d) for d in doc_diagnostics],
            "pages": [asdict(pe) for pe in page_extractions],
        }

        spatial_map = {
            "schema_layer": "spatial_representation",
            "schema_version": SCHEMA_VERSION,
            "run_id": run_id,
            "document_version": document_version,
            "source_pdf": str(pdf_path),
            "grid_snap_tol": self.grid_snap_tol,
            "table_snap_tol": self.table_snap_tol,
            "containment_eps": self.containment_eps,
            "association_thresholds": {
                "iou_threshold": self.association_iou_threshold,
                "duplicate_iou_threshold": self.association_duplicate_iou_threshold,
                "containment_threshold": self.association_containment_threshold,
            },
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
            missing_pages = sorted(p + 1 for p in (set(selected) - set(by_page.keys())))
            if missing_pages:
                return by_page, ExtractionDiagnostic(
                    operation="Document.to_json",
                    status="partial",
                    items_detected=total_boxes,
                    partial_result=True,
                    error=f"missing requested pages from Document.to_json(): {missing_pages}",
                )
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
        pymupdf_version: str,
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

        to_json_items: list[RawItem] = []
        all_table_cells: list[RawItem] = []
        parent_cell_edges: list[ObservationEdge] = []
        table_grids: dict[str, dict[str, Any]] = {}
        to_json_mode = "ocr_or_native_layout" if self.use_ocr else "native_layout"
        to_json_ocr_prov = "requested_unverified_per_item" if self.use_ocr else "not_requested"

        # 1. PyMuPDF 2.2 Document.to_json() boxes
        for b_idx, box in enumerate(to_json_page.get("boxes", [])):
            bbox: BBox = (
                float(box["x0"]),
                float(box["y0"]),
                float(box["x1"]),
                float(box["y1"]),
            )
            boxclass = str(box.get("boxclass", "unknown"))
            src_id = f"to_json:p{page_num}:box:{b_idx}"
            obs_id, det_uuid = make_deterministic_ids(document_version, pymupdf_version, page_num, src_id)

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
                cell_items, tbl_spatial, t_status, align_warn, cell_stats = self._extract_table_cells(
                    cells_2d=cells_2d,
                    extract_2d=extract_2d,
                    table_bbox=tbl_bbox,
                    parent_table_obs_id=obs_id,
                    cell_api="Document.to_json.table_cell",
                    extraction_mode=to_json_mode,
                    ocr_requested=self.use_ocr,
                    ocr_provenance=to_json_ocr_prov,
                    document_version=document_version,
                    pymupdf_version=pymupdf_version,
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
                            items_detected=len(cell_items),
                            partial_result=True,
                            error=align_warn,
                        )
                    )
                all_table_cells.extend(cell_items)
                parent_cell_edges.extend(
                    self._build_parent_cell_edges(
                        parent_obs_id=obs_id,
                        parent_api="Document.to_json",
                        parent_bbox=bbox,
                        cell_items=cell_items,
                        iou_threshold=self.association_iou_threshold,
                        containment_threshold=self.association_containment_threshold,
                        document_version=document_version,
                        page_num=page_num,
                        edge_offset=len(parent_cell_edges),
                    )
                )
                table_meta = {
                    "table_row_count": tbl.get("row_count"),
                    "table_col_count": tbl.get("col_count"),
                    "table_text_status": t_status,
                    "table_cell_observation_ids": [c.observation_id for c in cell_items],
                    "table_extract": extract_2d,
                    **cell_stats,
                }
                table_grids[obs_id] = tbl_spatial
            else:
                text_val = " ".join(lines_txt)

            meta = {
                "header_level": box.get("header_level"),
                "max_fontsize": box.get("max_fontsize"),
                **table_meta,
            }
            if self.include_raw_payloads:
                meta["raw_box_payload"] = _json_safe(box)

            to_json_items.append(
                RawItem(
                    observation_id=obs_id,
                    uuid=det_uuid,
                    source_identity=src_id,
                    pymupdf_api="Document.to_json",
                    pymupdf_type=boxclass,
                    extraction_mode=to_json_mode,
                    ocr_requested=self.use_ocr,
                    ocr_provenance=to_json_ocr_prov,
                    observed_bbox=bbox,
                    normalized_bbox=_norm(bbox),
                    api_sequence=b_idx + 1,
                    geometry_content_fingerprint=make_geometry_content_fingerprint(boxclass, bbox, text_val),
                    text=text_val,
                    raw_metadata=meta,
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
                obs_id, det_uuid = make_deterministic_ids(document_version, pymupdf_version, page_num, src_id)
                txt = ""
                if b_type == 0:
                    txt = " ".join(
                        "".join(str(s.get("text", "")) for s in ln.get("spans", [])).strip()
                        for ln in blk.get("lines", [])
                    ).strip()
                meta = {
                    "block_number": b_num,
                    "block_type_int": b_type,
                    "line_count": len(blk.get("lines", [])) if b_type == 0 else 0,
                }
                if self.include_raw_payloads:
                    meta["raw_block_payload"] = _json_safe(blk)
                dict_items.append(
                    RawItem(
                        observation_id=obs_id,
                        uuid=det_uuid,
                        source_identity=src_id,
                        pymupdf_api='page.get_text("dict", sort=False)',
                        pymupdf_type=b_type_name,
                        extraction_mode=ext_mode,
                        ocr_requested=False,
                        ocr_provenance="native_only_api",
                        observed_bbox=bbox,
                        normalized_bbox=_norm(bbox),
                        api_sequence=b_idx + 1,
                        geometry_content_fingerprint=make_geometry_content_fingerprint(b_type_name, bbox, txt),
                        text=txt,
                        raw_metadata=meta,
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
            n_det = len(dict_items)
            diagnostics.append(
                ExtractionDiagnostic(
                    operation='page.get_text("dict", sort=False)',
                    status="partial" if n_det > 0 else "failed",
                    items_detected=n_det,
                    partial_result=n_det > 0,
                    error=repr(exc),
                )
            )

        # 3. page.get_image_info(xrefs=True)
        image_items: list[RawItem] = []
        try:
            for i_idx, img in enumerate(page.get_image_info(xrefs=True)):
                bbox = tuple(float(v) for v in img["bbox"])
                src_id = f"image_occ:{i_idx}"
                obs_id, det_uuid = make_deterministic_ids(document_version, pymupdf_version, page_num, src_id)
                meta = {
                    "xref": int(img.get("xref", 0)),
                    "width": int(img.get("width", 0)),
                    "height": int(img.get("height", 0)),
                }
                image_items.append(
                    RawItem(
                        observation_id=obs_id,
                        uuid=det_uuid,
                        source_identity=src_id,
                        pymupdf_api="page.get_image_info(xrefs=True)",
                        pymupdf_type="image",
                        extraction_mode="native_image",
                        ocr_requested=False,
                        ocr_provenance="native_only_api",
                        observed_bbox=bbox,
                        normalized_bbox=_norm(bbox),
                        api_sequence=i_idx + 1,
                        geometry_content_fingerprint=make_geometry_content_fingerprint("image", bbox, f"xref={meta['xref']}"),
                        raw_metadata=meta,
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
            n_det = len(image_items)
            diagnostics.append(
                ExtractionDiagnostic(
                    operation="page.get_image_info(xrefs=True)",
                    status="partial" if n_det > 0 else "failed",
                    items_detected=n_det,
                    partial_result=n_det > 0,
                    error=repr(exc),
                )
            )

        # 4a. page.get_drawings(extended=True)
        drawings: list[Any] = []
        get_drawings_ok = False
        try:
            drawings = page.get_drawings(extended=True)
            get_drawings_ok = True
            diagnostics.append(
                ExtractionDiagnostic(
                    operation="page.get_drawings(extended=True)",
                    status="success",
                    items_detected=len(drawings),
                )
            )
        except Exception as exc:
            diagnostics.append(
                ExtractionDiagnostic(
                    operation="page.get_drawings(extended=True)",
                    status="failed",
                    items_detected=0,
                    error=repr(exc),
                )
            )

        # 4b. page.cluster_drawings()
        cluster_items: list[RawItem] = []
        try:
            if get_drawings_ok:
                try:
                    clustered = page.cluster_drawings(drawings=drawings)
                    cluster_status = "success"
                    cluster_err = None
                except TypeError as exc:
                    clustered = page.cluster_drawings()
                    cluster_status = "fallback"
                    cluster_err = f"cluster_drawings(drawings=...) unsupported, used no-arg: {exc!r}"
            else:
                clustered = page.cluster_drawings()
                cluster_status = "fallback"
                cluster_err = "get_drawings failed; ran cluster_drawings() directly"

            for c_idx, rect in enumerate(clustered):
                bbox = tuple(float(v) for v in rect)
                src_id = f"drawing_cluster:{c_idx}"
                obs_id, det_uuid = make_deterministic_ids(document_version, pymupdf_version, page_num, src_id)
                cluster_items.append(
                    RawItem(
                        observation_id=obs_id,
                        uuid=det_uuid,
                        source_identity=src_id,
                        pymupdf_api="page.cluster_drawings",
                        pymupdf_type="drawing_cluster",
                        extraction_mode="native_vector_drawing",
                        ocr_requested=False,
                        ocr_provenance="native_only_api",
                        observed_bbox=bbox,
                        normalized_bbox=_norm(bbox),
                        api_sequence=c_idx + 1,
                        geometry_content_fingerprint=make_geometry_content_fingerprint("drawing_cluster", bbox, ""),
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
            n_det = len(cluster_items)
            diagnostics.append(
                ExtractionDiagnostic(
                    operation="page.cluster_drawings",
                    status="partial" if n_det > 0 else "failed",
                    items_detected=n_det,
                    partial_result=n_det > 0,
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
                obs_id, det_uuid = make_deterministic_ids(document_version, pymupdf_version, page_num, src_id)
                cells_2d = [list(getattr(r, "cells", []) or []) for r in (getattr(tbl, "rows", []) or [])]
                extract_failed_err: str | None = None
                try:
                    extract_2d = tbl.extract() or []
                except Exception as exc:
                    extract_2d = []
                    extract_failed_err = repr(exc)
                    diagnostics.append(
                        ExtractionDiagnostic(
                            operation=f"page.find_tables.extract:{src_id}",
                            status="failed",
                            items_detected=0,
                            error=extract_failed_err,
                        )
                    )
                cell_items, tbl_spatial, t_status, align_warn, cell_stats = self._extract_table_cells(
                    cells_2d=cells_2d,
                    extract_2d=extract_2d,
                    table_bbox=bbox,
                    parent_table_obs_id=obs_id,
                    cell_api="page.find_tables.table_cell",
                    extraction_mode="native_table_finder",
                    ocr_requested=False,
                    ocr_provenance="native_only_api",
                    document_version=document_version,
                    pymupdf_version=pymupdf_version,
                    page_num=page_num,
                    source_prefix=src_id,
                    page_w=page_w,
                    page_h=page_h,
                    snap_tol=self.table_snap_tol,
                    containment_eps=self.containment_eps,
                )
                if align_warn and extract_failed_err is None:
                    diagnostics.append(
                        ExtractionDiagnostic(
                            operation=f"page.find_tables.align:{src_id}",
                            status="fallback",
                            items_detected=len(cell_items),
                            partial_result=True,
                            error=align_warn,
                        )
                    )
                all_table_cells.extend(cell_items)
                parent_cell_edges.extend(
                    self._build_parent_cell_edges(
                        parent_obs_id=obs_id,
                        parent_api="page.find_tables",
                        parent_bbox=bbox,
                        cell_items=cell_items,
                        iou_threshold=self.association_iou_threshold,
                        containment_threshold=self.association_containment_threshold,
                        document_version=document_version,
                        page_num=page_num,
                        edge_offset=len(parent_cell_edges),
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
                        ocr_requested=False,
                        ocr_provenance="native_only_api",
                        observed_bbox=bbox,
                        normalized_bbox=_norm(bbox),
                        api_sequence=t_idx + 1,
                        geometry_content_fingerprint=make_geometry_content_fingerprint(
                            "table", bbox, f"r={getattr(tbl, 'row_count', 0)},c={getattr(tbl, 'col_count', 0)}"
                        ),
                        raw_metadata={
                            "row_count": getattr(tbl, "row_count", None),
                            "col_count": getattr(tbl, "col_count", None),
                            "table_text_status": t_status,
                            "table_cell_observation_ids": [c.observation_id for c in cell_items],
                            "table_extract": extract_2d,
                            **cell_stats,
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
            n_det = len(table_items)
            diagnostics.append(
                ExtractionDiagnostic(
                    operation="page.find_tables",
                    status="partial" if n_det > 0 else "failed",
                    items_detected=n_det,
                    partial_result=n_det > 0,
                    error=repr(exc),
                )
            )

        # Auxiliary streams
        text_trace_data, tt_count = self._safe_stream("page.get_texttrace", page.get_texttrace, diagnostics)
        bbox_log_data, bl_count = self._safe_stream(
            "page.get_bboxlog", lambda: page.get_bboxlog(layers=True), diagnostics
        )

        # Derived Spatial Layer (all_items includes table_cells for cross-source graph)
        primary_items = to_json_items if to_json_items else (dict_items + image_items + cluster_items + table_items)
        all_items = to_json_items + dict_items + image_items + cluster_items + table_items + all_table_cells
        col_tracks, row_tracks, item_grid_positions, geom_validation = self._assign_grid_positions(
            primary_items,
            all_items,
            page_w,
            page_h,
            self.grid_snap_tol,
            self.containment_eps,
        )
        cross_edges = self._build_observation_edges(
            all_items=all_items,
            document_version=document_version,
            page_num=page_num,
            page_w=page_w,
            page_h=page_h,
            iou_threshold=self.association_iou_threshold,
            duplicate_iou_threshold=self.association_duplicate_iou_threshold,
            containment_threshold=self.association_containment_threshold,
            edge_offset=len(parent_cell_edges),
        )
        obs_edges = parent_cell_edges + cross_edges

        failed_ops = sum(1 for d in diagnostics if d.status == "failed")
        partial_ops = sum(1 for d in diagnostics if d.status == "partial")
        fallback_ops = sum(1 for d in diagnostics if d.status == "fallback")
        counts = {
            "to_json_boxes": len(to_json_items),
            "dict_blocks": len(dict_items),
            "image_occurrences": len(image_items),
            "drawings_raw": len(drawings),
            "drawing_clusters": len(cluster_items),
            "find_tables": len(table_items),
            "table_cells": len(all_table_cells),
            "text_trace": tt_count,
            "bbox_log": bl_count,
            "observation_edges": len(obs_edges),
            "diagnostics_failed": failed_ops,
            "diagnostics_partial": partial_ops,
            "diagnostics_fallback": fallback_ops,
            "geometry_validation_failures": geom_validation["failed_count"],
        }

        raw_streams = None
        if self.include_raw_payloads:
            raw_streams = {
                "drawings_raw": _json_safe(drawings),
                "text_trace": _json_safe(text_trace_data),
                "bbox_log": _json_safe(bbox_log_data),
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
            table_cells=all_table_cells,
            diagnostics=diagnostics,
            counts=counts,
            raw_streams=raw_streams,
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
            observation_edges=obs_edges,
            geometry_validation=geom_validation,
        )
        return extraction_result, spatial_map

    @staticmethod
    def _safe_stream(
        op_name: str,
        fn: Any,
        diagnostics: list[ExtractionDiagnostic],
    ) -> tuple[list[Any], int]:
        try:
            data = list(fn())
            diagnostics.append(ExtractionDiagnostic(operation=op_name, status="success", items_detected=len(data)))
            return data, len(data)
        except Exception as exc:
            diagnostics.append(ExtractionDiagnostic(operation=op_name, status="failed", items_detected=0, error=repr(exc)))
            return [], 0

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
    ) -> tuple[int, int]:
        """Hard containment invariant: edges[s-1] <= v0 and edges[e-1] >= v1 whenever in bounds."""
        eps = 1e-9
        candidates_s = [i for i in range(len(edges) - 1) if edges[i] <= v0 + eps]
        s_idx = candidates_s[-1] if candidates_s else 0
        candidates_e = [i for i in range(s_idx + 1, len(edges)) if edges[i] >= v1 - eps]
        e_idx = candidates_e[0] if candidates_e else len(edges) - 1
        return s_idx + 1, e_idx + 1

    @classmethod
    def _make_grid_position(
        cls,
        x_edges: list[float],
        y_edges: list[float],
        bbox: BBox,
        containment_eps: float,
    ) -> GridPosition:
        cs, ce = cls._compute_containing_span(x_edges, bbox[0], bbox[2])
        rs, re_ = cls._compute_containing_span(y_edges, bbox[1], bbox[3])
        q_bbox: BBox = (x_edges[cs - 1], y_edges[rs - 1], x_edges[ce - 1], y_edges[re_ - 1])
        deltas = (
            max(0.0, bbox[0] - q_bbox[0]),
            max(0.0, bbox[1] - q_bbox[1]),
            max(0.0, q_bbox[2] - bbox[2]),
            max(0.0, q_bbox[3] - bbox[3]),
        )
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
        parent_table_obs_id: str,
        cell_api: str,
        extraction_mode: str,
        ocr_requested: bool,
        ocr_provenance: str,
        document_version: str,
        pymupdf_version: str,
        page_num: int,
        source_prefix: str,
        page_w: float,
        page_h: float,
        snap_tol: float,
        containment_eps: float,
    ) -> tuple[list[RawItem], dict[str, Any], str, str | None, dict[str, int]]:
        raw_cells: list[tuple[int, int, BBox, str]] = []
        align_warnings: list[str] = []
        has_extract = bool(extract_2d)

        if has_extract and len(extract_2d) != len(cells_2d):
            align_warnings.append(f"extract row count ({len(extract_2d)}) != cells row count ({len(cells_2d)})")

        for r_idx, row in enumerate(cells_2d):
            if not isinstance(row, (list, tuple)):
                continue
            ext_row: list[Any] | tuple[Any, ...] | None = None
            if has_extract:
                if r_idx >= len(extract_2d) or not isinstance(extract_2d[r_idx], (list, tuple)):
                    align_warnings.append(f"row {r_idx}: missing extraction row")
                else:
                    ext_row = extract_2d[r_idx]
                    if len(ext_row) != len(row):
                        align_warnings.append(f"row {r_idx}: extract cols ({len(ext_row)}) != cell cols ({len(row)})")

            for c_idx, rect in enumerate(row):
                if rect is None or not isinstance(rect, (list, tuple)) or len(rect) != 4:
                    continue
                cb: BBox = (float(rect[0]), float(rect[1]), float(rect[2]), float(rect[3]))
                txt_raw = ext_row[c_idx] if (ext_row is not None and c_idx < len(ext_row)) else None
                txt = str(txt_raw).strip() if txt_raw is not None else ""
                raw_cells.append((r_idx, c_idx, cb, txt))

        if not raw_cells:
            return (
                [],
                {"col_tracks_pct": [100.0], "row_tracks_pct": [100.0], "cell_grid_positions": {}},
                "no_cell_geometry",
                "; ".join(align_warnings) if align_warnings else None,
                {"non_empty_cell_count": 0, "empty_cell_count": 0},
            )

        if not has_extract:
            table_text_status = "geometry_only_text_unavailable"
            align_warnings.append("cell geometry present but extract_2d text array is empty")
        elif align_warnings:
            table_text_status = "alignment_mismatch"
        else:
            table_text_status = "extracted_ok"

        align_msg = "; ".join(align_warnings) if align_warnings else None

        tx0, ty0, tx1, ty1 = table_bbox
        tw = max(tx1 - tx0, 1.0)
        th = max(ty1 - ty0, 1.0)
        x_edges = cls._quantize_edges([cb[0] for _, _, cb, _ in raw_cells] + [cb[2] for _, _, cb, _ in raw_cells], tx0, tx1, snap_tol)
        y_edges = cls._quantize_edges([cb[1] for _, _, cb, _ in raw_cells] + [cb[3] for _, _, cb, _ in raw_cells], ty0, ty1, snap_tol)

        col_tracks = [round((x_edges[i + 1] - x_edges[i]) / tw * 100.0, 2) for i in range(len(x_edges) - 1)]
        row_tracks = [round((y_edges[i + 1] - y_edges[i]) / th * 100.0, 2) for i in range(len(y_edges) - 1)]

        cell_items: list[RawItem] = []
        cell_grid_positions: dict[str, dict[str, Any]] = {}
        non_empty = 0
        for seq_idx, (r_idx, c_idx, cb, txt) in enumerate(raw_cells, start=1):
            if txt:
                non_empty += 1
            src_id = f"{source_prefix}:cell:{r_idx}:{c_idx}"
            obs_id, det_uuid = make_deterministic_ids(document_version, pymupdf_version, page_num, src_id)
            cell_items.append(
                RawItem(
                    observation_id=obs_id,
                    uuid=det_uuid,
                    source_identity=src_id,
                    pymupdf_api=cell_api,
                    pymupdf_type="table_cell",
                    extraction_mode=extraction_mode,
                    ocr_requested=ocr_requested,
                    ocr_provenance=ocr_provenance,
                    observed_bbox=cb,
                    normalized_bbox=(
                        cb[0] / page_w if page_w else 0.0,
                        cb[1] / page_h if page_h else 0.0,
                        cb[2] / page_w if page_w else 0.0,
                        cb[3] / page_h if page_h else 0.0,
                    ),
                    api_sequence=seq_idx,
                    geometry_content_fingerprint=make_geometry_content_fingerprint("table_cell", cb, txt),
                    text=txt,
                    raw_metadata={
                        "parent_table_observation_id": parent_table_obs_id,
                        "row_index": r_idx,
                        "col_index": c_idx,
                    },
                )
            )
            gp = cls._make_grid_position(x_edges, y_edges, cb, containment_eps)
            cell_grid_positions[obs_id] = asdict(gp)

        cell_stats = {
            "non_empty_cell_count": non_empty,
            "empty_cell_count": len(raw_cells) - non_empty,
        }
        return (
            cell_items,
            {
                "col_tracks_pct": col_tracks,
                "row_tracks_pct": row_tracks,
                "cell_grid_positions": cell_grid_positions,
            },
            table_text_status,
            align_msg,
            cell_stats,
        )

    @staticmethod
    def _build_parent_cell_edges(
        *,
        parent_obs_id: str,
        parent_api: str,
        parent_bbox: BBox,
        cell_items: list[RawItem],
        iou_threshold: float,
        containment_threshold: float,
        document_version: str,
        page_num: int,
        edge_offset: int,
    ) -> list[ObservationEdge]:
        edges: list[ObservationEdge] = []
        for cell in cell_items:
            iou, parent_in_cell, cell_in_parent, _, _ = _bbox_metrics(parent_bbox, cell.observed_bbox)
            if cell_in_parent >= containment_threshold:
                relationship = "contains"
            elif iou >= iou_threshold:
                relationship = "overlaps"
            else:
                # Ownership remains explicit in RawItem.raw_metadata; do not
                # manufacture a geometric edge when the boxes do not support it.
                continue
            edges.append(
                ObservationEdge(
                    edge_id=make_edge_id(parent_obs_id, cell.observation_id, relationship),
                    source_observation_id=parent_obs_id,
                    target_observation_id=cell.observation_id,
                    source_api=parent_api,
                    target_api=cell.pymupdf_api,
                    relationship="contains",
                    iou=round(iou, 4),
                    source_in_target_ratio=round(parent_in_cell, 4),
                    target_in_source_ratio=round(cell_in_parent, 4),
                )
            )
        return edges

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
            gp = cls._make_grid_position(x_edges, y_edges, it.observed_bbox, containment_eps)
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
    def _build_observation_edges(
        *,
        all_items: list[RawItem],
        document_version: str,
        page_num: int,
        page_w: float,
        page_h: float,
        iou_threshold: float,
        duplicate_iou_threshold: float,
        containment_threshold: float,
        edge_offset: int = 0,
    ) -> list[ObservationEdge]:
        """Spatial-hash-indexed pairwise cross-API associations (no transitive merging)."""
        n = len(all_items)
        if n < 2:
            return []

        cell_size = max(page_w, page_h, 64.0) / 16.0
        buckets: dict[tuple[int, int], list[int]] = {}
        for idx, it in enumerate(all_items):
            x0, y0, x1, y1 = it.observed_bbox
            gx0 = int(math.floor(x0 / cell_size))
            gx1 = int(math.floor(x1 / cell_size))
            gy0 = int(math.floor(y0 / cell_size))
            gy1 = int(math.floor(y1 / cell_size))
            for gx in range(gx0, gx1 + 1):
                for gy in range(gy0, gy1 + 1):
                    buckets.setdefault((gx, gy), []).append(idx)

        seen_pairs: set[tuple[int, int]] = set()
        edges: list[ObservationEdge] = []
        e_idx = edge_offset

        for idxs in buckets.values():
            if len(idxs) < 2:
                continue
            for pos_a in range(len(idxs)):
                i = idxs[pos_a]
                for pos_b in range(pos_a + 1, len(idxs)):
                    j = idxs[pos_b]
                    pair = (i, j) if i < j else (j, i)
                    if pair in seen_pairs:
                        continue
                    seen_pairs.add(pair)

                    a = all_items[pair[0]]
                    b = all_items[pair[1]]
                    a_parent = (a.raw_metadata or {}).get("parent_table_observation_id")
                    b_parent = (b.raw_metadata or {}).get("parent_table_observation_id")
                    if a_parent == b.observation_id or b_parent == a.observation_id:
                        continue
                    if a.pymupdf_api == b.pymupdf_api:
                        continue

                    iou, a_in_b, b_in_a, area_a, area_b = _bbox_metrics(a.observed_bbox, b.observed_bbox)
                    if iou >= duplicate_iou_threshold:
                        rel = "possible_duplicate"
                    elif b_in_a >= containment_threshold and area_a >= area_b:
                        rel = "contains"
                    elif a_in_b >= containment_threshold and area_b > area_a:
                        rel = "contained_by"
                    elif iou >= iou_threshold:
                        rel = "overlaps"
                    else:
                        continue

                    edges.append(
                        ObservationEdge(
                            edge_id=make_edge_id(a.observation_id, b.observation_id, rel),
                            source_observation_id=a.observation_id,
                            target_observation_id=b.observation_id,
                            source_api=a.pymupdf_api,
                            target_api=b.pymupdf_api,
                            relationship=rel,
                            iou=round(iou, 4),
                            source_in_target_ratio=round(a_in_b, 4),
                            target_in_source_ratio=round(b_in_a, 4),
                        )
                    )
                    e_idx += 1

        return edges


# ---------------------------------------------------------------------------
# Visual Artifact Renderer (HTML + separate PNG clips; keeps JSON lightweight)
# ---------------------------------------------------------------------------


def render_reconstructed_html(
    manifest: dict[str, Any],
    spatial_map: dict[str, Any],
    pdf_path: Path,
    out_html: Path,
    html_mode: str = "preferred",
) -> None:
    if html_mode not in {"preferred", "all"}:
        raise ValueError(f"Unsupported html_mode={html_mode!r}; expected 'preferred' or 'all'.")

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

            all_obs = (
                page["to_json_boxes"]
                + page["dict_blocks"]
                + page["image_occurrences"]
                + page["drawing_clusters"]
                + page["tables_found"]
            )
            if html_mode == "all":
                items = all_obs
                policy_note = "all-observations inspection"
            else:
                if page["to_json_boxes"]:
                    items = page["to_json_boxes"]
                    omitted = len(all_obs) - len(items)
                    policy_note = f"preferred-source (to_json_boxes; {omitted} other-API observations in manifest)"
                else:
                    items = all_obs
                    policy_note = "fallback all-API (to_json_boxes empty)"

            cells_by_id = {c["observation_id"]: c for c in page.get("table_cells", [])}
            item_gps = sp["item_grid_positions"]
            table_grids = sp["table_grids"]
            cards: list[str] = []

            for it in items:
                obs_id = it["observation_id"]
                gp = item_gps[obs_id]
                ptype = it["pymupdf_type"]
                meta = it.get("raw_metadata") or {}
                cell_ids = meta.get("table_cell_observation_ids") or []

                if ptype in {"picture", "image", "formula", "drawing_cluster"}:
                    bx0, by0, bx1, by1 = it["observed_bbox"]
                    if bx1 > bx0 and by1 > by0:
                        clip_name = f"p{p_num}_{it['source_identity'].replace(':', '_')}.png"
                        clip_path = clips_dir / clip_name
                        pix = pdf_page.get_pixmap(clip=pymupdf.Rect(*it["observed_bbox"]), dpi=144, alpha=False)
                        pix.save(str(clip_path))
                        rel_src = f"{clips_dir.name}/{clip_name}"
                        body = f'<img class="visual-clip" src="{html.escape(rel_src)}" alt="{html.escape(ptype)}" />'
                    else:
                        body = f'<div class="content">[{html.escape(ptype)}: degenerate bbox]</div>'
                elif ptype == "table" and cell_ids and obs_id in table_grids:
                    tg = table_grids[obs_id]
                    t_cols_css = " ".join(f"{w}fr" for w in (tg.get("col_tracks_pct") or [100.0]))
                    t_rows_css = " ".join("auto" for _ in (tg.get("row_tracks_pct") or [100.0]))
                    seen_bboxes: set[tuple[float, ...]] = set()
                    cell_divs: list[str] = []
                    for c_obs_id in cell_ids:
                        cell = cells_by_id.get(c_obs_id)
                        if not cell:
                            continue
                        cb_key = tuple(round(v, 2) for v in cell["observed_bbox"])
                        if cb_key in seen_bboxes:
                            continue
                        seen_bboxes.add(cb_key)
                        cmeta = cell.get("raw_metadata") or {}
                        cgp = tg["cell_grid_positions"][c_obs_id]
                        cell_text = html.escape(cell.get("text") or "")
                        cell_divs.append(
                            f'<div class="table-cell" '
                            f'data-observation-id="{html.escape(c_obs_id)}" '
                            f'data-uuid="{cell["uuid"]}" '
                            f'data-row="{cmeta.get("row_index")}" '
                            f'data-col="{cmeta.get("col_index")}" '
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

                containment_ok = gp["containment_valid"]
                grid_col_css = gp["grid_column"] if containment_ok else "1 / -1"
                grid_row_css = gp["grid_row"] if containment_ok else "auto"
                warn_cls = "" if containment_ok else " containment-invalid"
                warn_tag = "" if containment_ok else " · [CONTAINMENT INVALID]"

                cards.append(
                    f'<div class="node type-{html.escape(ptype)}{warn_cls}" '
                    f'data-observation-id="{html.escape(obs_id)}" '
                    f'data-uuid="{it["uuid"]}" '
                    f'data-seq="{it["api_sequence"]}" '
                    f'data-pymupdf-api="{html.escape(it["pymupdf_api"])}" '
                    f'data-pymupdf-type="{html.escape(ptype)}" '
                    f'data-source="{html.escape(it["source_identity"])}" '
                    f'data-containment-valid="{str(containment_ok).lower()}" '
                    f'style="grid-column: {grid_col_css}; grid-row: {grid_row_css};">'
                    f'<span class="badge">#{it["api_sequence"]} · {html.escape(ptype)} · {html.escape(it["source_identity"])}{warn_tag}</span>'
                    f'{body}'
                    f'</div>'
                )

            sections.append(
                f'<section class="pdf-page" data-page="{p_num}">'
                f'<h2>Page {p_num} ({len(items)} rendered · {policy_note} · {len(sp["observation_edges"])} edges)</h2>'
                f'<div class="page-grid" style="grid-template-columns: {cols_css}; grid-template-rows: {rows_css};">'
                + "\n".join(cards)
                + "</div></section>"
            )

    doc_html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Raw PyMuPDF Grid ({html.escape(html_mode)}) — {html.escape(Path(manifest["source_pdf"]).name)}</title>
<style>
  body {{ font-family: system-ui, -apple-system, sans-serif; background: #f1f5f9; margin: 24px; color: #0f172a; }}
  .pdf-page {{ background: #fff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 16px; margin-bottom: 28px; max-width: 960px; margin-inline: auto; }}
  .pdf-page h2 {{ margin: 0 0 12px; font-size: 14px; color: #334155; }}
  .page-grid {{ display: grid; gap: 3px; border: 1px dashed #e2e8f0; padding: 6px; }}
  .node {{ border: 1px solid #cbd5e1; border-radius: 4px; padding: 5px 7px; font-size: 12px; background: #f8fafc; overflow-wrap: anywhere; }}
  .containment-invalid {{ border-color: #ef4444; background: #fef2f2; }}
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
        if not token:
            continue
        if "-" in token:
            first, last = map(int, token.split("-", 1))
            if first > last:
                raise ValueError(f"Invalid reversed page range '{token}' (start > end).")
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
    parser.add_argument("--use-ocr", action="store_true", help="Request OCR in Document.to_json()")
    parser.add_argument("--include-raw-payloads", action="store_true", help="Retain full raw PyMuPDF payloads in manifest")
    parser.add_argument("--emit-html", action="store_true", help="Write reconstructed CSS-Grid HTML + PNG clips")
    parser.add_argument("--html-mode", choices=["preferred", "all"], default="preferred", help="HTML view mode")
    args = parser.parse_args()

    if not args.pdf.is_file():
        print(f"File not found: {args.pdf}", file=sys.stderr)
        return 2

    with pymupdf.open(args.pdf) as doc:
        selected = parse_pages(args.pages, doc.page_count) if args.pages.strip() else None

    wrapper = PyMuPDFRawGridWrapper(
        use_layout=not args.no_layout,
        use_ocr=args.use_ocr,
        include_raw_payloads=args.include_raw_payloads,
    )
    manifest, spatial_map = wrapper.extract_document(args.pdf, pages=selected)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = args.output_dir / f"{args.pdf.stem}.layout-manifest.json"
    spatial_path = args.output_dir / f"{args.pdf.stem}.spatial-grid.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    spatial_path.write_text(json.dumps(spatial_map, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Saved manifest: {manifest_path}")
    print(f"Saved spatial grid: {spatial_path}")

    if args.emit_html:
        html_path = args.output_dir / f"{args.pdf.stem}.reconstructed.html"
        render_reconstructed_html(manifest, spatial_map, args.pdf, html_path, html_mode=args.html_mode)
        print(f"Saved HTML: {html_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())