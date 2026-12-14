"""Evidence-preserving P4 table topology and cell ownership analysis."""
from __future__ import annotations

import hashlib
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from learning_platform.models.v1.document import NativeObjectRecord
from learning_platform.pipeline.v1.capture.archive import CaptureArchive
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    SourceObservationIndex,
    SourceObservationResolver,
)
from learning_platform.pipeline.v1.mapper.pdfmapperpmp_to_cd_mapper import (
    CapturedTextBlock,
    CapturedTextSpan,
)
from learning_platform.pipeline.v1.specialists.contracts import (
    SpecialistFinding,
    SpecialistProposal,
)
from learning_platform.pipeline.v1.specialists.registry import (
    SpecialistDescriptor,
    SpecialistRegistry,
)
from learning_platform.pipeline.v1.specialists.tables.contracts import (
    TableCellCompleteness,
    TableCellSlot,
    TableContentAssignment,
    TableEdgeSupport,
    TableLogicalGroup,
    TablePageResult,
    TableRegionComponent,
    TableSlotDisposition,
    TableTopologyAlternative,
)


def _stable_id(*parts: str) -> str:
    return hashlib.sha256("\\x1f".join(parts).encode("utf-8")).hexdigest()


def _bounds(value: Any) -> tuple[float, float, float, float] | None:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)) or len(value) != 4:
        return None
    try:
        result: tuple[float, float, float, float] = (
            float(value[0]), float(value[1]), float(value[2]), float(value[3]),
        )
    except (TypeError, ValueError):
        return None
    if not all(item == item and abs(item) != float("inf") for item in result):
        return None
    if result[2] < result[0] or result[3] < result[1]:
        return None
    return result


def _available(value: Any) -> Any:
    if isinstance(value, Mapping) and value.get("status") == "available":
        return value.get("value")
    return None


def _center(bounds: tuple[float, float, float, float]) -> tuple[float, float]:
    return ((bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2)


def _point(value: Any) -> tuple[float, float] | None:
    """Read a captured point in either sequence or JSON-object form."""
    if isinstance(value, Mapping):
        coordinates = (value.get("x"), value.get("y"))
    elif isinstance(value, Sequence) and not isinstance(value, (str, bytes)) and len(value) >= 2:
        coordinates = (value[0], value[1])
    else:
        return None
    try:
        point = (float(coordinates[0]), float(coordinates[1]))
    except (TypeError, ValueError):
        return None
    if not all(math.isfinite(coordinate) for coordinate in point):
        return None
    return point


def _contains(outer: tuple[float, float, float, float], inner: tuple[float, float, float, float]) -> bool:
    tolerance = 0.5
    return (
        inner[0] >= outer[0] - tolerance
        and inner[1] >= outer[1] - tolerance
        and inner[2] <= outer[2] + tolerance
        and inner[3] <= outer[3] + tolerance
    )


def _alignment_evidence(
    bounds: tuple[float, float, float, float] | None,
    text_blocks: Sequence[CapturedTextBlock],
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    if bounds is None:
        return (), ()
    x0, y0, x1, y1 = bounds
    tolerance = max(1.0, min(x1 - x0, y1 - y0) * 0.01)
    spans: list[tuple[CapturedTextSpan, tuple[float, float, float, float]]] = []
    for block in text_blocks:
        for span in block.spans:
            span_bounds = span.bounds
            if span_bounds is None:
                continue
            center = _center(span_bounds)
            if bounds[0] <= center[0] <= bounds[2] and bounds[1] <= center[1] <= bounds[3]:
                spans.append((span, span_bounds))
    evidence_ids: set[str] = set()
    axes: set[str] = set()

    def clusters(
        field: int,
    ) -> list[list[tuple[CapturedTextSpan, tuple[float, float, float, float]]]]:
        ordered = sorted(
            spans,
            key=lambda item: (item[1][field], item[0].source_address.stable_id),
        )
        groups: list[list[tuple[CapturedTextSpan, tuple[float, float, float, float]]]] = []
        for span, span_bounds in ordered:
            coordinate = span_bounds[field]
            if not groups or abs(coordinate - groups[-1][0][1][field]) > tolerance:
                groups.append([(span, span_bounds)])
            else:
                groups[-1].append((span, span_bounds))
        return groups

    for field in (0, 2):
        for group in clusters(field):
            row_positions = {
                round(_center(span_bounds)[1] / tolerance)
                for _span, span_bounds in group
            }
            if len(group) >= 2 and len(row_positions) >= 2:
                axes.add("vertical_columns")
                evidence_ids.update(span.source_address.stable_id for span, _ in group)
    for field in (1, 3):
        for group in clusters(field):
            column_positions = {
                round(_center(span_bounds)[0] / tolerance)
                for _span, span_bounds in group
            }
            if len(group) >= 2 and len(column_positions) >= 2:
                axes.add("horizontal_rows")
                evidence_ids.update(span.source_address.stable_id for span, _ in group)
    return tuple(sorted(evidence_ids)), tuple(sorted(axes))


def _local_rotation(
    bounds: tuple[float, float, float, float] | None,
    text_blocks: Sequence[CapturedTextBlock],
) -> float | None:
    if bounds is None:
        return None
    angles: list[float] = []
    for block in text_blocks:
        for line in block.line_geometry:
            if not isinstance(line, Mapping):
                continue
            line_bounds = _bounds(line.get("bounds"))
            direction = line.get("direction")
            if line_bounds is None or not isinstance(direction, Sequence) or len(direction) != 2:
                continue
            center = _center(line_bounds)
            if not (
                bounds[0] <= center[0] <= bounds[2]
                and bounds[1] <= center[1] <= bounds[3]
            ):
                continue
            try:
                dx, dy = float(direction[0]), float(direction[1])
            except (TypeError, ValueError):
                continue
            if dx == 0 and dy == 0:
                continue
            angles.append(math.degrees(math.atan2(dy, dx)))
    if len(angles) < 2:
        return None
    reference = angles[0]
    if any(abs(((angle - reference + 180) % 360) - 180) > 5 for angle in angles[1:]):
        return None
    normalized = ((sum(angles) / len(angles) + 180) % 360) - 180
    return None if abs(normalized) <= 1 else normalized


def _line_segments(native_objects: Sequence[NativeObjectRecord]) -> tuple[tuple[str, tuple[float, float], tuple[float, float]], ...]:
    result: list[tuple[str, tuple[float, float], tuple[float, float]]] = []
    for item in native_objects:
        if item.kind != "drawing":
            continue
        raw_items = item.payload.get("items", [])
        if not isinstance(raw_items, Sequence):
            continue
        for drawing_item in raw_items:
            if not isinstance(drawing_item, Sequence) or len(drawing_item) < 2:
                continue
            if drawing_item[0] == "re":
                rect = _bounds(drawing_item[1])
                if rect is None:
                    continue
                x0, y0, x1, y1 = rect
                result.extend((
                    (item.source_address.stable_id, (x0, y0), (x1, y0)),
                    (item.source_address.stable_id, (x1, y0), (x1, y1)),
                    (item.source_address.stable_id, (x1, y1), (x0, y1)),
                    (item.source_address.stable_id, (x0, y1), (x0, y0)),
                ))
                continue
            if drawing_item[0] != "l" or len(drawing_item) < 3:
                continue
            p0 = _point(drawing_item[1])
            p1 = _point(drawing_item[2])
            if p0 is None or p1 is None:
                continue
            result.append((item.source_address.stable_id, p0, p1))
    return tuple(result)


def _edge_support(
    bounds: tuple[float, float, float, float],
    line_segments: Sequence[tuple[str, tuple[float, float], tuple[float, float]]],
    *,
    local_rotation_degrees: float | None = None,
) -> tuple[TableEdgeSupport, ...]:
    coordinate_space = "page"
    if local_rotation_degrees is not None and abs(local_rotation_degrees) > 1:
        quarter_turn = round(local_rotation_degrees / 90.0) * 90.0
        if abs(local_rotation_degrees - quarter_turn) > 1.0:
            return tuple(TableEdgeSupport(
                edge=edge,
                status="unresolved",
                reason=(
                    "non-orthogonal local rotation cannot be qualified from an "
                    "axis-aligned candidate bbox; preserve page-space geometry"
                ),
                coordinate_space="unresolved",
            ) for edge in ("top", "right", "bottom", "left"))

        center = ((bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2)
        radians = math.radians(-quarter_turn)
        cosine, sine = math.cos(radians), math.sin(radians)

        def to_local(point: tuple[float, float]) -> tuple[float, float]:
            dx, dy = point[0] - center[0], point[1] - center[1]
            return (
                center[0] + cosine * dx - sine * dy,
                center[1] + sine * dx + cosine * dy,
            )

        corners = tuple(to_local(point) for point in (
            (bounds[0], bounds[1]), (bounds[2], bounds[1]),
            (bounds[2], bounds[3]), (bounds[0], bounds[3]),
        ))
        bounds = (
            min(point[0] for point in corners),
            min(point[1] for point in corners),
            max(point[0] for point in corners),
            max(point[1] for point in corners),
        )
        line_segments = tuple(
            (source_id, to_local(p0), to_local(p1))
            for source_id, p0, p1 in line_segments
        )
        coordinate_space = "component_local"

    x0, y0, x1, y1 = bounds
    width, height = x1 - x0, y1 - y0
    tolerance = max(1.5, min(width, height) * 0.015)
    intervals: dict[str, list[tuple[float, float, str]]] = {
        edge: [] for edge in ("top", "right", "bottom", "left")
    }

    for source_id, p0, p1 in line_segments:
        dx, dy = abs(p1[0] - p0[0]), abs(p1[1] - p0[1])
        if dy <= tolerance:
            left, right = sorted((p0[0], p1[0]))
            clipped = (max(x0, left), min(x1, right))
            if clipped[1] > clipped[0]:
                y = (p0[1] + p1[1]) / 2
                if abs(y - y0) <= tolerance:
                    intervals["top"].append((clipped[0], clipped[1], source_id))
                if abs(y - y1) <= tolerance:
                    intervals["bottom"].append((clipped[0], clipped[1], source_id))
        if dx <= tolerance:
            top, bottom = sorted((p0[1], p1[1]))
            clipped = (max(y0, top), min(y1, bottom))
            if clipped[1] > clipped[0]:
                x = (p0[0] + p1[0]) / 2
                if abs(x - x0) <= tolerance:
                    intervals["left"].append((clipped[0], clipped[1], source_id))
                if abs(x - x1) <= tolerance:
                    intervals["right"].append((clipped[0], clipped[1], source_id))

    results: list[TableEdgeSupport] = []
    for edge in ("top", "right", "bottom", "left"):
        edge_start, edge_end = (x0, x1) if edge in {"top", "bottom"} else (y0, y1)
        edge_length = edge_end - edge_start
        spans = sorted((start, end) for start, end, _source in intervals[edge])
        merged: list[list[float]] = []
        for start, end in spans:
            if not merged or start > merged[-1][1]:
                merged.append([start, end])
            else:
                merged[-1][1] = max(merged[-1][1], end)
        covered = sum(end - start for start, end in merged)
        ratio = min(1.0, covered / edge_length) if edge_length > 0 else 0.0
        source_ids = tuple(sorted({source for _start, _end, source in intervals[edge]}))
        status = (
            "supported" if ratio >= 0.8 else
            "partially_supported" if ratio > 0 else
            "native_candidate_only"
        )
        results.append(TableEdgeSupport(
            edge=edge,
            status=status,
            coverage_ratio=ratio,
            source_ids=source_ids,
            reason=(
                "captured drawing segments independently cover at least 80% of this edge"
                if status == "supported" else
                "captured drawing segments partially support this edge"
                if status == "partially_supported" else
                "only the native table candidate bbox supports this edge; no independent line match"
            ),
            coordinate_space=coordinate_space,
        ))
    return tuple(results)


def _row_slots(
    *,
    attempt_id: str,
    candidate_id: str,
    table_index: int,
    raw_table: Mapping[str, Any],
) -> tuple[tuple[TableCellSlot, ...], ...]:
    raw_rows = _available(raw_table.get("rows"))
    if not isinstance(raw_rows, list):
        return ()
    raw_placements = raw_table.get("placements")
    placements = (
        raw_placements if isinstance(raw_placements, Mapping)
        and raw_placements.get("status") == "available" else None
    )
    placement_rows = placements.get("rows", []) if isinstance(placements, Mapping) else []
    rows: list[tuple[TableCellSlot, ...]] = []
    flat_index = 0
    for row_index, raw_row in enumerate(raw_rows):
        raw_cells = _available(raw_row.get("cells")) if isinstance(raw_row, Mapping) else None
        if not isinstance(raw_cells, list):
            raw_cells = []
        slots: list[TableCellSlot] = []
        for column_index, raw_cell in enumerate(raw_cells):
            cell_index = flat_index
            flat_index += 1
            cell_bounds = _bounds(raw_cell)
            state = (
                "missing_none" if raw_cell is None else
                "geometry" if cell_bounds is not None else
                "empty_geometry"
            )
            placement = None
            if (
                isinstance(placement_rows, list)
                and row_index < len(placement_rows)
                and isinstance(placement_rows[row_index], list)
                and column_index < len(placement_rows[row_index])
            ):
                placement = placement_rows[row_index][column_index]
            span_values = []
            for field in ("rowspan", "colspan"):
                raw_value = (
                    placement.get(field)
                    if isinstance(placement, Mapping)
                    and placement.get("status") == "available" else None
                )
                value = (
                    raw_value.get("value")
                    if isinstance(raw_value, Mapping) and raw_value.get("status") == "available"
                    else 1
                )
                span_values.append(value if isinstance(value, int) and value > 0 else 1)
            slots.append(TableCellSlot(
                slot_id=_stable_id(
                    "table-cell-slot-v1", attempt_id, candidate_id,
                    str(table_index), str(row_index), str(column_index),
                ),
                row_index=row_index,
                column_index=column_index,
                state=state,
                bounds=cell_bounds,
                row_span=span_values[0],
                column_span=span_values[1],
                source_cell_index=cell_index,
            ))
        rows.append(tuple(slots))

    # A None slot covered by an explicit native span is not a missing source
    # position. Keep it distinct from both a true missing slot and an empty cell.
    covered: dict[tuple[int, int], str] = {}
    for row in rows:
        for slot in row:
            if slot.state not in {"geometry", "empty_geometry"} or (
                slot.row_span == 1 and slot.column_span == 1
            ):
                continue
            for row_index in range(slot.row_index, slot.row_index + slot.row_span):
                for column_index in range(
                    slot.column_index, slot.column_index + slot.column_span
                ):
                    coordinate = (row_index, column_index)
                    if coordinate == (slot.row_index, slot.column_index):
                        continue
                    prior = covered.get(coordinate)
                    if prior is not None and prior != slot.slot_id:
                        raise ValueError("native merged-cell placements overlap inconsistently")
                    covered[coordinate] = slot.slot_id
    reconciled_rows: list[tuple[TableCellSlot, ...]] = []
    for row in rows:
        reconciled_slots: list[TableCellSlot] = []
        for slot in row:
            coordinate = (slot.row_index, slot.column_index)
            origin_slot_id = covered.get(coordinate)
            if origin_slot_id is not None:
                if slot.state != "missing_none":
                    raise ValueError("native merged-cell span overlaps a non-None row slot")
                slot = slot.model_copy(update={
                    "state": "covered_by_span",
                    "covered_by_slot_id": origin_slot_id,
                })
            reconciled_slots.append(slot)
        reconciled_rows.append(tuple(reconciled_slots))
    return tuple(reconciled_rows)


def _content_assignments(
    candidate_id: str,
    slots: Sequence[Sequence[TableCellSlot]],
    text_blocks: Sequence[CapturedTextBlock],
    native_objects: Sequence[NativeObjectRecord],
    region_bounds: tuple[float, float, float, float] | None,
    boundary_source_ids: frozenset[str],
) -> tuple[TableContentAssignment, ...]:
    cells = [slot for row in slots for slot in row if slot.state == "geometry" and slot.bounds]
    assignments: list[TableContentAssignment] = []

    def assign(source_id: str, source_kind: str, source_bounds: Any) -> None:
        bounds = _bounds(source_bounds)
        if bounds is None:
            assignments.append(TableContentAssignment(
                source_id=source_id, source_kind=source_kind, candidate_id=candidate_id,
                status="geometry_unavailable",
                evidence=("source observation has no valid page-space bounds",),
            ))
            return
        center = _center(bounds)
        matches = [
            cell for cell in cells
            if cell.bounds is not None
            and bounds[0] < cell.bounds[2]
            and bounds[2] > cell.bounds[0]
            and bounds[1] < cell.bounds[3]
            and bounds[3] > cell.bounds[1]
        ]
        contained = [
            cell for cell in matches
            if cell.bounds is not None and _contains(cell.bounds, bounds)
        ]
        if len(contained) == 1 and len(matches) == 1:
            assignments.append(TableContentAssignment(
                source_id=source_id, source_kind=source_kind, candidate_id=candidate_id,
                cell_slot_id=contained[0].slot_id, status="assigned",
                evidence=("complete source observation bounds are contained by exactly one native cell",),
            ))
        elif matches:
            assignments.append(TableContentAssignment(
                source_id=source_id, source_kind=source_kind, candidate_id=candidate_id,
                status="ambiguous",
                candidate_cell_slot_ids=tuple(sorted(cell.slot_id for cell in matches)),
                evidence=("source observation crosses or overlaps native cell boundaries",),
            ))
        elif region_bounds is not None and (
            region_bounds[0] < bounds[2]
            and region_bounds[2] > bounds[0]
            and region_bounds[1] < bounds[3]
            and region_bounds[3] > bounds[1]
        ):
            assignments.append(TableContentAssignment(
                source_id=source_id, source_kind=source_kind, candidate_id=candidate_id,
                status="unassigned",
                evidence=("observation is within table candidate region but no cell owns its center",),
            ))
        else:
            assignments.append(TableContentAssignment(
                source_id=source_id, source_kind=source_kind, candidate_id=candidate_id,
                status="outside_region",
                evidence=("observation center is outside this table candidate region",),
            ))

    for block in text_blocks:
        for span in block.spans:
            assign(span.source_address.stable_id, "text_span", span.bounds)
    for native in native_objects:
        if native.kind == "image_resource":
            continue
        if native.kind == "drawing" and boundary_source_ids and native.source_address.stable_id in boundary_source_ids:
            continue
        assign(native.source_address.stable_id, native.kind, (
            native.bounds.x0, native.bounds.y0, native.bounds.x1, native.bounds.y1
        ) if native.bounds is not None else None)
    return tuple(assignments)


@dataclass(frozen=True, slots=True)
class TableReconstructionInput:
    archive: CaptureArchive
    source_index: SourceObservationIndex
    page_number: int
    text_blocks: tuple[CapturedTextBlock, ...]
    native_objects: tuple[NativeObjectRecord, ...]
    accepted_candidate_ids: tuple[str, ...] = ()
    logical_groups: tuple[TableLogicalGroup, ...] = ()


class TableReconstructionSpecialist:
    """Preserve native alternatives and derive conservative cell ownership hypotheses."""

    specialist_id = "table_reconstruction"
    version = "1.0"

    def probe(self, source_index: SourceObservationIndex, page_number: int) -> SpecialistProposal:
        entries = [
            item for item in source_index.entries
            if item.reference_kind == "facet_collection"
            and item.scope_kind == "page"
            and item.page_number == page_number
            and item.facet_name == "tables"
        ]
        coverage = [
            item for item in source_index.coverage
            if item.scope_kind == "page" and item.page_number == page_number
            and item.facet_name == "tables"
        ]
        if any(item.status == "unsupported" for item in coverage):
            status, reason = "unsupported", "table attempts are unsupported by the selected capture profile"
        elif any(item.status in {"unavailable", "capture_failed", "not_checked", None} for item in coverage):
            status, reason = "unavailable", "table attempt capture is unavailable or incomplete"
        elif coverage and all(item.status in {"checked_absent", "not_applicable"} for item in coverage):
            status, reason = "not_applicable", "table capture completed with no native table candidates"
        elif entries and any(item.status in {"observed", "partial"} for item in coverage):
            return SpecialistProposal(
                specialist_id=self.specialist_id,
                page_number=page_number,
                status="applicable",
                evidence_source_ids=(":".join(entries[0].identity_key),),
                reasons=("P2 indexes a page-scoped native table-attempt collection with successful or partial capture",),
            )
        else:
            status, reason = "unavailable", "P2 has no table attempt collection or conclusive coverage"
        return SpecialistProposal(
            specialist_id=self.specialist_id, page_number=page_number,
            status=status, reasons=(reason,),
        )

    def run(self, inputs: TableReconstructionInput) -> TablePageResult:
        if inputs.page_number < 1:
            raise ValueError("page_number must be a physical page number")
        if inputs.source_index.archive_id != inputs.archive.archive_id:
            raise ValueError("P2 source index belongs to another capture archive")
        resolver = SourceObservationResolver()
        resolved = resolver.resolve_entries(inputs.archive, inputs.source_index)
        entries = [
            item for item in inputs.source_index.entries
            if item.reference_kind == "facet_collection"
            and item.scope_kind == "page"
            and item.page_number == inputs.page_number
            and item.facet_name == "tables"
        ]
        if len(entries) != 1:
            raise ValueError("P2 must contain exactly one page-scoped table attempt collection")
        collection = resolved.get(entries[0].identity_key)
        if collection is None or len(collection) != 1 or not isinstance(collection[0], list):
            raise ValueError("P2 table attempt collection did not resolve to one archived list")
        attempts = tuple(item for item in collection[0] if isinstance(item, Mapping))
        if len(attempts) != len(collection[0]):
            raise ValueError("P1 table attempt collection contains a non-mapping attempt")
        line_segments = _line_segments(inputs.native_objects)
        alternatives: list[TableTopologyAlternative] = []
        for attempt in attempts:
            attempt_id = str(attempt.get("attempt_id") or "")
            family = str(attempt.get("family") or "")
            if not attempt_id or family not in {"baseline", "alternate", "union", "derived", "parameter_probe"}:
                raise ValueError("table attempt lacks stable identity or recognized attempt family")
            raw_tables = attempt.get("tables", [])
            if not isinstance(raw_tables, list):
                raise ValueError("table attempt tables must be a list")
            for table_index, raw_table in enumerate(raw_tables):
                if not isinstance(raw_table, Mapping):
                    continue
                bbox = _bounds(_available(raw_table.get("bbox")))
                candidate_id = f"{attempt_id}:table:{table_index}"
                alignment_source_ids, alignment_axes = _alignment_evidence(
                    bbox, inputs.text_blocks
                )
                local_rotation = _local_rotation(bbox, inputs.text_blocks)
                region = TableRegionComponent(
                    component_id=f"{candidate_id}:component:0",
                    page_number=inputs.page_number,
                    bounds=bbox,
                    local_rotation_degrees=local_rotation,
                    alignment_source_ids=alignment_source_ids,
                    alignment_axes=alignment_axes,
                    edge_support=(
                        _edge_support(
                            bbox, line_segments, local_rotation_degrees=local_rotation
                        ) if bbox is not None else tuple(
                            TableEdgeSupport(
                                edge=edge, status="unresolved",
                                reason="native table candidate did not expose valid bounds",
                            )
                            for edge in ("top", "right", "bottom", "left")
                        )
                    ),
                )
                slots = _row_slots(
                    attempt_id=attempt_id, candidate_id=candidate_id,
                    table_index=table_index, raw_table=raw_table,
                )
                assignments = _content_assignments(
                    candidate_id,
                    slots,
                    inputs.text_blocks,
                    inputs.native_objects,
                    bbox,
                    frozenset(
                        source_id
                        for edge in region.edge_support
                        for source_id in edge.source_ids
                    ),
                )
                slot_dispositions = tuple(
                    TableSlotDisposition(
                        candidate_id=candidate_id,
                        slot_id=slot.slot_id,
                        disposition=(
                            "missing_none" if slot.state == "missing_none" else
                            "covered_by_span" if slot.state == "covered_by_span" else
                            "alternative_not_selected"
                        ),
                        covered_by_slot_id=slot.covered_by_slot_id,
                        reason=(
                            "native row slot is None; no cell geometry is invented"
                            if slot.state == "missing_none" else
                            "native merged-cell span covers this positional slot"
                            if slot.state == "covered_by_span" else
                            "cell slot is retained as an unselected native topology alternative"
                        ),
                    )
                    for row in slots for slot in row
                )
                extract_projection = _available(raw_table.get("extract"))
                text_spans_by_id = {
                    span.source_address.stable_id: span
                    for block in inputs.text_blocks for span in block.spans
                }

                def extract_discrepancies(slot: TableCellSlot) -> tuple[str, ...]:
                    if not isinstance(extract_projection, list):
                        return ("native_extract_unavailable",)
                    if slot.row_index >= len(extract_projection):
                        return ("native_extract_row_missing",)
                    extracted_row = extract_projection[slot.row_index]
                    if not isinstance(extracted_row, list) or slot.column_index >= len(extracted_row):
                        return ("native_extract_column_missing",)
                    native_value = extracted_row[slot.column_index]
                    assigned_spans = sorted(
                        (
                            text_spans_by_id[item.source_id]
                            for item in assignments
                            if item.cell_slot_id == slot.slot_id
                            and item.source_kind == "text_span"
                            and item.status == "assigned"
                            and item.source_id in text_spans_by_id
                        ),
                        key=lambda span: span.source_address.native_position,
                    )
                    source_value = "".join(span.text for span in assigned_spans)
                    if ("" if native_value is None else native_value) == source_value:
                        return ("native_extract_matches_source_spans",)
                    return ("native_extract_differs_from_source_spans",)

                def modality_state(slot: TableCellSlot, source_kind: str) -> str:
                    assigned = any(
                        item.cell_slot_id == slot.slot_id
                        and item.source_kind == source_kind
                        and item.status == "assigned"
                        for item in assignments
                    )
                    unresolved = any(
                        slot.slot_id in item.candidate_cell_slot_ids
                        and item.source_kind == source_kind
                        and item.status in {"ambiguous", "unassigned", "geometry_unavailable"}
                        for item in assignments
                    )
                    if source_kind == "text_span":
                        if assigned and not unresolved:
                            return "complete"
                        if assigned or unresolved:
                            return "partial"
                        return "not_applicable"
                    return "partial" if assigned or unresolved else "unavailable"

                completeness = tuple(
                    TableCellCompleteness(
                        cell_slot_id=slot.slot_id,
                        modality_status={
                            "text": modality_state(slot, "text_span"),
                            "drawings": modality_state(slot, "drawing"),
                            "images": modality_state(slot, "image_occurrence"),
                            "links": modality_state(slot, "link"),
                            "annotations": modality_state(slot, "annotation"),
                            "widgets": modality_state(slot, "widget"),
                            "equations": "unavailable",
                            "lists": "unavailable",
                        },
                        unresolved_source_ids=tuple(sorted(
                            item.source_id for item in assignments
                            if (
                                item.cell_slot_id == slot.slot_id
                                or slot.slot_id in item.candidate_cell_slot_ids
                            )
                            and item.status in {"ambiguous", "unassigned", "geometry_unavailable"}
                        )),
                        discrepancy_codes=(
                            "native_extract_is_comparison_only",
                            *extract_discrepancies(slot),
                        ),
                    )
                    for row in slots for slot in row if slot.state not in {"missing_none", "covered_by_span"}
                )
                alternatives.append(TableTopologyAlternative(
                    candidate_id=candidate_id,
                    attempt_id=attempt_id,
                    attempt_family=family,
                    table_index=table_index,
                    region=region,
                    row_count=_available(raw_table.get("row_count")),
                    column_count=_available(raw_table.get("col_count")),
                    rows=slots,
                    flattened_cells=tuple(_available(raw_table.get("cells")) or ()),
                    native_extract_projection=_available(raw_table.get("extract")),
                    header=raw_table.get("header"),
                    header_rows=raw_table.get("header_rows") or {},
                    section_rows=raw_table.get("section_rows") or {},
                    placements=raw_table.get("placements") or {},
                    markdown_projection=raw_table.get("to_markdown") or {},
                    html_projection=raw_table.get("to_html") or {},
                    content_assignments=assignments,
                    slot_dispositions=slot_dispositions,
                    completeness=completeness,
                ))

        candidate_ids = {item.candidate_id for item in alternatives}
        if not set(inputs.accepted_candidate_ids).issubset(candidate_ids):
            raise ValueError("accepted candidate IDs must refer to captured native alternatives")
        grouped_candidates = [
            candidate_id for group in inputs.logical_groups for candidate_id in group.candidate_ids
        ]
        if len(grouped_candidates) != len(set(grouped_candidates)):
            raise ValueError("a table candidate cannot belong to multiple logical table groups")
        if not set(grouped_candidates).issubset(set(inputs.accepted_candidate_ids)):
            raise ValueError("logical table groups may contain only explicitly accepted candidates")
        selected = set(inputs.accepted_candidate_ids)
        reserved = {
            assignment.source_id
            for alternative in alternatives if alternative.candidate_id in selected
            for assignment in alternative.content_assignments
            if assignment.source_kind == "text_span" and assignment.status == "assigned"
        }
        successful_attempts = [
            item for item in attempts if item.get("status") == "available"
        ]
        failed_attempts = [
            item for item in attempts if item.get("status") != "available"
        ]
        status = (
            "unavailable" if not successful_attempts else
            "partial" if failed_attempts or (alternatives and not selected) else
            "completed" if selected and alternatives else
            "not_applicable"
        )
        findings: tuple[SpecialistFinding, ...] = (
            SpecialistFinding(
                code="TABLE_NATIVE_ALTERNATIVES_RETAINED",
                severity="info",
                message="Native attempts remain independent alternatives; no detector result is treated as source truth.",
                source_ids=tuple(sorted({item.attempt_id for item in alternatives})),
            ),
            SpecialistFinding(
                code="TABLE_EXTRACT_COMPARISON_ONLY",
                severity="info",
                message="Table.extract() is retained only as a comparison projection.",
            ),
            SpecialistFinding(
                code="TABLE_CELL_COMPLETENESS_UNQUALIFIED",
                severity="warning",
                message="Cell completeness remains partial/unavailable until relevant modalities are adjudicated.",
            ),
        )
        if alternatives and not selected:
            findings += (SpecialistFinding(
                code="TABLE_CANDIDATES_REQUIRE_ADJUDICATION",
                severity="warning",
                message="Native candidates were preserved but none was promoted without explicit adjudication.",
                source_ids=tuple(item.candidate_id for item in alternatives),
            ),)
        elif selected:
            findings += (SpecialistFinding(
                code="TABLE_CANDIDATES_EXPLICITLY_ACCEPTED",
                severity="info",
                message="Candidate IDs were explicitly supplied by the caller; no detector output was automatically promoted.",
                source_ids=tuple(sorted(selected)),
            ),)
        return TablePageResult(
            page_number=inputs.page_number,
            status=status,
            attempt_collection_id=":".join(entries[0].identity_key),
            attempts=attempts,
            alternatives=tuple(alternatives),
            selected_candidate_ids=inputs.accepted_candidate_ids,
            slot_dispositions=tuple(
                item for alternative in alternatives for item in alternative.slot_dispositions
            ),
            logical_groups=inputs.logical_groups,
            reserved_text_source_ids=tuple(sorted(reserved)),
            findings=findings,
            topology_findings=(
                "Native attempts are independent alternatives.",
                "Table.extract() is a comparison projection only.",
                "Missing None slots are not regularized into canonical cells.",
            ),
        )


def register_table_reconstruction_specialist(
    registry: SpecialistRegistry,
) -> TableReconstructionSpecialist:
    """Register the table specialist as an overlapping page-family capability."""
    specialist = TableReconstructionSpecialist()
    registry.register(SpecialistDescriptor(
        specialist_id=specialist.specialist_id,
        probe=specialist.probe,
        execute=specialist.run,
        version=specialist.version,
        source_element_types=("text_span", "drawing", "image_occurrence", "link", "annotation", "widget"),
        facet_names=("tables",),
    ))
    return specialist
