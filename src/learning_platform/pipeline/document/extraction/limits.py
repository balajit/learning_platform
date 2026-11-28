"""Explicit resource budgets for bounded PDF evidence capture."""

from __future__ import annotations

from dataclasses import dataclass, fields


@dataclass(frozen=True, slots=True)
class ExtractionLimits:
    """Optional limits; unset values preserve the existing capture behavior."""

    max_pages: int | None = None
    max_text_characters: int | None = None
    max_images: int | None = None
    max_image_bytes: int | None = None
    max_drawings: int | None = None
    max_table_cells: int | None = None
    max_ocr_regions: int | None = None
    max_math_depth: int | None = None

    def __post_init__(self) -> None:
        for field in fields(self):
            name = field.name
            value = getattr(self, name)
            if value is not None and value < 0:
                raise ValueError(f"{name} must be non-negative")


def limit_failure(limit: str, configured: int, observed: int) -> dict[str, object]:
    """Return a stable failure record for a refused resource budget."""
    return {
        "code": "RESOURCE_LIMIT_EXCEEDED",
        "limit": limit,
        "configured": configured,
        "observed": observed,
        "recoverable": False,
    }
