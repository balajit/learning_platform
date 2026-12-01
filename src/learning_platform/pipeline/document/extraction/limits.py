"""Explicit resource budgets for bounded PDF evidence capture."""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields


@dataclass(frozen=True, slots=True)
class TableReconstructionLimits:
    """Bounds for table inference before quadratic work begins."""

    max_candidates: int = 256
    max_rows: int = 2_000
    max_columns: int = 256
    max_occupancy_cells: int = 100_000
    max_iterations: int = 32
    max_pairwise_comparisons: int = 1_000_000

    def __post_init__(self) -> None:
        for name, value in asdict(self).items():
            if value < 0:
                raise ValueError(f"{name} must be non-negative")

    def as_dict(self) -> dict[str, int]:
        return {name: int(value) for name, value in asdict(self).items()}


@dataclass(frozen=True, slots=True)
class ExtractionLimits:
    """Optional limits; ``max_pages`` bounds each processing part of a document."""

    max_pages: int | None = None
    max_text_characters: int | None = None
    max_images: int | None = None
    max_image_bytes: int | None = None
    max_drawings: int | None = None
    max_table_cells: int | None = None
    max_ocr_regions: int | None = None
    max_ocr_pixels: int | None = None
    max_ocr_bytes: int | None = None
    max_math_depth: int | None = None
    max_table_candidates: int | None = None
    max_table_rows: int | None = None
    max_table_columns: int | None = None
    max_table_occupancy_cells: int | None = None
    max_table_reconstruction_iterations: int | None = None
    max_table_pairwise_comparisons: int | None = None

    def __post_init__(self) -> None:
        for field in fields(self):
            name = field.name
            value = getattr(self, name)
            if value is not None and value < 0:
                raise ValueError(f"{name} must be non-negative")

    def table_reconstruction_limits(self) -> TableReconstructionLimits:
        defaults = TableReconstructionLimits()
        return TableReconstructionLimits(
            max_candidates=(
                self.max_table_candidates
                if self.max_table_candidates is not None
                else defaults.max_candidates
            ),
            max_rows=(
                self.max_table_rows if self.max_table_rows is not None else defaults.max_rows
            ),
            max_columns=(
                self.max_table_columns
                if self.max_table_columns is not None
                else defaults.max_columns
            ),
            max_occupancy_cells=(
                self.max_table_occupancy_cells
                if self.max_table_occupancy_cells is not None
                else defaults.max_occupancy_cells
            ),
            max_iterations=(
                self.max_table_reconstruction_iterations
                if self.max_table_reconstruction_iterations is not None
                else defaults.max_iterations
            ),
            max_pairwise_comparisons=(
                self.max_table_pairwise_comparisons
                if self.max_table_pairwise_comparisons is not None
                else defaults.max_pairwise_comparisons
            ),
        )


def limit_failure(limit: str, configured: int, observed: int) -> dict[str, object]:
    """Return a stable failure record for a refused resource budget."""
    return {
        "code": "RESOURCE_LIMIT_EXCEEDED",
        "limit": limit,
        "configured": configured,
        "observed": observed,
        "recoverable": False,
    }
