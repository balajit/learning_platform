from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pymupdf
import pytest

from learning_platform.pipeline.v1.admission import ProcessingLimits, admit_source
from learning_platform.pipeline.v1.capture.archive import load_capture_archive
from learning_platform.pipeline.v1.capture.coordinator import capture_pdf_to_archive
from learning_platform.pipeline.v1.capture.pymupdf.profile import create_pymupdf_capture_profile
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    build_source_observation_index,
)
from learning_platform.pipeline.v1.specialists.notation_evidence import (
    _drawing_component_bounds,
    _drawing_component_points,
    build_page_spatial_map,
)


def _limits() -> ProcessingLimits:
    return ProcessingLimits(
        max_source_bytes=5_000_000,
        max_pages=5,
        max_text_bytes=100_000,
        max_drawings_per_page=500,
        max_image_bytes=2_000_000,
        max_image_width=4000,
        max_image_height=4000,
        max_image_pixels=8_000_000,
        max_page_seconds=60.0,
        max_worker_rss_bytes=512_000_000,
        max_document_seconds=120.0,
        max_document_worker_rss_bytes=1_000_000_000,
        max_total_rss_bytes=4_000_000_000,
        max_workers=1,
        max_queue_depth=1,
        max_temp_storage_bytes=10_000_000,
        max_retries=0,
        page_chunk_size=1,
    )


def _source_pdf(path: Path) -> None:
    document = pymupdf.open()
    page = document.new_page(width=300, height=180)
    page.insert_text((30, 50), "v = 12 m/s", fontsize=12)
    page.draw_line((30, 70), (150, 70), color=(0, 0, 0), width=1)
    document.save(path)
    document.close()


@pytest.mark.parametrize(
    ("component", "expected"),
    [
        (("l", [1, 2], [3, 4]), (1.0, 2.0, 3.0, 4.0)),
        (("c", [1, 2], [4, 5], [2, 7], [6, 1]), (1.0, 1.0, 6.0, 7.0)),
        (("re", [2, 3, 4, 5], 1), (2.0, 3.0, 4.0, 5.0)),
        (("qu", [[1, 2], [5, 2], [5, 6], [1, 6]]), (1.0, 2.0, 5.0, 6.0)),
        (("unsupported", [1, 2]), None),
        (("l", [1, 2], ["bad", 4]), None),
    ],
)
def test_drawing_component_bounds_preserve_supported_primitive_geometry(
    component: object,
    expected: tuple[float, float, float, float] | None,
) -> None:
    assert _drawing_component_bounds(component) == expected


def test_page_spatial_map_is_a_deterministic_view_of_existing_p1_p2_evidence(
    tmp_path: Path,
) -> None:
    source = tmp_path / "notation-evidence.pdf"
    _source_pdf(source)
    limits = _limits()
    admitted = admit_source(
        source, staging_directory=tmp_path / "admitted", limits=limits
    )
    capture_run = capture_pdf_to_archive(
        admitted,
        profile=create_pymupdf_capture_profile(limits),
        archive_directory=tmp_path / "archive",
    )
    archive = load_capture_archive(capture_run.archive_path)
    source_index = build_source_observation_index(archive)

    result = build_page_spatial_map(archive, source_index, 1)
    repeated = build_page_spatial_map(archive, source_index, 1)

    assert result == repeated
    assert result.archive_id == archive.archive_id
    assert result.source_index_sha256 == source_index.index_sha256
    assert result.page_status == "captured"
    assert result.page_geometry is not None
    assert result.page_frame is not None
    assert result.page_frame.rotation_degrees == 0
    assert result.page_frame.page_rect_displayed is not None
    assert result.page_frame.page_rect_coordinate_space == (
        "mupdf-top-left-y-down-displayed"
    )
    assert result.page_frame.media_box_pdf is not None
    assert result.page_frame.media_box_coordinate_space == "pdf-bottom-left-y-up"
    assert result.page_frame.crop_box_pdf is not None
    assert result.page_frame.crop_box_coordinate_space == "pdf-bottom-left-y-up"
    assert result.page_frame.text_coordinate_space == (
        "mupdf-top-left-y-down-unrotated"
    )
    assert result.page_frame.transform_chain_status == "not_captured"

    kinds = {item.kind for item in result.observations}
    assert {"text_block", "text_span", "text_character", "drawing"} <= kinds
    assert "drawing_component" in kinds
    line_components = [
        item for item in result.observations
        if item.kind == "drawing_component"
        and item.attributes.get("provider_component_kind") == "l"
    ]
    assert line_components
    assert any(
        item.bounds is not None
        and item.bounds[0] <= 30.0
        and item.bounds[2] >= 150.0
        and item.bounds[1] == item.bounds[3]
        and item.coordinate_space == "mupdf-top-left-y-down-unrotated"
        for item in line_components
    )
    assert "text_trace_character" in kinds
    assert "bboxlog_event" in kinds

    indexed_keys = {item.identity_key for item in source_index.entries}
    assert all(
        item.locator.p2_identity_key in indexed_keys
        for item in result.observations
    )

    rawdict_characters = [
        item for item in result.observations if item.kind == "text_character"
    ]
    assert rawdict_characters
    assert all(item.source_address_id is not None for item in rawdict_characters)
    assert all(
        item.locator.p2_identity_key == ("source", item.source_address_id)
        and item.locator.nested_path[0] == "chars"
        for item in rawdict_characters
    )

    text_trace_characters = [
        item for item in result.observations if item.kind == "text_trace_character"
    ]
    assert text_trace_characters
    assert all(item.locator.p2_identity_key[0] == "facet" for item in text_trace_characters)

    assert type(result).model_validate_json(result.model_dump_json()) == result


def test_page_spatial_map_rejects_an_index_from_another_archive(tmp_path: Path) -> None:
    source = tmp_path / "notation-evidence.pdf"
    _source_pdf(source)
    limits = _limits()
    admitted = admit_source(
        source, staging_directory=tmp_path / "admitted", limits=limits
    )
    capture_run = capture_pdf_to_archive(
        admitted,
        profile=create_pymupdf_capture_profile(limits),
        archive_directory=tmp_path / "archive",
    )
    archive = load_capture_archive(capture_run.archive_path)
    source_index = build_source_observation_index(archive)
    foreign_index = source_index.model_copy(update={"archive_id": "f" * 64})

    with pytest.raises(ValueError, match="another capture archive"):
        build_page_spatial_map(archive, foreign_index, 1)


def test_page_spatial_map_rejects_a_non_physical_page_number(tmp_path: Path) -> None:
    source = tmp_path / "notation-evidence.pdf"
    _source_pdf(source)
    limits = _limits()
    admitted = admit_source(
        source, staging_directory=tmp_path / "admitted", limits=limits
    )
    capture_run = capture_pdf_to_archive(
        admitted,
        profile=create_pymupdf_capture_profile(limits),
        archive_directory=tmp_path / "archive",
    )
    archive = load_capture_archive(capture_run.archive_path)
    source_index = build_source_observation_index(archive)

    with pytest.raises(ValueError, match="physical page range"):
        build_page_spatial_map(archive, source_index, 2)


@pytest.mark.parametrize(
    "quad",
    [
        ((1, 2), (5, 3), (2, 7), (6, 8)),
        SimpleNamespace(
            ul=(1, 2), ur=(5, 3), ll=(2, 7), lr=(6, 8),
        ),
        pymupdf.Quad(
            pymupdf.Point(1, 2), pymupdf.Point(5, 3),
            pymupdf.Point(2, 7), pymupdf.Point(6, 8),
        ),
    ],
)
def test_quadrilateral_points_and_bounds_share_exact_ordered_corners(
    quad: object,
) -> None:
    component = ("qu", quad)
    expected_points = [[1.0, 2.0], [5.0, 3.0], [2.0, 7.0], [6.0, 8.0]]

    assert _drawing_component_points(component) == expected_points
    assert _drawing_component_bounds(component) == (1.0, 2.0, 6.0, 8.0)


@pytest.mark.parametrize(
    "quad",
    [
        ((1, 2), (5, 3), (2, 7)),
        ((1, 2), (5, 3), (2, 7), (float("nan"), 8)),
        ((1, 2), (5, 3), (2, 7), (float("inf"), 8)),
        SimpleNamespace(ul=(1, 2), ur=(5, 3), ll=(2, 7)),
    ],
)
def test_malformed_quadrilaterals_have_no_derived_geometry(quad: object) -> None:
    component = ("qu", quad)

    assert _drawing_component_points(component) is None
    assert _drawing_component_bounds(component) is None


def test_glyph_quad_derivation_is_source_bound_and_budgeted(tmp_path: Path) -> None:
    source = tmp_path / "glyph-quad.pdf"
    _source_pdf(source)
    limits = _limits()
    admitted = admit_source(source, staging_directory=tmp_path / "admitted", limits=limits)
    run = capture_pdf_to_archive(
        admitted, profile=create_pymupdf_capture_profile(limits),
        archive_directory=tmp_path / "archive",
    )
    archive = load_capture_archive(run.archive_path)
    source_index = build_source_observation_index(archive)

    spatial_map = build_page_spatial_map(archive, source_index, 1)
    characters = [
        item for item in spatial_map.observations if item.kind == "text_character"
    ]
    assert characters
    assert all(item.glyph_geometry is not None for item in characters)
    assert any(item.glyph_geometry.status == "available" for item in characters)
    assert all(
        item.glyph_geometry.source_address_id == item.source_address_id
        and item.glyph_geometry.nested_path == item.locator.nested_path
        for item in characters
    )
    assert type(spatial_map).model_validate_json(spatial_map.model_dump_json()) == spatial_map

    limited = build_page_spatial_map(
        archive, source_index, 1, max_glyph_quad_derivations=1
    )
    limited_characters = [
        item for item in limited.observations if item.kind == "text_character"
    ]
    assert sum(
        item.glyph_geometry.status == "available"
        for item in limited_characters if item.glyph_geometry is not None
    ) <= 1
    assert any(
        item.glyph_geometry.status == "not_attempted_budget"
        for item in limited_characters if item.glyph_geometry is not None
    )
    assert len(limited_characters) == len(characters)
    assert limited.derived_geometry_status == "partial"
    assert len(limited.enumeration_reports) == 1
    assert limited.enumeration_reports[0].complete is False
    assert limited.enumeration_reports[0].next_unprocessed_candidate_key is not None


