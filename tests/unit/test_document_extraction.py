"""Tests for immutable native page extraction evidence."""

from __future__ import annotations

import json

import pytest


class _Page:
    number = 2

    class _Rect:
        width = 300.0
        height = 400.0

    rect = _Rect()
    rotation = 0
    mediabox = (0.0, 0.0, 300.0, 400.0)
    cropbox = (0.0, 0.0, 300.0, 400.0)
    transformation_matrix = (1.0, 0.0, 0.0, -1.0, 0.0, 400.0)
    rotation_matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    derotation_matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)

    def __init__(self) -> None:
        self.calls: list[str] = []

    def get_text(self, kind: str):
        self.calls.append(kind)
        if kind == "rawdict":
            return {
                "width": 300.0,
                "height": 400.0,
                "blocks": [
                    {
                        "type": 0,
                        "bbox": (10.0, 20.0, 50.0, 32.0),
                        "lines": [
                            {
                                "bbox": (10.0, 20.0, 50.0, 32.0),
                                "wmode": 0,
                                "dir": (1.0, 0.0),
                                "spans": [
                                    {
                                        "font": "TestFont",
                                        "size": 12.0,
                                        "bbox": (10.0, 20.0, 50.0, 32.0),
                                        "origin": (10.0, 30.0),
                                        "chars": [
                                            {
                                                "c": "A",
                                                "bbox": (10.0, 20.0, 18.0, 32.0),
                                                "origin": (10.0, 30.0),
                                            },
                                            {"bbox": (18.0, 20.0, 26.0, 32.0)},
                                        ],
                                    }
                                ],
                            }
                        ],
                    }
                ],
            }
        if kind == "dict":
            return {
                "blocks": [
                    {
                        "type": 0,
                        "bbox": (10.0, 20.0, 50.0, 32.0),
                        "lines": [
                            {
                                "bbox": (10.0, 20.0, 50.0, 32.0),
                                "spans": [
                                    {
                                        "text": "Source fidelity",
                                        "font": "TestFont",
                                        "size": 12.0,
                                        "bbox": (10.0, 20.0, 50.0, 32.0),
                                        "origin": (10.0, 30.0),
                                    }
                                ],
                            }
                        ],
                    }
                ],
            }
        if kind == "words":
            return [(10.0, 20.0, 50.0, 32.0, "A", 0, 0, 0)]
        raise AssertionError(kind)

    def get_images(self, full: bool = False):
        self.calls.append("images")
        return []

    def get_drawings(self):
        self.calls.append("drawings")
        return []

    def get_links(self):
        self.calls.append("links")
        return []

    def annots(self):
        self.calls.append("annotations")
        return []

    def widgets(self):
        self.calls.append("widgets")
        return []


def test_capture_preserves_raw_character_and_explicit_missing_values() -> None:
    from learning_platform.pipeline.document.extraction import capture_page

    context = capture_page(_Page(), "document-1", 3)
    character = context.evidence.text_blocks[0].lines[0].spans[0].characters

    assert character[0].text == "A"
    assert character[0].bbox == (10.0, 20.0, 18.0, 32.0)
    assert character[0].origin == (10.0, 30.0)
    assert character[1].text is None
    assert character[1].bbox == (18.0, 20.0, 26.0, 32.0)
    assert character[1].origin is None
    assert character[0].source_reference.native_position == (0, 0, 0, 0)
    assert character[0].source_reference.page_number == 3
    assert context.evidence.words[0].span_reference is not None
    assert context.evidence.words[0].span_reference.native_position == (0, 0, 0)
    assert context.evidence.geometry.media_box is not None
    assert context.evidence.geometry.media_box.coordinate_system.name == "pdf-bottom-left-y-up"
    assert context.evidence.geometry.page_rect.coordinate_system.name == (
        "mupdf-top-left-y-down-displayed"
    )
    assert context.evidence.geometry.normalized_coordinate_system.name == (
        "mupdf-top-left-y-down-unrotated"
    )
    assert character[0].bbox_coordinate_system.name == "mupdf-top-left-y-down-unrotated"


def test_terminal_inventory_contains_text_runs_not_aggregate_or_derived_views() -> None:
    from learning_platform.pipeline.document.extraction import capture_page
    from learning_platform.pipeline.document.extraction.models import DocumentExtraction
    from learning_platform.pipeline.document.table_contracts import (
        text_run_inventory_from_document_extraction,
    )

    evidence = capture_page(_Page(), "document-1", 3).evidence
    document = DocumentExtraction(document_id="document-1", page_count=1, pages=(evidence,))
    inventory = text_run_inventory_from_document_extraction(document)

    assert len(inventory) == 1
    assert inventory[0].category == "text_run"
    assert "/span/0.0.0@" in inventory[0].source_atom_id
    assert "/page/" in inventory[0].source_atom_id
    assert "/character/" not in inventory[0].source_atom_id
    assert "/word/" not in inventory[0].source_atom_id


def test_capture_preserves_rotated_and_cropped_page_geometry() -> None:
    import pymupdf

    from learning_platform.pipeline.document.extraction import capture_page

    document = pymupdf.open()
    page = document.new_page(width=200, height=100)
    page.set_cropbox(pymupdf.Rect(20, 10, 180, 90))
    page.set_rotation(90)

    geometry = capture_page(page, "document-1", 1).evidence.geometry

    assert geometry.media_box is not None
    assert geometry.media_box.values == (0.0, 0.0, 200.0, 100.0)
    assert geometry.crop_box is not None
    assert geometry.crop_box.values == (20.0, 10.0, 180.0, 90.0)
    assert geometry.page_rect.values == (0.0, 0.0, 80.0, 160.0)
    assert (geometry.width, geometry.height, geometry.rotation) == (80.0, 160.0, 90)
    assert geometry.rotation_matrix == (0.0, 1.0, -1.0, 0.0, 80.0, 0.0)
    assert geometry.transformation_matrix == (1.0, 0.0, 0.0, -1.0, 0.0, 80.0)
    assert geometry.normalized_page_rect.values == (0.0, 0.0, 200.0, 100.0)


def test_capture_document_keeps_mixed_page_sizes_and_rotations() -> None:
    import pymupdf

    from learning_platform.pipeline.document.extraction import capture_document

    document = pymupdf.open()
    first = document.new_page(width=612, height=792)
    second = document.new_page(width=1000, height=300)
    second.set_rotation(90)

    evidence = capture_document(document, "document-1")

    assert [page.geometry.page_rect.values for page in evidence.pages] == [
        (0.0, 0.0, 612.0, 792.0),
        (0.0, 0.0, 300.0, 1000.0),
    ]
    assert [page.geometry.rotation for page in evidence.pages] == [0, 90]
    assert first is not None


def test_capture_is_deterministic_and_round_trips() -> None:
    from learning_platform.pipeline.document.extraction import PageExtraction, capture_page

    first = capture_page(_Page(), "document-1", 3).evidence
    second = capture_page(_Page(), "document-1", 3).evidence

    assert first.extraction_id == second.extraction_id
    assert first.canonical_json() == second.canonical_json()
    assert first.evidence_digest() == second.evidence_digest()
    assert PageExtraction.model_validate(json.loads(first.canonical_json())) == first


def test_capture_evidence_is_frozen_recursively() -> None:
    from learning_platform.pipeline.document.extraction import capture_page

    evidence = capture_page(_Page(), "document-1", 3).evidence

    with pytest.raises((AttributeError, TypeError, ValueError)):
        evidence.page_number = 4  # type: ignore[misc]
    with pytest.raises((AttributeError, TypeError, ValueError)):
        evidence.text_blocks[0].lines[0].spans[0].text = "changed"  # type: ignore[misc]
    assert isinstance(evidence.text_blocks, tuple)
    assert isinstance(evidence.text_blocks[0].lines, tuple)


def test_context_caches_legacy_dict_and_words_inputs() -> None:
    from learning_platform.pipeline.document.extraction import capture_page
    from learning_platform.pipeline.document.segment import segment_page

    page = _Page()
    context = capture_page(page, "document-1", 3)
    segment_page(page, extraction_context=context)

    assert page.calls.count("rawdict") == 1
    assert page.calls.count("dict") == 1
    assert page.calls.count("words") == 1


def test_segmented_span_points_to_immutable_source_reference() -> None:
    from learning_platform.pipeline.document.extraction import capture_page
    from learning_platform.pipeline.document.segment import segment_page

    page = _Page()
    context = capture_page(page, "document-1", 3)
    layout = segment_page(page, doc_id="document-1", extraction_context=context)
    span = layout.blocks_in_order()[0].lines[0].spans[0]

    assert span.provenance.source_reference is not None
    assert context.evidence.extraction_id in span.provenance.source_reference


def test_text_representations_keep_raw_text_and_record_font_transformations() -> None:
    from learning_platform.pipeline.document.extraction import derive_text_representation

    known = derive_text_representation("\uf041", "Symbol")
    assert known.raw_text == "\uf041"
    assert known.normalized_text == "\uf041"
    assert known.display_text == "Α"
    assert known.mapping_status == "known_font_mapping"
    assert known.transformations[0].transformation_type == "font_specific_decoding"
    assert known.transformations[0].original_value == "\uf041"

    unresolved = derive_text_representation("\uf072", "Calibri")
    assert unresolved.raw_text == "\uf072"
    assert unresolved.display_text == ""
    assert unresolved.mapping_status == "unresolved"
    assert unresolved.limitation is not None
    assert unresolved.transformations[0].transformation_type == "private_use_handling"


def test_text_transformations_are_deterministic_and_round_trip() -> None:
    import json

    from learning_platform.pipeline.document.extraction import derive_text_representation
    from learning_platform.pipeline.document.extraction.models import TextRepresentation

    first = derive_text_representation("ﬁ", "TestFont")
    second = derive_text_representation("ﬁ", "TestFont")
    assert (
        first.transformations[0].transformation_id == second.transformations[0].transformation_id
    )
    assert first.display_text == "fi"
    assert TextRepresentation.model_validate(json.loads(first.model_dump_json())) == first


def test_filtered_text_blocks_keep_original_native_block_index() -> None:
    from learning_platform.pipeline.document.extraction import capture_page
    from learning_platform.pipeline.document.segment import (
        clear_furniture_cache,
        segment_page,
    )

    clear_furniture_cache()
    page = _Page()
    raw = page.get_text
    page.get_text = lambda kind: (
        {"blocks": [{"type": 1, "bbox": (0, 0, 1, 1)}, *raw(kind)["blocks"]]}
        if kind in ("rawdict", "dict")
        else raw(kind)
    )
    context = capture_page(page, "document-1", 3)
    layout = segment_page(page, doc_id="document-1", extraction_context=context)
    spans = [
        span for block in layout.blocks_in_order() for line in block.lines for span in line.spans
    ]
    span = next(span for span in spans if span.raw_text == "Source fidelity")
    assert span.provenance.block_index == 1
    assert span.provenance.source_reference is not None
    assert "/span/1.0.0@" in span.provenance.source_reference
    clear_furniture_cache()


def test_native_inventory_distinguishes_image_resource_and_occurrences() -> None:
    import pymupdf

    from learning_platform.pipeline.document.extraction import capture_page

    document = pymupdf.open()
    page = document.new_page(width=100, height=100)
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 4, 3), False)
    pixmap.clear_with(255)
    page.insert_image(pymupdf.Rect(10, 10, 30, 25), pixmap=pixmap)
    xref = page.get_images(full=True)[0][0]
    page.insert_image(pymupdf.Rect(40, 40, 60, 55), xref=xref)

    evidence = capture_page(page, "document-1", 1).evidence

    assert len(evidence.image_resources) == 1
    assert len(evidence.image_occurrences) == 2
    assert evidence.image_resources[0].image_sha256 is not None
    assert evidence.image_resources[0].image_bytes_base64 is not None
    assert evidence.inventory is not None
    assert evidence.inventory.images == 1
    assert evidence.inventory.image_occurrences == 2
    assert (
        evidence.evidence_digest()
        == capture_page(
            page,
            "document-1",
            1,
        ).evidence.evidence_digest()
    )


def test_document_inventory_captures_document_facets() -> None:
    import pymupdf

    from learning_platform.pipeline.document.extraction import capture_document

    document = pymupdf.open()
    document.set_metadata({"title": "Inventory test"})
    document.new_page()

    evidence = capture_document(document, "document-1", pages=[document[0]])

    assert evidence.page_count == 1
    assert '"title":"Inventory test"' in evidence.metadata_json
    assert evidence.pages[0].page_number == 1
    assert {item.facet for item in evidence.coverage} >= {
        "metadata",
        "table_of_contents",
        "embedded_files",
        "security",
        "pages",
    }


def test_document_capture_enumerates_pages_and_deduplicates_resources() -> None:
    import pymupdf

    from learning_platform.pipeline.document.extraction import capture_document

    document = pymupdf.open()
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 4, 3), False)
    pixmap.clear_with(255)
    page = document.new_page(width=100, height=100)
    page.insert_image(pymupdf.Rect(10, 10, 30, 25), pixmap=pixmap)
    xref = page.get_images(full=True)[0][0]
    page = document.new_page(width=100, height=100)
    page.insert_image(pymupdf.Rect(40, 40, 60, 55), xref=xref)

    evidence = capture_document(document, "document-1")

    assert len(evidence.pages) == 2
    assert len(evidence.image_resources) == 1
    assert sum(len(page.image_occurrences) for page in evidence.pages) == 2
    page_coverage = next(item for item in evidence.coverage if item.facet == "pages")
    assert page_coverage.status.value == "observed"
    assert page_coverage.detail is None


def test_explicit_page_parts_preserve_original_source_page_identity(tmp_path) -> None:
    import pymupdf

    from learning_platform.pipeline.document.extraction import (
        build_extraction_archive,
        capture_document,
        load_extraction_archive,
    )

    document = pymupdf.open()
    for index in range(6):
        page = document.new_page(width=100, height=100)
        page.insert_text((10, 20), f"page-{index + 1}")
    parts = [
        capture_document(document, "document-1", pages=[document[0], document[1]]),
        capture_document(document, "document-1", pages=[document[2], document[3]]),
        capture_document(document, "document-1", pages=[document[4], document[5]]),
    ]

    page_numbers = [page.page_number for part in parts for page in part.pages]
    aggregate = parts[0].model_copy(
        update={
            "pages": tuple(page for part in parts for page in part.pages),
        }
    )
    archive = build_extraction_archive(aggregate)
    archive_path = tmp_path / "partitioned-archive"
    archive.write(archive_path)
    reloaded = load_extraction_archive(archive_path)
    source_pages = [
        reference.source_reference.page_number
        for part in parts
        for page in part.pages
        for reference in page.words
        if reference.source_reference is not None
    ]
    assert page_numbers == [1, 2, 3, 4, 5, 6]
    assert sorted(page.page_number for page in aggregate.pages) == list(range(1, 7))
    assert sorted(page.page_number for page in reloaded.evidence.pages) == list(range(1, 7))
    assert set(source_pages) == set(page_numbers)
    assert all(page_number in set(page_numbers) for page_number in source_pages)


def test_explicit_page_subset_rejects_missing_and_duplicate_source_identity() -> None:
    from types import SimpleNamespace

    import pymupdf

    from learning_platform.pipeline.document.extraction import capture_document

    document = pymupdf.open()
    document.new_page(width=100, height=100)
    document.new_page(width=100, height=100)
    missing = SimpleNamespace(number=None)
    missing_result = capture_document(document, "document-1", pages=[missing])
    duplicate_result = capture_document(
        document,
        "document-1",
        pages=[document[0], document[0]],
    )

    assert missing_result.pages == ()
    assert '"source_page_identity":"missing"' in missing_result.page_failures_json
    assert len(duplicate_result.pages) == 1
    assert '"source_page_identity":"duplicate"' in duplicate_result.page_failures_json


def test_drawing_and_native_objects_retain_source_payloads() -> None:
    import pymupdf

    from learning_platform.pipeline.document.extraction import capture_page

    document = pymupdf.open()
    page = document.new_page(width=200, height=200)
    page.draw_rect(pymupdf.Rect(10, 10, 80, 60), color=(1, 0, 0), fill=(0, 1, 0), width=2)
    page.insert_link(
        {
            "kind": pymupdf.LINK_URI,
            "from": pymupdf.Rect(10, 70, 80, 90),
            "uri": "https://example.invalid/resource",
        }
    )
    page.add_text_annot((20, 100), "review note")
    widget = pymupdf.Widget()
    widget.field_name = "answer"
    widget.field_type = pymupdf.PDF_WIDGET_TYPE_TEXT
    widget.field_value = "42"
    widget.rect = pymupdf.Rect(20, 130, 100, 150)
    page.add_widget(widget)
    page = document.reload_page(page)

    evidence = capture_page(page, "document-1", 1).evidence

    assert evidence.drawings[0].items_json != "[]"
    assert evidence.drawings[0].line_width == 2.0
    assert evidence.links[0].kind == "link"
    assert "example.invalid" in evidence.links[0].metadata_json
    assert evidence.annotations[0].kind == "annotation"
    assert "review note" in evidence.annotations[0].metadata_json
    assert evidence.widgets[0].kind == "widget"
    assert "answer" in evidence.widgets[0].metadata_json


def test_extraction_archive_externalizes_image_assets_and_is_deterministic(tmp_path) -> None:
    import hashlib
    import json

    import pymupdf

    from learning_platform.pipeline.document.extraction import (
        build_extraction_archive,
        capture_document,
        load_extraction_archive,
    )

    document = pymupdf.open()
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 4, 3), False)
    pixmap.clear_with(255)
    page = document.new_page(width=100, height=100)
    page.insert_image(pymupdf.Rect(10, 10, 30, 25), pixmap=pixmap)
    evidence = capture_document(document, "document-1")
    source = b"source-pdf-bytes"

    first = build_extraction_archive(
        evidence,
        source_bytes=source,
        source_filename=r"C:\private\input.pdf",
        extraction_configuration={"capture": "native"},
        normalization_version="1",
        pipeline_version="test",
    )
    second = build_extraction_archive(
        evidence,
        source_bytes=source,
        source_filename=r"C:\private\input.pdf",
        extraction_configuration={"capture": "native"},
        normalization_version="1",
        pipeline_version="test",
    )

    assert first.manifest_json() == second.manifest_json()
    assert first.evidence_json() == second.evidence_json()
    assert first.assets[0].reference.sha256 == hashlib.sha256(first.assets[0].payload).hexdigest()
    assert first.evidence.image_resources[0].image_bytes_base64 is None
    assert first.evidence.image_resources[0].asset_reference is not None
    assert first.manifest.source_filename == "input.pdf"
    assert first.manifest.source_sha256 == hashlib.sha256(source).hexdigest()
    assert json.loads(first.evidence_json())["schema_version"] == "7"
    assert first.evidence.stable_id == "document-1"
    assert first.evidence.pages[0].stable_id.endswith(
        f"/page/1@{first.evidence.pages[0].extraction_id}"
    )

    output = first.write(tmp_path / "archive")
    assert (output / "manifest.json").is_file()
    assert (output / "evidence.json").is_file()
    assert (output / first.assets[0].reference.relative_path).read_bytes() == first.assets[
        0
    ].payload
    loaded = load_extraction_archive(output)
    assert loaded.manifest_json() == first.manifest_json()
    assert loaded.evidence_json() == first.evidence_json()


def test_effective_configuration_changes_manifest_identity_without_secrets_or_paths() -> None:
    import pymupdf

    from learning_platform.pipeline.document.extraction import (
        build_extraction_archive,
        capture_document,
    )

    document = pymupdf.open()
    document.new_page(width=100, height=100)
    evidence = capture_document(document, "configuration-document")
    baseline = build_extraction_archive(
        evidence,
        source_filename="/private/source.pdf",
        extraction_configuration={
            "configured_limits": {"max_ocr_pixels": 100},
            "provider": "test-provider",
        },
    )
    changed = build_extraction_archive(
        evidence,
        source_filename="/private/source.pdf",
        extraction_configuration={
            "configured_limits": {"max_ocr_pixels": 101},
            "provider": "test-provider",
        },
    )

    assert baseline.manifest_id != changed.manifest_id
    assert baseline.manifest.source_filename == "source.pdf"
    manifest = baseline.manifest_json()
    assert "/private/" not in manifest
    assert "secret" not in manifest.lower()


def test_extraction_archive_rejects_existing_destination_and_bad_asset_digest(tmp_path) -> None:
    import base64

    from learning_platform.pipeline.document.extraction import (
        DocumentExtraction,
        RawImageResource,
        SourceReference,
        build_extraction_archive,
    )

    reference = SourceReference(
        document_id="document-1",
        page_number=1,
        element_type="image_resource",
        extraction_id="extraction-1",
    )
    resource = RawImageResource(
        image_sha256="0" * 64,
        image_bytes_base64=base64.b64encode(b"asset").decode("ascii"),
        metadata_json="{}",
        source_reference=reference,
    )
    evidence = DocumentExtraction(
        document_id="document-1",
        page_count=0,
        image_resources=(resource,),
    )

    import pytest

    with pytest.raises(ValueError, match="digest"):
        build_extraction_archive(evidence)

    destination = tmp_path / "archive"
    destination.mkdir()
    with pytest.raises(FileExistsError):
        build_extraction_archive(DocumentExtraction(document_id="document-1", page_count=0)).write(
            destination,
        )
