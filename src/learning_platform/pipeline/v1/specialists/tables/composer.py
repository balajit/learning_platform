"""Canonical B composition for explicitly accepted P4 table alternatives."""
from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid5

from learning_platform.models.v1.document import (
    AnnotationPayload,
    CanonicalDocument,
    DocumentElement,
    ElementType,
    FormFieldPayload,
    GraphicPayload,
    ImagePayload,
    LinkPayload,
    NativeObjectRecord,
    SourceAddress,
    SpatialBounds,
    TableCellPayload,
    TablePayload,
    TableRowPayload,
    TextSegmentPayload,
)
from learning_platform.pipeline.v1.mapper.canonical_document_mould import SealedCanonicalDocument
from learning_platform.pipeline.v1.mapper.pdfmapperpmp_to_cd_mapper import (
    BaselineMappingReport,
    CapturedTextBlock,
)
from learning_platform.pipeline.v1.specialists.builder import CanonicalDocumentBuilder
from learning_platform.pipeline.v1.specialists.contracts import (
    SourceDisposition,
    SpecialistFinding,
    TransformationRecord,
)
from learning_platform.pipeline.v1.specialists.tables.contracts import (
    TablePageResult,
    TableReconciliationReport,
    TableSlotDisposition,
    TableTopologyAlternative,
)

_NAMESPACE = UUID("e5cb2a9c-88b9-5e45-a5e7-4a7f0a7a4f83")


def _id(kind: str, *parts: str) -> UUID:
    digest = hashlib.sha256("\\x1f".join(parts).encode("utf-8")).hexdigest()
    return uuid5(_NAMESPACE, f"p4-table-v1:{kind}:{digest}")


def _bounds(value: tuple[float, float, float, float] | None) -> SpatialBounds | None:
    if value is None:
        return None
    return SpatialBounds(
        x0=value[0], y0=value[1], x1=value[2], y1=value[3],
        coordinate_space="mupdf-top-left-y-down-unrotated",
    )


def _header_levels(alternative: TableTopologyAlternative) -> dict[int, int]:
    raw = alternative.header_rows
    if not isinstance(raw, dict) or raw.get("status") != "available":
        return {}
    value = raw.get("value")
    if isinstance(value, list):
        return {
            row_index: 0 for row_index in value
            if isinstance(row_index, int) and row_index >= 0
        }
    if isinstance(value, dict):
        rows = value.get("rows", value.get("row_indices", []))
        if isinstance(rows, list):
            return {
                row_index: level
                for level, row_index in enumerate(rows)
                if isinstance(row_index, int) and row_index >= 0
            }
    return {}


@dataclass(frozen=True, slots=True)
class TableCompositionInput:
    page_result: TablePageResult
    working_document: CanonicalDocument
    baseline: SealedCanonicalDocument
    text_blocks: tuple[CapturedTextBlock, ...]
    native_objects: tuple[NativeObjectRecord, ...]
    mapping_report: BaselineMappingReport | None = None


@dataclass(frozen=True, slots=True)
class TableCompositionResult:
    page_result: TablePageResult
    working_document: CanonicalDocument
    reserved_text_source_ids: tuple[str, ...]


def reconcile_table_result(
    *,
    baseline: SealedCanonicalDocument,
    mapping_report: BaselineMappingReport,
    page_result: TablePageResult,
    working_document: CanonicalDocument,
) -> TableReconciliationReport:
    """Reconcile accepted table source units and derived slots against baseline A and B."""
    if not baseline.verify():
        raise ValueError("sealed CanonicalDocument A failed integrity verification")
    if baseline.load_mapping_report() != mapping_report:
        raise ValueError("table reconciliation mapping report differs from sealed baseline A")
    baseline_document = baseline.load_document()
    if baseline_document.document_id != working_document.document_id:
        raise ValueError("table reconciliation compares different logical documents")
    if not page_result.composition_applied:
        raise ValueError("table reconciliation requires canonical composition to be applied")

    mapping_by_source = {
        item.source_reference_id: item for item in mapping_report.observations
    }
    nodes_by_id = {str(item.id): item for item in working_document.nodes}
    inventory_by_source = {
        item.source_id: item
        for page_inventory in working_document.page_element_inventory
        if page_inventory.page_number == page_result.page_number
        for item in page_inventory.elements
    }
    selected_assignments = [
        assignment
        for alternative in page_result.alternatives
        if alternative.candidate_id in page_result.selected_candidate_ids
        for assignment in alternative.content_assignments
        if assignment.status == "assigned"
    ]
    for assignment in selected_assignments:
        inventory_item = inventory_by_source.get(assignment.source_id)
        if inventory_item is None or inventory_item.status != "consumed":
            raise ValueError(
                f"accepted table source {assignment.source_id} is not terminal in page inventory"
            )

    for disposition in page_result.source_dispositions:
        if disposition.source_id not in mapping_by_source:
            raise ValueError(
                f"table source {disposition.source_id} is absent from baseline mapping report"
            )
        if disposition.disposition == "represented":
            if not disposition.canonical_target_ids:
                raise ValueError("represented table source has no canonical target")
            targets = []
            for target_id in disposition.canonical_target_ids:
                target = nodes_by_id.get(target_id)
                if target is None:
                    raise ValueError(f"table source target {target_id} is dangling in B")
                if disposition.source_id not in {
                    address.stable_id for address in target.source_addresses
                }:
                    raise ValueError(
                        f"table target {target_id} does not retain source {disposition.source_id}"
                    )
                targets.append(target)
            target_types = [item.type for item in targets]
            if target_types.count(ElementType.TABLE_CELL) != 1:
                raise ValueError("represented table content must target exactly one canonical cell")
            if disposition.source_kind == "text_span":
                if (
                    len(targets) != 2
                    or target_types.count(ElementType.TEXT_SEGMENT) != 1
                ):
                    raise ValueError(
                        "text spans must project to exactly one cell and one text segment"
                    )
            elif (
                len(targets) != 2
                or not any(
                    item in {
                        ElementType.GRAPHIC, ElementType.IMAGE,
                        ElementType.LINK, ElementType.FORM_FIELD,
                    }
                    for item in target_types
                )
            ):
                raise ValueError(
                    "native cell content must project to exactly one cell and one typed child"
                )
        elif disposition.canonical_target_ids:
            for target_id in disposition.canonical_target_ids:
                target = nodes_by_id.get(target_id)
                if target is None:
                    raise ValueError(f"unresolved table source relation {target_id} is dangling in B")
                if disposition.source_id not in {
                    address.stable_id for address in target.source_addresses
                }:
                    raise ValueError(
                        f"unresolved table relation {target_id} does not retain source {disposition.source_id}"
                    )

    for output_id in page_result.output_element_ids:
        if output_id not in nodes_by_id:
            raise ValueError(f"table specialist output {output_id} is missing from B")
    actual_table_candidates = {
        item.payload.candidate_id
        for item in working_document.nodes
        if item.type is ElementType.TABLE
        and isinstance(item.payload, TablePayload)
        and item.page_number == page_result.page_number
        and item.metadata.get("p4_specialist") == "table_reconstruction"
    }
    if actual_table_candidates != set(page_result.selected_candidate_ids):
        raise ValueError("CanonicalDocument B table roots differ from accepted table candidates")
    for table_root in (
        item for item in working_document.nodes
        if item.type is ElementType.TABLE
        and item.page_number == page_result.page_number
        and item.metadata.get("p4_specialist") == "table_reconstruction"
    ):
        root_source_ids = {address.stable_id for address in table_root.source_addresses}
        for source_id in table_root.metadata.get("boundary_source_ids", []):
            if source_id not in mapping_by_source or source_id not in root_source_ids:
                raise ValueError(
                    f"table boundary evidence {source_id} is not reconciled to A and B"
                )

    emitted = missing = covered = alternative = unresolved = 0
    slot_by_key = {
        (item.candidate_id, item.slot_id): item for item in page_result.slot_dispositions
    }
    for slot in page_result.slot_dispositions:
        if slot.disposition == "covered_by_span":
            covered_by_slot_id = slot.covered_by_slot_id
            if covered_by_slot_id is None:
                raise ValueError("merged-cell slot requires the origin slot identity")
            origin = slot_by_key.get((slot.candidate_id, covered_by_slot_id))
            if origin is None or origin.disposition not in {
                "emitted", "alternative_not_selected",
            }:
                raise ValueError("merged-cell slot has no reconciled origin cell")
        if slot.disposition == "emitted":
            emitted += 1
            if len(slot.canonical_target_ids) != 1:
                raise ValueError("emitted table slot must resolve to exactly one canonical cell")
            cell = nodes_by_id.get(slot.canonical_target_ids[0])
            if cell is None or cell.type is not ElementType.TABLE_CELL:
                raise ValueError("emitted table slot target is not a canonical table cell")
            if getattr(cell.payload, "slot_id", None) != slot.slot_id:
                raise ValueError("canonical table cell slot identity differs from its terminal unit")
        elif slot.disposition == "missing_none":
            missing += 1
        elif slot.disposition == "covered_by_span":
            covered += 1
        elif slot.disposition == "alternative_not_selected":
            alternative += 1
        else:
            unresolved += 1
        if slot.disposition != "emitted" and any(
            getattr(node.payload, "slot_id", None) == slot.slot_id
            for node in working_document.nodes
            if node.type is ElementType.TABLE_CELL
        ):
            raise ValueError("non-emitted table slot unexpectedly has a canonical cell")

    represented = sum(
        item.disposition == "represented" for item in page_result.source_dispositions
    )
    unresolved_sources = len(page_result.source_dispositions) - represented
    status = "partial" if unresolved_sources or unresolved else "reconciled"
    if not baseline.verify():
        raise ValueError("baseline A changed during table-to-B reconciliation")
    return TableReconciliationReport(
        baseline_document_id=baseline_document.document_id,
        page_number=page_result.page_number,
        status=status,
        source_unit_count=len(page_result.source_dispositions),
        represented_source_count=represented,
        unresolved_source_count=unresolved_sources,
        slot_unit_count=len(page_result.slot_dispositions),
        emitted_slot_count=emitted,
        missing_slot_count=missing,
        covered_slot_count=covered,
        alternative_slot_count=alternative,
        unresolved_slot_count=unresolved,
        canonical_output_count=len(page_result.output_element_ids),
        findings=(
            "Every accepted table source unit has exactly one disposition.",
            "Every native positional slot has exactly one terminal disposition.",
            "Every emitted cell target is verified in CanonicalDocument B.",
            "Cross-cell source observations are not split; they remain explicitly unresolved.",
            "Baseline A and its mapping report remain immutable.",
        ),
    )


class TableComposer:
    """Apply only caller-adjudicated table candidates to the shared CanonicalDocument B."""

    def compose(self, inputs: TableCompositionInput) -> TableCompositionResult:
        if not inputs.baseline.verify():
            raise ValueError("sealed CanonicalDocument A failed integrity verification")
        baseline_document = inputs.baseline.load_document()
        if baseline_document.document_id != inputs.working_document.document_id:
            raise ValueError("CanonicalDocument A and B must share logical document identity")
        if not inputs.page_result.selected_candidate_ids:
            return TableCompositionResult(
                page_result=inputs.page_result,
                working_document=inputs.working_document,
                reserved_text_source_ids=(),
            )
        if inputs.page_result.status not in {"completed", "partial"}:
            raise ValueError("selected table candidates require a completed or partial analysis result")

        text_by_id = {
            span.source_address.stable_id: span
            for block in inputs.text_blocks for span in block.spans
        }
        native_by_id = {
            item.source_address.stable_id: item for item in inputs.native_objects
        }
        alternatives = {
            item.candidate_id: item for item in inputs.page_result.alternatives
        }
        logical_table_ids = {
            candidate_id: group.logical_table_id
            for group in inputs.page_result.logical_groups
            for candidate_id in group.candidate_ids
        }
        logical_components = {
            group.logical_table_id: tuple(
                alternatives[candidate_id].region.bounds
                for candidate_id in group.candidate_ids
                if candidate_id in alternatives
                and alternatives[candidate_id].region.bounds is not None
            )
            for group in inputs.page_result.logical_groups
        }
        logical_rotations = {
            group.logical_table_id: tuple(
                alternatives[candidate_id].region.local_rotation_degrees
                for candidate_id in group.candidate_ids
                if candidate_id in alternatives
                and alternatives[candidate_id].region.bounds is not None
            )
            for group in inputs.page_result.logical_groups
        }
        logical_component_ids = {
            group.logical_table_id: tuple(
                alternatives[candidate_id].region.component_id
                for candidate_id in group.candidate_ids
                if candidate_id in alternatives
                and alternatives[candidate_id].region.bounds is not None
            )
            for group in inputs.page_result.logical_groups
        }
        builder = CanonicalDocumentBuilder(inputs.working_document)
        output_ids: list[str] = []
        dispositions: dict[str, SourceDisposition] = {}
        transformations: list[TransformationRecord] = []
        reserved_text_ids: set[str] = set()
        selected_content_owners: dict[str, str] = {}
        selected_slot_targets: dict[str, str] = {}
        slot_dispositions: list[TableSlotDisposition] = []

        for candidate_id in inputs.page_result.selected_candidate_ids:
            alternative = alternatives[candidate_id]
            table_output_start = len(output_ids)
            assignments_by_cell: dict[str, list[Any]] = {}
            for assignment in alternative.content_assignments:
                if assignment.status == "outside_region":
                    continue
                if assignment.status == "assigned" and assignment.cell_slot_id is not None:
                    prior_owner = selected_content_owners.get(assignment.source_id)
                    if prior_owner is not None and prior_owner != assignment.cell_slot_id:
                        raise ValueError(
                            f"source observation {assignment.source_id} is assigned to multiple selected cells"
                        )
                    selected_content_owners[assignment.source_id] = assignment.cell_slot_id
                    assignments_by_cell.setdefault(assignment.cell_slot_id, []).append(assignment)
                elif assignment.status in {
                    "ambiguous", "unassigned", "geometry_unavailable",
                }:
                    if assignment.source_id in dispositions:
                        raise ValueError(f"duplicate table disposition for {assignment.source_id}")
                    dispositions[assignment.source_id] = SourceDisposition(
                        source_id=assignment.source_id,
                        source_kind=assignment.source_kind,
                        disposition="unresolved",
                        reason=f"table cell ownership is {assignment.status}",
                    )

            candidate_text_ids = tuple(sorted(
                assignment.source_id
                for assignment in alternative.content_assignments
                if assignment.source_kind == "text_span" and assignment.status == "assigned"
            ))
            table_id = _id("table", candidate_id)
            logical_table_id = logical_table_ids.get(candidate_id, candidate_id)
            component_bounds = logical_components.get(
                logical_table_id,
                (alternative.region.bounds,) if alternative.region.bounds is not None else (),
            )
            component_rotations = logical_rotations.get(
                logical_table_id,
                (alternative.region.local_rotation_degrees,)
                if alternative.region.bounds is not None else (),
            )
            component_ids = logical_component_ids.get(
                logical_table_id,
                (alternative.region.component_id,)
                if alternative.region.bounds is not None else (),
            )
            row_widths = [len(row) for row in alternative.rows]
            has_irregular_slots = (
                len(set(row_widths)) > 1
                or any(slot.state == "missing_none" for row in alternative.rows for slot in row)
            )
            header = alternative.header
            header_levels = _header_levels(alternative)
            external_header = (
                header if isinstance(header, dict)
                and isinstance(header.get("external"), dict)
                and header["external"].get("value") is True
                else None
            )
            region_source_ids = {
                source_id
                for edge in alternative.region.edge_support
                for source_id in edge.source_ids
            } | set(alternative.region.alignment_source_ids)
            table_source_addresses = []
            for source_id in sorted(set(candidate_text_ids) | region_source_ids):
                source = text_by_id.get(source_id)
                native = native_by_id.get(source_id)
                if source is not None:
                    table_source_addresses.append(source.source_address)
                elif native is not None:
                    table_source_addresses.append(native.source_address)
            table_element = DocumentElement(
                id=table_id,
                type=ElementType.TABLE,
                page_number=inputs.page_result.page_number,
                sequence=len(inputs.working_document.roots),
                bounds=_bounds(alternative.region.bounds),
                source_addresses=table_source_addresses,
                payload=TablePayload(
                    layout="irregular" if has_irregular_slots else "grid",
                    header_row_count=len(header_levels) if header_levels else None,
                    native_row_count=alternative.row_count,
                    native_column_count=alternative.column_count,
                    attempt_id=alternative.attempt_id,
                    candidate_id=candidate_id,
                    logical_table_id=logical_table_id,
                    region_components=component_bounds,
                    region_component_ids=component_ids,
                    region_component_rotations=component_rotations,
                    coordinate_space=alternative.region.coordinate_space,
                    external_header=external_header,
                    native_header_rows=alternative.header_rows,
                    native_section_rows=alternative.section_rows,
                    native_extract_comparison_only=True,
                ),
                metadata={
                    "p4_specialist": "table_reconstruction",
                    "candidate_selection": "explicit_caller_adjudication",
                    "native_attempt_family": alternative.attempt_family,
                    "native_table_index": alternative.table_index,
                    "local_rotation_degrees": alternative.region.local_rotation_degrees,
                    "text_alignment_source_ids": list(alternative.region.alignment_source_ids),
                    "text_alignment_axes": list(alternative.region.alignment_axes),
                    "boundary_source_ids": sorted(region_source_ids),
                    "edge_support": [
                        item.model_dump(mode="json") for item in alternative.region.edge_support
                    ],
                    "native_extract_projection": alternative.native_extract_projection,
                    "native_header": header,
                    "native_header_rows": alternative.header_rows,
                    "native_section_rows": alternative.section_rows,
                    "logical_table_group": logical_table_id,
                    "logical_component_candidate_ids": [
                        candidate_id
                        for candidate_id, group_id in logical_table_ids.items()
                        if group_id == logical_table_id
                    ] or [candidate_id],
                    "reading_order_status": "source_order_only",
                },
            )
            builder.add_root(table_element)
            output_ids.append(str(table_id))

            for row_index, slots in enumerate(alternative.rows):
                row_id = _id("row", candidate_id, str(row_index))
                row_element = DocumentElement(
                    id=row_id,
                    type=ElementType.TABLE_ROW,
                    parent_id=table_id,
                    page_number=inputs.page_result.page_number,
                    sequence=row_index,
                    payload=TableRowPayload(
                        row_index=row_index,
                        is_header=row_index in header_levels,
                        header_level=header_levels.get(row_index),
                    ),
                    metadata={"native_row_index": row_index},
                )
                builder.add_child(table_id, row_element)
                output_ids.append(str(row_id))

                for slot in slots:
                    if slot.state in {"missing_none", "covered_by_span"}:
                        continue
                    cell_id = _id("cell", candidate_id, slot.slot_id)
                    row_span, column_span = slot.row_span, slot.column_span
                    cell_assignments = assignments_by_cell.get(slot.slot_id, [])
                    ordered_assignments = sorted(
                        cell_assignments,
                        key=lambda item: (
                            text_by_id[item.source_id].source_address.native_position
                            if item.source_id in text_by_id else
                            native_by_id[item.source_id].source_address.native_position
                            if item.source_id in native_by_id else (10**9,)
                        ),
                    )
                    cell_source_addresses: list[SourceAddress] = []
                    for assignment in ordered_assignments:
                        source = text_by_id.get(assignment.source_id)
                        native = native_by_id.get(assignment.source_id)
                        if source is not None:
                            cell_source_addresses.append(source.source_address)
                        elif native is not None:
                            cell_source_addresses.append(native.source_address)

                    cell_element = DocumentElement(
                        id=cell_id,
                        type=ElementType.TABLE_CELL,
                        parent_id=row_id,
                        page_number=inputs.page_result.page_number,
                        sequence=slot.column_index,
                        bounds=_bounds(slot.bounds),
                        source_addresses=cell_source_addresses,
                        payload=TableCellPayload(
                            row_index=slot.row_index,
                            column_index=slot.column_index,
                            slot_state=slot.state,
                            slot_id=slot.slot_id,
                            source_cell_index=slot.source_cell_index,
                            is_header=slot.row_index in header_levels,
                            row_span=row_span,
                            column_span=column_span,
                        ),
                        metadata={
                            "native_slot_state": slot.state,
                            "native_row_index": slot.row_index,
                            "native_column_index": slot.column_index,
                            "annotation_source_ids": [
                                item.source_id for item in cell_assignments
                                if item.source_kind == "annotation"
                            ],
                            "unresolved_native_source_ids": [
                                item.source_id for item in cell_assignments
                                if item.source_kind not in {"text_span", "drawing", "image_occurrence", "link", "widget", "annotation"}
                            ],
                        },
                    )
                    builder.add_child(row_id, cell_element)
                    output_ids.append(str(cell_id))
                    selected_slot_targets[slot.slot_id] = str(cell_id)

                    child_sequence = 0
                    for assignment in ordered_assignments:
                        source_id = assignment.source_id
                        span = text_by_id.get(source_id)
                        native = native_by_id.get(source_id)
                        if span is not None:
                            if source_id in reserved_text_ids:
                                raise ValueError(f"text source {source_id} was consumed twice")
                            segment_id = _id("text-segment", source_id)
                            segment = DocumentElement(
                                id=segment_id,
                                type=ElementType.TEXT_SEGMENT,
                                parent_id=cell_id,
                                page_number=inputs.page_result.page_number,
                                sequence=child_sequence,
                                bounds=_bounds(span.bounds),
                                source_addresses=[span.source_address],
                                payload=TextSegmentPayload(text=span.text, style=span.style),
                                metadata={
                                    "p4_specialist": "table_reconstruction",
                                    "text_preservation": "exact_captured_span_text",
                                    "source_native_position": list(span.source_address.native_position),
                                },
                            )
                            builder.add_child(cell_id, segment)
                            builder.mark_source_consumed(
                                inputs.page_result.page_number, source_id
                            )
                            reserved_text_ids.add(source_id)
                            if source_id in dispositions:
                                raise ValueError(f"duplicate text-span disposition for {source_id}")
                            dispositions[source_id] = SourceDisposition(
                                source_id=source_id,
                                source_kind="text_span",
                                disposition="represented",
                                canonical_target_ids=(str(cell_id), str(segment_id)),
                                reason="exact captured text span is represented inside its accepted table cell",
                            )
                            output_ids.append(str(segment_id))
                            child_sequence += 1
                            continue
                        if native is None:
                            continue
                        child = self._native_child(
                            native, cell_id, inputs.page_result.page_number, child_sequence
                        )
                        if child is not None:
                            builder.add_child(cell_id, child)
                            output_ids.append(str(child.id))
                            if source_id in dispositions:
                                raise ValueError(f"duplicate native-object disposition for {source_id}")
                            dispositions[source_id] = SourceDisposition(
                                source_id=source_id,
                                source_kind=native.kind,
                                disposition="represented",
                                canonical_target_ids=(str(cell_id), str(child.id)),
                                reason="source-backed native object is represented inside its accepted table cell",
                            )
                            child_sequence += 1
                        else:
                            if source_id in dispositions:
                                raise ValueError(f"duplicate native-object disposition for {source_id}")
                            dispositions[source_id] = SourceDisposition(
                                source_id=source_id,
                                source_kind=native.kind,
                                disposition="unresolved",
                                canonical_target_ids=(str(cell_id),),
                                reason=(
                                    "annotation remains a native observation; no canonical annotation element type is defined"
                                    if native.kind == "annotation" else
                                    f"no canonical cell-content element type is defined for {native.kind}"
                                ),
                            )
                        builder.mark_source_consumed(
                            inputs.page_result.page_number, source_id
                        )

            if candidate_text_ids:
                transformations.append(TransformationRecord(
                    transformation_id=str(_id("transformation", candidate_id, *candidate_text_ids)),
                    operation="compose_table_cells_from_native_topology",
                    rule_version="1.0",
                    input_source_ids=candidate_text_ids,
                    output_element_ids=tuple(output_ids[table_output_start:]),
                    evidence=(
                        f"native attempt {alternative.attempt_id}",
                        "P2 reverse-resolved RAWDICT source spans",
                        "cell-center containment assignment",
                        "Table.extract() retained only as a comparison projection",
                    ),
                ))
            for row in alternative.rows:
                for slot in row:
                    if slot.state == "missing_none":
                        disposition, reason = (
                            "missing_none", "native None slot is retained without a canonical cell"
                        )
                    elif slot.state == "covered_by_span":
                        disposition, reason = (
                            "covered_by_span", "native merged-cell span covers this positional slot"
                        )
                    elif slot.slot_id in selected_slot_targets:
                        disposition, reason = (
                            "emitted", "accepted topology slot is represented by a canonical table cell"
                        )
                    else:
                        disposition, reason = (
                            "unresolved", "accepted topology slot did not produce a canonical cell"
                        )
                    slot_dispositions.append(TableSlotDisposition(
                        candidate_id=candidate_id,
                        slot_id=slot.slot_id,
                        disposition=disposition,
                        canonical_target_ids=(
                            (selected_slot_targets[slot.slot_id],)
                            if disposition == "emitted" else ()
                        ),
                        covered_by_slot_id=(
                            slot.covered_by_slot_id if disposition == "covered_by_span" else None
                        ),
                        reason=reason,
                    ))

        for alternative in inputs.page_result.alternatives:
            if alternative.candidate_id in inputs.page_result.selected_candidate_ids:
                continue
            for row in alternative.rows:
                for slot in row:
                    disposition = (
                        "missing_none" if slot.state == "missing_none" else
                        "covered_by_span" if slot.state == "covered_by_span" else
                        "alternative_not_selected"
                    )
                    slot_dispositions.append(TableSlotDisposition(
                        candidate_id=alternative.candidate_id,
                        slot_id=slot.slot_id,
                        disposition=disposition,
                        covered_by_slot_id=(
                            slot.covered_by_slot_id if disposition == "covered_by_span" else None
                        ),
                        reason=(
                            "native None slot retained"
                            if disposition == "missing_none" else
                            "slot is covered by a merged-cell span"
                            if disposition == "covered_by_span" else
                            "candidate remains an unselected native alternative"
                        ),
                    ))

        if len(dispositions) != len(set(dispositions)):
            raise ValueError("table specialist produced duplicate source dispositions")
        if not inputs.baseline.verify():
            raise ValueError("CanonicalDocument A changed during table composition")
        working_document = builder.validate()
        page_result = TablePageResult.model_validate({
            **inputs.page_result.model_dump(mode="python"),
            "status": "partial",
            "source_dispositions": tuple(sorted(dispositions.values(), key=lambda item: item.source_id)),
            "transformations": tuple(transformations),
            "output_element_ids": tuple(output_ids),
            "slot_dispositions": tuple(slot_dispositions),
            "composition_applied": True,
            "findings": tuple(inputs.page_result.findings) + (
                SpecialistFinding(
                    code="TABLE_CANONICAL_COMPOSITION_APPLIED",
                    severity="info",
                    message="Explicitly accepted native topology was composed into the shared CanonicalDocument B.",
                    source_ids=tuple(sorted(reserved_text_ids)),
                ),
            ),
        })
        if inputs.mapping_report is not None:
            reconciliation = reconcile_table_result(
                baseline=inputs.baseline,
                mapping_report=inputs.mapping_report,
                page_result=page_result,
                working_document=working_document,
            )
            page_result = TablePageResult.model_validate({
                **page_result.model_dump(mode="python"),
                "reconciliation": reconciliation,
            })
        return TableCompositionResult(
            page_result=page_result,
            working_document=working_document,
            reserved_text_source_ids=tuple(sorted(reserved_text_ids)),
        )

    @staticmethod
    def _native_child(
        native: NativeObjectRecord,
        parent_id: UUID,
        page_number: int,
        sequence: int,
    ) -> DocumentElement | None:
        bounds = native.bounds
        spatial = None if bounds is None else SpatialBounds(
            x0=bounds.x0, y0=bounds.y0, x1=bounds.x1, y1=bounds.y1,
            coordinate_space=bounds.coordinate_space,
        )
        metadata: dict[str, Any] = {
            "p4_specialist": "table_reconstruction",
            "native_object_kind": native.kind,
        }
        common = {
            "parent_id": parent_id,
            "page_number": page_number,
            "sequence": sequence,
            "bounds": spatial,
            "source_addresses": [native.source_address],
            "metadata": metadata,
        }
        if native.kind == "image_occurrence":
            return DocumentElement(
                id=_id("image", native.source_address.stable_id),
                type=ElementType.IMAGE,
                payload=ImagePayload(
                    resource_id=native.payload.get("asset_sha256"),
                ),
                **common,
            )
        if native.kind == "drawing":
            return DocumentElement(
                id=_id("graphic", native.source_address.stable_id),
                type=ElementType.GRAPHIC,
                payload=GraphicPayload(graphic_kind="vector"),
                **common,
            )
        if native.kind == "link":
            target = native.payload.get("uri")
            if target is None and native.payload.get("page") is not None:
                target = f"page:{native.payload['page']}"
            if not target:
                return None
            return DocumentElement(
                id=_id("link", native.source_address.stable_id),
                type=ElementType.LINK,
                payload=LinkPayload(target=str(target), target_kind="unknown"),
                **common,
            )
        if native.kind == "widget":
            field_type = str(native.payload.get("field_type", "")).lower()
            field_kind = (
                "checkbox" if "check" in field_type else
                "radio" if "radio" in field_type else
                "signature" if "sign" in field_type else
                "text" if field_type else "unknown"
            )
            return DocumentElement(
                id=_id("form-field", native.source_address.stable_id),
                type=ElementType.FORM_FIELD,
                payload=FormFieldPayload(
                    field_kind=field_kind,
                    label=(
                        str(native.payload["field_name"])
                        if native.payload.get("field_name") is not None else None
                    ),
                    value=(
                        str(native.payload["field_value"])
                        if native.payload.get("field_value") is not None else None
                    ),
                ),
                **common,
            )
        if native.kind == "annotation":
            raw_type = native.payload.get("type")
            if isinstance(raw_type, (list, tuple)) and raw_type:
                annotation_kind = str(raw_type[-1])
            elif raw_type is not None:
                annotation_kind = str(raw_type)
            else:
                annotation_kind = "unknown"
            raw_info = native.payload.get("info")
            info = raw_info if isinstance(raw_info, Mapping) else {}
            raw_flags = native.payload.get("flags")
            return DocumentElement(
                id=_id("annotation", native.source_address.stable_id),
                type=ElementType.ANNOTATION,
                payload=AnnotationPayload(
                    annotation_kind=annotation_kind,
                    content=(str(info["content"]) if info.get("content") is not None else None),
                    author=(str(info["title"]) if info.get("title") is not None else None),
                    subject=(str(info["subject"]) if info.get("subject") is not None else None),
                    flags=(int(raw_flags) if isinstance(raw_flags, int) else None),
                ),
                metadata={
                    **metadata,
                    "native_annotation_payload": native.payload,
                    "annotation_representation": "typed_source_backed_child",
                },
                **{key: value for key, value in common.items() if key != "metadata"},
            )
        return None
