"""Adapter from composed P4 table outputs to the owner-neutral SD-18 region contract."""
from __future__ import annotations

from learning_platform.models.v1.document import (
    CanonicalDocument,
    ElementType,
    TableCellPayload,
    TablePayload,
)
from learning_platform.pipeline.v1.specialists.page_layout import (
    PageLayoutCanonicalRegionReference,
)
from learning_platform.pipeline.v1.specialists.tables.contracts import TablePageResult


def build_table_page_layout_references(
    page_result: TablePageResult,
    canonical_document: CanonicalDocument,
) -> tuple[PageLayoutCanonicalRegionReference, ...]:
    """Expose table region geometry while preserving canonical element ownership."""
    if not page_result.composition_applied and page_result.selected_candidate_ids:
        raise ValueError("selected table overlays require completed canonical table composition")

    nodes_by_id = {str(element.id): element for element in canonical_document.nodes}
    tables_by_candidate: dict[str, list[tuple[str, TablePayload, int | None]]] = {}
    for element in canonical_document.nodes:
        if element.type is ElementType.TABLE and isinstance(element.payload, TablePayload):
            candidate_id = element.payload.candidate_id
            if candidate_id:
                tables_by_candidate.setdefault(candidate_id, []).append(
                    (str(element.id), element.payload, element.page_number)
                )

    selected = set(page_result.selected_candidate_ids)
    if page_result.alternatives and not page_result.attempt_collection_id:
        raise ValueError("table alternatives require their exact P2 facet-collection identity")
    references: list[PageLayoutCanonicalRegionReference] = []
    for alternative in page_result.alternatives:
        component = alternative.region
        if component.page_number != page_result.page_number:
            raise ValueError("table region component belongs to another physical page")
        expected_candidate_id = f"{alternative.attempt_id}:table:{alternative.table_index}"
        if alternative.candidate_id != expected_candidate_id:
            raise ValueError("table candidate identity differs from its captured attempt and index")
        canonical_matches = tables_by_candidate.get(alternative.candidate_id, [])
        if alternative.candidate_id in selected:
            if len(canonical_matches) != 1:
                raise ValueError(
                    "each selected table candidate must resolve to exactly one "
                    "canonical TABLE element"
                )
            canonical_id, payload, canonical_page = canonical_matches[0]
            if canonical_page != page_result.page_number:
                raise ValueError("canonical table element belongs to another physical page")
            if component.bounds is not None:
                try:
                    component_index = payload.region_component_ids.index(component.component_id)
                except ValueError as exc:
                    raise ValueError(
                        "canonical table payload does not retain its region component identity"
                    ) from exc
                if payload.coordinate_space != component.coordinate_space:
                    raise ValueError(
                        "canonical table coordinate space differs from its region evidence"
                    )
                if (
                    component_index >= len(payload.region_components)
                    or payload.region_components[component_index] != component.bounds
                ):
                    raise ValueError("canonical table geometry differs from its region evidence")
                if (
                    component_index >= len(payload.region_component_rotations)
                    or payload.region_component_rotations[component_index]
                    != component.local_rotation_degrees
                ):
                    raise ValueError("canonical table rotation differs from its region evidence")
            disposition = "active"
            table_element_id = canonical_id
        else:
            if canonical_matches:
                raise ValueError(
                    "unselected table alternatives cannot have canonical TABLE elements"
                )
            canonical_id = None
            table_element_id = None
            disposition = "alternative_not_selected"

        references.append(PageLayoutCanonicalRegionReference(
            region_family="table",
            page_number=page_result.page_number,
            candidate_id=alternative.candidate_id,
            component_id=component.component_id,
            source_collection_identity=page_result.attempt_collection_id,
            source_group_id=alternative.attempt_id,
            source_item_index=alternative.table_index,
            canonical_element_id=canonical_id,
            disposition=disposition,
            bounds=component.bounds,
            coordinate_space=component.coordinate_space if component.bounds is not None else None,
            local_rotation_degrees=component.local_rotation_degrees,
        ))

        if table_element_id is not None:
            for cell in canonical_document.nodes:
                if (
                    cell.type is not ElementType.TABLE_CELL
                    or not isinstance(cell.payload, TableCellPayload)
                    or cell.page_number != page_result.page_number
                ):
                    continue
                row = nodes_by_id.get(str(cell.parent_id)) if cell.parent_id is not None else None
                if (
                    row is None
                    or row.type is not ElementType.TABLE_ROW
                    or str(row.parent_id) != table_element_id
                ):
                    continue
                if not cell.payload.slot_id:
                    raise ValueError("canonical table cells must retain their source slot identity")
                cell_bounds = cell.bounds
                references.append(PageLayoutCanonicalRegionReference(
                    region_family="table_cell",
                    page_number=page_result.page_number,
                    candidate_id=alternative.candidate_id,
                    component_id=cell.payload.slot_id,
                    source_collection_identity=page_result.attempt_collection_id,
                    source_group_id=alternative.attempt_id,
                    source_item_index=alternative.table_index,
                    canonical_element_id=str(cell.id),
                    canonical_parent_element_id=str(cell.parent_id),
                    disposition="active",
                    bounds=(
                        (cell_bounds.x0, cell_bounds.y0, cell_bounds.x1, cell_bounds.y1)
                        if cell_bounds is not None else None
                    ),
                    coordinate_space=(
                        cell_bounds.coordinate_space if cell_bounds is not None else None
                    ),
                ))
    return tuple(sorted(
        references,
        key=lambda item: (item.region_family, item.candidate_id, item.component_id),
    ))
