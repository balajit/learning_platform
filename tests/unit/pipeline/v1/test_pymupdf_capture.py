"""Integration tests for the V1 PyMuPDF capture-to-archive workflow."""

from __future__ import annotations

import base64

import pymupdf
import pytest

from learning_platform.pipeline.v1.admission import ProcessingLimits, admit_source
from learning_platform.pipeline.v1.capture.archive import load_capture_archive
from learning_platform.pipeline.v1.capture.coordinator import capture_pdf_to_archive
from learning_platform.pipeline.v1.capture.pymupdf.profile import create_pymupdf_capture_profile
from learning_platform.pipeline.v1.mapper.archive_adapter import ArchiveToMapperAdapter
from learning_platform.pipeline.v1.mapper.pdfmapperpmp_to_cd_mapper import PdfMapperPmpToCdMapper


def _limits(**overrides: object) -> ProcessingLimits:
    values: dict[str, object] = {
        "max_source_bytes": 5_000_000,
        "max_pages": 10,
        "max_text_bytes": 100_000,
        "max_drawings_per_page": 500,
        "max_image_bytes": 2_000_000,
        "max_image_width": 4000,
        "max_image_height": 4000,
        "max_image_pixels": 8_000_000,
        "max_page_seconds": 30.0,
        "max_worker_rss_bytes": 512_000_000,
        "max_total_rss_bytes": 1_000_000_000,
        "max_workers": 1,
        "max_queue_depth": 1,
        "max_temp_storage_bytes": 10_000_000,
        "max_retries": 0,
        "page_chunk_size": 1,
    }
    values.update(overrides)
    return ProcessingLimits.model_validate(values)


def _make_pdf(path, *, text: str = "Native capture integration", image: bool = False) -> None:
    document = pymupdf.open()
    page = document.new_page(width=300, height=400)
    page.insert_text((40, 60), text, fontsize=12)
    page.draw_rect(pymupdf.Rect(35, 80, 150, 110), color=(0, 0, 0))
    if image:
        png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/kz8AAAAASUVORK5CYII="
        )
        page.insert_image(pymupdf.Rect(180, 80, 220, 120), stream=png)
    document.save(path)
    document.close()


def _capture(source_path, tmp_path, *, image: bool = False, **limit_overrides: object):
    admitted = admit_source(
        source_path,
        staging_directory=tmp_path / "private-source",
        limits=_limits(),
    )
    profile = create_pymupdf_capture_profile(_limits(**limit_overrides))
    return capture_pdf_to_archive(
        admitted,
        profile=profile,
        archive_directory=tmp_path / "capture-archive",
    )


def test_pdf_capture_archives_native_text_geometry_and_drawing_evidence(tmp_path) -> None:
    source = tmp_path / "source.pdf"
    _make_pdf(source)
    result = _capture(source, tmp_path)
    loaded = load_capture_archive(result.archive_path)

    assert loaded.manifest.expected_page_count == 1
    assert loaded.manifest.page_outcomes[0].status == "captured"
    assert loaded.evidence.page_observations[0]["geometry"]["text_coordinate_space"] == (
        "mupdf-top-left-y-down-unrotated"
    )
    mapper_input = ArchiveToMapperAdapter().to_mapper_input(loaded)
    assert len(mapper_input.pages) == 1
    captured_page = mapper_input.pages[0]
    assert captured_page.geometry.width == pytest.approx(300)
    assert any(
        span.text == "Native capture integration"
        for block in captured_page.text_blocks
        for span in block.spans
    )
    assert any(item.kind == "drawing" for item in captured_page.native_objects)

    mapped = PdfMapperPmpToCdMapper().map_document(mapper_input)
    assert mapped.document.metadata.checksum == loaded.manifest.source_identity.sha256
    assert mapped.document.pages[0].page_number == 1
    assert any(
        item.disposition == "unsupported_by_mapping_contract"
        and "text_span" in item.source_reference_id
        for item in mapped.mapping_report.observations
    )


def test_pdf_capture_externalizes_image_bytes_and_verifies_asset_digest(tmp_path) -> None:
    source = tmp_path / "image.pdf"
    _make_pdf(source, image=True)
    result = _capture(source, tmp_path, image=True)
    loaded = load_capture_archive(result.archive_path)

    assert loaded.assets
    assert len({asset.reference.sha256 for asset in loaded.assets}) == len(loaded.assets)
    assert all(asset.reference.byte_size == len(asset.payload) for asset in loaded.assets)
    assert any(
        item.kind in {"image_resource", "image_occurrence"}
        for item in ArchiveToMapperAdapter().to_mapper_input(loaded).pages[0].native_objects
    )


def test_text_resource_limit_becomes_explicit_failed_page_outcome(tmp_path) -> None:
    source = tmp_path / "over-limit.pdf"
    _make_pdf(source, text="This text exceeds the configured limit")
    result = _capture(source, tmp_path, max_text_bytes=4)
    loaded = load_capture_archive(result.archive_path)

    assert loaded.manifest.page_outcomes[0].status == "failed"
    mapper_input = ArchiveToMapperAdapter().to_mapper_input(loaded)
    assert mapper_input.capture_status == "failed"
    assert mapper_input.pages == []
    assert any("text_byte_limit_exceeded" in str(item) for item in mapper_input.diagnostics)


def test_capture_cancelled_before_page_work_records_unavailable_outcome(tmp_path) -> None:
    from threading import Event

    source = tmp_path / "cancelled.pdf"
    _make_pdf(source)
    admitted = admit_source(
        source,
        staging_directory=tmp_path / "private-source",
        limits=_limits(),
    )
    profile = create_pymupdf_capture_profile(_limits())
    cancellation = Event()
    cancellation.set()

    result = capture_pdf_to_archive(
        admitted,
        profile=profile,
        archive_directory=tmp_path / "cancelled-archive",
        cancellation=cancellation,
    )

    assert result.archive.manifest.page_outcomes[0].status == "unavailable"
    assert ArchiveToMapperAdapter().to_mapper_input(result.archive).capture_status == "failed"
