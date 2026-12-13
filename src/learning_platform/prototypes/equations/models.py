"""Typed Pydantic records for the isolated equation-processing experiment."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PrototypeModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SourceReference(PrototypeModel):
    name: str = Field(min_length=1)
    url: str = Field(min_length=1)
    locator: str | None = None


class EquationCorpusEntry(PrototypeModel):
    entry_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]+$")
    domain: Literal["mathematics", "numerical_analysis", "physics", "chemistry"]
    topic: str = Field(min_length=1)
    subtopic: str = Field(min_length=1)
    difficulty: Literal["intermediate", "advanced", "graduate"]
    description: str = ""
    latex: str = Field(min_length=1)
    presentation: Literal["display", "inline"] = "display"
    parser_mode: Literal["symbolic", "syntax_only"] = "symbolic"
    source_references: tuple[SourceReference, ...] = ()


class EquationCorpus(PrototypeModel):
    schema_version: str = "1.0"
    title: str = Field(min_length=1)
    description: str = ""
    entries: tuple[EquationCorpusEntry, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_unique_ids(self) -> EquationCorpus:
        identifiers = [entry.entry_id for entry in self.entries]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("equation corpus entry_id values must be unique")
        return self


class LatexParseResult(PrototypeModel):
    entry_id: str
    backend: str
    status: Literal["parsed", "ambiguous", "unsupported", "failed"]
    source_latex: str
    expression: str | None = None
    alternatives: tuple[str, ...] = ()
    diagnostics: tuple[str, ...] = ()
    elapsed_ms: float = Field(ge=0)


class PdfBuildResult(PrototypeModel):
    compiler: str
    status: Literal["compiled", "failed"]
    source_tex_path: str
    output_pdf_path: str
    log_path: str
    return_code: int
    page_count: int = Field(ge=0)
    warnings: tuple[str, ...] = ()


class CharacterObservation(PrototypeModel):
    index: int = Field(ge=0)
    value: str
    bbox: tuple[float, float, float, float] | None = None
    origin: tuple[float, float] | None = None


class SpanObservation(PrototypeModel):
    index: int = Field(ge=0)
    text: str
    bbox: tuple[float, float, float, float] | None = None
    origin: tuple[float, float] | None = None
    font: str | None = None
    size: float | None = None
    flags: int | None = None
    color: int | None = None
    characters: tuple[CharacterObservation, ...] = ()


class LineObservation(PrototypeModel):
    index: int = Field(ge=0)
    bbox: tuple[float, float, float, float] | None = None
    writing_mode: int | None = None
    direction: tuple[float, float] | None = None
    spans: tuple[SpanObservation, ...] = ()


class ImageObservation(PrototypeModel):
    bbox: tuple[float, float, float, float] | None = None
    width: int | None = None
    height: int | None = None
    image_mask: bool | None = None


class BlockObservation(PrototypeModel):
    index: int = Field(ge=0)
    block_type: int
    bbox: tuple[float, float, float, float] | None = None
    lines: tuple[LineObservation, ...] = ()
    image: ImageObservation | None = None


class DrawingObservation(PrototypeModel):
    index: int = Field(ge=0)
    bbox: tuple[float, float, float, float] | None = None
    item_count: int = Field(ge=0)
    sequence_number: int | None = None
    drawing_type: str | None = None
    fill: tuple[float, ...] | None = None
    color: tuple[float, ...] | None = None
    width: float | None = None


class BBoxLogObservation(PrototypeModel):
    index: int = Field(ge=0)
    operation: str
    bbox: tuple[float, float, float, float] | None = None


class TextTraceCharacter(PrototypeModel):
    value: str
    glyph_id: int | None = None
    origin: tuple[float, float] | None = None
    bbox: tuple[float, float, float, float] | None = None


class TextTraceObservation(PrototypeModel):
    index: int = Field(ge=0)
    font: str | None = None
    size: float | None = None
    sequence_number: int | None = None
    writing_mode: int | None = None
    bidi_level: int | None = None
    direction: tuple[float, float] | None = None
    character_count: int = Field(ge=0)
    text: str = ""
    characters: tuple[TextTraceCharacter, ...] = ()


class PageObservation(PrototypeModel):
    page_index: int = Field(ge=0)
    width: float
    height: float
    rotation: int
    text_unsorted: str
    text_sorted: str
    span_stream_text: str
    character_stream_text: str
    blocks: tuple[BlockObservation, ...] = ()
    drawings: tuple[DrawingObservation, ...] = ()
    bbox_log: tuple[BBoxLogObservation, ...] = ()
    text_traces: tuple[TextTraceObservation, ...] = ()
    image_xrefs: tuple[int, ...] = ()
    word_count_unsorted: int = Field(ge=0)
    word_count_sorted: int = Field(ge=0)
    character_count: int = Field(ge=0)


class PdfDocumentObservation(PrototypeModel):
    source_path: str
    source_sha256: str
    page_count: int = Field(ge=0)
    pymupdf_version: str
    pages: tuple[PageObservation, ...]


class EquationPageCase(PrototypeModel):
    entry_id: str
    page_index: int = Field(ge=0)
    source_latex: str
    presentation: Literal["display", "inline"]
    symbolic_parse_status: Literal["parsed", "ambiguous", "unsupported", "failed"]
    observed_text: str
    sorted_text: str
    span_stream_text: str
    character_stream_text: str
    character_count: int = Field(ge=0)
    drawing_count: int = Field(ge=0)
    image_count: int = Field(ge=0)


class EquationExperimentReport(PrototypeModel):
    report_version: str = "1.0"
    corpus_title: str
    corpus_schema_version: str
    corpus_entry_count: int = Field(ge=1)
    symbolic_parser_results: tuple[LatexParseResult, ...]
    pdf_build: PdfBuildResult | None = None
    page_cases: tuple[EquationPageCase, ...] = ()
    pdf_observation: PdfDocumentObservation
    notes: tuple[str, ...] = ()
