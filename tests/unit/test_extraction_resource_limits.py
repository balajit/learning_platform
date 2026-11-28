"""Observable extraction resource-limit qualification."""

from __future__ import annotations

from learning_platform.pipeline.document.extraction import ExtractionLimits, capture_document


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


def test_page_limit_is_recorded_without_silent_truncation() -> None:
    evidence = capture_document(
        _Document(),
        "doc-1",
        limits=ExtractionLimits(max_pages=1),
    )

    assert evidence.pages == ()
    assert evidence.page_failures_json
    assert "RESOURCE_LIMIT_EXCEEDED" in evidence.page_failures_json


def test_negative_limits_are_rejected() -> None:
    try:
        ExtractionLimits(max_pages=-1)
    except ValueError as exc:
        assert "max_pages" in str(exc)
    else:
        raise AssertionError("negative extraction limit was accepted")
