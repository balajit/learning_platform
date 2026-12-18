"""Integration tests for the V1 PyMuPDF capture-to-archive workflow."""

from __future__ import annotations

import base64
import multiprocessing
from pathlib import Path
from threading import current_thread, main_thread

import pymupdf
import pytest

from learning_platform.models.v1.document import SourceAddress
from learning_platform.pipeline.v1.admission import ProcessingLimits, admit_source
from learning_platform.pipeline.v1.capture.archive import load_capture_archive
from learning_platform.pipeline.v1.capture.contracts import PageWorkItem
from learning_platform.pipeline.v1.capture.coordinator import capture_pdf_to_archive
from learning_platform.pipeline.v1.capture.pymupdf import page_process
from learning_platform.pipeline.v1.capture.pymupdf.document_session import PyMuPDFDocumentSession
from learning_platform.pipeline.v1.capture.pymupdf.page_capture import PyMuPDFPageCaptureWorker
from learning_platform.pipeline.v1.capture.pymupdf.profile import (
    create_pymupdf_capture_profile,
    pymupdf_runtime,
)
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    SourceObservationResolver,
    build_source_observation_index,
    reconcile_source_observation_index,
)
from learning_platform.pipeline.v1.mapper.archive_adapter import ArchiveToMapperAdapter
from learning_platform.pipeline.v1.mapper.pdfmapperpmp_to_cd_mapper import PdfMapperPmpToCdMapper
from learning_platform.pipeline.v1.specialists.notation_evidence import build_page_spatial_map

pytestmark = pytest.mark.capture


def _limits(**overrides: object) -> ProcessingLimits:
    # Aggregate RSS includes pytest and its descendants; leave CI-runner headroom.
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
        "max_document_seconds": 60.0,
        "max_document_worker_rss_bytes": 1_000_000_000,
        "max_total_rss_bytes": 4_000_000_000,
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

def _capture(
    source_path, tmp_path, *, image: bool = False,
    table_attempts: tuple[str, ...] = ("baseline_default",),
    **limit_overrides: object,
):
    admitted = admit_source(
        source_path,
        staging_directory=tmp_path / "private-source",
        limits=_limits(),
    )
    profile = create_pymupdf_capture_profile(
        _limits(**limit_overrides), table_attempts=table_attempts
    )
    return capture_pdf_to_archive(
        admitted,
        profile=profile,
        archive_directory=tmp_path / "capture-archive",
    )

def test_page_extraction_runs_in_process_without_worker_startup(tmp_path) -> None:
    source = tmp_path / "direct-page-extraction.pdf"
    _make_pdf(source, text="direct extraction evidence", image=True)
    admitted = admit_source(
        source,
        staging_directory=tmp_path / "private-source",
        limits=_limits(),
    )
    profile = create_pymupdf_capture_profile(_limits())
    work_item = PageWorkItem(
        capture_identity="c" * 64,
        source_sha256=admitted.identity.sha256,
        page_index=0,
        profile_id=profile.profile_id,
        profile_version=profile.profile_version,
    )

    with PyMuPDFDocumentSession(admitted, profile) as session:
        result = PyMuPDFPageCaptureWorker().capture_page(
            session.document, work_item, profile
        )

    assert result.outcome.status == "captured"
    assert result.mapper_page is not None
    assert any(
        span["text"] == "direct extraction evidence"
        for block in result.mapper_page["text_blocks"]
        for span in block["spans"]
    )
    native_kinds = {
        item["kind"] for item in result.mapper_page["native_objects"]
    }
    assert "drawing" in native_kinds
    assert result.raw_observations["asset_payloads"]
    assert not [
        child for child in multiprocessing.active_children()
        if child.name.startswith(("pymupdf-page-", "pymupdf-document-capture"))
    ]


@pytest.fixture(scope="module")
def captured_pdf_bundle(tmp_path_factory):
    """Capture one representative text/drawing/image PDF for archive-only tests."""
    root = tmp_path_factory.mktemp("shared-pymupdf-capture")
    source = root / "shared-evidence.pdf"
    _make_pdf(source, text="left  right", image=True)
    result = _capture(source, root)
    return load_capture_archive(result.archive_path)


def test_native_profile_preserves_repeated_whitespace_and_pins_ligature_flag(
    captured_pdf_bundle,
) -> None:
    mapper_input = ArchiveToMapperAdapter().to_mapper_input(captured_pdf_bundle)
    captured_text = [
        span.text
        for page in mapper_input.pages
        for block in page.text_blocks
        for span in block.spans
    ]
    profile = create_pymupdf_capture_profile(_limits())

    assert "left  right" in captured_text
    assert profile.text_flags == (
        "TEXT_PRESERVE_WHITESPACE",
        "TEXT_PRESERVE_LIGATURES",
        "TEXT_PRESERVE_IMAGES",
    )
    assert profile.profile_version == "6"
    assert "Page.get_drawings(extended=True)" in profile.api_calls
    assert "Page.get_bboxlog(layers=True)" in profile.api_calls
    assert profile.sort_text is False
    assert profile.normalization_policy == "none"

def test_pdf_capture_archives_native_text_geometry_and_drawing_evidence(
    captured_pdf_bundle,
) -> None:
    loaded = captured_pdf_bundle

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
        span.text == "left  right"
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

@pytest.mark.slow
def test_extended_drawing_context_and_layered_paint_log_survive_archive_reload(tmp_path) -> None:
    source = (
        Path(__file__).resolve().parents[4]
        / "docs"
        / "chatgpt"
        / "testdata"
        / "a2_p09.pdf"
    )
    result = _capture(
        source,
        tmp_path,
        max_pages=2,
        max_text_bytes=5_000_000,
        max_drawings_per_page=10_000,
        max_image_bytes=20_000_000,
        max_image_width=20_000,
        max_image_height=20_000,
        max_image_pixels=200_000_000,
        max_page_seconds=180.0,
        max_document_seconds=240.0,
        max_worker_rss_bytes=2_000_000_000,
        max_document_worker_rss_bytes=2_000_000_000,
        max_temp_storage_bytes=30_000_000,
    )
    loaded = load_capture_archive(result.archive_path)
    loaded.verify()
    envelope = loaded.evidence.page_observations[0]
    # Successful pages retain native objects in the mapper-input page record;
    # page_observations holds the supplemental raw provider facets (bboxlog, etc.).
    captured_page = loaded.evidence.mapper_input["pages"][0]
    drawing_records = [
        item for item in captured_page["native_objects"] if item["kind"] == "drawing"
    ]
    drawing_types = {item["payload"].get("type") for item in drawing_records}
    assert {"clip", "group", "f", "s"} <= drawing_types

    bboxlog = envelope["bboxlog"]
    assert bboxlog
    assert all(isinstance(event, list) and len(event) == 3 for event in bboxlog)
    bboxlog_by_sequence = {index: event for index, event in enumerate(bboxlog)}
    for drawing in drawing_records:
        drawing_type = drawing["payload"].get("type")
        if drawing_type not in {"f", "s"}:
            continue
        sequence = drawing["payload"].get("seqno")
        assert type(sequence) is int
        assert bboxlog_by_sequence[sequence][0] == (
            "fill-path" if drawing_type == "f" else "stroke-path"
        )

    index = build_source_observation_index(loaded)
    spatial_map = build_page_spatial_map(loaded, index, 1)
    drawing_contexts = [
        item for item in spatial_map.observations if item.kind == "drawing_context"
    ]
    assert {"clip", "group"} <= {
        item.attributes["type"] for item in drawing_contexts
    }
    assert all(
        item.source_address_id is not None
        and item.locator.p2_identity_key == ("source", item.source_address_id)
        and item.locator.nested_path == ("payload",)
        for item in drawing_contexts
    )
    drawing_payloads = {
        item["source_address"]["stable_id"]: item["payload"]
        for item in drawing_records
    }
    for context in drawing_contexts:
        source_payload = drawing_payloads[context.source_address_id]
        for field in (
            "type", "level", "layer", "scissor", "rect", "isolated",
            "knockout", "blendmode", "opacity", "even_odd", "closePath",
        ):
            if field in source_payload:
                assert context.attributes[field] == source_payload[field]
    assert not any(
        item.kind == "drawing" and item.attributes.get("type") in {"clip", "group"}
        for item in spatial_map.observations
    )

    bboxlog_observations = [
        item for item in spatial_map.observations if item.kind == "bboxlog_event"
    ]
    assert len(bboxlog_observations) == len(bboxlog)
    for observation in bboxlog_observations:
        sequence = observation.source_order[0]
        event = bboxlog[sequence]
        assert observation.attributes["paint_sequence"] == sequence
        assert observation.attributes["event_type"] == event[0]
        assert observation.attributes["layer"] == event[2]
        assert observation.locator.nested_path == (sequence,)


@pytest.mark.slow
def test_real_pdf_link_rectangles_survive_capture_and_archive_reload(tmp_path) -> None:
    source = (
        Path(__file__).resolve().parents[4]
        / "docs"
        / "chatgpt"
        / "testdata"
        / "chem_p12.pdf"
    )
    with pymupdf.open(source) as original_document:
        original_links = original_document[0].get_links()
    result = _capture(
        source,
        tmp_path,
        max_pages=2,
        max_text_bytes=1_000_000,
        max_drawings_per_page=10_000,
        max_image_bytes=10_000_000,
        max_image_width=10_000,
        max_image_height=10_000,
        max_image_pixels=100_000_000,
        max_page_seconds=120.0,
        max_document_seconds=240.0,
        max_document_worker_rss_bytes=2_000_000_000,
        max_temp_storage_bytes=20_000_000,
    )
    loaded = load_capture_archive(result.archive_path)
    loaded.verify()
    assert loaded.manifest.page_outcomes[0].status == "captured"

    captured_page = ArchiveToMapperAdapter().to_mapper_input(loaded).pages[0]
    links = [item for item in captured_page.native_objects if item.kind == "link"]
    assert len(links) == len(original_links) >= 2
    for captured, original in zip(links, original_links, strict=True):
        expected_from = [float(value) for value in original["from"]]
        assert captured.payload["from"] == expected_from
        assert captured.bounds is not None
        assert (
            captured.bounds.x0,
            captured.bounds.y0,
            captured.bounds.x1,
            captured.bounds.y1,
        ) == tuple(expected_from)
        assert set(original).issubset(captured.payload)
        for key in ("kind", "xref", "uri", "page"):
            if key in original:
                assert captured.payload[key] == original[key]

def test_pdf_capture_externalizes_image_bytes_and_verifies_asset_digest(
    captured_pdf_bundle,
) -> None:
    loaded = captured_pdf_bundle

    assert loaded.assets
    assert len({asset.reference.sha256 for asset in loaded.assets}) == len(loaded.assets)
    assert all(asset.reference.byte_size == len(asset.payload) for asset in loaded.assets)
    assert any(
        item.kind in {"image_resource", "image_occurrence"}
        for item in ArchiveToMapperAdapter().to_mapper_input(loaded).pages[0].native_objects
    )

def test_pdf_capture_preserves_real_provider_ligature_without_normalization(tmp_path) -> None:
    source = tmp_path / "ligature.pdf"
    document = pymupdf.open()
    page = document.new_page(width=300, height=120)
    # Story-backed HTML embeds a Unicode-capable font in the PDF. This tests
    # the provider's actual glyph-to-text result rather than mocking get_text.
    page.insert_htmlbox(
        pymupdf.Rect(20, 20, 280, 100),
        "<p style='font-family: sans-serif'>office ﬁle</p>",
    )
    document.save(source)
    document.close()

    admitted = admit_source(
        source,
        staging_directory=tmp_path / "private-source",
        limits=_limits(),
    )
    profile = create_pymupdf_capture_profile(_limits())
    flags = (
        int(pymupdf.TEXT_PRESERVE_WHITESPACE)
        | int(pymupdf.TEXT_PRESERVE_LIGATURES)
        | int(pymupdf.TEXT_PRESERVE_IMAGES)
    )

    with pymupdf.open(admitted.path) as provider_document:
        raw = provider_document[0].get_text("rawdict", flags=flags, sort=False)
    provider_text = "".join(
        str(character.get("c") or "")
        for block in raw.get("blocks", [])
        if block.get("type", 0) == 0
        for line in block.get("lines", [])
        for span in line.get("spans", [])
        for character in span.get("chars", [])
    )
    assert "ﬁ" in provider_text

    result = capture_pdf_to_archive(
        admitted,
        profile=profile,
        archive_directory=tmp_path / "capture-archive",
    )
    loaded = load_capture_archive(result.archive_path)
    mapper_input = ArchiveToMapperAdapter().to_mapper_input(loaded)
    captured_text = "".join(
        span.text
        for page in mapper_input.pages
        for block in page.text_blocks
        for span in block.spans
    )
    mapped = PdfMapperPmpToCdMapper().map_document(mapper_input)

    assert captured_text == provider_text
    assert "ﬁ" in captured_text
    assert profile.text_flags == (
        "TEXT_PRESERVE_WHITESPACE",
        "TEXT_PRESERVE_LIGATURES",
        "TEXT_PRESERVE_IMAGES",
    )
    assert profile.sort_text is False
    assert profile.normalization_policy == "none"
    assert any(
        item.disposition == "unsupported_by_mapping_contract"
        and "text_span" in item.source_reference_id
        for item in mapped.mapping_report.observations
    )

def test_text_facet_failure_does_not_suppress_image_capture(tmp_path, monkeypatch) -> None:
    source = tmp_path / "text-failure-with-image.pdf"
    _make_pdf(source, image=True)
    admitted = admit_source(
        source,
        staging_directory=tmp_path / "private-source",
        limits=_limits(),
    )
    profile = create_pymupdf_capture_profile(_limits())
    work_item = PageWorkItem(
        capture_identity="a" * 64,
        source_sha256=admitted.identity.sha256,
        page_index=0,
        profile_id=profile.profile_id,
        profile_version=profile.profile_version,
    )

    def fail_text(*args, **kwargs):
        raise RuntimeError("simulated text extraction failure")

    monkeypatch.setattr(pymupdf.Page, "get_text", fail_text)
    with PyMuPDFDocumentSession(admitted, profile) as session:
        result = PyMuPDFPageCaptureWorker().capture_page(
            session.document, work_item, profile
        )

    facet_status = {item.facet: item.status for item in result.facets}
    assert result.outcome.status == "failed"
    assert result.mapper_page is None
    assert facet_status["text"] == "capture_failed"
    assert facet_status["images"] == "observed"
    assert result.raw_observations["asset_payloads"]
    native_kinds = {item["kind"] for item in result.raw_observations["native_objects"]}
    assert facet_status["drawings"] == "observed"
    assert "drawing" in native_kinds
    assert "image_resource" in native_kinds
    # Text extraction failed, so there is no rawdict image block to support an occurrence.
    assert "image_occurrence" not in native_kinds
    assert {
        item["sha256"] for item in result.raw_observations["asset_references"]
    } == {
        item["sha256"] for item in result.raw_observations["asset_payloads"]
    }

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

def test_failed_page_retains_and_indexes_independently_captured_native_observations(
    tmp_path,
) -> None:
    source = tmp_path / "partial-native-observations.pdf"
    _make_pdf(source, text="Text exceeds the deliberately tiny budget", image=True)

    profile = create_pymupdf_capture_profile(_limits())
    text_flags = 0
    for flag_name in profile.text_flags:
        text_flags |= int(getattr(pymupdf, flag_name))
    with pymupdf.open(source) as source_document:
        source_page = source_document[0]
        rawdict = source_page.get_text("rawdict", flags=text_flags, sort=profile.sort_text)
        rawdict_blocks = rawdict.get("blocks", [])
        image_block_indices = [
            index
            for index, block in enumerate(rawdict_blocks)
            if isinstance(block, dict) and block.get("type") == 1
        ]
        image_resource_count = len(source_page.get_images(full=True))

    assert image_resource_count == 1
    assert len(image_block_indices) == 1, "fixture must expose one rawdict image occurrence"

    result = _capture(source, tmp_path, max_text_bytes=4)
    loaded = load_capture_archive(result.archive_path)
    envelope = loaded.evidence.page_observations[0]

    assert loaded.manifest.page_outcomes[0].status == "failed"
    assert ArchiveToMapperAdapter().to_mapper_input(loaded).pages == []
    assert (
        {item["facet"]: item["status"] for item in envelope["facets"]}["text"]
        == "partial"
    )
    retained = envelope["native_objects"]
    retained_kinds = {item["kind"] for item in retained}
    assert {"drawing", "image_resource", "image_occurrence"}.issubset(retained_kinds)
    resource_records = [item for item in retained if item["kind"] == "image_resource"]
    occurrence_records = [item for item in retained if item["kind"] == "image_occurrence"]
    assert len(resource_records) == image_resource_count
    assert len(occurrence_records) == len(image_block_indices)
    assert {item["payload"]["block_index"] for item in occurrence_records} == set(
        image_block_indices
    )
    assert loaded.assets
    assert all(asset.reference.byte_size == len(asset.payload) for asset in loaded.assets)

    index = build_source_observation_index(loaded)
    assert build_source_observation_index(loaded) == index
    resolved = SourceObservationResolver().resolve_entries(loaded, index)
    entries_by_id = {
        entry.source_address.stable_id: entry
        for entry in index.entries
        if entry.source_address is not None
    }
    for native_index, native_record in enumerate(retained):
        address = SourceAddress.model_validate(native_record["source_address"])
        entry = entries_by_id[address.stable_id]
        assert entry.source_address == address
        identity_locations = [
            location for location in entry.evidence_locations if location.role == "identity"
        ]
        assert len(identity_locations) == 1
        assert identity_locations[0].section == "page_observations"
        assert identity_locations[0].path == f"/0/native_objects/{native_index}"
        assert native_record in resolved[entry.identity_key]



def test_table_attempt_capture_policy_is_part_of_the_sealed_profile(tmp_path) -> None:
    source = tmp_path / "ruled-table-alternate.pdf"
    document = pymupdf.open()
    page = document.new_page(width=300, height=200)
    for x in (30, 120, 210):
        page.draw_line((x, 30), (x, 120), color=(0, 0, 0), width=1)
    for y in (30, 60, 90, 120):
        page.draw_line((30, y), (210, y), color=(0, 0, 0), width=1)
    page.insert_text((40, 50), "A", fontsize=10)
    page.insert_text((130, 50), "B", fontsize=10)
    document.save(source)
    document.close()

    names = ("baseline_default", "lines_layout_disabled")
    result = _capture(source, tmp_path, table_attempts=names)
    loaded = load_capture_archive(result.archive_path)
    attempts = loaded.evidence.page_observations[0]["tables"]["attempts"]

    assert loaded.manifest.profile.profile_version == "6"
    assert loaded.manifest.profile.table_attempts == names
    assert [item["name"] for item in attempts] == list(names)


def test_page_deadline_is_enforced_by_terminating_the_isolated_worker(tmp_path) -> None:
    source = tmp_path / "deadline.pdf"
    _make_pdf(source)
    result = _capture(source, tmp_path, max_page_seconds=0.001)
    outcome = result.archive.manifest.page_outcomes[0]

    assert outcome.status == "failed"
    assert "page_time_limit_exceeded" in (outcome.reason or "")
    assert result.archive.evidence.page_observations[0]["page_outcome"]["status"] == "failed"
    timeout_facets = {
        item["facet"]: item["status"]
        for item in result.archive.evidence.page_observations[0]["facets"]
    }
    assert timeout_facets["page"] == "capture_failed"
    assert timeout_facets["text"] == "unavailable"
    assert timeout_facets["images"] == "unavailable"
    assert not any(
        child.name.startswith("pymupdf-page-")
        for child in multiprocessing.active_children()
    )

def test_worker_rss_budget_terminates_an_over_budget_worker(tmp_path) -> None:
    source = tmp_path / "worker-rss.pdf"
    _make_pdf(source)
    result = _capture(source, tmp_path, max_worker_rss_bytes=1_000_000)
    outcome = result.archive.manifest.page_outcomes[0]

    assert outcome.status == "failed"
    assert "worker_rss_limit_exceeded" in (outcome.reason or "")
    assert result.archive.evidence.page_observations[0]["page_outcome"]["status"] == "failed"
    rss_facets = {
        item["facet"]: item["status"]
        for item in result.archive.evidence.page_observations[0]["facets"]
    }
    assert rss_facets["page"] == "capture_failed"
    assert rss_facets["text"] == "unavailable"

def test_total_rss_budget_rejects_capture_before_page_work(tmp_path, monkeypatch) -> None:
    source = tmp_path / "total-rss.pdf"
    _make_pdf(source)
    real_memory_snapshot = page_process._memory_snapshot

    def over_budget_snapshot(parent, worker_pid=None):
        if current_thread() is main_thread():
            return 500_000_001, 0, 0
        return real_memory_snapshot(parent, worker_pid)

    monkeypatch.setattr(page_process, "_memory_snapshot", over_budget_snapshot)
    with pytest.raises(RuntimeError, match="total_rss_limit_exceeded during capture_start"):
        _capture(
            source,
            tmp_path,
            max_worker_rss_bytes=200 * 1024 * 1024,
            max_document_worker_rss_bytes=200 * 1024 * 1024,
            max_total_rss_bytes=500_000_000,
        )

    destination = tmp_path / "capture-archive"
    assert not destination.exists()
    assert not destination.with_name(f".{destination.name}.lock").exists()
    assert not list(tmp_path.glob(f".{destination.name}-*"))
    assert not any(child.name.startswith("pymupdf-page-") for child in multiprocessing.active_children())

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
    cancelled_facets = {
        item["facet"]: item["status"]
        for item in result.archive.evidence.page_observations[0]["facets"]
    }
    assert cancelled_facets["page"] == "unavailable"
    assert cancelled_facets["text"] == "unavailable"

@pytest.mark.integration
@pytest.mark.slow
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
    assert admitted.identity.sha256 == (
        "a5499f0552217eba31e9182d59173cde0215895374d536bf65cee3ec6e053102"
    )
    assert admitted.identity.size_bytes == 2_076_292
    profile = create_pymupdf_capture_profile(limits)
    # Layout-list capture is covered separately; keep this large source-coverage
    # check within its original document-worker RSS budget.
    profile = profile.model_copy(update={
        "optional_facets": tuple(
            facet for facet in profile.optional_facets if facet != "layout_lists"
        ),
    })
    result = capture_pdf_to_archive(
        admitted,
        profile=profile,
        archive_directory=tmp_path / "representative-archive",
    )
    loaded = load_capture_archive(result.archive_path)
    mapper_input = ArchiveToMapperAdapter().to_mapper_input(loaded)
    mapped = PdfMapperPmpToCdMapper().map_document(mapper_input)
    index = build_source_observation_index(loaded)
    resolved = SourceObservationResolver().resolve_entries(loaded, index)
    indexed_source_ids = {
        entry.source_address.stable_id
        for entry in index.entries
        if entry.source_address is not None
    }
    assert indexed_source_ids == {
        item.source_reference_id for item in mapped.mapping_report.observations
    }
    assert set(resolved) == {entry.identity_key for entry in index.entries}
    assert all(resolved[entry.identity_key] for entry in index.entries)

    assert loaded.manifest.source_identity.sha256 == admitted.identity.sha256
    assert loaded.manifest.source_identity.size_bytes == admitted.identity.size_bytes
    assert loaded.manifest.expected_page_count == 18
    assert len(loaded.manifest.page_outcomes) == 18
    assert all(item.status == "captured" for item in loaded.manifest.page_outcomes)
    assert len(mapped.document.pages) == 18
    assert [item.page_number for item in mapped.document.pages] == list(range(1, 19))
    assert all(item.geometry.width > 0 and item.geometry.height > 0 for item in mapped.document.pages)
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
    assert mapped.document.nodes == []
    assert mapped.document.roots == []
    assert mapped.document.reading_order.status == "not_established"
    mapping_by_source = {
        item.source_reference_id: item for item in mapped.mapping_report.observations
    }
    for page in mapped.document.pages:
        page_mapping = mapping_by_source[page.source_address.stable_id]
        assert page.origin_id is not None
        assert page_mapping.disposition == "mapped"
        assert page_mapping.canonical_target_ids == (page.origin_id,)
        assert mapped.mapping_report.reverse_lookup[str(page.origin_id)] == (
            page.source_address.stable_id,
        )

    metadata_observation = next(
        item for item in mapper_input.document_native_objects
        if item.kind == "document_metadata"
    )
    metadata_mapping = mapping_by_source[metadata_observation.source_address.stable_id]
    assert mapped.document.metadata.origin_id is not None
    assert metadata_mapping.disposition == "mapped"
    assert metadata_mapping.canonical_target_ids == (mapped.document.metadata.origin_id,)
    assert mapped.mapping_report.reverse_lookup[str(mapped.document.metadata.origin_id)] == (
        metadata_observation.source_address.stable_id,
    )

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

def test_archive_storage_limit_rejects_publication_without_partial_archive(tmp_path) -> None:
    source = tmp_path / "storage-boundary.pdf"
    _make_pdf(source, text="A representative page whose archive exceeds one byte")
    admitted = admit_source(
        source,
        staging_directory=tmp_path / "private-source",
        limits=_limits(),
    )
    archive_path = tmp_path / "storage-limited-archive"
    profile = create_pymupdf_capture_profile(_limits(max_temp_storage_bytes=1))

    with pytest.raises(ValueError, match="exceed max_temp_storage_bytes"):
        capture_pdf_to_archive(
            admitted,
            profile=profile,
            archive_directory=archive_path,
        )

    assert not archive_path.exists()
    assert not archive_path.with_name(f".{archive_path.name}.lock").exists()
    assert not list(tmp_path.glob(f".{archive_path.name}-*"))

def test_real_pdf_capture_archive_builds_reverse_resolvable_source_index(
    captured_pdf_bundle, monkeypatch
) -> None:
    loaded = captured_pdf_bundle

    def reject_pdf_reopen(*args, **kwargs):
        raise AssertionError("source index must not reopen the PDF")

    monkeypatch.setattr(pymupdf, "open", reject_pdf_reopen)
    index = build_source_observation_index(loaded)
    resolver = SourceObservationResolver()
    resolved = resolver.resolve_entries(loaded, index)
    assert set(resolved) == {entry.identity_key for entry in index.entries}
    for entry in index.entries:
        values = resolved[entry.identity_key]
        assert values
        if entry.source_address is not None:
            typed_records = [
                value for value in values
                if isinstance(value, dict) and "source_address" in value
            ]
            assert len(typed_records) == 1
            assert SourceAddress.model_validate(
                typed_records[0]["source_address"]
            ) == entry.source_address
        elif entry.asset_reference is not None:
            assert any(isinstance(value, bytes) for value in values)
        else:
            assert isinstance(values[0], list) and values[0]

    mapper_input = loaded.evidence.mapper_input
    expected_addresses: dict[str, SourceAddress] = {}

    def remember_address(raw_address: object) -> None:
        address = SourceAddress.model_validate(raw_address)
        previous = expected_addresses.get(address.stable_id)
        assert previous is None or previous == address
        expected_addresses[address.stable_id] = address

    for page in mapper_input["pages"]:
        remember_address(page["source_address"])
        for text_block in page["text_blocks"]:
            remember_address(text_block["source_address"])
            for span in text_block["spans"]:
                remember_address(span["source_address"])
        for native_object in page["native_objects"]:
            remember_address(native_object["source_address"])
    for native_object in mapper_input["document_native_objects"]:
        remember_address(native_object["source_address"])

    indexed_addresses = {
        entry.source_address.stable_id: entry.source_address
        for entry in index.entries
        if entry.source_address is not None
    }
    assert indexed_addresses == expected_addresses

    expected_entry_keys = {
        ("source", stable_id) for stable_id in expected_addresses
    }
    expected_entry_keys.update(
        ("asset", reference.sha256)
        for reference in loaded.manifest.asset_references
    )
    document_page_labels = loaded.evidence.document_observations[0].get(
        "navigation", {}
    ).get("page_labels", [])
    if document_page_labels:
        expected_entry_keys.add(("facet", "document", "", "page_labels"))
    document_layout_lists = loaded.evidence.document_observations[0].get("layout_lists", [])
    if document_layout_lists:
        expected_entry_keys.add(("facet", "document", "", "layout_lists"))
    for page_number, envelope in enumerate(loaded.evidence.page_observations, start=1):
        for facet_name in ("texttrace", "bboxlog"):
            collection = envelope.get(facet_name)
            if isinstance(collection, list) and collection:
                expected_entry_keys.add(
                    ("facet", "page", str(page_number), facet_name)
                )
        table_evidence = envelope.get("tables")
        if isinstance(table_evidence, dict):
            table_attempts = table_evidence.get("attempts")
            if isinstance(table_attempts, list) and table_attempts:
                expected_entry_keys.add(
                    ("facet", "page", str(page_number), "tables")
                )
    assert {entry.identity_key for entry in index.entries} == expected_entry_keys

    result_summary = reconcile_source_observation_index(loaded, index)
    assert result_summary.archive_id == loaded.archive_id
    assert result_summary.index_sha256 == index.index_sha256
    assert result_summary.verified_entry_count == len(expected_entry_keys)

    source_types = {
        item.source_address.element_type
        for item in index.entries if item.source_address is not None
    }
    expected_source_types = {
        address.element_type for address in expected_addresses.values()
    }
    assert source_types == expected_source_types
    assert {"page", "text_block", "text_span", "drawing", "image_resource"} <= source_types
    assert any(
        item.scope_kind == "page" and item.facet_name == "text" and item.status == "observed"
        for item in index.coverage
    )



@pytest.mark.parametrize("profile_version", ("1", "2", "3"))
def test_legacy_profile_identity_generation_matches_coordinator_and_manifest(
    tmp_path,
    profile_version: str,
) -> None:
    source = tmp_path / "legacy-profile-source.pdf"
    _make_pdf(source)
    admitted = admit_source(
        source,
        staging_directory=tmp_path / "legacy-staging",
        limits=_limits(),
    )
    limits = _limits()
    current_profile = create_pymupdf_capture_profile(limits)
    legacy_profile = current_profile.model_copy(update={
        "profile_version": profile_version,
        "table_attempts": None,
        "api_calls": tuple(
            "Page.find_tables() [bounded baseline, alternate, and derived attempts]"
            if item.startswith("Page.find_tables()") else item
            for item in current_profile.api_calls
        ),
    })
    runtime = pymupdf_runtime()
    legacy_configuration = legacy_profile.model_dump(mode="json")
    legacy_configuration.pop("table_attempts", None)
    assert legacy_profile.capture_identity_configuration() == legacy_configuration
    expected_identity = admitted.identity.capture_identity(
        capture_schema_version="1",
        capture_profile_id=legacy_profile.profile_id,
        capture_profile_version=profile_version,
        pymupdf_version=runtime.pymupdf_version,
        mupdf_version=runtime.mupdf_version,
        python_version=runtime.python_version,
        configuration=legacy_configuration,
    )

    capture_run = capture_pdf_to_archive(
        admitted,
        profile=legacy_profile,
        archive_directory=tmp_path / f"legacy-capture-v{profile_version}",
    )
    archive = load_capture_archive(capture_run.archive_path)

    assert capture_run.archive.archive_id == expected_identity
    assert archive.manifest.capture_identity == expected_identity
    assert archive.manifest.profile.table_attempts is None


def test_table_attempts_survive_archive_reload_and_p2_index(tmp_path) -> None:
    source = tmp_path / "ruled-table.pdf"
    document = pymupdf.open()
    page = document.new_page(width=300, height=200)
    for x in (30, 120, 210):
        page.draw_line((x, 30), (x, 120), color=(0, 0, 0), width=1)
    for y in (30, 60, 90, 120):
        page.draw_line((30, y), (210, y), color=(0, 0, 0), width=1)
    page.insert_text((40, 50), "A", fontsize=10)
    page.insert_text((130, 50), "B", fontsize=10)
    page.insert_text((40, 80), "1", fontsize=10)
    page.insert_text((130, 80), "2", fontsize=10)
    document.save(source)
    document.close()

    result = _capture(source, tmp_path)
    loaded = load_capture_archive(result.archive_path)
    envelope = loaded.evidence.page_observations[0]
    table_evidence = envelope["tables"]
    assert table_evidence["schema_version"] == "1"
    assert table_evidence["attempt_count"] == 1
    assert len(table_evidence["attempts"]) == 1
    assert table_evidence["attempts"][0]["family"] == "baseline"
    assert table_evidence["attempts"][0]["requested_kwargs"] == {}
    assert all(
        item["pymupdf_version"] and item["mupdf_version"]
        for item in table_evidence["attempts"]
    )

    facet_status = {
        item["facet"]: item["status"] for item in envelope["facets"]
    }
    assert facet_status["tables"] == table_evidence["status"]
    assert loaded.manifest.profile.profile_version == "6"
    assert loaded.manifest.profile.table_attempts == ("baseline_default",)

    index = build_source_observation_index(loaded)
    table_entries = [
        item for item in index.entries
        if item.reference_kind == "facet_collection" and item.facet_name == "tables"
    ]
    assert len(table_entries) == 1
    resolved = SourceObservationResolver().resolve_entries(loaded, index)
    assert resolved[table_entries[0].identity_key][0] == table_evidence["attempts"]
    assert reconcile_source_observation_index(loaded, index).archive_id == loaded.archive_id



def test_capture_qualification_records_pinned_runtime_and_required_provider_api() -> None:
    """Fail fast when CI runs against a different PyMuPDF/MuPDF behavior target."""
    runtime = pymupdf_runtime()
    profile = create_pymupdf_capture_profile(_limits())

    assert runtime.python_version.startswith("3.13.")
    # uv.lock pins the PyMuPDF binding; qualify the exact MuPDF engine bundled
    # by that pinned distribution rather than accepting any non-empty version.
    assert runtime.pymupdf_version == "2.2"
    assert runtime.mupdf_version == "1.28.6"
    assert profile.profile_version == "6"
    assert profile.execution_mode == "sequential"

    required_page_apis = (
        "get_text", "get_images", "get_drawings", "get_links",
        "annots", "widgets", "get_texttrace", "get_bboxlog", "find_tables",
    )
    missing = [
        name for name in required_page_apis
        if not callable(getattr(pymupdf.Page, name, None))
    ]
    assert not missing, f"pinned PyMuPDF runtime is missing capture APIs: {missing}"

    required_flags = (
        "TEXT_PRESERVE_WHITESPACE",
        "TEXT_PRESERVE_LIGATURES",
        "TEXT_PRESERVE_IMAGES",
    )
    assert profile.text_flags == required_flags
    assert all(hasattr(pymupdf, name) for name in required_flags)
