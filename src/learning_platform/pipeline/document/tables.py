"""Table regions from native vector rules (spec §9: tables are emergent).

``find_table_regions`` is the pipeline's own lattice detector: PyMuPDF
``find_tables`` with line-only strategies (text-sniffing strategies
over-segment wrapped text into phantom rows/cols).

Single-row and single-cell lattices are kept — a 1×N quantity row is data,
not furniture. Layout frames (Cornell Big-Ideas|Details ruling, worksheet
frames, page boxes) are excluded structurally, not by size: a frame-scale
region whose inside text is mostly prose is furniture; a frame-scale region
full of stubs is a real full-page data table (A2 p8/p18, GTO ledgers).
Both tests are page-relative fractions — no point sizes, no fixed counts.

Used twice: SEGMENT suppresses ruled rects strictly inside a region (cells
are structure, not figure art); DETECT confirms TABLE blocks against these
regions via the ``FindTablesProvider``.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re

from learning_platform.pipeline.document.profile import (
    TABLE_STUB_MAX_LEN,
    rule_cross_edge,
    table_border_margin,
)

_LOG = logging.getLogger(__name__)

_SENTENCE_RE = re.compile(r"[A-Za-z]{2,}.*\.\s*$")


class _AlignmentTable:
    """Minimal provider projection for an accepted native alignment grid."""

    def __init__(self, bbox, grid: list[list[str]], row_edges: list[float] | None = None) -> None:
        from types import SimpleNamespace

        self.bbox = tuple(float(value) for value in bbox)
        self._grid = [list(row) for row in grid]
        self.row_count = len(self._grid)
        self.column_count = max((len(row) for row in self._grid), default=0)
        x0, y0, x1, y1 = self.bbox
        edges = row_edges or [
            y0 + (y1 - y0) * index / max(self.row_count, 1) for index in range(self.row_count + 1)
        ]
        col_width = (x1 - x0) / max(self.column_count, 1)
        self.rows = []
        self.cells = []
        for row in range(self.row_count):
            row_box = (x0, edges[row], x1, edges[row + 1])
            row_cells = []
            for column in range(self.column_count):
                cell = (
                    x0 + column * col_width,
                    row_box[1],
                    x0 + (column + 1) * col_width,
                    row_box[3],
                )
                row_cells.append(cell)
                self.cells.append(cell)
            self.rows.append(SimpleNamespace(bbox=row_box, cells=row_cells))

    def extract(self) -> list[list[str]]:
        return [list(row) for row in self._grid]


def _is_stub_text(text: str) -> bool:
    """Short, non-sentence text: a label or value, never a paragraph."""
    t = (text or "").strip()
    if not t or len(t) > TABLE_STUB_MAX_LEN:
        return False
    return not bool(_SENTENCE_RE.search(t))


def hugs_all_edges(box: tuple, width: float, height: float) -> bool:
    """True when the box is a page-border frame (all four edges at the rim)."""
    try:
        # This compatibility helper describes page-border contact. Candidate
        # table padding uses local geometry at its call sites.
        mx, my = table_border_margin(width), table_border_margin(height)
    except (TypeError, ValueError):
        return False
    return box[0] <= mx and box[1] <= my and box[2] >= width - mx and box[3] >= height - my


def _native_lines(page) -> list[tuple[str, float, float]]:
    """(text, center-x, center-y) for native text lines, best effort."""
    try:
        blocks = page.get_text("dict").get("blocks", [])
    except Exception:  # noqa: BLE001 — lattice is best-effort
        return []
    out = []
    for b in blocks:
        if b.get("type", 0) != 0:
            continue
        for ln in b.get("lines", []):
            t = "".join(s.get("text", "") for s in ln.get("spans", [])).strip()
            if not t:
                continue
            lb = ln.get("bbox") or [0, 0, 0, 0]
            out.append((t, (lb[0] + lb[2]) / 2.0, (lb[1] + lb[3]) / 2.0))
    return out


def _native_line_boxes(page) -> list[tuple[str, tuple[float, float, float, float]]]:
    """Return native text-line boxes for conservative alignment proposals."""
    try:
        blocks = page.get_text("dict").get("blocks", [])
    except Exception:  # noqa: BLE001 - candidate evidence is best effort
        return []
    out = []
    for block in blocks:
        if block.get("type", 0) != 0:
            continue
        for line in block.get("lines", []):
            text = "".join(str(span.get("text", "")) for span in line.get("spans", [])).strip()
            box = line.get("bbox")
            if not text or not box or len(box) != 4:
                continue
            try:
                out.append((text, tuple(float(value) for value in box)))
            except (TypeError, ValueError):
                continue
    return out


def _alignment_proposal(
    page,
    width: float,
    height: float,
    native_line_boxes: list[tuple[str, tuple[float, float, float, float]]] | None = None,
) -> dict | None:
    """Propose a borderless table from repeated local text alignments.

    This is intentionally a proposal only. Resolution must reconcile it with
    geometry and ownership evidence before it becomes a table region.
    """
    lines = native_line_boxes if native_line_boxes is not None else _native_line_boxes(page)
    if len(lines) < 4 or width <= 0 or height <= 0:
        return None
    heights = sorted(box[3] - box[1] for _, box in lines if box[3] > box[1])
    if not heights:
        return None
    tolerance = max(heights[len(heights) // 2] * 1.5, 2.0)
    centers = sorted((box[0] + box[2]) / 2.0 for _, box in lines)
    clusters: list[list[float]] = []
    for center in centers:
        if not clusters or center - clusters[-1][-1] > tolerance:
            clusters.append([center])
        else:
            clusters[-1].append(center)
    clusters = [cluster for cluster in clusters if len(cluster) >= 2]
    if len(clusters) < 2:
        return None
    selected = [
        (text, box)
        for text, box in lines
        if any(
            abs((box[0] + box[2]) / 2.0 - sum(cluster) / len(cluster)) <= tolerance
            or abs(box[0] - sum(cluster) / len(cluster)) <= tolerance
            for cluster in clusters
        )
    ]
    if len(selected) < 4:
        return None
    row_tolerance = max(heights[len(heights) // 2] * 0.75, 1.0)
    row_clusters: list[list[float]] = []
    for center in sorted((box[1] + box[3]) / 2.0 for _, box in selected):
        if not row_clusters or center - row_clusters[-1][-1] > row_tolerance:
            row_clusters.append([center])
        else:
            row_clusters[-1].append(center)
    if len(row_clusters) < 2:
        return None
    x0 = min(box[0] for _, box in selected)
    y0 = min(box[1] for _, box in selected)
    x1 = max(box[2] for _, box in selected)
    y1 = max(box[3] for _, box in selected)
    if (x1 - x0) <= 0 or (y1 - y0) <= 0:
        return None
    grid = [
        [
            next(
                (
                    text
                    for text, box in selected
                    if abs((box[1] + box[3]) / 2.0 - sum(row) / len(row)) <= row_tolerance
                    and (
                        abs((box[0] + box[2]) / 2.0 - sum(col) / len(col)) <= tolerance
                        or abs(box[0] - sum(col) / len(col)) <= tolerance
                    )
                ),
                "",
            )
            for col in clusters
        ]
        for row in row_clusters
    ]
    logical_grid: list[list[str]] = []
    continuation_origins: list[tuple[int, int]] = []
    logical_groups: list[list[int]] = []
    for visual_index, visual_row in enumerate(grid):
        if (
            logical_grid
            and visual_row
            and visual_row[0]
            and not any(visual_row[1:])
            and logical_grid[-1][0]
        ):
            logical_grid[-1][0] = f"{logical_grid[-1][0]}\n{visual_row[0]}"
            continuation_origins.append((len(logical_grid) - 1, 0))
            logical_groups[-1].append(visual_index)
        else:
            logical_grid.append(list(visual_row))
            logical_groups.append([visual_index])
    visual_centers = [sum(row) / len(row) for row in row_clusters]
    row_edges = [y0]
    for left, right in zip(logical_groups, logical_groups[1:], strict=False):
        row_edges.append((visual_centers[left[-1]] + visual_centers[right[0]]) / 2.0)
    row_edges.append(y1)
    non_sentence = sum(not _is_stub_text(text) for text, _box in selected)
    dense_row_threshold = max(2, (len(logical_grid) + 1) // 2)
    dense_rows = sum(sum(bool(value) for value in row) >= 2 for row in logical_grid)
    supported_columns = sum(
        sum(bool(row[column]) for row in logical_grid) >= dense_row_threshold
        for column in range(len(clusters))
    )
    sufficiently_independent = (
        len(row_clusters) >= 2
        and len(clusters) >= 2
        and dense_rows >= dense_row_threshold
        and supported_columns >= 2
        and non_sentence < len(selected) // 2
    )
    return {
        "candidate_id": (f"text-alignment:{tuple(round(value, 3) for value in (x0, y0, x1, y1))}"),
        "bbox": (x0, y0, x1, y1),
        "rows": len(logical_grid),
        "cols": len(clusters),
        "strategy": "text-alignment",
        "cells": [
            [
                text
                for text, box in selected
                if abs((box[1] + box[3]) / 2.0 - sum(row) / len(row)) <= row_tolerance
                and (
                    abs((box[0] + box[2]) / 2.0 - sum(col) / len(col)) <= tolerance
                    or abs(box[0] - sum(col) / len(col)) <= tolerance
                )
            ]
            for row in row_clusters
            for col in clusters
        ],
        "grid": logical_grid,
        "row_edges": row_edges,
        "visual_rows": len(row_clusters),
        "columns": len(clusters),
        "continuation_origins": continuation_origins,
        "evidence": [
            "repeated-text-column-centers",
            "repeated-text-row-centers",
            "local-text-geometry",
        ],
        "source_methods": ["alignment"],
        "boundary_evidence": [
            *[
                {
                    "axis": "x",
                    "coordinate": sum(cluster) / len(cluster),
                    "start": y0,
                    "end": y1,
                    "kind": "text_gutter",
                    "source_id": None,
                    "confidence": min(1.0, len(cluster) / len(selected)),
                }
                for cluster in clusters
            ],
            *[
                {
                    "axis": "y",
                    "coordinate": sum(row) / len(row),
                    "start": x0,
                    "end": x1,
                    "kind": "row_band",
                    "source_id": None,
                    "confidence": min(1.0, len(row) / len(selected)),
                }
                for row in row_clusters
            ],
        ],
        "confidence": min(1.0, 0.35 + 0.1 * len(clusters) + 0.1 * len(row_clusters)),
        "independent_row_evidence": len(row_clusters) >= 2,
        "independent_column_evidence": len(clusters) >= 2,
        "accepted_alignment": sufficiently_independent,
    }


def _candidate_diagnostic(box, rows, cols, width, height, texts, evidence):
    status, reason, score, reasons = _classify_lattice(
        box,
        rows,
        cols,
        width,
        height,
        texts,
        evidence,
    )
    return {
        "strategy": "native-lines-strict",
        "status": "proposed" if status == "accepted" else status,
        "reason": "ambiguous-frame-or-table" if status == "accepted" else reason,
        "bbox": box,
        "rows": rows,
        "columns": cols,
        "geometry_status": "provider" if width > 0 and height > 0 else "unavailable",
        "evidence": reasons,
        "confidence": score,
        "diagnostics": ["frame-evidence-retained"],
    }


def _classify_lattice(box, rows, cols, width, height, texts, evidence):
    """Classify a candidate from combined evidence, never one veto feature."""
    span_w = (box[2] - box[0]) / width if width else 0.0
    span_h = (box[3] - box[1]) / height if height else 0.0
    score = 0.0
    reasons = list(evidence)
    if rows > 1:
        score += 0.18
        reasons.append("multiple-row-structure")
    if cols > 1:
        score += 0.18
        reasons.append("multiple-column-structure")
    if span_w > 0 and span_h > 0:
        score += min(0.18, 0.09 * span_w + 0.09 * span_h)
    nonempty = [text.strip() for text in texts if text.strip()]
    prose_ratio = 0.0
    if nonempty:
        score += 0.18
        if len(nonempty) >= max(2, rows):
            score += 0.12
        prose_ratio = sum(not _is_stub_text(text) for text in nonempty) / len(nonempty)
        reasons.append("descriptive-cell-content" if prose_ratio else "label-value-cell-content")
        score -= 0.4 * prose_ratio
    if span_w >= 0.5 and span_h >= 0.5:
        reasons.append("large-region-is-supporting-evidence")
        # A large shallow frame carrying many lines is a writing/layout
        # frame, not a compact data table. Keep compact stub-filled frames as
        # candidates; reject only when density or prose supplies the
        # competing structural explanation.
        if rows <= 3 and (prose_ratio > 0.75 or len(nonempty) > max(rows * cols * 10, 20)):
            reasons.append("dense-shallow-frame-content")
            return (
                "rejected",
                "ambiguous-frame-or-table",
                min(score, 1.0),
                list(dict.fromkeys(reasons)),
            )
    status = "accepted" if score >= 0.45 else "proposed"
    reason = "evidence-weighted-table" if status == "accepted" else "ambiguous-frame-or-table"
    return status, reason, min(score, 1.0), list(dict.fromkeys(reasons))


def inspect_table_regions(
    page,
    *,
    raise_errors: bool = False,
    native_line_boxes: list[tuple[str, tuple[float, float, float, float]]] | None = None,
    owner_identity: str = "unknown-source",
    configuration_fingerprint: str = "table-discovery-v1",
    max_candidates: int | None = None,
) -> tuple[list[dict], list[dict]]:
    """Return accepted regions and observations for all table strategies."""
    try:
        width, height = float(page.rect.width), float(page.rect.height)
    except (AttributeError, TypeError, ValueError):
        width = height = 0.0
    geometry_status = "provider" if width > 0 and height > 0 else "unavailable"
    observations: list[dict] = []
    out = []
    try:
        tables = (
            page.find_tables(
                horizontal_strategy="lines_strict",
                vertical_strategy="lines_strict",
                # PyMuPDF 2.x enables layout-backed table detection by default;
                # keep this native-line strategy independent of that provider.
                use_layout=False,
            ).tables
            or []
        )
    except Exception as exc:  # noqa: BLE001 - table finder is optional
        if raise_errors:
            raise
        observations.append(
            {
                "strategy": "native-lines-strict",
                "status": "error",
                "reason": f"provider-error:{type(exc).__name__}",
                "geometry_status": geometry_status,
                "evidence": ["provider-unavailable"],
            }
        )
        tables = []
    if max_candidates is not None and len(tables) > max_candidates:
        return [], [
            {
                "strategy": "native-lines-strict",
                "status": "error",
                "reason": "candidate-admission-resource-refusal",
                "geometry_status": geometry_status,
                "diagnostics": [
                    {
                        "code": "RESOURCE_LIMIT_EXCEEDED",
                        "limit": "max_candidates",
                        "configured": int(max_candidates),
                        "observed": len(tables),
                        "stage": "provider-enumeration-retention",
                        "provider_internal_materialization": True,
                        "recoverable": False,
                    }
                ],
            }
        ]
    # Native text is evidence for every candidate. A page span, row count, or
    # prose ratio is never an independent rejection rule.
    cached_lines: list | None = None
    for t in tables:
        try:
            rows, cols = int(t.row_count), int(t.col_count)
            if rows < 1 or cols < 1:
                observations.append(
                    {
                        "strategy": "native-lines-strict",
                        "status": "rejected",
                        "reason": "invalid-dimensions",
                        "geometry_status": geometry_status,
                    }
                )
                continue
            box = tuple(float(v) for v in t.bbox)
            if hugs_all_edges(box, width, height):
                observations.append(
                    {
                        "strategy": "native-lines-strict",
                        "status": "rejected",
                        "reason": "page-border-frame",
                        "bbox": box,
                        "rows": rows,
                        "columns": cols,
                        "geometry_status": geometry_status,
                        "evidence": ["all-four-page-edges", "structural-frame"],
                        "diagnostics": ["page-border-is-not-table-candidate"],
                    }
                )
                continue
            if cached_lines is None:
                cached_lines = _native_lines(page)
            inside = [
                tx
                for tx, cx, cy in cached_lines
                if box[0] <= cx <= box[2] and box[1] <= cy <= box[3]
            ]
            status, reason, score, evidence = _classify_lattice(
                box,
                rows,
                cols,
                width,
                height,
                inside,
                ["native-horizontal-lines", "native-vertical-lines"],
            )
            region = {
                "bbox": box,
                "rows": rows,
                "cols": cols,
                "table": t,
                "strategy": "native-lines-strict",
                "candidate_id": (f"native-lines-strict:{tuple(round(value, 3) for value in box)}"),
                "boundary_evidence": _table_boundary_evidence(t, box),
                "source_methods": ["native-lines-strict"],
                "evidence": evidence,
                "confidence": score,
            }
            if status == "accepted":
                out.append(region)
            observations.append(
                {
                    "strategy": "native-lines-strict",
                    "status": status,
                    "reason": reason,
                    "bbox": box,
                    "candidate_id": region["candidate_id"],
                    "boundary_evidence": region["boundary_evidence"],
                    "source_methods": region["source_methods"],
                    "rows": rows,
                    "columns": cols,
                    "geometry_status": geometry_status,
                    "evidence": region["evidence"],
                    "confidence": score,
                }
            )
            if status == "accepted" and hugs_all_edges(box, width, height):
                observations.append(
                    _candidate_diagnostic(
                        box,
                        rows,
                        cols,
                        width,
                        height,
                        inside,
                        ["all-four-page-edges", "accepted-native-grid"],
                    )
                )
        except Exception:  # noqa: BLE001 — skip malformed detections
            observations.append(
                {
                    "strategy": "native-lines-strict",
                    "status": "error",
                    "reason": "malformed-provider-candidate",
                    "geometry_status": geometry_status,
                }
            )
            continue
    # Evaluate text and alignment strategies even when a ruled candidate was
    # accepted. A ruled table elsewhere on the page must not suppress a
    # borderless-table proposal.
    try:
        text_tables = (
            page.find_tables(
                vertical_strategy="text",
                horizontal_strategy="text",
                min_words_vertical=3,
                min_words_horizontal=1,
                use_layout=False,
            ).tables
            or []
        )
    except Exception as exc:  # noqa: BLE001 - text proposals are optional
        observations.append(
            {
                "strategy": "text",
                "status": "error",
                "reason": f"provider-error:{type(exc).__name__}",
                "geometry_status": geometry_status,
                "evidence": ["proposal-provider-unavailable"],
            }
        )
        text_tables = []
    if max_candidates is not None and len(tables) + len(text_tables) > max_candidates:
        return [], [
            {
                "strategy": "table-discovery",
                "status": "error",
                "reason": "candidate-admission-resource-refusal",
                "geometry_status": geometry_status,
                "diagnostics": [
                    {
                        "code": "RESOURCE_LIMIT_EXCEEDED",
                        "limit": "max_candidates",
                        "configured": int(max_candidates),
                        "observed": len(tables) + len(text_tables),
                        "stage": "provider-enumeration-retention",
                        "provider_internal_materialization": True,
                        "recoverable": False,
                    }
                ],
            }
        ]
    for table in text_tables:
        try:
            rows, cols = int(table.row_count), int(table.col_count)
            box = tuple(float(value) for value in table.bbox)
        except (AttributeError, TypeError, ValueError):
            observations.append(
                {
                    "strategy": "text",
                    "status": "error",
                    "reason": "malformed-proposal",
                    "geometry_status": geometry_status,
                }
            )
            continue
        if rows < 1 or cols < 1 or box[2] <= box[0] or box[3] <= box[1]:
            observations.append(
                {
                    "strategy": "text",
                    "status": "rejected",
                    "reason": "invalid-proposal",
                    "bbox": box,
                    "rows": rows,
                    "columns": cols,
                    "geometry_status": geometry_status,
                }
            )
            continue
        observations.append(
            {
                "strategy": "text",
                "status": "proposed",
                "reason": "ambiguous-frame-or-table",
                "bbox": box,
                "candidate_id": f"text:{tuple(round(value, 3) for value in box)}",
                "rows": rows,
                "columns": cols,
                "geometry_status": geometry_status,
                "evidence": [
                    "provider-text-strategy",
                    "virtual-aligned-edges",
                    "descriptive-cell-content",
                ],
                "boundary_evidence": _table_boundary_evidence(table, box),
                "confidence": 0.45,
            }
        )
    proposal = _alignment_proposal(page, width, height, native_line_boxes)
    if proposal is not None:
        provider_error = any(item.get("status") == "error" for item in observations)
        try:
            has_vector_drawings = bool(page.get_drawings())
        except Exception:  # noqa: BLE001 — test doubles and providers may omit vectors
            has_vector_drawings = False
        accepted_alignment = (
            bool(proposal.get("accepted_alignment"))
            and not provider_error
            and not tables
            and not has_vector_drawings
        )
        alignment_observation = {
            **proposal,
            "status": "accepted" if accepted_alignment else "proposed",
            "reason": (
                "independent-row-column-evidence"
                if accepted_alignment
                else "borderless-alignment-candidate"
            ),
            "geometry_status": geometry_status,
            "strategy": "text-alignment",
            "source_methods": ["alignment"],
        }
        observations.append(alignment_observation)

        def _overlaps_existing(region: dict) -> bool:
            left = tuple(float(value) for value in proposal["bbox"])
            for existing in out:
                right = tuple(float(value) for value in existing["bbox"])
                ix = max(0.0, min(left[2], right[2]) - max(left[0], right[0]))
                iy = max(0.0, min(left[3], right[3]) - max(left[1], right[1]))
                intersection = ix * iy
                union = (
                    max(0.0, left[2] - left[0]) * max(0.0, left[3] - left[1])
                    + max(0.0, right[2] - right[0]) * max(0.0, right[3] - right[1])
                    - intersection
                )
                if union and intersection / union >= 0.5:
                    return True
            return False

        if accepted_alignment and not _overlaps_existing(proposal):
            out.append(
                {
                    "bbox": proposal["bbox"],
                    "rows": proposal["rows"],
                    "cols": proposal["cols"],
                    "table": _AlignmentTable(
                        proposal["bbox"], proposal["grid"], proposal["row_edges"]
                    ),
                    "strategy": "text-alignment",
                    "candidate_id": proposal["candidate_id"],
                    "boundary_evidence": proposal["boundary_evidence"],
                    "source_methods": ["alignment"],
                    "evidence": proposal["evidence"],
                    "confidence": proposal["confidence"],
                    "continuation_origins": proposal["continuation_origins"],
                }
            )
        # A provider text-grid observation is an independent detector output,
        # not a relabelled alignment observation. Admit it to fusion only when
        # the separate alignment detector has independently established the
        # same borderless region. Otherwise it remains a proposal and the
        # fail-closed reconciliation path preserves the ambiguity.
        if accepted_alignment and not tables:
            for observation in observations:
                if (
                    observation.get("strategy") != "text"
                    or observation.get("status") != "proposed"
                ):
                    continue
                left = tuple(float(value) for value in observation.get("bbox") or ())
                right = tuple(float(value) for value in proposal.get("bbox") or ())
                if len(left) != 4 or len(right) != 4:
                    continue
                ix = max(0.0, min(left[2], right[2]) - max(left[0], right[0]))
                iy = max(0.0, min(left[3], right[3]) - max(left[1], right[1]))
                intersection = ix * iy
                area_left = max(0.0, left[2] - left[0]) * max(0.0, left[3] - left[1])
                area_right = max(0.0, right[2] - right[0]) * max(0.0, right[3] - right[1])
                union = area_left + area_right - intersection
                if union and intersection / union >= 0.5:
                    observation["status"] = "accepted"
                    observation["reason"] = "independent-provider-and-alignment-evidence"
                    observation["source_methods"] = ["text-provider"]
                    # Preserve a provider grid that disagrees on visual row
                    # segmentation as partial column evidence. The alignment
                    # detector owns the independently derived logical rows;
                    # fusion must not silently relabel the provider's count.
                    if int(observation.get("rows", 0) or 0) != int(proposal.get("rows", 0) or 0):
                        observation["rows"] = 0
    # Keep source-level fail-closed evidence when a page resembles an
    # unsupported class but no accepted candidate exists. These observations
    # are diagnostics only; they never create a table region.
    drawing_boxes: list[tuple[float, float, float, float]] = []
    try:
        drawings = list(page.get_drawings() or [])
        drawing_boxes = [
            tuple(float(value) for value in drawing.get("rect"))
            for drawing in drawings
            if drawing.get("rect") is not None
        ]
        nested_scope = any(
            outer != inner
            and outer[0] <= inner[0]
            and outer[1] <= inner[1]
            and outer[2] >= inner[2]
            and outer[3] >= inner[3]
            for outer in drawing_boxes
            for inner in drawing_boxes
        )
    except (AttributeError, TypeError, ValueError):
        nested_scope = False
    if nested_scope:
        observations.append(
            {
                "strategy": "scope-classification",
                "status": "rejected",
                "reason": "nested-table-unsupported",
                "geometry_status": geometry_status,
                "evidence": ["nested-vector-regions"],
            }
        )
    elif drawing_boxes and not any(
        item.get("status") in {"accepted", "proposed", "error"} for item in observations
    ):
        observations.append(
            {
                "strategy": "scope-classification",
                "status": "rejected",
                "reason": "shaded-or-no-stroke-table-unverified",
                "geometry_status": geometry_status,
                "evidence": ["vector-fill-without-independent-grid"],
            }
        )
    elif not any(item.get("status") in {"accepted", "proposed", "error"} for item in observations):
        try:
            has_images = bool(page.get_images(full=True))
            has_text = bool(page.get_text("words") or ())
        except Exception:  # noqa: BLE001 — diagnostics remain best effort
            has_images = has_text = False
        if has_images and not has_text:
            observations.append(
                {
                    "strategy": "scope-classification",
                    "status": "rejected",
                    "reason": "scanned-image-only",
                    "geometry_status": geometry_status,
                    "evidence": ["image-only-source"],
                }
            )
        elif has_text:
            observations.append(
                {
                    "strategy": "scope-classification",
                    "status": "rejected",
                    "reason": "no-independent-table-evidence",
                    "geometry_status": geometry_status,
                    "evidence": ["source-text-without-complete-grid"],
                }
            )
    owner_payload = {
        "source": owner_identity,
        "page": int(getattr(page, "number", 0) or 0) + 1,
        "geometry": [width, height],
        "configuration": configuration_fingerprint,
    }
    owner_id = hashlib.sha256(
        json.dumps(owner_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    for region in out:
        region.setdefault("observation_owner_id", owner_id)
    for observation in observations:
        observation.setdefault("observation_owner_id", owner_id)
    return out, observations


def _table_boundary_evidence(table, box: tuple[float, float, float, float]) -> list[dict]:
    """Extract stable boundary observations from a native table candidate."""
    coordinates: dict[str, set[float]] = {"x": set(), "y": set()}
    for cell in getattr(table, "cells", ()) or ():
        try:
            x0, y0, x1, y1 = (float(value) for value in cell)
        except (TypeError, ValueError, IndexError):
            continue
        coordinates["x"].update((x0, x1))
        coordinates["y"].update((y0, y1))
    evidence: list[dict] = []
    for axis, values in coordinates.items():
        start, end = (box[1], box[3]) if axis == "x" else (box[0], box[2])
        for coordinate in sorted(values):
            evidence.append(
                {
                    "axis": axis,
                    "coordinate": coordinate,
                    "start": start,
                    "end": end,
                    "kind": "lattice",
                    "source_id": "pymupdf.table.cells",
                    "confidence": 1.0,
                }
            )
    return evidence


def find_table_regions(page, *, raise_errors: bool = False) -> list[dict]:
    """Return accepted native regions, preserving compatibility."""
    return inspect_table_regions(page, raise_errors=raise_errors)[0]


def cleaned_cells(region: dict) -> list[list[str]]:
    """Row-major cleaned cell text for a region from ``find_table_regions``."""
    import re

    table = region.get("table")
    if table is None:
        return []
    try:
        raw = table.extract() or []
    except Exception:  # noqa: BLE001 — extraction best effort
        return []
    grid = []
    for row in raw:
        grid.append([re.sub(r"\s+", " ", (c or "")).strip() for c in row])
    # Drop fully-empty border rows the lattice sometimes yields.
    return [r for r in grid if any(c for c in r)]


def _split_at_walls(ln, cells: list, ncols: int) -> list:
    """Split a wall-straddling line into per-column fragments.

    A drawn interior wall is ink-tight: spans strictly on each side
    belong to different cells (Table A quecto row: the ``10^{-30}``
    shares its baseline with the decimals entry but lives in the
    power column). Span centers decide against the live cell boxes;
    ties go left, mirroring the center-in-box order below. A lone
    span whose ink straddles a wall is split at native word boxes
    when a wall falls strictly inside an inter-word gap (Table A
    header ``Prefix Symbol``); anything else single-span stands.
    Fragments are model copies (flags, grid ids, bars
    ride along); only spans/bbox differ.
    """
    spans = list(getattr(ln, "spans", []) or [])
    bounds = []
    for ci, cb in enumerate(list(cells)):
        if ci >= ncols:
            break
        if not isinstance(cb, (tuple, list)) or len(cb) < 4:
            continue
        try:
            bounds.append((ci, float(cb[0]), float(cb[2])))
        except (TypeError, ValueError):
            continue
    if len(bounds) < 2:
        return [ln]
    if len(spans) < 2:
        # Single-span lines carry no center evidence to group by —
        # unless the ink itself straddles a wall inside the span's
        # own word boxes (Table A header ``Prefix Symbol``). Word
        # level split, or the whole line stands.
        try:
            _word = _split_at_word_gaps(ln, spans, bounds)
        except Exception:  # noqa: BLE001 — whole line stands
            _word = None
        return _word or [ln]

    def _col(cx: float) -> int:
        for ci, x0, x1 in bounds:
            if x0 <= cx <= x1:
                return ci
        best, best_d = bounds[0][0], None
        for ci, x0, x1 in bounds:
            d = x0 - cx if cx < x0 else cx - x1
            if best_d is None or d < best_d:
                best, best_d = ci, d
        return best

    # Same-word single vote (authoritative-first attachment): spans
    # sharing one native word (identical provenance + word_id) vote
    # once by their union bbox. A wall through one word is wall
    # through ink, and splitting the word across columns invents a
    # boundary print never drew. word_id -1 (unknown) votes alone,
    # exactly as before. The triple never carries role meaning: base
    # and affix share a word but not a role, so roles still come from
    # geometry alone.
    def _triple(s):
        try:
            _wid = int(getattr(s, "word_id", -1))
        except (TypeError, ValueError):
            return None
        if _wid is None or _wid < 0:
            return None
        try:
            _pv = getattr(s, "provenance", None)
            return (int(_pv.block_index), int(_pv.line_index), _wid)
        except (TypeError, ValueError, AttributeError):
            return None

    _units: list[list] = []
    _by_triple: dict = {}
    for s in spans:
        _k = _triple(s)
        if _k is None:
            _units.append([s])
        elif _k in _by_triple:
            _by_triple[_k].append(s)
        else:
            _by_triple[_k] = [s]
            _units.append(_by_triple[_k])
    groups: dict[int, list] = {}
    for _u in _units:
        try:
            _ux0 = min(float(s.bbox[0]) for s in _u)
            _ux1 = max(float(s.bbox[2]) for s in _u)
            _cx = (_ux0 + _ux1) / 2.0
        except (TypeError, IndexError, AttributeError, ValueError):
            continue
        groups.setdefault(_col(_cx), []).extend(_u)
    if len(groups) >= 2:
        # Refine straddling single-span groups at word gaps: a group
        # holding one span whose ink crosses a wall (Table A header
        # ``Prefix Symbol`` riding with ``Factor``) splits the same
        # way a lone straddler does. Groups that do not straddle, or
        # straddle through ink, stand exactly as grouped above.
        for _ci in list(groups):
            if len(groups[_ci]) != 1:
                continue
            _src_sp = groups[_ci][0]
            try:
                _pieces = _word_slice_pieces(_src_sp, bounds)
            except Exception:  # noqa: BLE001 — group stands
                _pieces = None
            if not _pieces:
                continue
            _new = []
            _ok = True
            for _ptx, _pbx in _pieces:
                try:
                    _pcx = (float(_pbx[0]) + float(_pbx[2])) / 2.0
                    # Slices keep word_id -1 (unknown): word identity
                    # is claimed only for whole spans, never for parts.
                    _ns = _src_sp.model_copy(
                        update={
                            "text": _ptx,
                            "bbox": tuple(float(v) for v in _pbx),
                            "word_id": -1,
                        }
                    )
                except (TypeError, ValueError, IndexError, AttributeError):
                    _ok = False
                    break
                _new.append((_pcx, _ns))
            if not _ok or not _new:
                continue
            del groups[_ci]
            for _pcx, _ns in _new:
                groups.setdefault(_col(_pcx), []).append(_ns)
    if len(groups) < 2:
        return [ln]
    frags = []
    for ci in sorted(groups):
        g = groups[ci]
        xs = [float(s.bbox[0]) for s in g] + [float(s.bbox[2]) for s in g]
        ys = [float(s.bbox[1]) for s in g] + [float(s.bbox[3]) for s in g]
        try:
            frags.append(
                ln.model_copy(
                    update={
                        "spans": g,
                        "bbox": (min(xs), min(ys), max(xs), max(ys)),
                    }
                )
            )
        except Exception:  # noqa: BLE001 — keep the whole line, never drop
            return [ln]
    return frags or [ln]


def _word_slice_pieces(span, bounds: list) -> list | None:
    """Partition one span's text at native inter-word gaps.

    Pure geometry: returns [(text, bbox)] pieces, or None on any
    veto. A drawn interior wall is ink-tight, so a wall strictly
    inside an inter-word gap is a column boundary the words already
    honor. All-or-nothing, no thresholds:
    - the span's native word boxes align 1:1 with its text runs and
      arrive x-ordered (else the cut point is unknowable — veto);
    - the span strictly straddles >=1 interior wall, and EVERY such
      wall falls strictly inside a distinct inter-word gap (a wall
      through ink, or two walls in one gap, vetoes the split);
    - every piece holds >=1 word.
    Slices partition the original text exactly (concatenation equals
    the source) with native word-box bboxes; the ledger reconciles
    them by that exact partition.
    """
    try:
        _tx = str(span.text or "")
        _boxes = []
        for _w in span.word_boxes or []:
            try:
                _wv = list(_w)
            except TypeError:
                return None
            if len(_wv) == 5:
                _wv = _wv[1:]
            if len(_wv) != 4:
                return None
            try:
                _boxes.append(tuple(float(v) for v in _wv))
            except (TypeError, ValueError):
                return None
        if len(_boxes) < 2:
            return None
        _runs = [(m.start(), m.end()) for m in re.finditer(r"\S+", _tx)]
        if len(_runs) != len(_boxes):
            return None
        for _a, _b in zip(_boxes, _boxes[1:]):
            if not (_a[0] <= _b[0]):
                return None  # unordered boxes: unalignable
        try:
            _sx0 = float(span.bbox[0])
            _sx1 = float(span.bbox[2])
        except (TypeError, ValueError, IndexError, AttributeError):
            return None
        if not (_sx1 > _sx0):
            return None
        _edges = sorted({float(x) for _, x0, x1 in bounds for x in (x0, x1)})
        if len(_edges) < 2:
            return None
        _lo, _hi = min(_edges[0], _edges[-1]), max(_edges[0], _edges[-1])
        _walls = sorted(
            {x for _ci, x0, x1 in bounds for x in (x0, x1) if _lo < x < _hi and _sx0 < x < _sx1}
        )
    except (TypeError, ValueError, IndexError, AttributeError):
        return None
    if not _walls:
        return None
    try:
        _cuts = []
        for _wx in _walls:
            _k = None
            for _i in range(len(_boxes) - 1):
                if _boxes[_i][2] < _wx < _boxes[_i + 1][0]:
                    _k = _i
                    break
            if _k is None or _k in _cuts:
                return None
            _cuts.append(_k)
        _cuts.sort()
        _bounds_idx = [0] + [c + 1 for c in _cuts] + [len(_runs)]
        _offs = sorted({_runs[b - 1][1] for b in _bounds_idx[1:-1]})
        if len(_offs) != len(_cuts):
            return None
        _edges_tx = [0] + _offs + [len(_tx)]
        pieces = []
        for _j in range(len(_edges_tx) - 1):
            _wb = _boxes[_bounds_idx[_j] : _bounds_idx[_j + 1]]
            _fx0 = min(b[0] for b in _wb)
            _fx1 = max(b[2] for b in _wb)
            _fy0 = min(b[1] for b in _wb)
            _fy1 = max(b[3] for b in _wb)
            if not (_fx1 > _fx0 and _fy1 > _fy0):
                return None
            pieces.append((_tx[_edges_tx[_j] : _edges_tx[_j + 1]], (_fx0, _fy0, _fx1, _fy1)))
        return pieces if len(pieces) >= 2 else None
    except (TypeError, ValueError, IndexError, AttributeError):
        return None


def _split_at_word_gaps(ln, spans: list, bounds: list) -> list | None:
    """Split a single-span wall-straddler into per-column fragments.

    Thin wrapper over :func:`_word_slice_pieces`: slices partition
    the original span (same characters, native boxes) and ride in
    fresh line fragments; the ledger reconciles them by exact text
    partition, so ink conservation never depends on object identity
    surviving the cut. Returns fragments, or None when the line
    must stand whole.
    """
    if len(spans) != 1:
        return None
    try:
        _pieces = _word_slice_pieces(spans[0], bounds)
    except Exception:  # noqa: BLE001 — whole line stands
        return None
    if not _pieces:
        return None
    try:
        frags = []
        for _ptx, _pbx in _pieces:
            # Slices keep word_id -1 (unknown) by construction: a
            # piece may cover several words, and word identity is
            # claimed only for whole spans, never for parts.
            _ns = spans[0].model_copy(
                update={
                    "text": _ptx,
                    "bbox": tuple(float(v) for v in _pbx),
                    "word_id": -1,
                }
            )
            frags.append(
                ln.model_copy(
                    update={
                        "spans": [_ns],
                        "bbox": tuple(float(v) for v in _pbx),
                    }
                )
            )
    except Exception:  # noqa: BLE001 — keep the whole line
        return None
    return frags if len(frags) >= 2 else None


def _rect_row_levels(page, region_bbox) -> list:
    """Row-boundary y-levels from rect-drawn ruling inside a region.

    The line-strategy lattice is blind to rect ink, so a rect-ruled
    band can arrive taller than print. A lattice band splits only on
    an end-to-end horizontal rule: a horizontal rect (width >= height
    -- orientation, never size) spanning the region within its own
    edge fraction, one level at its own vertical center. Vertical
    rects are columns, never row cuts; short fragmented ticks never
    cut lattice bands either -- their venue is tick-pair and
    line-geometry banding, not lattice subdivision. Midpoint must sit
    in the region; spanning and coincidence use the runs' own
    thickness. No points, no counts, no knowledge of any particular
    table.
    """
    try:
        _rx0, _ry0, _rx1, _ry1 = (float(v) for v in region_bbox)
    except (TypeError, ValueError):
        return []
    if _rx1 <= _rx0 or _ry1 <= _ry0:
        return []
    try:
        drawings = page.get_drawings()
    except Exception:  # noqa: BLE001 -- no vector layer
        return []
    _tol_edge = max(rule_cross_edge(_rx1 - _rx0), 0.1)
    _ys: list = []
    try:
        for _d in drawings or []:
            try:
                _items = _d.get("items", []) or []
            except (AttributeError, TypeError):
                continue
            for _it in _items:
                if not _it or _it[0] != "re" or len(_it) < 2:
                    continue
                try:
                    _rr = _it[1]
                    _ax0, _ay0 = float(_rr.x0), float(_rr.y0)
                    _ax1, _ay1 = float(_rr.x1), float(_rr.y1)
                except (AttributeError, TypeError, ValueError):
                    continue
                if _ax1 <= _ax0 or _ay1 <= _ay0:
                    continue
                if (_ax1 - _ax0) < (_ay1 - _ay0):
                    continue  # vertical: column ink, never a row cut
                if not (_rx0 <= (_ax0 + _ax1) / 2.0 <= _rx1):
                    continue
                _my = (_ay0 + _ay1) / 2.0
                if not (_ry0 <= _my <= _ry1):
                    continue
                if not (_ax0 <= _rx0 + _tol_edge and _ax1 >= _rx1 - _tol_edge):
                    continue  # fragmented tick: no lattice cut
                if _ay0 <= _ry0 + _tol_edge and _ay1 >= _ry1 - _tol_edge:
                    continue  # region frame, never an interior cut:
                    # the frame spans end-to-end by definition, so its
                    # own midpoint would otherwise cut the region in
                    # half (phantom row in the ruling gap)
                if _ay0 <= _ry0 <= _ay1 or _ay0 <= _ry1 <= _ay1:
                    continue  # border-coinciding rect: its ink straddles
                    # the region edge, so it is frame/border, never an
                    # interior divider (own thickness, no thresholds).
                _th = max(min(_ax1 - _ax0, _ay1 - _ay0), 0.0)
                _ys.append((_my, _th))
    except Exception:  # noqa: BLE001 -- strokes alone still rule
        pass
    _ys.sort()
    levels: list = []
    for _y, _th in _ys:
        if _y is None:
            continue
        if levels and abs(_y - levels[-1]) <= max(_th, 0.0):
            continue
        levels.append(_y)
    return levels


def _line_roles(ln) -> tuple:
    """(all_script, has_base) over non-empty spans; empty lines are neither."""
    try:
        spans = [s for s in (ln.spans or []) if str(getattr(s, "text", ""))]
    except (TypeError, AttributeError):
        return (False, False)
    if not spans:
        return (False, False)
    try:
        roles = [str(getattr(s, "script_role", "none") or "none") for s in spans]
    except (TypeError, AttributeError):
        return (False, False)
    return (all(r in ("sub", "super") for r in roles), any(r == "none" for r in roles))


def _shared_band(a, b) -> bool:
    """Same visual row: y-ranges strictly overlap (own heights only)."""
    try:
        _, ay0, _, ay1 = (float(v) for v in a.bbox)
        _, by0, _, by1 = (float(v) for v in b.bbox)
    except (TypeError, ValueError, IndexError, AttributeError):
        return False
    return min(ay1, by1) - max(ay0, by0) > 0


def _x_touch(a, b) -> bool:
    """Side-by-side within the pair's own height (charges sit adjacent)."""
    try:
        ax0, _, ax1, _ = (float(v) for v in a.bbox)
        bx0, _, bx1, _ = (float(v) for v in b.bbox)
        ah = float(a.bbox[3]) - float(a.bbox[1])
        bh = float(b.bbox[3]) - float(b.bbox[1])
    except (TypeError, ValueError, IndexError, AttributeError):
        return False
    if min(ah, bh) <= 0:
        return False
    return max(bx0 - ax1, ax0 - bx1, 0.0) <= min(ah, bh)


def _frag_before(fbox, sbox) -> bool:
    """Frag block reads before a placed span: x decides in-band, y decides stacked.

    Same-band neighbors (y-overlap at least half the smaller height)
    read left-to-right; x-touching but stacked neighbors (a charge
    grazing its base's top, a subscript under its superscript) read
    top-down. Exact edge tests only; the half-height band cut is the
    pair's own geometry. A strictly separated pair falls back to x.
    """
    try:
        fx0, fy0, fx1, fy1 = (float(v) for v in fbox)
        sx0, sy0, sx1, sy1 = (float(v) for v in sbox)
    except (TypeError, ValueError, IndexError):
        return False
    fh, sh = fy1 - fy0, sy1 - sy0
    if min(fh, sh) <= 0:
        return False
    if max(sx0 - fx1, fx0 - sx1, 0.0) > min(fh, sh):
        return fx1 <= sx0
    if min(fy1, sy1) - max(fy0, sy0) >= min(fh, sh) / 2.0:
        if fx1 <= sx0:
            return True
        if fx0 >= sx1:
            return False
        if fy0 < sy0:
            return True
        if fy0 > sy0:
            return False
        return fx0 < sx0
    if fy0 < sy0:
        return True
    if fy0 > sy0:
        return False
    return fx0 < sx0


def join_script_fragments(cell_lines: list) -> list:
    """Merge extraction-split script fragments back into their base line.

    A raised/lowered script span can arrive as its own native line when
    its displacement trips extraction grouping (S2O3 vs 2-, NO2 vs -),
    while siblings stay whole (Ba2+) — same chemistry, two atom shapes.
    The fence then holds a charge on its own line, y0-sorted ahead of
    its base. Within one already-fenced cell, a pair merges only when
    all three hold: shared row band (strict y-overlap — a true second
    visual row is disjoint and never fires), x-touching within the
    pair's own height, and role asymmetry (one side all-script with
    non-empty text, the other carrying base; bar/rule lines qualify
    for neither side). A bar-bound line never merges — a vinculum
    means fraction assembly owns the ink. The fragment block
    inserts at its own x-slot among the base spans (in-band
    neighbors read left-to-right, stacked ones top-down), so a
    charge anchors to the symbol it sits over instead of a line
    end; native span order is never touched. Bbox unions; stamps
    and flags ride from the base side via
    model_copy — inputs are never mutated (they are shared with flow
    accounting). Iterate to fixpoint; span/ink count unchanged, only
    atom boundaries move. No sizes, counts, or per-table knowledge.
    """
    lns = list(cell_lines or [])
    if len(lns) < 2:
        return lns
    while True:
        merged_any = False
        for _i in range(len(lns)):
            for _j in range(len(lns)):
                if _i == _j:
                    continue
                _a, _b = lns[_i], lns[_j]
                _ra, _rb = _line_roles(_a), _line_roles(_b)
                if _ra[0] and _rb[1]:
                    _frag, _base, _fi, _bi = _a, _b, _i, _j
                elif _rb[0] and _ra[1]:
                    _frag, _base, _fi, _bi = _b, _a, _j, _i
                else:
                    continue
                if getattr(_a, "bars", None) or getattr(_b, "bars", None):
                    continue  # vinculum-bound: fraction assembly owns it
                if not (_shared_band(_frag, _base) and _x_touch(_frag, _base)):
                    continue
                try:
                    _fspans = list(_frag.spans or [])
                    _bspans = list(_base.spans or [])
                    if not _fspans or not _bspans:
                        continue
                    _fx0, _fy0, _fx1, _fy1 = (float(v) for v in _frag.bbox)
                    _bx0, _by0, _bx1, _by1 = (float(v) for v in _base.bbox)
                    # Anchor at the frag's own x-slot among the base
                    # spans (never reorder placed spans — insertion
                    # only), so a charge lands on the symbol it sits
                    # over instead of a line end.
                    _fbox = (_fx0, _fy0, _fx1, _fy1)
                    _pooled = list(_bspans)
                    for _k, _s in enumerate(_pooled):
                        if _frag_before(_fbox, getattr(_s, "bbox", ())):
                            _pooled[_k:_k] = _fspans
                            break
                    else:
                        _pooled.extend(_fspans)
                    _union = (min(_fx0, _bx0), min(_fy0, _by0), max(_fx1, _bx1), max(_fy1, _by1))
                    _merged = _base.model_copy(update={"spans": _pooled, "bbox": _union})
                except Exception:  # noqa: BLE001 — keep the split lines
                    continue
                lns[_bi] = _merged
                del lns[_fi]
                merged_any = True
                break
            if merged_any:
                break
        if not merged_any:
            return lns


def assign_cells(region: dict, lines: list, page=None) -> tuple | None:
    """Assign native lines to lattice cells; None when nothing assigns.

    Ownership is cell geography, nothing else: a line belongs to the
    cell containing its center (center-in-box). A center exactly on a
    wall or outside every cell should not happen; when it does, the
    majority-area cell wins, and a line with no overlap at all stays
    unassigned (kept in flow — dropping is worse than duplicating).
    No style, font, size, or neighbor votes anywhere in this decision.
    Returns (grid, line_grid, done) where grid is the full text
    grid (empty strings for empty cells), line_grid the parallel per-cell
    Line lists (the fence: a cell owns exactly the lines inside its
    box), and done is the list of assigned lines; None if no line
    assigns. Full-width rows are never split (same boundary-crosser
    rule matrixed grids use); spanning records are computed separately
    by :func:`spanning_rows` so this contract never changes.

    Stacked baselines inside one tall ruled cell keep newline
    separation (one visual line per row of text, never mashed): ink
    and order preserved 1:1, no structure invented. Ruled ink on a
    perimeter assigns like any ink — same center test, no exception.
    """
    table = region.get("table")
    if table is None:
        return None
    try:
        rows = list(table.rows or [])
        if not rows:
            return None
        ncols = max(len(r.cells) for r in rows)
    except Exception:  # noqa: BLE001
        return None

    # Rect-ruled sub-rows: the line-strategy lattice is blind to rect
    # ink, so rect-ruled tables arrive with a handful of rows for
    # dozens of printed bands. Levels strictly inside a lattice row
    # split it; sub-rows inherit the parent's column boxes (dividers
    # run full height in a ruled grid). Agreement is a no-op — levels
    # landing on row edges split nothing. Page is optional: without
    # it the lattice stands as detected.
    #
    # Tightest-band homing (shared helper below): overlapping row
    # bands (a full-span shadow row plus real ruled sub-rows) home a
    # line to the smallest band containing its center, never the
    # first match — first-match starves real sub-rows of their ink
    # (Table A UNIT SYMBOLS rows 1-3: interior H rules + detector
    # boxes, emptied by the shadow row above them). Ties keep first
    # order, so disjoint bands behave exactly as before.
    def _tightest(rows, cy):
        _best = None
        for _i, _r in enumerate(rows):
            try:
                _b = _r.bbox
                _y0, _y1 = float(_b[1]), float(_b[3])
            except (TypeError, ValueError, IndexError, AttributeError):
                continue
            if not (_y0 <= cy <= _y1):
                continue
            _h = _y1 - _y0
            if _best is None or _h < _best[1] or (_h == _best[1] and _i < _best[0]):
                _best = (_i, _h)
        return None if _best is None else _best[0]

    _split_happened = False
    if page is not None:
        try:
            from types import SimpleNamespace as _NS

            _rb = region.get("bbox", ()) if isinstance(region, dict) else ()
            _rlv = _rect_row_levels(page, _rb)
        except Exception:  # noqa: BLE001 — lattice stands
            _rlv = []
        if _rlv:
            _sub: list = []
            for _r in rows:
                try:
                    _rbb = _r.bbox
                    _rt0, _rt1 = float(_rbb[1]), float(_rbb[3])
                    _rcells = list(_r.cells)
                except (TypeError, ValueError, IndexError, AttributeError):
                    _sub.append(_r)
                    continue
                _cuts = sorted({float(_y) for _y in _rlv if _rt0 < float(_y) < _rt1})
                if not _cuts:
                    _sub.append(_r)
                    continue
                _edges = [_rt0] + _cuts + [_rt1]
                for _k in range(len(_edges) - 1):
                    try:
                        _cb = [tuple(float(v) for v in _cb) for _cb in _rcells]
                    except (TypeError, ValueError):
                        _cb = list(_rcells)
                    _sub.append(
                        _NS(bbox=(_rbb[0], _edges[_k], _rbb[2], _edges[_k + 1]), cells=_cb)
                    )
            if len(_sub) > len(rows):
                rows = _sub
                _split_happened = True
    grid: list[list[list[str]]] = [[[] for _ in range(ncols)] for _ in rows]
    line_grid: list[list[list]] = [[[] for _ in range(ncols)] for _ in rows]
    done: list = []
    assigned_any = False
    for ln in lines:
        lb = ln.bbox
        area = max((lb[2] - lb[0]) * (lb[3] - lb[1]), 0.0)
        if area <= 0:
            continue
        # Wall-tight split first: a line straddling a drawn interior
        # wall carries ink for both sides; each side homes by its own
        # center below. The original counts as done when any fragment
        # assigns, so flow removal is unchanged (no copies ever).
        try:
            _cy0 = (lb[1] + lb[3]) / 2.0
            _srow = rows[_tightest(rows, _cy0)]
            # Full-width lines span: a line covering the row end to end
            # is one spanning cell, never per-column fragments (same
            # boundary-crosser rule matrixed grids use). Row extent, edge
            # fraction — generic geometry, no content test.
            try:
                _rwx0 = float(_srow.bbox[0])
                _rwx1 = float(_srow.bbox[2])
                _rtol = rule_cross_edge(max(_rwx1 - _rwx0, 0.0))
                _full = (
                    ncols > 1 and float(lb[0]) <= _rwx0 + _rtol and float(lb[2]) >= _rwx1 - _rtol
                )
            except (TypeError, ValueError, IndexError):
                _full = False
            if _full:
                _frags = [ln]
            else:
                _frags = _split_at_walls(ln, list(_srow.cells), ncols)
        except Exception:  # noqa: BLE001 — no split, existing path
            _frags = [ln]
        for _item in _frags:
            _src = ln
            lb = _item.bbox
            area = max((lb[2] - lb[0]) * (lb[3] - lb[1]), 0.0)
            if area <= 0:
                continue
            cx, cy = (lb[0] + lb[2]) / 2.0, (lb[1] + lb[3]) / 2.0
            home = None
            # Tightest band first, detection order on ties: disjoint
            # bands behave exactly as before; overlapping bands serve
            # the smallest container, never the first match.
            _cand = []
            for _ri, _r in enumerate(rows):
                try:
                    _rb = _r.bbox
                    _in = _rb[1] <= cy <= _rb[3]
                    _h = float(_rb[3]) - float(_rb[1])
                except (TypeError, ValueError, IndexError, AttributeError):
                    continue
                if _in:
                    _cand.append((_h, _ri, _r))
            _cand.sort(key=lambda t: (t[0], t[1]))
            for _h, ri, r in _cand:
                rb = r.bbox
                for ci, cb in enumerate(list(r.cells)):
                    if ci >= ncols:
                        break
                    if not isinstance(cb, (tuple, list)) or len(cb) < 4:
                        continue  # spanned/empty slot
                    if cb[0] <= cx <= cb[2]:
                        home = (ri, min(ci, ncols - 1))
                        break
                if home is not None:
                    break
            if home is None:
                # Should not happen (center outside every cell):
                # majority area wins; no overlap at all stays
                # unassigned.
                best = None
                for ri, r in enumerate(rows):
                    rb = r.bbox
                    iy0, iy1 = max(lb[1], rb[1]), min(lb[3], rb[3])
                    if iy1 - iy0 <= 0:
                        continue
                    for ci, cb in enumerate(list(r.cells)):
                        if ci >= ncols:
                            break
                        if not isinstance(cb, (tuple, list)) or len(cb) < 4:
                            continue
                        ix0, ix1 = max(lb[0], cb[0]), min(lb[2], cb[2])
                        ov = max(ix1 - ix0, 0.0) * (iy1 - iy0)
                        if best is None or ov > best[0]:
                            best = (ov, ri, min(ci, ncols - 1))
                if best is not None and best[0] > 0:
                    home = (best[1], best[2])
            if home is not None:
                grid[home[0]][home[1]].append(_item.text.strip())
                line_grid[home[0]][home[1]].append(_item)
                if _src not in done:
                    done.append(_src)
                assigned_any = True
    # Reading order inside a cell follows print baselines: lines
    # whose y-ranges overlap share a band and keep segment order
    # (raised script lines belong to their base — y0-sorting would
    # promote exponents above what they annotate). Disjoint bands
    # order top-first. Both grids reorder together so strings and
    # lines never diverge. Exact overlap tests only, no tolerance.
    for _ri, _row in enumerate(line_grid):
        for _ci, _lns in enumerate(_row):
            if len(_lns) < 2:
                continue
            _rep = list(range(len(_lns)))
            for _a in range(len(_lns)):
                for _bb in range(_a + 1, len(_lns)):
                    _ab, _cb = _lns[_a].bbox, _lns[_bb].bbox
                    if _ab[1] <= _cb[3] and _cb[1] <= _ab[3]:
                        _ra, _rb = _rep[_a], _rep[_bb]
                        while _rep[_ra] != _ra:
                            _ra = _rep[_ra]
                        while _rep[_rb] != _rb:
                            _rb = _rep[_rb]
                        if _ra != _rb:
                            _rep[_rb] = _ra
            _canon = []
            for _k in range(len(_lns)):
                _r = _rep[_k]
                while _rep[_r] != _r:
                    _r = _rep[_r]
                _canon.append(_r)
            _roots = {}
            for _k, _r in enumerate(_canon):
                _roots.setdefault(_r, []).append(_k)
            _band_top = {}
            for _r, _ks in _roots.items():
                _top = _lns[_ks[0]].bbox[1]
                for _k in _ks[1:]:
                    _y = _lns[_k].bbox[1]
                    if _y < _top:
                        _top = _y
                _band_top[_r] = _top
            _band_rank = {}
            for _rnk, _r in enumerate(sorted(_roots, key=_band_top.__getitem__)):
                _band_rank[_r] = _rnk
            _keys = [(_band_rank[_r], _k) for _k, _r in enumerate(_canon)]
            _ord = sorted(range(len(_lns)), key=_keys.__getitem__)
            line_grid[_ri][_ci] = [_lns[k] for k in _ord]
            _txt = grid[_ri][_ci]
            if len(_txt) == len(_ord):
                grid[_ri][_ci] = [_txt[k] for k in _ord]
    # Script-fragment join: extraction can split a raised/lowered
    # script into its own line inside an otherwise correct cell
    # (S2O3 vs 2-). Geography is decided — merge within the fence only,
    # then rebuild the parallel text grid from the fenced lines so
    # strings and lines never diverge (identical for unmerged cells).
    for _ri, _row in enumerate(line_grid):
        for _ci, _lns in enumerate(_row):
            if len(_lns) < 2:
                continue
            try:
                _joined = join_script_fragments(_lns)
            except Exception:  # noqa: BLE001 — keep the split lines
                continue
            if len(_joined) == len(_lns) and all(_m is _l for _m, _l in zip(_joined, _lns)):
                continue
            line_grid[_ri][_ci] = _joined
            grid[_ri][_ci] = [_ln.text.strip() for _ln in _joined]
    # Subdivision chrome: splitting can strand empty edge bands (frame
    # borders, outer rules) with no ink. Trim leading/trailing empties
    # only when subdivision actually split rows — agreement is a no-op
    # and untouched tables keep every lattice row, empty or not.
    # Interior bands stay as subdivided (each rect yields one level,
    # so no double-count slivers can exist to clean up).
    if _split_happened:
        while len(grid) > 1 and not any(line_grid[0]):
            grid.pop(0)
            line_grid.pop(0)
        while len(grid) > 1 and not any(line_grid[-1]):
            grid.pop()
            line_grid.pop()
        if not grid:
            return None

    # Phantom-row collapse (independent of subdivision): a leading or
    # trailing row that can never fill is not a row. Unfillable means
    # no fenced lines AND a band shadowed by earlier bands: first-match
    # homing (above) always serves the earlier row, so ink can never
    # land here. Boxes alone do not save it (partial boxes on a
    # shadowed band still home nowhere); disjoint bands always stay
    # (their emptiness needs ruling evidence, a compare-stage judgment,
    # not a fold decision). Rows, grid, and line_grid stay parallel.
    def _band(_i):
        try:
            _rb = rows[_i].bbox
            _b = (float(_rb[1]), float(_rb[3]))
            return _b if _b[1] > _b[0] else None
        except (IndexError, AttributeError, TypeError, ValueError):
            return None

    def _row_holds(_ri):
        _i = _ri if _ri >= 0 else len(grid) + _ri
        if _i < 0 or _i >= len(grid):
            return False
        try:
            if any(line_grid[_i]):
                return True
        except (IndexError, TypeError):
            return False
        _b = _band(_i)
        if _b is None:
            return False
        for _y in (_b[0], (_b[0] + _b[1]) / 2.0, _b[1]):
            _hit = False
            for _k in range(_i):
                _kb = _band(_k)
                if _kb is not None and _kb[0] <= _y <= _kb[1]:
                    _hit = True
                    break
            if not _hit:
                return True  # some y escapes all earlier bands: fillable
        return False  # fully shadowed and inkless: phantom

    while len(grid) > 1 and not _row_holds(0):
        grid.pop(0)
        line_grid.pop(0)
        rows.pop(0)
    while len(grid) > 1 and not _row_holds(-1):
        grid.pop()
        line_grid.pop()
        rows.pop()
    if not grid:
        return None
    if not assigned_any:
        return None
    return ([["\n".join(cell).strip() for cell in row] for row in grid], line_grid, done)


def spanning_rows(table, grid: list, line_grid: list) -> list:
    """Spanning rows for a lattice table: (row, 0, width) entries.

    A row whose every assigned line spans its full row width is one
    spanning cell, never per-column fragments — the same
    boundary-crosser rule matrixed grids use. Sole-content rows only;
    mixed rows keep center assignment. Row extent + edge fraction, the
    same idiom as the wall splitter above. Moves spanning lines to
    column 0 (top-first on ties) and clears the covered cells in place.
    Separate from :func:`assign_cells` so that contract never changes.
    """
    try:
        rows = list(table.rows or [])
        ncols = max((len(r) for r in grid), default=0)
    except (TypeError, AttributeError):
        return []
    if ncols < 2:
        return []
    spans: list[tuple[int, int, int]] = []
    for _ri in range(min(len(rows), len(grid))):
        try:
            _rb = rows[_ri].bbox
            _rx0, _rx1 = float(_rb[0]), float(_rb[2])
        except (TypeError, ValueError, IndexError, AttributeError):
            continue
        if _rx1 <= _rx0:
            continue
        _rtol = rule_cross_edge(_rx1 - _rx0)
        try:
            _rlines = [ln for _brow in (line_grid[_ri] or []) for ln in (_brow or [])]
        except (TypeError, IndexError):
            continue
        if not _rlines:
            continue
        try:
            _all_full = all(
                float(ln.bbox[0]) <= _rx0 + _rtol and float(ln.bbox[2]) >= _rx1 - _rtol
                for ln in _rlines
            )
        except (TypeError, ValueError, IndexError):
            continue
        if not _all_full:
            continue
        spans.append((_ri, 0, ncols))
        _pairs: list = []
        for _ci in range(ncols):
            try:
                _lns = list(line_grid[_ri][_ci])
            except (TypeError, IndexError):
                continue
            try:
                _old = grid[_ri][_ci]
            except (TypeError, IndexError):
                _old = ""
            _old_txt = _old if isinstance(_old, str) else "\n".join(str(x) for x in (_old or []))
            grid[_ri][_ci] = []
            line_grid[_ri][_ci] = []
            if not _lns and _old_txt.strip():
                # Text without fenced lines (defensive; the fence is
                # 1:1 with grid text by construction). Never dropped.
                _pairs.append((0.0, _old_txt.strip(), None))
                continue
            for _ln in _lns:
                try:
                    _y0 = float(_ln.bbox[1])
                except (TypeError, ValueError, IndexError, AttributeError):
                    _y0 = 0.0
                try:
                    _t = _ln.text.strip()
                except AttributeError:
                    _t = ""
                _pairs.append((_y0, _t, _ln))
        _pairs.sort(key=lambda p: p[0])
        grid[_ri][0] = "\n".join(_t for _, _t, _ in _pairs).strip()
        line_grid[_ri][0] = [_ln for _, _, _ln in _pairs if _ln is not None]
    return spans


def tall_cell_spans(table, grid: list, line_grid: list, page=None) -> list:
    """Vertical spans for tall unruled cells: (row, col, height) entries.

    Print sometimes draws one tall cell where the lattice holds a
    column of section rows (an unruled legend beside ruled sections).
    The fence then holds all the ink in the top cell with empty ghosts
    below; the grid claims cells print never drew. A top-inked run of
    empties below spans into one tall cell only when print draws no
    divider across the column over the covered rows: a horizontal rule
    spanning the column end-to-end (the row-cut definition: both edges
    within the shared edge fraction) vetoes; ticks, fraction bars,
    and border stubs never divide anything. Ruling presence is
    boolean (drawn or not); sizes, counts, and per-table knowledge
    play no role. Without a page there is no ruling evidence, so
    nothing spans. Record-only: no ink moves, empties stay empty,
    ledger census unchanged (covered cells are still inkless
    addresses). Subdivision is intra-cell and runs later; spans are
    inter-cell over empties, so the records never overlap.
    """
    try:
        rows = list(table.rows or []) if table is not None else []
    except (TypeError, AttributeError):
        rows = []
    try:
        _nrows = len(line_grid or [])
    except TypeError:
        return []
    if _nrows < 2 or page is None:
        return []
    try:
        _ncols = max(len(r or []) for r in line_grid)
    except (TypeError, ValueError):
        return []
    if _ncols < 1:
        return []
    try:
        drawings = page.get_drawings()
    except Exception:  # noqa: BLE001 — no vector layer
        return []

    def _cell_box(ri, ci):
        try:
            _cells = list(rows[ri].cells or [])
            _cb = _cells[ci]
            _x0, _y0, _x1, _y1 = (float(v) for v in _cb)
        except (TypeError, ValueError, IndexError, AttributeError):
            return None
        if not (_x1 > _x0 and _y1 > _y0):
            return None
        return (_x0, _y0, _x1, _y1)

    def _row_box(ri):
        try:
            _rb = rows[ri].bbox
            _x0, _y0, _x1, _y1 = (float(v) for v in _rb)
        except (TypeError, ValueError, IndexError, AttributeError):
            return None
        if not (_x1 > _x0 and _y1 > _y0):
            return None
        return (_x0, _y0, _x1, _y1)

    try:
        _tb = tuple(float(v) for v in table.bbox)
        _has_tb = len(_tb) == 4 and _tb[2] > _tb[0] and _tb[3] > _tb[1]
    except (TypeError, ValueError, AttributeError):
        _has_tb = False
        _tb = (0.0, 0.0, 0.0, 0.0)
    try:
        from learning_platform.pipeline.document.profile import (
            rule_cross_edge as _xedge,
        )
    except Exception:  # noqa: BLE001 — strict overlap fallback
        _xedge = None

    def _divides(rx0, rx1, cx0, cx1):
        # End-to-end across the column, both edges within the shared
        # edge fraction: the row-cut definition. Ticks, fraction bars,
        # and border stubs never divide anything.
        try:
            _tol = max(float(_xedge(cx1 - cx0)), 0.1) if _xedge is not None else 0.0
        except (TypeError, ValueError):
            _tol = 0.0
        return rx0 <= cx0 + _tol and rx1 >= cx1 - _tol

    # Horizontal ruling segments: (y_level, x0, x1). Rects by
    # orientation (width >= height, never size); strokes by the same
    # orientation idiom. A segment straddling the table's own top or
    # bottom edge is border, never a divider (the splitter's idiom).
    # Touching segments at one level union first: a divider drawn
    # per-cell still divides (joints at crossing verticals merge
    # exactly); gapped dashes never merge.
    _rules: list = []
    try:
        for _d in drawings or []:
            try:
                _items = list(_d.get("items", []) or [])
            except (AttributeError, TypeError):
                continue
            for _it in _items:
                if not _it:
                    continue
                try:
                    if _it[0] == "re" and len(_it) > 1:
                        _rr = _it[1]
                        _ax0, _ay0 = float(_rr.x0), float(_rr.y0)
                        _ax1, _ay1 = float(_rr.x1), float(_rr.y1)
                        if _ax1 <= _ax0 or _ay1 <= _ay0:
                            continue
                        if (_ax1 - _ax0) < (_ay1 - _ay0):
                            continue
                        if _has_tb and (_ay0 <= _tb[1] <= _ay1 or _ay0 <= _tb[3] <= _ay1):
                            continue  # border, never a divider
                        _rules.append(((_ay0 + _ay1) / 2.0, _ax0, _ax1))
                    elif _it[0] == "l" and len(_it) > 2:
                        _p0, _p1 = _it[1], _it[2]
                        _lx0, _ly0 = float(_p0.x), float(_p0.y)
                        _lx1, _ly1 = float(_p1.x), float(_p1.y)
                        if abs(_ly1 - _ly0) > abs(_lx1 - _lx0):
                            continue
                        if _lx1 == _lx0 and _ly1 == _ly0:
                            continue
                        _rules.append((_ly0, min(_lx0, _lx1), max(_lx0, _lx1)))
                except (TypeError, ValueError, AttributeError):
                    continue
    except Exception:  # noqa: BLE001 — no ruling evidence
        return []
    try:
        _by_y: dict = {}
        for _ry, _rx0, _rx1 in _rules:
            _by_y.setdefault(_ry, []).append((_rx0, _rx1))
        _rules = []
        for _ry in sorted(_by_y):
            _iv = sorted(_by_y[_ry])
            _cx0, _cx1 = _iv[0]
            for _ix0, _ix1 in _iv[1:]:
                if _ix0 <= _cx1:
                    _cx1 = max(_cx1, _ix1)
                else:
                    _rules.append((_ry, _cx0, _cx1))
                    _cx0, _cx1 = _ix0, _ix1
            _rules.append((_ry, _cx0, _cx1))
    except Exception:  # noqa: BLE001 — unmerged segments still rule
        pass

    def _divided(cbox, ytop, ybot):
        # A divider must cut between covered rows: the top edge is the
        # boundary with the inked cell above (inclusive — a rule there
        # divides them); the bottom edge is the spanned cell's own
        # border (strict — every cell has one). Same midpoint idiom
        # the row splitter uses for levels.
        _cx0, _cx1 = float(cbox[0]), float(cbox[2])
        for _ry, _rx0, _rx1 in _rules:
            if not (ytop <= _ry < ybot):
                continue
            if _divides(_rx0, _rx1, _cx0, _cx1):
                return True
        return False

    def _inked(ri, ci):
        try:
            return bool((line_grid[ri] or [])[ci])
        except (TypeError, IndexError):
            return False

    spans: list = []
    for _ci in range(_ncols):
        _ri = 0
        while _ri < _nrows:
            if not _inked(_ri, _ci):
                _ri += 1
                continue
            _run = 0
            while _ri + _run + 1 < _nrows and not _inked(_ri + _run + 1, _ci):
                _run += 1
            if _run >= 1:
                _cbox = _cell_box(_ri, _ci)
                _ctop = _row_box(_ri + 1)
                _bot = _row_box(_ri + _run)
                if _cbox is not None and _ctop is not None and _bot is not None:
                    try:
                        _ytop = float(_ctop[1])
                        _ybot = float(_bot[3])
                    except (TypeError, ValueError, IndexError):
                        _ytop, _ybot = None, None
                    if (
                        _ytop is not None
                        and _ybot is not None
                        and _ybot > _ytop
                        and not _divided(_cbox, _ytop, _ybot)
                    ):
                        spans.append((_ri, _ci, _run + 1))
            _ri += _run + 1
    return spans


def find_frame_boxes(page) -> list[dict]:
    """Border frames by touch-union of ruled rects: [{bbox, members}].

    Vector tables/figures/panels arrive as rect fragments (cell
    borders, border segments), never whole frames — a2_p16's four
    frames are 430 fragments. Touching rects (shared edge/point,
    half-point slop for float joints) union into components; each
    component is one frame with its member rects. No sizes, no
    counts: grouping is purely topological. Members carry the
    vertical edges the frame fence splits and refuses merges at.
    """
    try:
        drawings = page.get_drawings()
    except Exception:  # noqa: BLE001 — no vector layer
        return []
    boxes: list[tuple[float, float, float, float]] = []
    for d in drawings or []:
        try:
            items = d.get("items", []) or []
        except (AttributeError, TypeError):
            continue
        if not any(k == "re" for k, *_ in items):
            continue
        try:
            r = d.get("rect")
            if r is None:
                continue
            boxes.append((float(r.x0), float(r.y0), float(r.x1), float(r.y1)))
        except (TypeError, ValueError, AttributeError):
            continue
    parent = list(range(len(boxes)))

    def _find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            if (
                min(a[2], b[2]) - max(a[0], b[0]) >= -0.5
                and min(a[3], b[3]) - max(a[1], b[1]) >= -0.5
            ):
                ri, rj = _find(i), _find(j)
                if ri != rj:
                    parent[ri] = rj
    groups: dict[int, list] = {}
    for i in range(len(boxes)):
        groups.setdefault(_find(i), []).append(i)
    out = []
    for members in groups.values():
        xs0 = [boxes[i][0] for i in members]
        ys0 = [boxes[i][1] for i in members]
        xs1 = [boxes[i][2] for i in members]
        ys1 = [boxes[i][3] for i in members]
        out.append(
            {
                "bbox": (min(xs0), min(ys0), max(xs1), max(ys1)),
                "members": [boxes[i] for i in members],
            }
        )
    out.sort(key=lambda f: (f["bbox"][1], f["bbox"][0]))
    return out


def frame_wall_splits(box: tuple, frames: list[dict], line_h: float) -> list[float]:
    """Frame-wall x-positions strictly inside a box (fence verdict).

    A member rect's vertical edge splits the box only when the edge
    stands strictly inside its x-range, overlaps its y-range, and
    belongs to a frame at least twice the box's height (dimensionless
    ratio — table borders split text rows; checkbox-scale rects and
    rule-end ticks never do). Deterministic: same ink, same walls.
    """
    try:
        x0, y0, x1, y1 = (float(v) for v in box)
        lh = float(line_h or 0.0)
    except (TypeError, ValueError, IndexError):
        return []
    if x1 <= x0 or y1 <= y0 or lh <= 0:
        return []
    walls = []
    for fr in frames or []:
        try:
            fb = fr.get("bbox", ())
            fx0, fy0, fx1, fy1 = (float(v) for v in fb)
        except (TypeError, ValueError):
            continue
        if (fy1 - fy0) < 2.0 * lh:
            continue  # fragment-scale: never a fence
        try:
            members = fr.get("members", []) or []
        except AttributeError:
            continue
        for m in members:
            try:
                mx0, my0, mx1, my1 = (float(v) for v in m)
            except (TypeError, ValueError):
                continue
            for wx in (mx0, mx1):
                if x0 < wx < x1 and max(y0, my0) < min(y1, my1):
                    if not any(abs(wx - w) < 0.5 for w in walls):
                        walls.append(wx)
    return sorted(walls)
