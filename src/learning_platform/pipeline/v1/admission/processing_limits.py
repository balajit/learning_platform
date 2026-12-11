"""Explicit resource budgets for V1 source admission and capture.

No numeric defaults are provided: the approved capture profile must supply
budgets qualified for its deployment and representative corpus.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ProcessingLimits(BaseModel):
    """Immutable resource limits required by a bounded capture run."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    max_source_bytes: int = Field(gt=0)
    max_pages: int = Field(gt=0)
    max_text_bytes: int = Field(gt=0)
    max_drawings_per_page: int = Field(gt=0)
    max_image_bytes: int = Field(gt=0)
    max_image_width: int = Field(gt=0)
    max_image_height: int = Field(gt=0)
    max_image_pixels: int = Field(gt=0)
    max_page_seconds: float = Field(gt=0)
    max_worker_rss_bytes: int = Field(gt=0)
    max_document_seconds: float = Field(gt=0)
    max_document_worker_rss_bytes: int = Field(gt=0)
    max_total_rss_bytes: int = Field(gt=0)
    max_workers: int = Field(ge=1)
    max_queue_depth: int = Field(ge=1)
    max_temp_storage_bytes: int = Field(gt=0)
    max_retries: int = Field(ge=0)
    page_chunk_size: int = Field(ge=1)

    @model_validator(mode="after")
    def validate_aggregate_budgets(self) -> ProcessingLimits:
        if self.max_worker_rss_bytes > self.max_total_rss_bytes:
            raise ValueError("max_worker_rss_bytes cannot exceed max_total_rss_bytes")
        if self.max_document_worker_rss_bytes > self.max_total_rss_bytes:
            raise ValueError(
                "max_document_worker_rss_bytes cannot exceed max_total_rss_bytes"
            )
        if self.page_chunk_size > self.max_queue_depth:
            raise ValueError("page_chunk_size cannot exceed max_queue_depth")
        return self
