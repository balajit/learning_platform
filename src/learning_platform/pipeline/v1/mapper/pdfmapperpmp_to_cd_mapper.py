"""Pure projection from captured observations into CanonicalDocument.

This module deliberately has no PyMuPDF dependency and never opens a PDF.
Capture adapters own PyMuPDF and provide the versioned serializable input below.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from uuid import UUID, uuid5

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.models.v1.document import (
    CanonicalDocument,
    DocumentElement,
    DocumentMetadata,
    ElementType,
    NativeObjectRecord,
    OrderSequence,
    PageElementInventory,
    PageElementInventoryItem,
    PageGeometry,
    PageRecord,
    ReadingOrder,
    SourceAddress,
    SpatialBounds,
    TextSegmentPayload,
)

_NAMESPACE = UUID("4f8eec6e-c250-5ec4-8c45-4c3c9b0c1a11")


class CapturedTextSpan(BaseModel):
    """One already-captured text span; no provider object is permitted."""

    model_config = ConfigDict(frozen=True)

    source_address: SourceAddress
    text: str
    bounds: tuple[float, float, float, float] | None = None
    style: dict[str, Any] = Field(default_factory=dict)


class CapturedTextBlock(BaseModel):
    """A source text block with the captured line/span grouping preserved."""

    model_config = ConfigDict(frozen=True)

    source_address: SourceAddress
    bounds: tuple[float, float, float, float] | None = None
    spans: list[CapturedTextSpan] = Field(default_factory=list)
    line_geometry: list[dict[str, Any]] = Field(default_factory=list)
    native_block_type: int = 0


class CapturedPage(BaseModel):
    """Serializable page observations produced by the capture boundary."""

    model_config = ConfigDict(frozen=True)

    page_number: int = Field(ge=1)
    geometry: PageGeometry
    source_address: SourceAddress
    source_elements: list[SourceAddress] = Field(default_factory=list)
    text_blocks: list[CapturedTextBlock] = Field(default_factory=list)
    native_objects: list[NativeObjectRecord] = Field(default_factory=list)
    outcome: str = "captured"

    @model_validator(mode="after")
    def validate_source_elements(self) -> "CapturedPage":
        declared_ids = [item.stable_id for item in self.source_elements]
        declared_id_set = set(declared_ids)
        if len(declared_id_set) != len(declared_ids):
            raise ValueError("page source element IDs must be unique")
        required_sources = [
            source
            for block in self.text_blocks
            for source in (block.source_address, *(span.source_address for span in block.spans))
        ] + [item.source_address for item in self.native_objects]
        missing = sorted(
            source.stable_id
            for source in required_sources
            if source.stable_id not in declared_id_set
        )
        if missing:
            raise ValueError(
                "page source_elements must include every typed mapper observation; "
                f"missing: {', '.join(missing)}"
            )
        foreign_page_sources = [
            source.stable_id
            for source in self.source_elements
            if source.page_number != self.page_number
        ]
        if foreign_page_sources:
            raise ValueError(
                "page source_elements must reference the containing page; "
                f"foreign: {', '.join(foreign_page_sources)}"
            )
        return self


class CaptureObservationDocument(BaseModel):
    """Versioned mapper input; archive adapters and tests share this contract."""

    model_config = ConfigDict(frozen=True)

    contract_version: str = "1.0"
    document_id: str
    source: str = ""
    source_sha256: str
    archive_id: str
    mapper_profile: str = "pymupdf-native-v1"
    metadata: dict[str, Any] = Field(default_factory=dict)
    expected_page_count: int = Field(ge=0)
    pages: list[CapturedPage] = Field(default_factory=list)
    document_native_objects: list[NativeObjectRecord] = Field(default_factory=list)
    diagnostics: list[str] = Field(default_factory=list)


class ObservationMapping(BaseModel):
    """Mapping disposition for one capture observation."""

    model_config = ConfigDict(frozen=True)

    source_reference_id: str
    disposition: str
    canonical_element_ids: tuple[UUID, ...] = ()
    reason: str | None = None


class BaselineMappingReport(BaseModel):
    """Capture-to-A mapping fidelity, with forward and reverse lookup."""

    model_config = ConfigDict(frozen=True)

    contract_version: str = "1.0"
    mapper_version: str = "1.0"
    archive_id: str
    source_sha256: str
    observations: tuple[ObservationMapping, ...]
    reverse_lookup: dict[str, tuple[str, ...]]


class BaselineMappingResult(BaseModel):
    """Independent mapper output and its fidelity report."""

    document: CanonicalDocument
    mapping_report: BaselineMappingReport


def _stable_uuid(source: SourceAddress) -> UUID:
    return uuid5(_NAMESPACE, source.stable_id)


def _bounds(value: tuple[float, float, float, float] | None) -> SpatialBounds | None:
    if value is None:
        return None
    return SpatialBounds(x0=value[0], y0=value[1], x1=value[2], y1=value[3])


def _metadata(raw: Mapping[str, Any], page_count: int, source_sha256: str) -> DocumentMetadata:
    keywords = raw.get("keywords") or ""
    if isinstance(keywords, str):
        keyword_values = [item.strip() for item in keywords.split(",") if item.strip()]
    elif isinstance(keywords, list):
        keyword_values = [str(item) for item in keywords]
    else:
        keyword_values = []
    return DocumentMetadata(
        title=str(raw.get("title") or ""),
        author=str(raw.get("author") or ""),
        subject=str(raw.get("subject") or ""),
        keywords=keyword_values,
        creation_date=str(raw.get("creationDate") or raw.get("creation_date") or ""),
        modification_date=str(raw.get("modDate") or raw.get("modification_date") or ""),
        page_count=page_count,
        file_type="pdf",
        checksum=source_sha256,
        custom={"captured_metadata": dict(raw)},
    )


class PdfMapperPmpToCdMapper:
    """Deterministic mapper over captured observations, independently of capture."""

    mapper_version = "1.0"

    def map_document(self, capture: CaptureObservationDocument) -> BaselineMappingResult:
        if capture.contract_version != "1.0":
            raise ValueError(f"unsupported capture-observation contract: {capture.contract_version}")
        if not capture.document_id or not capture.source_sha256 or not capture.archive_id:
            raise ValueError("document_id, source_sha256 and archive_id are required")
        if len(capture.pages) > capture.expected_page_count:
            raise ValueError("captured page count exceeds expected page count")

        elements: list[DocumentElement] = []
        page_records: list[PageRecord] = []
        page_sequences: list[OrderSequence] = []
        mappings: dict[str, ObservationMapping] = {}
        reverse: dict[str, list[str]] = {}
        inventory_by_source_id: dict[str, PageElementInventoryItem] = {}
        page_element_inventories: list[PageElementInventory] = []
        native = list(capture.document_native_objects)
        diagnostics = list(capture.diagnostics)

        def record(source: SourceAddress, disposition: str, targets: list[UUID], reason: str | None = None) -> None:
            inventory_item = inventory_by_source_id.get(source.stable_id)
            if inventory_item is not None:
                inventory_item.status = "consumed"
            mappings[source.stable_id] = ObservationMapping(
                source_reference_id=source.stable_id,
                disposition=disposition,
                canonical_element_ids=tuple(targets),
                reason=reason,
            )
            for target in targets:
                reverse.setdefault(str(target), []).append(source.stable_id)

        for page in sorted(capture.pages, key=lambda item: item.page_number):
            page_records.append(PageRecord(
                page_number=page.page_number,
                geometry=page.geometry,
                source_address=page.source_address,
            ))
            page_inventory_items: list[PageElementInventoryItem] = []

            page_source_ids: set[str] = set()

            def add_inventory_item(source: SourceAddress) -> None:
                if source.stable_id in page_source_ids:
                    return
                if source.stable_id in inventory_by_source_id:
                    raise ValueError(
                        f"duplicate page element source ID: {source.stable_id}"
                    )
                item = PageElementInventoryItem(
                    source_id=source.stable_id,
                    type=source.element_type,
                )
                page_inventory_items.append(item)
                inventory_by_source_id[source.stable_id] = item
                page_source_ids.add(source.stable_id)

            # The capture inventory is authoritative for page elements. Include
            # any mapper-contract observations omitted by older fixture inputs.
            for source in page.source_elements:
                add_inventory_item(source)
            for source_block in page.text_blocks:
                add_inventory_item(source_block.source_address)
                for source_span in source_block.spans:
                    add_inventory_item(source_span.source_address)
            for source_native_object in page.native_objects:
                add_inventory_item(source_native_object.source_address)

            page_element_inventories.append(PageElementInventory(
                page_number=page.page_number,
                elements=page_inventory_items,
            ))
            record(page.source_address, "mapped", [], "page geometry is represented by PageRecord")
            page_roots: list[UUID] = []
            for block_index, block in enumerate(page.text_blocks):
                block_id = _stable_uuid(block.source_address)
                child_ids: list[UUID] = []
                children: list[DocumentElement] = []
                for span_index, span in enumerate(block.spans):
                    if not span.text:
                        record(span.source_address, "intentionally_excluded", [], "empty captured span")
                        continue
                    span_id = _stable_uuid(span.source_address)
                    children.append(DocumentElement(
                        id=span_id,
                        type=ElementType.TEXT_SEGMENT,
                        parent_id=block_id,
                        payload=TextSegmentPayload(text=span.text, style=dict(span.style)),
                        page_number=page.page_number,
                        sequence=len(elements) + len(children) + 1,
                        bounds=_bounds(span.bounds),
                        source_addresses=[span.source_address],
                        metadata={
                            "capture_profile": capture.mapper_profile,
                            "native_block_index": block_index,
                            "native_span_index": span_index,
                            "identity_kind": "origin",
                        },
                    ))
                    child_ids.append(span_id)
                    record(span.source_address, "mapped", [span_id])
                if not child_ids:
                    record(block.source_address, "intentionally_excluded", [], "block has no non-empty text spans")
                    continue
                paragraph = DocumentElement(
                    id=block_id,
                    type=ElementType.PARAGRAPH,
                    child_ids=child_ids,
                    page_number=page.page_number,
                    sequence=len(elements),
                    bounds=_bounds(block.bounds),
                    source_addresses=[block.source_address],
                    metadata={
                        "capture_profile": capture.mapper_profile,
                        "native_block_type": block.native_block_type,
                        "line_geometry": [dict(line) for line in block.line_geometry],
                        "projection_status": "source_text_block",
                        "semantic_classification": "not_established",
                        "identity_kind": "origin",
                    },
                )
                elements.extend([paragraph, *children])
                page_roots.append(block_id)
                record(block.source_address, "mapped", [block_id])
            for observation in page.native_objects:
                native.append(observation)
                record(observation.source_address, "retained_as_native_observation", [])
            if page.outcome != "captured":
                diagnostics.append(f"page {page.page_number} capture outcome: {page.outcome}")
            if page_roots:
                page_sequences.append(OrderSequence(
                    sequence_id=f"page-{page.page_number}-capture-order",
                    scope="page",
                    page_number=page.page_number,
                    node_ids=page_roots,
                    origin="capture_observation_order",
                    status="source_order",
                    evidence={"meaning": "captured provider sequence; not asserted reading order"},
                ))

        roots = [element.id for element in elements if element.parent_id is None]
        document = CanonicalDocument(
            document_id=capture.document_id,
            source=capture.source,
            metadata=_metadata(capture.metadata, capture.expected_page_count, capture.source_sha256),
            pages=page_records,
            page_element_inventory=page_element_inventories,
            roots=roots,
            nodes=elements,
            reading_order=ReadingOrder(
                root_ids=roots,
                node_ids=[],
                sequences=page_sequences,
                status="not_established",
            ),
            native_objects=native,
            diagnostics=diagnostics,
        )
        report = BaselineMappingReport(
            mapper_version=self.mapper_version,
            archive_id=capture.archive_id,
            source_sha256=capture.source_sha256,
            observations=tuple(mappings[key] for key in sorted(mappings)),
            reverse_lookup={key: tuple(sorted(value)) for key, value in sorted(reverse.items())},
        )
        return BaselineMappingResult(document=document, mapping_report=report)


def map_capture_observations(capture: CaptureObservationDocument) -> BaselineMappingResult:
    """Convenience entry point for production archive adapters and unit fixtures."""
    return PdfMapperPmpToCdMapper().map_document(capture)
