"""Typed, immutable models for page-native PyMuPDF evidence.

The mutable document layout is a derived representation. These models are a
capture archive: collections are tuples, nested models are frozen, and source
references are deterministic values rather than Python object identities.
"""

from __future__ import annotations

import hashlib
import json
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from learning_platform.pipeline.document.extraction.limits import (  # noqa: TC001
    TableReconstructionLimits,
)

BBox = tuple[float, float, float, float]
Point = tuple[float, float]
Matrix = tuple[float, float, float, float, float, float]


class EvidenceModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class CoordinateSystem(EvidenceModel):
    """The coordinate basis for a captured point, box, or page rectangle."""

    name: str
    origin: Literal["top-left", "bottom-left", "unknown"]
    axis_y: Literal["down", "up", "unknown"]
    unit: Literal["point", "unknown"]


def normalized_coordinate_system() -> CoordinateSystem:
    return CoordinateSystem(
        name="mupdf-top-left-y-down-unrotated",
        origin="top-left",
        axis_y="down",
        unit="point",
    )


class BoundingBox(EvidenceModel):
    """A box whose coordinate basis cannot be confused with another box."""

    values: BBox
    coordinate_system: CoordinateSystem


class CoverageStatus(StrEnum):
    OBSERVED = "observed"
    ABSENT = "absent"
    PARTIAL = "partial"
    UNSUPPORTED = "unsupported"
    FAILED = "failed"


# One authoritative inventory is shared by successful capture and fallback
# evidence so omitted document-level facets remain explicit after persistence.
DOCUMENT_FACETS: tuple[str, ...] = (
    "metadata",
    "table_of_contents",
    "embedded_files",
    "named_destinations",
    "optional_content",
    "security",
)


class ExtractionCoverage(EvidenceModel):
    facet: str
    status: CoverageStatus
    detail: str | None = None


class ExtractionFailure(EvidenceModel):
    """Typed failure or bounded degradation recorded in source evidence."""

    code: str
    stage: str
    message: str
    page_number: int | None = None
    element_reference: str | None = None
    recoverable: bool = True


class SourceReference(EvidenceModel):
    """Stable reference into one immutable page capture."""

    document_id: str
    page_number: int
    element_type: str
    native_position: tuple[int, ...] = ()
    extraction_id: str

    @property
    def stable_id(self) -> str:
        position = ".".join(str(value) for value in self.native_position) or "root"
        return (
            f"{self.document_id}/page/{self.page_number}/"
            f"{self.element_type}/{position}@{self.extraction_id}"
        )

    @classmethod
    def from_stable_id(cls, value: str) -> SourceReference:
        """Parse a stable reference without accepting ambiguous identifiers."""
        if not isinstance(value, str) or "@" not in value:
            raise ValueError("invalid source reference")
        prefix, extraction_id = value.rsplit("@", 1)
        parts = prefix.split("/")
        if len(parts) != 5 or parts[1] != "page" or not extraction_id:
            raise ValueError("invalid source reference")
        document_id, _, page_text, element_type, position_text = parts
        if not document_id or not element_type:
            raise ValueError("invalid source reference")
        try:
            page_number = int(page_text)
        except ValueError as exc:
            raise ValueError("invalid source page") from exc
        if page_number < 1:
            raise ValueError("source page must be positive")
        if position_text == "root":
            position: tuple[int, ...] = ()
        else:
            try:
                position = tuple(int(item) for item in position_text.split("."))
            except ValueError as exc:
                raise ValueError("invalid native position") from exc
            if not position or any(item < 0 for item in position):
                raise ValueError("native position must be non-negative")
        return cls(
            document_id=document_id,
            page_number=page_number,
            element_type=element_type,
            native_position=position,
            extraction_id=extraction_id,
        )


class AssetReference(EvidenceModel):
    """A content-addressed binary referenced by extraction evidence."""

    asset_id: str
    sha256: str
    relative_path: str
    media_type: str | None = None
    byte_size: int | None = None


class TextTransformation(EvidenceModel):
    """One deterministic change from captured text to derived text."""

    transformation_id: str
    source_reference: SourceReference | None = None
    transformation_type: str
    original_value: str
    resulting_value: str
    reason: str
    algorithm: str
    algorithm_version: str
    confidence: float | None = None


class OcrRegionOutcome(EvidenceModel):
    """Auditable OCR/native reconciliation result for one image region."""

    region_id: str
    bbox: BBox
    coordinate_system: CoordinateSystem
    status: Literal[
        "native_text_available",
        "ocr_required",
        "ocr_completed",
        "ocr_failed",
        "ocr_empty",
        "intentionally_excluded",
        "unresolved",
    ]
    reconciliation: Literal[
        "native_only",
        "ocr_only",
        "both_preserved",
        "duplicate_suppressed",
        "excluded",
        "unresolved",
    ]
    provider: str | None = None
    provider_version: str | None = None
    source_image_reference: str | None = None
    source_image_resource_reference: str | None = None
    source_image_sha256: str | None = None
    native_text: str = ""
    ocr_text: str = ""
    confidence: float | None = None
    confidence_threshold: float | None = None
    confidence_policy: str | None = None
    render_scale: float | None = None
    low_confidence_count: int = 0
    native_coverage_area: float | None = None
    native_coverage_ratio: float | None = None
    transformations: tuple[TextTransformation, ...] = ()
    detail: str | None = None


class TextRepresentation(EvidenceModel):
    """Native text plus normalized and presentation selections."""

    raw_text: str
    normalized_text: str
    display_text: str
    mapping_status: Literal[
        "direct_unicode",
        "known_font_mapping",
        "heuristic_recovery",
        "ocr_derived",
        "unresolved",
    ] = "direct_unicode"
    transformations: tuple[TextTransformation, ...] = ()
    limitation: str | None = None


class PageGeometry(EvidenceModel):
    """Source and normalized geometry captured from one native page."""

    media_box: BoundingBox | None = None
    crop_box: BoundingBox | None = None
    page_rect: BoundingBox
    width: float
    height: float
    source_width: float
    source_height: float
    rotation: int = 0
    transformation_matrix: Matrix | None = None
    rotation_matrix: Matrix | None = None
    derotation_matrix: Matrix | None = None
    coordinate_origin: Literal["top-left", "bottom-left", "unknown"] = "top-left"
    coordinate_unit: Literal["point", "unknown"] = "point"
    original_coordinate_system: CoordinateSystem
    normalized_coordinate_system: CoordinateSystem
    display_coordinate_system: CoordinateSystem

    @property
    def normalized_page_rect(self) -> BoundingBox:
        return BoundingBox(
            values=(0.0, 0.0, self.source_width, self.source_height),
            coordinate_system=self.normalized_coordinate_system,
        )


class RawCharacter(EvidenceModel):
    text: str | None = None
    raw_text: str | None = None
    normalized_text: str | None = None
    display_text: str | None = None
    bbox: BBox | None = None
    origin: Point | None = None
    synthetic: bool | None = None
    source_reference: SourceReference
    text_representation: TextRepresentation | None = None
    bbox_coordinate_system: CoordinateSystem = Field(default_factory=normalized_coordinate_system)


class TextRunAtom(EvidenceModel):
    """Provider-neutral terminal text-content atom.

    Native provider spans populate this contract during capture. Lines,
    blocks, characters, and words remain aggregate or derived evidence and do
    not receive independent terminal ownership dispositions.
    """

    text: str | None = None
    raw_text: str | None = None
    normalized_text: str | None = None
    display_text: str | None = None
    font: str | None = None
    size: float | None = None
    bbox: BBox | None = None
    origin: Point | None = None
    writing_direction: Point | None = None
    flags: int | None = None
    color: int | None = None
    char_flags: int | None = None
    alpha: int | None = None
    ascender: float | None = None
    descender: float | None = None
    rendering_metadata_json: str = "{}"
    characters: tuple[RawCharacter, ...] = ()
    source_reference: SourceReference
    text_representation: TextRepresentation | None = None
    bbox_coordinate_system: CoordinateSystem = Field(default_factory=normalized_coordinate_system)


# Compatibility name for existing capture and segmenter callers. The domain
# object is TextRunAtom; RawSpan is retained as a non-breaking import alias.
RawSpan = TextRunAtom


class RawLine(EvidenceModel):
    bbox: BBox | None = None
    writing_mode: int | None = None
    writing_direction: Point | None = None
    spans: tuple[TextRunAtom, ...] = ()
    source_reference: SourceReference
    bbox_coordinate_system: CoordinateSystem = Field(default_factory=normalized_coordinate_system)


class RawTextBlock(EvidenceModel):
    bbox: BBox | None = None
    block_type: int | None = None
    lines: tuple[RawLine, ...] = ()
    source_reference: SourceReference
    bbox_coordinate_system: CoordinateSystem = Field(default_factory=normalized_coordinate_system)


class RawWord(EvidenceModel):
    text: str | None = None
    raw_text: str | None = None
    normalized_text: str | None = None
    display_text: str | None = None
    bbox: BBox | None = None
    block_index: int | None = None
    line_index: int | None = None
    word_index: int | None = None
    span_reference: SourceReference | None = None
    source_reference: SourceReference
    text_representation: TextRepresentation | None = None
    bbox_coordinate_system: CoordinateSystem = Field(default_factory=normalized_coordinate_system)


class RawImage(EvidenceModel):
    xref: int | None = None
    smask: int | None = None
    width: int | None = None
    height: int | None = None
    rects: tuple[BBox, ...] = ()
    metadata_json: str
    source_reference: SourceReference
    bbox_coordinate_system: CoordinateSystem = Field(default_factory=normalized_coordinate_system)


class RawImageOccurrence(EvidenceModel):
    """One placement of an image resource on a page."""

    xref: int | None = None
    bbox: BBox | None = None
    matrix_json: str | None = None
    metadata_json: str
    resource_reference: SourceReference | None = None
    source_reference: SourceReference
    extraction_failure: str | None = None
    bbox_coordinate_system: CoordinateSystem = Field(default_factory=normalized_coordinate_system)


class RawImageResource(EvidenceModel):
    """One embedded image resource, shared by any number of occurrences."""

    xref: int | None = None
    smask: int | None = None
    width: int | None = None
    height: int | None = None
    image_format: str | None = None
    colorspace: str | None = None
    alpha: bool | None = None
    image_sha256: str | None = None
    image_bytes_base64: str | None = None
    asset_reference: AssetReference | None = None
    metadata_json: str
    source_reference: SourceReference
    extraction_failure: str | None = None


class RawDrawing(EvidenceModel):
    bbox: BBox | None = None
    drawing_type: str | None = None
    color_json: str | None = None
    fill_json: str | None = None
    line_width: float | None = None
    opacity: float | None = None
    fill_opacity: float | None = None
    close_path: bool | None = None
    items_json: str = "[]"
    metadata_json: str
    source_reference: SourceReference
    bbox_coordinate_system: CoordinateSystem = Field(default_factory=normalized_coordinate_system)


class RawTableCell(EvidenceModel):
    row_index: int
    column_index: int
    bbox: BBox | None = None
    raw_text: str | None = None
    extracted_text: str | None = None
    status: Literal[
        "extracted",
        "empty_source_cell",
        "no_extractable_text",
        "extraction_failed",
        "geometry_inferred",
    ]
    merged: bool | None = None
    merge_origin: tuple[int, int] | None = None
    source_references: tuple[SourceReference, ...] = ()
    bbox_coordinate_system: CoordinateSystem = Field(default_factory=normalized_coordinate_system)


class RawTable(EvidenceModel):
    bbox: BBox | None = None
    row_count: int
    column_count: int
    detection_method: str
    confidence: float | None = None
    cells: tuple[RawTableCell, ...] = ()
    extraction_warnings: tuple[str, ...] = ()
    metadata_json: str = "{}"
    source_reference: SourceReference
    bbox_coordinate_system: CoordinateSystem = Field(default_factory=normalized_coordinate_system)


class RawNativeObject(EvidenceModel):
    """Opaque but deterministic snapshot for links, annotations, and widgets."""

    kind: Literal["link", "annotation", "widget"]
    bbox: BBox | None = None
    metadata_json: str
    source_reference: SourceReference
    bbox_coordinate_system: CoordinateSystem = Field(default_factory=normalized_coordinate_system)


class PageSpatialPartition(EvidenceModel):
    """Deterministic post-provider work partition for bounded page processing."""

    partition_id: str
    page_number: int
    ordinal: int
    bbox: BBox
    source_references: tuple[str, ...] = ()
    reason: str = "drawing_budget"


class PageExtraction(EvidenceModel):
    """Complete typed projection of one page's captured native facets."""

    schema_version: str = "7"
    coordinate_system: str = "mupdf-top-left-y-down-unrotated"
    provider: str = "pymupdf"
    provider_version: str | None = None
    engine_version: str | None = None
    document_id: str
    page_number: int
    geometry: PageGeometry
    extraction_id: str
    text_blocks: tuple[RawTextBlock, ...] = ()
    words: tuple[RawWord, ...] = ()
    images: tuple[RawImage, ...] = ()
    image_resources: tuple[RawImageResource, ...] = ()
    image_occurrences: tuple[RawImageOccurrence, ...] = ()
    drawings: tuple[RawDrawing, ...] = ()
    spatial_partitions: tuple[PageSpatialPartition, ...] = ()
    tables: tuple[RawTable, ...] = ()
    links: tuple[RawNativeObject, ...] = ()
    annotations: tuple[RawNativeObject, ...] = ()
    widgets: tuple[RawNativeObject, ...] = ()
    transformations: tuple[TextTransformation, ...] = ()
    coverage: tuple[ExtractionCoverage, ...] = ()
    extraction_warnings: tuple[str, ...] = ()
    inventory: ElementInventory | None = None
    ocr_regions: tuple[OcrRegionOutcome, ...] = ()
    failures: tuple[ExtractionFailure, ...] = ()

    @property
    def stable_id(self) -> str:
        return f"{self.document_id}/page/{self.page_number}@{self.extraction_id}"

    def canonical_json(self) -> str:
        """Return deterministic JSON suitable for persistence or hashing."""
        return json.dumps(
            self.model_dump(mode="json"),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )

    def evidence_digest(self) -> str:
        return hashlib.sha256(self.canonical_json().encode("utf-8")).hexdigest()


class PageExtractionContext(EvidenceModel):
    """Capture plus cached legacy inputs for the existing segmenter.

    ``dict_blocks_json`` and ``words_json`` are serialized snapshots rather
    than mutable dictionaries. Each accessor returns a new compatibility view,
    while ``evidence`` remains frozen and is the durable source archive.
    """

    evidence: PageExtraction
    dict_blocks_json: str = Field(repr=False)
    words_json: str = Field(repr=False)
    math_depth_limit: int | None = None
    table_reconstruction_limits: TableReconstructionLimits | None = None

    def dict_blocks(self) -> list[dict[str, Any]]:
        value = json.loads(self.dict_blocks_json)
        return value if isinstance(value, list) else []

    def word_rows(self) -> list[list[Any]]:
        value = json.loads(self.words_json)
        return value if isinstance(value, list) else []

    def span_reference(
        self,
        block_index: int,
        line_index: int,
        span_index: int,
    ) -> SourceReference:
        return SourceReference(
            document_id=self.evidence.document_id,
            page_number=self.evidence.page_number,
            element_type="span",
            native_position=(block_index, line_index, span_index),
            extraction_id=self.evidence.extraction_id,
        )

    def extraction_dict(self) -> dict[str, Any]:
        return self.evidence.model_dump(mode="json")


class ElementInventory(EvidenceModel):
    """Counts of native elements observed during one page capture."""

    text_blocks: int = 0
    text_spans: int = 0
    characters: int = 0
    words: int = 0
    images: int = 0
    image_occurrences: int = 0
    drawings: int = 0
    tables: int = 0
    table_cells: int = 0
    links: int = 0
    annotations: int = 0
    widgets: int = 0
    unsupported_elements: int = 0
    failed_elements: int = 0
    unsupported_facets: int = 0
    failed_facets: int = 0


class DocumentExtraction(EvidenceModel):
    """Document-level declarations plus immutable page-native inventories."""

    schema_version: str = "7"
    provider: str = "pymupdf"
    provider_version: str | None = None
    engine_version: str | None = None
    document_id: str
    page_count: int
    metadata_json: str = "{}"
    toc_json: str = "[]"
    embedded_files_json: str = "[]"
    named_destinations_json: str = "{}"
    optional_content_json: str = "{}"
    security_json: str = "{}"
    image_resources: tuple[RawImageResource, ...] = ()
    pages: tuple[PageExtraction, ...] = ()
    page_failures_json: str = "[]"
    coverage: tuple[ExtractionCoverage, ...] = ()
    extraction_warnings: tuple[str, ...] = ()
    failures: tuple[ExtractionFailure, ...] = ()

    @property
    def stable_id(self) -> str:
        return self.document_id

    def canonical_json(self) -> str:
        return json.dumps(
            self.model_dump(mode="json"),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )

    def evidence_digest(self) -> str:
        return hashlib.sha256(self.canonical_json().encode("utf-8")).hexdigest()

    def reference_index(self) -> dict[str, object]:
        """Index every captured native object and transformation by stable ID."""
        index: dict[str, object] = {}

        def add(value: object) -> None:
            reference = getattr(value, "source_reference", None)
            stable_id = getattr(reference, "stable_id", None)
            if isinstance(stable_id, str):
                index[stable_id] = value

        for page in self.pages:
            add(page)
            for block in page.text_blocks:
                add(block)
                for line in block.lines:
                    add(line)
                    for span in line.spans:
                        add(span)
                        for character in span.characters:
                            add(character)
            for collection in (
                page.words,
                page.images,
                page.image_resources,
                page.image_occurrences,
                page.drawings,
                page.tables,
                page.links,
                page.annotations,
                page.widgets,
            ):
                for item in collection:
                    add(item)
                    if isinstance(item, RawTable):
                        for cell in item.cells:
                            for reference in cell.source_references:
                                index[reference.stable_id] = cell
                            index[
                                f"{item.source_reference.stable_id}/cell/"
                                f"{cell.row_index}.{cell.column_index}"
                            ] = cell
            for outcome in page.ocr_regions:
                index[outcome.region_id] = outcome
                index[f"ocr/{outcome.region_id}"] = outcome
                for transformation in outcome.transformations:
                    index[transformation.transformation_id] = transformation
                    index[f"transformation/{transformation.transformation_id}"] = transformation
            for transformation in page.transformations:
                index[transformation.transformation_id] = transformation
                index[f"transformation/{transformation.transformation_id}"] = transformation
        return index


PageExtraction.model_rebuild()
