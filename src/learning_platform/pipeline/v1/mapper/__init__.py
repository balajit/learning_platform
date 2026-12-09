"""Canonical mapping adapters for pipeline V1."""

from learning_platform.pipeline.v1.mapper.pdfmapperpmp_to_cd_mapper import (
    BaselineMappingReport,
    BaselineMappingResult,
    CaptureObservationDocument,
    CapturedPage,
    CapturedTextBlock,
    CapturedTextSpan,
    PdfMapperPmpToCdMapper,
    map_capture_observations,
)

__all__ = [
    "BaselineMappingReport",
    "BaselineMappingResult",
    "CaptureObservationDocument",
    "CapturedPage",
    "CapturedTextBlock",
    "CapturedTextSpan",
    "PdfMapperPmpToCdMapper",
    "map_capture_observations",
]
