from __future__ import annotations

import json
from pathlib import Path

import pytest

from learning_platform.pipeline.v1.admission import ProcessingLimits, admit_source
from learning_platform.pipeline.v1.capture.archive import load_capture_archive
from learning_platform.pipeline.v1.capture.coordinator import capture_pdf_to_archive
from learning_platform.pipeline.v1.capture.pymupdf.profile import create_pymupdf_capture_profile
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    build_source_observation_index,
)
from learning_platform.pipeline.v1.mapper.archive_adapter import ArchiveToMapperAdapter
from learning_platform.pipeline.v1.mapper.pdfmapperpmp_to_cd_mapper import map_capture_observations
from learning_platform.pipeline.v1.specialists.notation_evidence import build_page_spatial_map
from scripts.generate_notation_test_pdfs import generate_suite

_FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "fixtures" / "notation_pdf_generator"
_SUITE_PATH = _FIXTURE_ROOT / "controlled_suite.json"
_ORACLE_PATH = _FIXTURE_ROOT / "expected_results.json"
_REAL_PDF_PATH = Path(__file__).resolve().parents[1] / "unit" / "fixtures" / "pdfs" / "AP_Physics_1_Review2.pdf"


def _limits(
    *,
    max_pages: int = 5,
    max_text_bytes: int = 100_000,
    max_drawings_per_page: int = 500,
    max_image_bytes: int = 2_000_000,
    max_temp_storage_bytes: int = 10_000_000,
    max_page_seconds: float = 60.0,
    max_document_seconds: float = 120.0,
) -> ProcessingLimits:
    return ProcessingLimits(
        max_source_bytes=5_000_000,
        max_pages=max_pages,
        max_text_bytes=max_text_bytes,
        max_drawings_per_page=max_drawings_per_page,
        max_image_bytes=max_image_bytes,
        max_image_width=4000,
        max_image_height=4000,
        max_image_pixels=8_000_000,
        max_page_seconds=max_page_seconds,
        max_worker_rss_bytes=512_000_000,
        max_document_seconds=max_document_seconds,
        max_document_worker_rss_bytes=1_000_000_000,
        max_total_rss_bytes=4_000_000_000,
        max_workers=1,
        max_queue_depth=1,
        max_temp_storage_bytes=max_temp_storage_bytes,
        max_retries=0,
        page_chunk_size=1,
    )


@pytest.mark.integration
@pytest.mark.e2e
def test_generated_pdf_qualifies_through_normal_v1_capture_and_observation_mapping(
    tmp_path: Path,
) -> None:
    generated = generate_suite(_SUITE_PATH, tmp_path / "generated")
    pdf_path = tmp_path / "generated" / generated.cases[0].pdf_path

    limits = _limits()
    admitted = admit_source(
        pdf_path,
        staging_directory=tmp_path / "admitted",
        limits=limits,
    )
    capture_run = capture_pdf_to_archive(
        admitted,
        profile=create_pymupdf_capture_profile(limits),
        archive_directory=tmp_path / "capture-archive",
    )
    archive = load_capture_archive(capture_run.archive_path)
    source_index = build_source_observation_index(archive)

    mapped = map_capture_observations(ArchiveToMapperAdapter().to_mapper_input(archive))
    assert mapped.document.metadata.extraction is not None
    assert mapped.document.metadata.extraction.archive_id == archive.archive_id
    assert mapped.document.metadata.extraction.page_count == 2
    assert mapped.mapping_report.archive_id == archive.archive_id

    spatial_maps = {
        page_number: build_page_spatial_map(archive, source_index, page_number)
        for page_number in range(1, archive.manifest.expected_page_count + 1)
    }
    assert set(spatial_maps) == {1, 2}

    # The oracle is loaded only after the normal source admission, P1 capture,
    # P2 indexing, and mapper projection have completed. It is never supplied
    # to the generator, capture profile, archive, or pipeline functions.
    oracle = json.loads(_ORACLE_PATH.read_text(encoding="utf-8"))
    assert oracle["suite_id"] == generated.suite_id
    expected_case = next(
        item for item in oracle["cases"]
        if item["case_id"] == generated.cases[0].case_id
    )
    generated_case = generated.cases[0]

    for expected_page in expected_case["pages"]:
        page_number = expected_page["page_number"]
        page_map = spatial_maps[page_number]
        assert page_map.page_status == "captured"
        observed_kinds = {item.kind for item in page_map.observations}
        assert set(expected_page["required_observation_kinds"]) <= observed_kinds

        span_text = [
            item.text for item in page_map.observations
            if item.kind == "text_span" and item.text is not None
        ]
        for expected_text in expected_page["required_span_text"]:
            assert any(expected_text in observed for observed in span_text), (
                f"page {page_number} did not preserve expected text span {expected_text!r}; "
                f"observed={span_text!r}"
            )

        minimum_components = expected_page.get("minimum_drawing_components")
        if minimum_components is not None:
            component_count = sum(
                item.kind == "drawing_component" for item in page_map.observations
            )
            assert component_count >= minimum_components

        expected_rotation = expected_page.get("expected_rotation_degrees")
        if expected_rotation is not None:
            assert page_map.page_frame is not None
            assert page_map.page_frame.rotation_degrees == expected_rotation

        if expected_page.get("expected_crop_box"):
            assert page_map.page_frame is not None
            assert page_map.page_frame.crop_box_pdf is not None

        overflow_element = expected_page.get("expected_textbox_overflow_element")
        if overflow_element is not None:
            generation_page = generated_case.pages[page_number - 1]
            rendered = {item.element_id: item for item in generation_page.elements}
            assert rendered[overflow_element].status == "textbox_overflow"

 

@pytest.mark.integration
@pytest.mark.e2e
@pytest.mark.slow
def test_real_physics_pdf_smoke_through_normal_v1_capture_and_mapping(
    tmp_path: Path,
) -> None:
    limits = _limits(
        max_pages=100,
        max_text_bytes=2_000_000,
        max_drawings_per_page=5_000,
        max_image_bytes=20_000_000,
        max_temp_storage_bytes=100_000_000,
        max_page_seconds=120.0,
        max_document_seconds=900.0,
    )
    admitted = admit_source(
        _REAL_PDF_PATH,
        staging_directory=tmp_path / "admitted-real",
        limits=limits,
    )
    capture_run = capture_pdf_to_archive(
        admitted,
        profile=create_pymupdf_capture_profile(limits),
        archive_directory=tmp_path / "real-capture-archive",
    )
    archive = load_capture_archive(capture_run.archive_path)
    source_index = build_source_observation_index(archive)
    mapped = map_capture_observations(ArchiveToMapperAdapter().to_mapper_input(archive))

    assert archive.manifest.expected_page_count > 1
    assert mapped.mapping_report.archive_id == archive.archive_id
    captured_pages = [
        outcome.page_index + 1
        for outcome in archive.manifest.page_outcomes
        if outcome.status == "captured"
    ]
    assert captured_pages, "real PDF produced no successfully captured pages"
    spatial_map = build_page_spatial_map(archive, source_index, captured_pages[0])
    assert spatial_map.page_status == "captured"
    assert spatial_map.observations
