"""Immutable native evidence captured from one PyMuPDF page."""

from learning_platform.pipeline.document.extraction.capture import capture_page
from learning_platform.pipeline.document.extraction.models import (
    CoverageStatus,
    ExtractionCoverage,
    PageExtraction,
    PageExtractionContext,
    PageGeometry,
    RawCharacter,
    RawDrawing,
    RawImage,
    RawLine,
    RawNativeObject,
    RawSpan,
    RawTextBlock,
    RawWord,
    SourceReference,
)

__all__ = [
    "CoverageStatus",
    "ExtractionCoverage",
    "PageExtraction",
    "PageExtractionContext",
    "PageGeometry",
    "RawCharacter",
    "RawDrawing",
    "RawImage",
    "RawLine",
    "RawNativeObject",
    "RawSpan",
    "RawTextBlock",
    "RawWord",
    "SourceReference",
    "capture_page",
]
