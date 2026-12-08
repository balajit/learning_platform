"""PyMuPDF source adapter for pipeline V1."""

from learning_platform.pipeline.v1.capture.pymupdf.mapper import (
    PdfMapperPmpToCdMapper,
    map_pymupdf_document,
)

__all__ = ["PdfMapperPmpToCdMapper", "map_pymupdf_document"]
