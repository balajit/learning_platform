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
    ExtractionBinding,
    ExtractionCompleteness,
    ExtractionPageBinding,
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
    coordinate_space: str = "mupdf-top-left-y-down-unrotated"
    style: dict[str, Any] = Field(default_factory=dict)


class CapturedTextBlock(BaseModel):
    """A source text block with the captured line/span grouping preserved."""

    model_config = ConfigDict(frozen=True)

    source_address: SourceAddress
    bounds: tuple[float, float, float, float] | None = None
    coordinate_space: str = "mupdf-top-left-y-down-unrotated"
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
            or source.document_id != self.source_address.document_id
        ]
        if self.source_address.page_number != self.page_number:
            raise ValueError("page source address must identify the containing physical page")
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
    manifest_id: str = ""
    source_size: int = 0
    page_outcomes: list[dict[str, Any]] = Field(default_factory=list)
    capture_status: str = "unknown"
    mapper_profile: str = "pymupdf-native-v1"
    metadata: dict[str, Any] = Field(default_factory=dict)
    expected_page_count: int = Field(ge=0)
    pages: list[CapturedPage] = Field(default_factory=list)
    document_native_objects: list[NativeObjectRecord] = Field(default_factory=list)
    diagnostics: list[str] = Field(default_factory=list)


class ObservationMapping(BaseModel):
    """Mapping disposition and stable canonical target identities for one observation."""

    model_config = ConfigDict(frozen=True)

    source_reference_id: str
    disposition: str
    canonical_target_ids: tuple[UUID, ...] = ()
    reason: str | None = None

    @model_validator(mode="after")
    def validate_mapped_targets(self) -> "ObservationMapping":
        if self.disposition == "mapped" and not self.canonical_target_ids:
            raise ValueError("mapped observations must identify at least one canonical target")
        return self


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
        """Project only source facts with a direct, non-semantic canonical equivalent.

        Raw text blocks/spans remain explicit unsupported observations here: turning a
        provider block into a paragraph would classify content before the specialist
        pipeline has established text flow and semantic structure.
        """
        if capture.contract_version != "1.0":
            raise ValueError(f"unsupported capture-observation contract: {capture.contract_version}")
        if not capture.document_id or not capture.source_sha256 or not capture.archive_id:
            raise ValueError("document_id, source_sha256 and archive_id are required")
        if len(capture.source_sha256) != 64 or any(ch not in "0123456789abcdef" for ch in capture.source_sha256.lower()):
            raise ValueError("source_sha256 must be a 64-character hexadecimal digest")
        if len(capture.pages) > capture.expected_page_count:
            raise ValueError("captured page count exceeds expected page count")

        elements: list[DocumentElement] = []
        page_records: list[PageRecord] = []
        mappings: dict[str, ObservationMapping] = {}
        reverse: dict[str, list[str]] = {}
        inventory_by_source_id: dict[str, PageElementInventoryItem] = {}
        page_element_inventories: list[PageElementInventory] = []
        native = []
        diagnostics = list(capture.diagnostics)

        def record(
            source: SourceAddress,
            disposition: str,
            targets: list[UUID] | None = None,
            reason: str | None = None,
        ) -> None:
            target_ids = targets or []
            if source.stable_id in mappings:
                raise ValueError(f"duplicate capture observation identity: {source.stable_id}")
            inventory_item = inventory_by_source_id.get(source.stable_id)
            if inventory_item is not None and disposition in {
                "mapped", "retained_as_native_observation"
            }:
                inventory_item.status = "consumed"
            mappings[source.stable_id] = ObservationMapping(
                source_reference_id=source.stable_id,
                disposition=disposition,
                canonical_target_ids=tuple(target_ids),
                reason=reason,
            )
            for target in target_ids:
                reverse.setdefault(str(target), []).append(source.stable_id)

        for page in sorted(capture.pages, key=lambda item: item.page_number):
            if page.page_number > capture.expected_page_count:
                raise ValueError(f"page {page.page_number} exceeds expected_page_count")
            if page.source_address.document_id != capture.document_id:
                raise ValueError("page source address document identity differs from capture document")
            if page.source_address.page_number != page.page_number:
                raise ValueError("page source address does not identify its physical page")
            if page.geometry.width <= 0 or page.geometry.height <= 0:
                diagnostics.append(f"page {page.page_number} has invalid non-positive geometry")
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
                    raise ValueError(f"duplicate page element source ID: {source.stable_id}")
                item = PageElementInventoryItem(source_id=source.stable_id, type=source.element_type)
                page_inventory_items.append(item)
                inventory_by_source_id[source.stable_id] = item
                page_source_ids.add(source.stable_id)

            for source in page.source_elements:
                add_inventory_item(source)
            for block in page.text_blocks:
                add_inventory_item(block.source_address)
                for span in block.spans:
                    add_inventory_item(span.source_address)
            for item in page.native_objects:
                add_inventory_item(item.source_address)

            page_element_inventories.append(PageElementInventory(
                page_number=page.page_number, elements=page_inventory_items,
            ))
            page_origin_id = _stable_uuid(page.source_address)
            page_records[-1] = page_records[-1].model_copy(update={"origin_id": page_origin_id})
            record(
                page.source_address,
                "mapped",
                [page_origin_id],
                "page geometry and physical page identity are represented by PageRecord.origin_id",
            )

            for block in page.text_blocks:
                record(
                    block.source_address,
                    "unsupported_by_mapping_contract",
                    [],
                    "a provider text block is not yet a canonical semantic paragraph; text-flow specialists own that decision",
                )
                for span in block.spans:
                    if not span.text:
                        record(span.source_address, "intentionally_excluded", [], "captured span contains no text")
                    else:
                        record(
                            span.source_address,
                            "unsupported_by_mapping_contract",
                            [],
                            "TEXT_SEGMENT is inline; creating a parent here would require semantic structure not established by the mapper",
                        )

            for observation in page.native_objects:
                record(
                    observation.source_address,
                    "unsupported_by_mapping_contract",
                    [],
                    "raw PyMuPDF facet remains authoritative in the immutable archive; P1 does not duplicate it into CanonicalDocument",
                )

            for source in page.source_elements:
                if source.stable_id not in mappings:
                    record(
                        source,
                        "unsupported_by_mapping_contract",
                        [],
                        "source observation is inventoried but has no typed projection in this mapper contract",
                    )

        metadata_observations = [
            item for item in capture.document_native_objects
            if item.kind == "document_metadata"
        ]
        if len(metadata_observations) != 1:
            raise ValueError(
                "capture must contain exactly one document_metadata observation "
                "to establish DocumentMetadata.origin_id"
            )
        metadata_observation = metadata_observations[0]
        metadata_origin_id = _stable_uuid(metadata_observation.source_address)
        metadata = _metadata(
            capture.metadata,
            capture.expected_page_count,
            capture.source_sha256,
        )
        metadata.origin_id = metadata_origin_id

        for observation in capture.document_native_objects:
            if observation.kind == "document_metadata":
                record(
                    observation.source_address,
                    "mapped",
                    [metadata_origin_id],
                    "source metadata fields are represented by DocumentMetadata.origin_id",
                )
            else:
                record(
                    observation.source_address,
                    "unsupported_by_mapping_contract",
                    [],
                    "document-level native evidence remains authoritative in the immutable archive",
                )

        outcomes = capture.page_outcomes or [
            {"page_number": page.page_number, "status": "captured"}
            for page in capture.pages
        ]
        outcome_by_page = {int(item["page_number"]): item for item in outcomes}
        if len(outcome_by_page) != len(outcomes):
            raise ValueError("capture page outcomes contain duplicate physical page numbers")
        if set(outcome_by_page) != set(range(1, capture.expected_page_count + 1)):
            raise ValueError("capture page outcomes must account for every physical page")
        captured_page_numbers = {
            page_number for page_number, outcome in outcome_by_page.items()
            if outcome["status"] == "captured"
        }
        actual_page_numbers = {page.page_number for page in capture.pages}
        if len(actual_page_numbers) != len(capture.pages):
            raise ValueError("capture observations contain duplicate physical pages")
        if actual_page_numbers != captured_page_numbers:
            raise ValueError("captured page observations must match captured page outcomes exactly")
        captured_count = sum(1 for item in outcomes if item["status"] == "captured")
        failed_count = sum(1 for item in outcomes if item["status"] == "failed")
        inferred_status = "complete" if captured_count == capture.expected_page_count else (
            "failed" if captured_count == 0 else "partial"
        )
        extraction_status = capture.capture_status if capture.capture_status in {
            "complete", "partial", "failed"
        } else inferred_status
        geometry_by_page = {item.page_number: item.geometry.model_dump(mode="json") for item in page_records}
        page_bindings = [
            ExtractionPageBinding(
                page_number=int(item["page_number"]),
                extraction_id=item.get("extraction_id"),
                geometry=geometry_by_page.get(int(item["page_number"]), {}),
                source_reference_count=len(next(
                    (page.source_elements for page in capture.pages if page.page_number == int(item["page_number"])), []
                )),
                status=item["status"],
            )
            for item in sorted(outcomes, key=lambda value: int(value["page_number"]))
        ]
        metadata.extraction = ExtractionBinding(
            manifest_id=capture.manifest_id or capture.archive_id,
            archive_id=capture.archive_id,
            source_sha256=capture.source_sha256,
            source_size=capture.source_size,
            extraction_schema_version=capture.contract_version,
            extraction_status=extraction_status,
            page_count=capture.expected_page_count,
            page_geometries=page_bindings,
            completeness=ExtractionCompleteness(
                status=extraction_status,
                expected_pages=capture.expected_page_count,
                captured_pages=captured_count,
                failed_pages=failed_count,
            ),
        )
        roots: list[UUID] = []
        document = CanonicalDocument(
            document_id=capture.document_id,
            source=capture.source,
            metadata=metadata,
            pages=page_records,
            page_element_inventory=page_element_inventories,
            roots=roots,
            nodes=elements,
            reading_order=ReadingOrder(root_ids=roots, node_ids=[], status="not_established"),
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
