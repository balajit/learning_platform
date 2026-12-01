"""Observable extraction resource-limit qualification."""

from __future__ import annotations

from pathlib import Path

import pymupdf

from learning_platform.pipeline.document.extraction import (
    ExtractionLimits,
    capture_document,
    capture_page,
)


class _Document:
    page_count = 2

    def __getitem__(self, index: int):
        return _Page(index)


class _Page:
    def __init__(self, number: int) -> None:
        self.number = number

    class _Rect:
        width = 100.0
        height = 100.0

    rect = _Rect()
    rotation = 0
    mediabox = (0.0, 0.0, 100.0, 100.0)
    cropbox = (0.0, 0.0, 100.0, 100.0)
    transformation_matrix = (1.0, 0.0, 0.0, -1.0, 0.0, 100.0)
    rotation_matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    derotation_matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)

    def get_text(self, kind: str):
        if kind == "rawdict":
            return {"blocks": []}
        if kind == "dict":
            return {"blocks": []}
        if kind == "words":
            return []
        raise AssertionError(kind)

    def get_images(self, full: bool = False):
        return []

    def get_drawings(self):
        return []

    def get_links(self):
        return []

    def annots(self):
        return []

    def widgets(self):
        return []


def test_document_capture_processes_all_pages_across_parts() -> None:
    evidence = capture_document(
        _Document(),
        "doc-1",
        limits=ExtractionLimits(max_pages=1),
    )

    assert len(evidence.pages) == 2
    assert evidence.page_failures_json == "[]"


def test_over_limit_explicit_part_is_refused() -> None:
    document = _Document()
    evidence = capture_document(
        document,
        "doc-1",
        pages=[document[0], document[1]],
        limits=ExtractionLimits(max_pages=1),
    )

    assert evidence.pages == ()
    assert "RESOURCE_LIMIT_EXCEEDED" in evidence.page_failures_json


def test_exact_page_limit_is_admitted() -> None:
    evidence = capture_document(
        _Document(),
        "doc-1",
        limits=ExtractionLimits(max_pages=2),
    )

    assert len(evidence.pages) == 2
    assert evidence.page_failures_json == "[]"


def test_text_limit_failure_records_configured_and_observed_values() -> None:
    fixture = Path(__file__).parent / "fixtures" / "pdfs" / "e_equations.pdf"
    with pymupdf.open(fixture) as document:
        observed_context = capture_page(document[0], "resource-limit-fixture", 1)
        observed = sum(
            len(char.text or "")
            for block in observed_context.evidence.text_blocks
            for line in block.lines
            for span in line.spans
            for char in span.characters
        )
        assert observed > 0
        limited_context = capture_page(
            document[0],
            "resource-limit-fixture",
            1,
            limits=ExtractionLimits(max_text_characters=observed - 1),
        )

    failures = [
        failure
        for failure in limited_context.evidence.failures
        if failure.code == "RESOURCE_LIMIT_EXCEEDED"
    ]
    assert failures
    assert '"configured":' in failures[0].message
    assert '"observed":' in failures[0].message
    assert '"limit": "max_text_characters"' in failures[0].message


def test_image_byte_limit_accepts_exact_and_rejects_overage() -> None:
    fixture = Path(__file__).parent / "fixtures" / "pdfs" / "synth_picture_cell.pdf"
    with pymupdf.open(fixture) as document:
        observed_context = capture_page(document[0], "image-limit-fixture", 1)
        observed = sum(
            len(__import__("base64").b64decode(resource.image_bytes_base64))
            for resource in observed_context.evidence.image_resources
            if resource.image_bytes_base64
        )
        assert observed > 0
        exact = capture_page(
            document[0],
            "image-limit-fixture",
            1,
            limits=ExtractionLimits(max_image_bytes=observed),
        )
        overage = capture_page(
            document[0],
            "image-limit-fixture",
            1,
            limits=ExtractionLimits(max_image_bytes=observed - 1),
        )

    assert not any(
        failure.code == "RESOURCE_LIMIT_EXCEEDED" and "max_image_bytes" in failure.message
        for failure in exact.evidence.failures
    )
    failures = [
        failure
        for failure in overage.evidence.failures
        if failure.code == "RESOURCE_LIMIT_EXCEEDED" and "max_image_bytes" in failure.message
    ]
    assert failures
    assert '"configured":' in failures[0].message
    assert '"observed":' in failures[0].message


def test_drawing_budget_partitions_without_dropping_drawings() -> None:
    drawing_document = pymupdf.open()
    drawing_page = drawing_document.new_page(width=100, height=100)
    drawing_page.draw_rect(pymupdf.Rect(10, 10, 40, 40))
    drawing_page.draw_rect(pymupdf.Rect(60, 60, 90, 90))
    try:
        drawing_limited = capture_page(
            drawing_page,
            "drawing-limit-fixture",
            1,
            limits=ExtractionLimits(max_drawings=1),
        )
    finally:
        drawing_document.close()

    assert len(drawing_limited.evidence.drawings) == 2
    assert len(drawing_limited.evidence.spatial_partitions) == 2
    assert all(
        partition.source_references for partition in drawing_limited.evidence.spatial_partitions
    )

    fixture = Path(__file__).parent / "fixtures" / "pdfs" / "synth_picture_cell.pdf"
    with pymupdf.open(fixture) as document:
        table_limited = capture_page(
            document[0],
            "table-cell-limit-fixture",
            1,
            limits=ExtractionLimits(max_table_cells=0),
        )

    assert table_limited.evidence.tables
    assert not any(
        failure.code == "RESOURCE_LIMIT_EXCEEDED" and "max_table_cells" in failure.message
        for failure in table_limited.evidence.failures
    )


def test_table_provider_failure_is_not_geometry_inference() -> None:
    document = pymupdf.open()
    page = document.new_page(width=100, height=100)

    class FailedTable:
        cells = [None]

        def extract(self):
            raise RuntimeError("provider failure")

    try:
        evidence = capture_page(
            page,
            "table-provider-failure",
            1,
            table_regions_override=[
                {
                    "bbox": (10.0, 10.0, 90.0, 90.0),
                    "rows": 1,
                    "cols": 1,
                    "table": FailedTable(),
                }
            ],
            table_observations_override=[],
        ).evidence
    finally:
        document.close()

    assert evidence.tables[0].cells[0].status == "extraction_failed"


def test_successful_empty_table_remains_distinct_from_provider_failure() -> None:
    document = pymupdf.open()
    page = document.new_page(width=100, height=100)

    class EmptyTable:
        cells = [None]

        def extract(self):
            return [[]]

    try:
        evidence = capture_page(
            page,
            "table-empty-success",
            1,
            table_regions_override=[
                {
                    "bbox": (10.0, 10.0, 90.0, 90.0),
                    "rows": 1,
                    "cols": 1,
                    "table": EmptyTable(),
                }
            ],
            table_observations_override=[],
        ).evidence
    finally:
        document.close()

    assert evidence.tables[0].cells[0].status == "geometry_inferred"


def test_negative_limits_are_rejected() -> None:
    try:
        ExtractionLimits(max_pages=-1)
    except ValueError as exc:
        assert "max_pages" in str(exc)
    else:
        raise AssertionError("negative extraction limit was accepted")


def test_table_reconstruction_limits_are_configurable_and_bounded() -> None:
    limits = ExtractionLimits(
        max_table_candidates=3,
        max_table_rows=4,
        max_table_columns=5,
        max_table_occupancy_cells=20,
        max_table_reconstruction_iterations=6,
        max_table_pairwise_comparisons=100,
    ).table_reconstruction_limits()

    assert limits.as_dict() == {
        "max_candidates": 3,
        "max_rows": 4,
        "max_columns": 5,
        "max_occupancy_cells": 20,
        "max_iterations": 6,
        "max_pairwise_comparisons": 100,
    }
