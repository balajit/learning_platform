"""Versioned, format-neutral CanonicalDocument contract.

Canonical elements share one typed hierarchy. Structural containers own ordered
children; content-bearing elements carry typed payloads; some elements do both.
"""
from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.models.v1.notation import NotationArtifact


class ElementType(StrEnum):
    """Semantic and structural roles available in a canonical document."""

    SECTION = "section"
    HEADING = "heading"
    PARAGRAPH = "paragraph"
    TEXT_SEGMENT = "text_segment"
    LINK = "link"
    EQUATION = "equation"
    TABLE = "table"
    TABLE_ROW = "table_row"
    TABLE_CELL = "table_cell"
    LIST = "list"
    LIST_ITEM = "list_item"
    FIGURE = "figure"
    IMAGE = "image"
    GRAPHIC = "graphic"
    CAPTION = "caption"
    CODE_BLOCK = "code_block"
    DEFINITION = "definition"
    EXERCISE = "exercise"
    QUESTION = "question"
    QUESTION_OPTION = "question_option"
    FORM_AREA = "form_area"
    FORM_FIELD = "form_field"
    ANNOTATION = "annotation"
    LINED_FIELD_GROUP = "lined_field_group"
    TABLE_OF_CONTENTS = "table_of_contents"
    TOC_ENTRY = "toc_entry"
    METADATA_BLOCK = "metadata_block"
    NOTE = "note"
    CALLOUT = "callout"
    REFERENCE = "reference"
    PAGE_BREAK = "page_break"
    PAGE_HEADER = "page_header"
    PAGE_FOOTER = "page_footer"


class TextSegmentPayload(BaseModel):
    type: Literal["text_segment"] = "text_segment"
    text: str
    language: str | None = None
    style: dict[str, Any] = Field(default_factory=dict)


class LinkPayload(BaseModel):
    type: Literal["link"] = "link"
    target: str
    target_kind: Literal["external", "internal", "page", "unknown"] = "external"


class EquationPayload(BaseModel):
    type: Literal["equation"] = "equation"
    latex: str | None = None
    mathml: str | None = None
    plain_text: str | None = None
    display: bool = False
    label: str | None = None
    # Additive, optional field: older Equation payloads remain deserializable.
    notation_artifact: NotationArtifact | None = None


class TablePayload(BaseModel):
    type: Literal["table"] = "table"
    layout: Literal["grid", "irregular", "unknown"] = "unknown"
    header_row_count: int | None = Field(default=None, ge=0)
    native_row_count: int | None = Field(default=None, ge=0)
    native_column_count: int | None = Field(default=None, ge=0)
    attempt_id: str | None = None
    candidate_id: str | None = None
    logical_table_id: str | None = None
    region_components: tuple[tuple[float, float, float, float], ...] = ()
    region_component_ids: tuple[str, ...] = ()
    region_component_rotations: tuple[float | None, ...] = ()
    coordinate_space: str | None = None
    external_header: dict[str, Any] | None = None
    native_header_rows: dict[str, Any] = Field(default_factory=dict)
    native_section_rows: dict[str, Any] = Field(default_factory=dict)
    native_extract_comparison_only: bool = True

    @model_validator(mode="after")
    def validate_region_components(self) -> TablePayload:
        lengths = {
            len(value) for value in (
                self.region_components,
                self.region_component_ids,
                self.region_component_rotations,
            ) if value
        }
        if len(lengths) > 1:
            raise ValueError("table component IDs, geometry and rotations must align")
        if self.region_components and not self.region_component_ids:
            raise ValueError("table component geometry requires stable component IDs")
        return self


class TableRowPayload(BaseModel):
    type: Literal["table_row"] = "table_row"
    row_index: int = Field(default=0, ge=0)
    is_header: bool = False
    header_level: int | None = Field(default=None, ge=0)


class TableCellPayload(BaseModel):
    type: Literal["table_cell"] = "table_cell"
    row_index: int = Field(default=0, ge=0)
    column_index: int = Field(default=0, ge=0)
    slot_state: Literal["geometry", "empty_geometry"] = "geometry"
    slot_id: str | None = None
    source_cell_index: int | None = Field(default=None, ge=0)
    row_span: int = Field(default=1, ge=1)
    column_span: int = Field(default=1, ge=1)
    is_header: bool = False
    horizontal_alignment: Literal["left", "center", "right", "justify"] | None = None
    vertical_alignment: Literal["top", "middle", "bottom"] | None = None


class ListPayload(BaseModel):
    type: Literal["list"] = "list"
    style: Literal["bullet", "numbered", "alpha", "roman", "checkbox", "unknown"] = "unknown"
    start: int | None = None


class ListItemPayload(BaseModel):
    type: Literal["list_item"] = "list_item"
    marker: str | None = None


class HeadingPayload(BaseModel):
    type: Literal["heading"] = "heading"
    level: int | None = Field(default=None, ge=1)


class ImagePayload(BaseModel):
    type: Literal["image"] = "image"
    resource_id: str | None = None
    alt_text: str | None = None
    media_type: str | None = None


class GraphicPayload(BaseModel):
    type: Literal["graphic"] = "graphic"
    graphic_kind: Literal["vector", "chart", "diagram", "shape", "unknown"] = "unknown"
    resource_id: str | None = None
    description: str | None = None


class DefinitionPayload(BaseModel):
    type: Literal["definition"] = "definition"
    term: str


class ExercisePayload(BaseModel):
    type: Literal["exercise"] = "exercise"
    exercise_kind: str = "unknown"
    title: str | None = None


class QuestionPayload(BaseModel):
    type: Literal["question"] = "question"
    question_kind: str = "unknown"


class QuestionOptionPayload(BaseModel):
    type: Literal["question_option"] = "question_option"
    label: str | None = None


class FormAreaPayload(BaseModel):
    type: Literal["form_area"] = "form_area"
    label: str | None = None


class FormFieldPayload(BaseModel):
    type: Literal["form_field"] = "form_field"
    field_kind: Literal["text", "checkbox", "radio", "signature", "unknown"] = "unknown"
    label: str | None = None
    value: str | None = None


class AnnotationPayload(BaseModel):
    type: Literal["annotation"] = "annotation"
    annotation_kind: str = "unknown"
    content: str | None = None
    title: str | None = None
    author: str | None = None
    subject: str | None = None
    flags: int | None = None


class LinedFieldGroupPayload(BaseModel):
    type: Literal["lined_field_group"] = "lined_field_group"
    label: str | None = None


class TableOfContentsPayload(BaseModel):
    type: Literal["table_of_contents"] = "table_of_contents"
    title: str | None = None


class TocEntryPayload(BaseModel):
    type: Literal["toc_entry"] = "toc_entry"
    label: str
    page_number: int | None = Field(default=None, ge=1)
    target_element_id: UUID | None = None


class MetadataBlockPayload(BaseModel):
    type: Literal["metadata_block"] = "metadata_block"
    key: str | None = None
    value: str | None = None
    entries: dict[str, str] = Field(default_factory=dict)


class CodeBlockPayload(BaseModel):
    type: Literal["code_block"] = "code_block"
    code: str
    language: str | None = None


class NotePayload(BaseModel):
    type: Literal["note"] = "note"
    text: str | None = None
    category: Literal["info", "tip", "warning", "danger", "unknown"] = "unknown"


class CalloutPayload(BaseModel):
    type: Literal["callout"] = "callout"
    title: str | None = None
    category: Literal["example", "non_example", "reminder", "unknown"] = "unknown"


class ReferencePayload(BaseModel):
    type: Literal["reference"] = "reference"
    label: str | None = None
    target: str | None = None
    reference_kind: Literal["bibliographic", "cross_reference", "unknown"] = "unknown"


class PageMarkerPayload(BaseModel):
    type: Literal["page_break", "page_header", "page_footer"]
    text: str | None = None
    page_number: int | None = Field(default=None, ge=1)


ElementPayload = Annotated[
    TextSegmentPayload
    | LinkPayload
    | EquationPayload
    | TablePayload
    | TableRowPayload
    | TableCellPayload
    | ListPayload
    | ListItemPayload
    | HeadingPayload
    | ImagePayload
    | GraphicPayload
    | DefinitionPayload
    | ExercisePayload
    | QuestionPayload
    | QuestionOptionPayload
    | FormAreaPayload
    | FormFieldPayload
    | AnnotationPayload
    | LinedFieldGroupPayload
    | TableOfContentsPayload
    | TocEntryPayload
    | MetadataBlockPayload
    | CodeBlockPayload
    | NotePayload
    | CalloutPayload
    | ReferencePayload
    | PageMarkerPayload,
    Field(discriminator="type"),
]


class SourceAddress(BaseModel):
    """Stable address of a native source observation."""

    model_config = ConfigDict(frozen=True)

    provider: str
    document_id: str
    page_number: int | None = None
    element_type: str
    native_position: tuple[int, ...] = ()
    stable_id: str


class PageGeometry(BaseModel):
    """Page dimensions and coordinate-space declaration."""

    width: float
    height: float
    rotation: int = 0
    coordinate_space: str = "mupdf-top-left-y-down"
    media_box: tuple[float, float, float, float] | None = None
    crop_box: tuple[float, float, float, float] | None = None


class SpatialBounds(BaseModel):
    """A bounding box in the declared page coordinate space."""

    x0: float
    y0: float
    x1: float
    y1: float
    coordinate_space: str = "mupdf-top-left-y-down"


class ExtractionPageBinding(BaseModel):
    """Compact canonical pointer to one page in immutable capture evidence."""

    page_number: int = Field(ge=1)
    extraction_id: str | None = None
    geometry: dict[str, Any] = Field(default_factory=dict)
    source_reference_count: int = 0
    transformation_count: int = 0
    status: Literal["captured", "failed", "unavailable"] = "unavailable"


class ExtractionCompleteness(BaseModel):
    """Document-level accounting for captured, projected, and certified evidence."""

    status: Literal["complete", "partial", "failed", "unknown"] = "unknown"
    certification_status: Literal["certified", "not_certified", "unavailable"] = "unavailable"
    census_status: Literal["succeeded", "unavailable", "failed"] = "unavailable"
    expected_pages: int = 0
    captured_pages: int = 0
    failed_pages: int = 0
    verified_pages: int = 0
    failed_verifications: int = 0
    warnings: list[str] = Field(default_factory=list)


class ExtractionBinding(BaseModel):
    """Reference from the canonical output to its immutable source archive."""

    manifest_id: str = ""
    archive_id: str = ""
    source_sha256: str = ""
    source_size: int = 0
    extraction_schema_version: str = ""
    extraction_status: Literal["complete", "partial", "failed", "unknown"] = "unknown"
    certification_status: Literal["certified", "not_certified", "unavailable"] = "unavailable"
    page_count: int = 0
    page_geometries: list[ExtractionPageBinding] = Field(default_factory=list)
    completeness: ExtractionCompleteness = Field(default_factory=ExtractionCompleteness)
    completeness_report_id: str = ""
    completeness_report: dict[str, Any] = Field(default_factory=dict)


class DocumentMetadata(BaseModel):
    """Format-neutral metadata about the source document."""

    origin_id: UUID | None = None
    title: str = ""
    author: str = ""
    subject: str = ""
    keywords: list[str] = Field(default_factory=list)
    creation_date: str = ""
    modification_date: str = ""
    language: str = ""
    page_count: int = 0
    file_size: int = 0
    file_type: str = ""
    checksum: str = ""
    custom: dict[str, Any] = Field(default_factory=dict)
    extraction: ExtractionBinding | None = None


class DocumentElement(BaseModel):
    """One typed canonical element in the document hierarchy."""

    id: UUID
    type: ElementType
    parent_id: UUID | None = None
    child_ids: list[UUID] = Field(default_factory=list)
    payload: ElementPayload | None = None
    page_number: int | None = Field(default=None, ge=1)
    sequence: int = 0
    bounds: SpatialBounds | None = None
    source_addresses: list[SourceAddress] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_payload_type(self) -> DocumentElement:
        required_payload_types = {
            ElementType.TEXT_SEGMENT,
            ElementType.LINK,
            ElementType.EQUATION,
            ElementType.IMAGE,
            ElementType.GRAPHIC,
            ElementType.CODE_BLOCK,
            ElementType.DEFINITION,
            ElementType.EXERCISE,
            ElementType.QUESTION,
            ElementType.FORM_FIELD,
            ElementType.ANNOTATION,
            ElementType.TOC_ENTRY,
            ElementType.METADATA_BLOCK,
            ElementType.REFERENCE,
        }
        if self.type in required_payload_types and self.payload is None:
            raise ValueError(f"{self.type.value} requires a typed payload")
        if self.payload is not None and self.payload.type != self.type.value:
            raise ValueError(
                f"element type {self.type.value!r} does not match "
                f"payload type {self.payload.type!r}"
            )
        return self


_INLINE = {ElementType.TEXT_SEGMENT, ElementType.LINK, ElementType.EQUATION}
_BLOCK = {
    ElementType.HEADING, ElementType.PARAGRAPH, ElementType.TABLE, ElementType.LIST,
    ElementType.FIGURE, ElementType.EQUATION, ElementType.CODE_BLOCK,
    ElementType.DEFINITION, ElementType.EXERCISE, ElementType.QUESTION,
    ElementType.FORM_AREA, ElementType.LINED_FIELD_GROUP, ElementType.TABLE_OF_CONTENTS,
    ElementType.METADATA_BLOCK, ElementType.NOTE, ElementType.CALLOUT,
    ElementType.REFERENCE, ElementType.PAGE_BREAK,
    ElementType.PAGE_HEADER, ElementType.PAGE_FOOTER, ElementType.ANNOTATION,
}
_ALLOWED_CHILDREN: dict[ElementType, set[ElementType]] = {
    ElementType.SECTION: _BLOCK | {ElementType.SECTION},
    ElementType.HEADING: _INLINE,
    ElementType.PARAGRAPH: _INLINE,
    ElementType.CAPTION: _INLINE,
    ElementType.LINK: {ElementType.TEXT_SEGMENT},
    ElementType.TABLE: {ElementType.TABLE_ROW, ElementType.CAPTION},
    ElementType.TABLE_ROW: {ElementType.TABLE_CELL},
    ElementType.TABLE_CELL: _BLOCK | _INLINE | {
        ElementType.SECTION, ElementType.FORM_FIELD, ElementType.IMAGE, ElementType.GRAPHIC,
        ElementType.ANNOTATION,
    },
    ElementType.LIST: {ElementType.LIST_ITEM},
    ElementType.LIST_ITEM: _BLOCK | _INLINE | {ElementType.SECTION},
    ElementType.FIGURE: {ElementType.IMAGE, ElementType.GRAPHIC, ElementType.CAPTION},
    ElementType.DEFINITION: _BLOCK | _INLINE,
    ElementType.EXERCISE: _BLOCK,
    ElementType.QUESTION: _BLOCK | {ElementType.QUESTION_OPTION},
    ElementType.QUESTION_OPTION: _BLOCK,
    ElementType.FORM_AREA: _BLOCK | {ElementType.FORM_FIELD, ElementType.LINED_FIELD_GROUP},
    ElementType.FORM_FIELD: _INLINE,
    ElementType.LINED_FIELD_GROUP: {ElementType.FORM_FIELD},
    ElementType.TABLE_OF_CONTENTS: {ElementType.TOC_ENTRY},
    ElementType.NOTE: _BLOCK | _INLINE,
    ElementType.CALLOUT: _BLOCK | _INLINE,
}


class PageRecord(BaseModel):
    page_number: int = Field(ge=1)
    geometry: PageGeometry
    source_address: SourceAddress
    origin_id: UUID | None = None


class PageElementInventoryItem(BaseModel):
    """Lightweight source-element entry used to track canonical construction."""

    source_id: str = Field(min_length=1)
    type: str = Field(min_length=1)
    status: Literal["pending", "consumed"] = "pending"


class PageElementInventory(BaseModel):
    """Per-page source-element consumption inventory owned by CanonicalDocument."""

    page_number: int = Field(ge=1)
    elements: list[PageElementInventoryItem] = Field(default_factory=list)


class NativeObjectRecord(BaseModel):
    """Inventory record for source facets not emitted as canonical elements."""

    kind: str
    page_number: int | None = None
    source_address: SourceAddress
    bounds: SpatialBounds | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    disposition: str = "retained_as_source_observation"


class OrderSequence(BaseModel):
    """An ordered source or reconstructed sequence with explicit scope."""

    sequence_id: str
    scope: str
    page_number: int | None = None
    region_id: str | None = None
    node_ids: list[UUID] = Field(default_factory=list)
    origin: str
    status: str = "source_order"
    evidence: dict[str, Any] = Field(default_factory=dict)


class ReadingOrder(BaseModel):
    """Separate source-order sequences from established reading order."""

    root_ids: list[UUID] = Field(default_factory=list)
    node_ids: list[UUID] = Field(default_factory=list)
    sequences: list[OrderSequence] = Field(default_factory=list)
    status: str = "not_established"


class FootnoteAssociation(BaseModel):
    """Typed page-local relation from an exact marker range to a note paragraph."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    association_id: str = Field(min_length=1)
    marker_element_id: UUID
    marker_source_id: str = Field(min_length=1)
    marker_start: int = Field(ge=0)
    marker_end: int = Field(gt=0)
    marker_text: str = Field(min_length=1)
    note_body_element_id: UUID
    note_body_source_ids: tuple[str, ...] = Field(min_length=1)
    page_number: int = Field(ge=1)
    evidence_source_ids: tuple[str, ...] = Field(min_length=2)
    rule_version: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_source_ranges(self) -> FootnoteAssociation:
        if self.marker_end - self.marker_start != len(self.marker_text):
            raise ValueError("footnote marker range length must equal its exact source text")
        if len(set(self.note_body_source_ids)) != len(self.note_body_source_ids):
            raise ValueError("footnote note-body source IDs must be unique")
        if self.marker_source_id in self.note_body_source_ids:
            raise ValueError("footnote marker and note body cannot share a source span")
        required_evidence = {self.marker_source_id, *self.note_body_source_ids}
        if set(self.evidence_source_ids) != required_evidence:
            raise ValueError("footnote association evidence must exactly match marker and note-body sources")
        if len(set(self.evidence_source_ids)) != len(self.evidence_source_ids):
            raise ValueError("footnote association evidence source IDs must be unique")
        return self


class CanonicalDocument(BaseModel):
    """Format-neutral canonical document envelope; schema version is metadata."""

    schema_version: str = "1.2"
    document_id: str
    source: str = ""
    metadata: DocumentMetadata = Field(default_factory=DocumentMetadata)
    pages: list[PageRecord] = Field(default_factory=list)
    page_element_inventory: list[PageElementInventory] = Field(default_factory=list)
    roots: list[UUID] = Field(default_factory=list)
    nodes: list[DocumentElement] = Field(default_factory=list)
    reading_order: ReadingOrder = Field(default_factory=ReadingOrder)
    footnote_associations: list[FootnoteAssociation] = Field(default_factory=list)
    native_objects: list[NativeObjectRecord] = Field(default_factory=list)
    diagnostics: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_element_graph(self) -> CanonicalDocument:
        by_id = {element.id: element for element in self.nodes}
        if len(by_id) != len(self.nodes):
            raise ValueError("Canonical element IDs must be unique")

        inventory_page_numbers = [page.page_number for page in self.page_element_inventory]
        if len(set(inventory_page_numbers)) != len(inventory_page_numbers):
            raise ValueError("Page element inventory page numbers must be unique")
        known_page_numbers = {page.page_number for page in self.pages}
        inventory_source_ids = [
            item.source_id
            for page_inventory in self.page_element_inventory
            for item in page_inventory.elements
        ]
        if len(set(inventory_source_ids)) != len(inventory_source_ids):
            raise ValueError("Page element inventory source IDs must be unique")
        for page_inventory in self.page_element_inventory:
            if page_inventory.page_number not in known_page_numbers:
                raise ValueError(
                    f"Page element inventory references unknown page "
                    f"{page_inventory.page_number}"
                )

        expected_roots = [element.id for element in self.nodes if element.parent_id is None]
        if set(self.roots) != set(expected_roots) or len(self.roots) != len(expected_roots):
            raise ValueError("roots must contain every and only parentless element exactly once")

        for element in self.nodes:
            if (
                isinstance(element.payload, TocEntryPayload)
                and element.payload.target_element_id is not None
                and element.payload.target_element_id not in by_id
            ):
                raise ValueError(
                    f"table-of-contents entry {element.id} references missing target "
                    f"{element.payload.target_element_id}"
                )
            if len(set(element.child_ids)) != len(element.child_ids):
                raise ValueError(f"element {element.id} contains duplicate child IDs")
            if element.parent_id is None and element.type not in _BLOCK | {ElementType.SECTION}:
                raise ValueError(f"{element.type.value} cannot be a document root")
            if (
                element.parent_id is None
                and element.type is ElementType.EQUATION
                and isinstance(element.payload, EquationPayload)
                and not element.payload.display
            ):
                raise ValueError("inline equations cannot be document roots")
            for child_id in element.child_ids:
                child = by_id.get(child_id)
                if child is None:
                    raise ValueError(f"element {element.id} references missing child {child_id}")
                if child.parent_id != element.id:
                    raise ValueError(f"parent/child mismatch for element {child_id}")
                if child.type not in _ALLOWED_CHILDREN.get(element.type, set()):
                    raise ValueError(f"{element.type.value} cannot contain {child.type.value}")
                if child.type is ElementType.EQUATION and isinstance(
                    child.payload, EquationPayload
                ):
                    if element.type in {
                        ElementType.PARAGRAPH, ElementType.HEADING, ElementType.CAPTION,
                        ElementType.LINK,
                    } and child.payload.display:
                        raise ValueError("display equations cannot be inline children")
                    if element.type is ElementType.SECTION and not child.payload.display:
                        raise ValueError("inline equations must be owned by an inline container")
            if element.parent_id is not None:
                parent = by_id.get(element.parent_id)
                if parent is None or element.id not in parent.child_ids:
                    raise ValueError(f"missing or inconsistent parent for element {element.id}")

        association_ids = [item.association_id for item in self.footnote_associations]
        if len(set(association_ids)) != len(association_ids):
            raise ValueError("footnote association IDs must be unique")
        association_pairs: set[tuple[UUID, int, int, UUID]] = set()
        for association in self.footnote_associations:
            marker = by_id.get(association.marker_element_id)
            note_body = by_id.get(association.note_body_element_id)
            if marker is None or note_body is None:
                raise ValueError("footnote association references a missing canonical element")
            if marker.type is not ElementType.TEXT_SEGMENT or not isinstance(
                marker.payload, TextSegmentPayload
            ):
                raise ValueError("footnote marker target must be a text segment")
            if note_body.type is not ElementType.PARAGRAPH:
                raise ValueError("footnote note-body target must be a paragraph")
            if marker.page_number != association.page_number or (
                note_body.page_number != association.page_number
            ):
                raise ValueError("footnote association targets must remain on its physical page")
            if association.page_number not in known_page_numbers:
                raise ValueError("footnote association references an unknown physical page")
            marker_addresses = {
                item.stable_id: item for item in marker.source_addresses
            }
            marker_address = marker_addresses.get(association.marker_source_id)
            if marker_address is None:
                raise ValueError("footnote marker source does not belong to its target text segment")
            if (
                marker_address.document_id != self.document_id
                or marker_address.page_number != association.page_number
            ):
                raise ValueError("footnote marker source belongs to another document or page")
            marker_text = marker.payload.text[
                association.marker_start:association.marker_end
            ]
            if marker_text != association.marker_text:
                raise ValueError("footnote marker range does not match exact canonical source text")
            note_addresses = {
                item.stable_id: item for item in note_body.source_addresses
            }
            if set(association.note_body_source_ids) != set(note_addresses):
                raise ValueError("footnote relation must retain every source span of its note paragraph")
            if any(
                note_addresses[source_id].document_id != self.document_id
                or note_addresses[source_id].page_number != association.page_number
                for source_id in association.note_body_source_ids
            ):
                raise ValueError("footnote note-body source belongs to another document or page")
            pair = (
                association.marker_element_id,
                association.marker_start,
                association.marker_end,
                association.note_body_element_id,
            )
            if pair in association_pairs:
                raise ValueError("duplicate footnote marker-to-note-body association")
            association_pairs.add(pair)

        visited: set[UUID] = set()
        active: set[UUID] = set()

        def visit(element_id: UUID) -> None:
            if element_id in active:
                raise ValueError("Canonical element hierarchy contains a cycle")
            if element_id in visited:
                raise ValueError("Canonical element is reachable more than once")
            active.add(element_id)
            for child_id in by_id[element_id].child_ids:
                visit(child_id)
            active.remove(element_id)
            visited.add(element_id)

        for root_id in self.roots:
            visit(root_id)
        if len(visited) != len(self.nodes):
            raise ValueError("Every canonical element must be reachable from exactly one root")

        if self.reading_order.root_ids != self.roots:
            raise ValueError("reading_order.root_ids must preserve the canonical root sequence")
        if len(set(self.reading_order.node_ids)) != len(self.reading_order.node_ids):
            raise ValueError("A reading-order sequence cannot contain duplicate element IDs")
        sequence_ids = [sequence.sequence_id for sequence in self.reading_order.sequences]
        if len(set(sequence_ids)) != len(sequence_ids):
            raise ValueError("Order sequence IDs must be unique")
        for element_id in self.reading_order.node_ids:
            if element_id not in by_id:
                raise ValueError(f"reading order references missing element {element_id}")
        for sequence in self.reading_order.sequences:
            if len(set(sequence.node_ids)) != len(sequence.node_ids):
                raise ValueError(f"Order sequence {sequence.sequence_id} contains duplicate IDs")
            for element_id in sequence.node_ids:
                if element_id not in by_id:
                    raise ValueError(
                        f"Order sequence {sequence.sequence_id} references missing element "
                        f"{element_id}"
                    )
        return self


# Compatibility name for callers that still use the graph-oriented term.
DocumentNode = DocumentElement
