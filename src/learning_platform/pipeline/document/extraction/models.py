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

BBox = tuple[float, float, float, float]
Point = tuple[float, float]


class EvidenceModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class CoverageStatus(StrEnum):
    OBSERVED = "observed"
    ABSENT = "absent"
    UNSUPPORTED = "unsupported"
    FAILED = "failed"


class ExtractionCoverage(EvidenceModel):
    facet: str
    status: CoverageStatus
    detail: str | None = None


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


class PageGeometry(EvidenceModel):
    width: float
    height: float


class RawCharacter(EvidenceModel):
    text: str | None = None
    bbox: BBox | None = None
    origin: Point | None = None
    synthetic: bool | None = None
    source_reference: SourceReference


class RawSpan(EvidenceModel):
    text: str | None = None
    font: str | None = None
    size: float | None = None
    bbox: BBox | None = None
    origin: Point | None = None
    writing_direction: Point | None = None
    characters: tuple[RawCharacter, ...] = ()
    source_reference: SourceReference


class RawLine(EvidenceModel):
    bbox: BBox | None = None
    writing_mode: int | None = None
    writing_direction: Point | None = None
    spans: tuple[RawSpan, ...] = ()
    source_reference: SourceReference


class RawTextBlock(EvidenceModel):
    bbox: BBox | None = None
    block_type: int | None = None
    lines: tuple[RawLine, ...] = ()
    source_reference: SourceReference


class RawWord(EvidenceModel):
    text: str | None = None
    bbox: BBox | None = None
    block_index: int | None = None
    line_index: int | None = None
    word_index: int | None = None
    span_reference: SourceReference | None = None
    source_reference: SourceReference


class RawImage(EvidenceModel):
    xref: int | None = None
    smask: int | None = None
    width: int | None = None
    height: int | None = None
    rects: tuple[BBox, ...] = ()
    metadata_json: str
    source_reference: SourceReference


class RawDrawing(EvidenceModel):
    bbox: BBox | None = None
    metadata_json: str
    source_reference: SourceReference


class RawNativeObject(EvidenceModel):
    """Opaque but deterministic snapshot for links, annotations, and widgets."""

    kind: Literal["link", "annotation", "widget"]
    bbox: BBox | None = None
    metadata_json: str
    source_reference: SourceReference


class PageExtraction(EvidenceModel):
    """Complete typed projection of one page's captured native facets."""

    schema_version: str = "1"
    coordinate_system: str = "mupdf-top-left-y-down"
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
    drawings: tuple[RawDrawing, ...] = ()
    links: tuple[RawNativeObject, ...] = ()
    annotations: tuple[RawNativeObject, ...] = ()
    widgets: tuple[RawNativeObject, ...] = ()
    coverage: tuple[ExtractionCoverage, ...] = ()
    extraction_warnings: tuple[str, ...] = ()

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
