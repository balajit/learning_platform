from __future__ import annotations

import pymupdf

from learning_platform.pipeline.v1.capture.pymupdf.page_capture import _json_safe
from learning_platform.pipeline.v1.specialists.notation_evidence import (
    _drawing_component_bounds,
)


def test_json_safe_preserves_pymupdf_points_for_drawing_components() -> None:
    component = [
        "l",
        pymupdf.Point(30.0, 70.0),
        pymupdf.Point(150.0, 70.0),
    ]

    archived = _json_safe(component)

    assert archived == ["l", [30.0, 70.0], [150.0, 70.0]]
    assert _drawing_component_bounds(archived) == (30.0, 70.0, 150.0, 70.0)
