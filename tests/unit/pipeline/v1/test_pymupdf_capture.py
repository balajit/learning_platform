"""Integration tests for the V1 PyMuPDF capture-to-archive workflow."""

from __future__ import annotations

import base64
from pathlib import Path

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


def test_text_facet_failure_does_not_suppress_image_capture(tmp_path, monkeypatch) -> None:
    source = tmp_path / "text-failure-with-image.pdf"
    _make_pdf(source, image=True)

    def fail_text(*args, **kwargs):
        raise RuntimeError("simulated text extraction failure")

    monkeypatch.setattr(pymupdf.Page, "get_text", fail_text)
    result = _capture(source, tmp_path)
    loaded = load_capture_archive(result.archive_path)
    page_observation = loaded.evidence.page_observations[0]
    facet_status = {
        item["facet"]: item["status"]
        for item in page_observation["facets"]
    }
    mapper_input = ArchiveToMapperAdapter().to_mapper_input(loaded)

    assert loaded.manifest.page_outcomes[0].status == "failed"
    assert loaded.assets
    assert facet_status["text"] == "capture_failed"
    assert facet_status["images"] == "observed"
    assert mapper_input.capture_status == "failed"
    assert mapper_input.pages == []
    assert {
        asset.reference.sha256 for asset in loaded.assets
    } == {
        item["sha256"] for item in page_observation["asset_references"]
    }
    assert all(
        asset.reference.byte_size == len(asset.payload)
        for asset in loaded.assets
    )


def test_image_only_page_is_captured_with_explicitly_unavailable_text(tmp_path) -> None:
    source = tmp_path / "image-only.pdf"
    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/kz8AAAAASUVORK5CYII="
    )
    document = pymupdf.open()
    page = document.new_page(width=300, height=400)
    page.insert_image(pymupdf.Rect(30, 30, 230, 230), stream=png)
    document.save(source)
    document.close()

    result = _capture(source, tmp_path)
    loaded = load_capture_archive(result.archive_path)
    mapper_input = ArchiveToMapperAdapter().to_mapper_input(loaded)
    facet_status = {
        item["facet"]: item["status"]
        for item in loaded.evidence.page_observations[0]["facets"]
    }

    assert loaded.manifest.page_outcomes[0].status == "captured"
    assert len(mapper_input.pages) == 1
    assert loaded.assets
    assert facet_status["text"] == "unavailable"
    assert facet_status["images"] == "observed"


def test_image_resource_limit_is_reported_as_partial_image_capture(tmp_path) -> None:
    source = tmp_path / "oversized-image.pdf"
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 4, 4), 0)
    pixmap.clear_with(255)
    document = pymupdf.open()
    page = document.new_page(width=300, height=400)
    page.insert_image(pymupdf.Rect(30, 30, 230, 230), stream=pixmap.tobytes("png"))
    document.save(source)
    document.close()

    result = _capture(source, tmp_path, max_image_width=1)
    loaded = load_capture_archive(result.archive_path)
    facet_status = {
        item["facet"]: item["status"]
        for item in loaded.evidence.page_observations[0]["facets"]
    }

    assert loaded.manifest.page_outcomes[0].status == "captured"
    assert facet_status["images"] == "partial"
    assert not loaded.assets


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


@pytest.mark.integration
def test_representative_18_page_pdf_preserves_page_and_source_observation_coverage(tmp_path) -> None:
    fixture = (
        Path(__file__).resolve().parents[4]
        / "tests"
        / "unit"
        / "fixtures"
        / "pdfs"
        / "AP_Physics_1_Review2.pdf"
    )
    assert fixture.is_file()
    limits = _limits(
        max_source_bytes=150_000_000,
        max_pages=32,
        max_text_bytes=20_000_000,
        max_drawings_per_page=10_000,
        max_image_bytes=100_000_000,
        max_image_width=20_000,
        max_image_height=20_000,
        max_image_pixels=100_000_000,
        max_page_seconds=180.0,
        max_worker_rss_bytes=2_000_000_000,
        max_total_rss_bytes=4_000_000_000,
        max_temp_storage_bytes=1_000_000_000,
    )
    admitted = admit_source(
        fixture,
        staging_directory=tmp_path / "private-source",
        limits=limits,
    )
    profile = create_pymupdf_capture_profile(limits)
    result = capture_pdf_to_archive(
        admitted,
        profile=profile,
        archive_directory=tmp_path / "representative-archive",
    )
    loaded = load_capture_archive(result.archive_path)
    mapper_input = ArchiveToMapperAdapter().to_mapper_input(loaded)
    mapped = PdfMapperPmpToCdMapper().map_document(mapper_input)

    assert loaded.manifest.expected_page_count == 18
    assert len(loaded.manifest.page_outcomes) == 18
    assert all(item.status == "captured" for item in loaded.manifest.page_outcomes)
    assert len(mapped.document.pages) == 18
    assert [item.page_number for item in mapped.document.pages] == list(range(1, 19))
    assert all(item.geometry.width > 0 and item.geometry.height > 0 for item in mapped.document.pages)
    assert mapped.document.reading_order.status == "not_established"
    assert mapped.document.nodes == []

    by_page = {page.page_number: page for page in mapper_input.pages}
    for page_number in (3, 10, 15):
        assert any(
            item.kind in {"image_resource", "image_occurrence"}
            for item in by_page[page_number].native_objects
        )
    assert any(
        span.text.strip()
        for block in by_page[6].text_blocks
        for span in block.spans
    )
    assert any(item.kind == "drawing" for item in by_page[8].native_objects)

    expected_source_refs = {
        page.source_address.stable_id
        for page in mapper_input.pages
    } | {
        source.stable_id
        for page in mapper_input.pages
        for source in page.source_elements
    } | {
        item.source_address.stable_id
        for item in mapper_input.document_native_objects
    }
    reported_source_refs = {
        item.source_reference_id for item in mapped.mapping_report.observations
    }
    assert reported_source_refs == expected_source_refs


@pytest.mark.integration
def test_capture_preserves_mixed_size_rotated_and_cropped_page_geometry(tmp_path) -> None:
    source = tmp_path / "mixed-geometry.pdf"
    document = pymupdf.open()
    first = document.new_page(width=300, height=400)
    first.insert_text((30, 40), "Portrait page")
    second = document.new_page(width=500, height=300)
    second.set_cropbox(pymupdf.Rect(20, 20, 480, 280))
    second.set_rotation(90)
    second.insert_text((40, 60), "Rotated cropped page")
    document.save(source)
    document.close()

    result = _capture(source, tmp_path)
    mapper_input = ArchiveToMapperAdapter().to_mapper_input(result.archive)

    assert len(mapper_input.pages) == 2
    assert mapper_input.pages[0].geometry.width == pytest.approx(300)
    assert mapper_input.pages[0].geometry.height == pytest.approx(400)
    assert mapper_input.pages[1].geometry.rotation == 90
    assert mapper_input.pages[1].geometry.width == pytest.approx(460)
    assert mapper_input.pages[1].geometry.height == pytest.approx(260)
    assert mapper_input.pages[1].geometry.coordinate_space == "mupdf-top-left-y-down-unrotated"


@pytest.mark.integration
def test_encrypted_pdf_is_rejected_without_creating_capture_archive(tmp_path) -> None:
    source = tmp_path / "encrypted.pdf"
    document = pymupdf.open()
    document.new_page()
    document.save(
        source,
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        owner_pw="owner-secret",
        user_pw="user-secret",
    )
    document.close()

    admitted = admit_source(
        source,
        staging_directory=tmp_path / "private-source",
        limits=_limits(),
    )
    profile = create_pymupdf_capture_profile(_limits())
    destination = tmp_path / "encrypted-archive"

    with pytest.raises(ValueError, match="encrypted PDF"):
        capture_pdf_to_archive(
            admitted,
            profile=profile,
            archive_directory=destination,
        )
    assert not destination.exists()
