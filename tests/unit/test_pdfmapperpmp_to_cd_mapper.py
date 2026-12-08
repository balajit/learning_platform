"""Full-behavior certification tests for the PyMuPDF -> CanonicalDocument v1 mapper.

These tests intentionally combine real PyMuPDF-generated PDFs with narrow
provider doubles for behaviors that are difficult to make deterministic with
PDF geometry alone (table candidate topology and provider failures).
"""
from __future__ import annotations

import json
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pymupdf
import pytest

from learning_platform.models.document import Figure, Paragraph, TableOfContents
from learning_platform.models.v1.document import (
    CanonicalDocumentV1,
    NativeObjectRecord,
    SourceAddress,
)
from learning_platform.pipeline.document.mapper import (
    PdfMapperPmpToCdMapper,
    map_pymupdf_document,
)


def _new_document(*, pages: int = 1) -> pymupdf.Document:
    document = pymupdf.open()
    for _ in range(pages):
        document.new_page(width=420, height=595)
    return document


def _native(document: CanonicalDocumentV1, kind: str) -> list[NativeObjectRecord]:
    return [record for record in document.native_objects if record.kind == kind]


def _plain_text(document: CanonicalDocumentV1) -> list[str]:
    result: list[str] = []
    for node in document.nodes:
        content = node.content
        if isinstance(content, Paragraph):
            result.append(content.text.plain_text)
    return result


class PageProxy:
    """Delegate to a real PyMuPDF page while overriding selected provider APIs."""

    def __init__(self, page: object, *, tables: list[object] | Exception | None = None, rawdict_transform: Callable[[dict[str, Any]], dict[str, Any]] | None = None) -> None:
        self._page = page
        self._tables = tables
        self._rawdict_transform = rawdict_transform

    def __getattr__(self, name: str) -> Any:
        return getattr(self._page, name)

    def find_tables(self) -> Any:
        if isinstance(self._tables, Exception):
            raise self._tables
        return SimpleNamespace(tables=self._tables or [])

    def get_text(self, option: str = "text", *args: Any, **kwargs: Any) -> Any:
        result = self._page.get_text(option, *args, **kwargs)
        if option == "rawdict" and self._rawdict_transform is not None:
            return self._rawdict_transform(result)
        return result


class DocumentProxy:
    def __init__(self, document: object, page_proxies: list[PageProxy]) -> None:
        self._document = document
        self._page_proxies = page_proxies
        self.metadata = document.metadata
        self.page_count = len(page_proxies)

    def load_page(self, index: int) -> PageProxy:
        return self._page_proxies[index]

    def get_toc(self) -> list[list[Any]]:
        return self._document.get_toc()


def _table_for_text_blocks(blocks: list[dict[str, Any]]) -> SimpleNamespace:
    text_blocks = [block for block in blocks if block.get("type") == 0]
    assert len(text_blocks) >= 2
    first = text_blocks[0]["bbox"]
    second = text_blocks[1]["bbox"]

    def expanded(
        box: tuple[float, float, float, float], pad: float = 2.0
    ) -> tuple[float, float, float, float]:
        return (box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad)

    cell_a = expanded(first)
    cell_b = expanded(second)
    table_box = (
        min(cell_a[0], cell_b[0]) - 2,
        min(cell_a[1], cell_b[1]) - 2,
        max(cell_a[2], cell_b[2]) + 2,
        max(cell_a[3], cell_b[3]) + 2,
    )
    row = SimpleNamespace(cells=[cell_a, cell_b])
    table = SimpleNamespace(
        bbox=table_box,
        rows=[row],
        extract=lambda: [["provider-alpha", "provider-beta"]],
    )
    return table


def test_mapper_requires_stable_document_identity() -> None:
    with pytest.raises(ValueError, match="document_id or a stable source"):
        PdfMapperPmpToCdMapper()


def test_mapper_accepts_document_id_or_derives_repeatable_source_identity() -> None:
    mapper = PdfMapperPmpToCdMapper(source="course/unit-1.pdf")
    same = PdfMapperPmpToCdMapper(source="course/unit-1.pdf")
    different = PdfMapperPmpToCdMapper(source="course/unit-2.pdf")

    assert mapper.document_id == same.document_id
    assert mapper.document_id != different.document_id
    assert len(mapper.document_id) == 32


def test_empty_pdf_maps_to_valid_empty_canonical_document() -> None:
    document = pymupdf.open()
    try:
        mapped = map_pymupdf_document(document, document_id="empty-pdf")
    finally:
        document.close()

    assert isinstance(mapped, CanonicalDocumentV1)
    assert mapped.document_id == "empty-pdf"
    assert mapped.pages == []
    assert mapped.nodes == []
    assert mapped.roots == []
    assert mapped.reading_order.status == "not_established"


def test_maps_metadata_page_geometry_and_source_addresses() -> None:
    document = _new_document()
    page = document[0]
    page.insert_text((40, 60), "Metadata and geometry", fontsize=13)
    document.set_metadata({
        "title": "Mapper certification",
        "author": "Learning Platform",
        "subject": "Canonical mapping",
        "keywords": "physics, mechanics, revision",
        "creationDate": "D:20261207000000",
    })
    try:
        mapped = map_pymupdf_document(
            document, document_id="metadata-fixture", source="fixtures/metadata.pdf"
        )
    finally:
        document.close()

    assert mapped.source == "fixtures/metadata.pdf"
    assert mapped.metadata.title == "Mapper certification"
    assert mapped.metadata.author == "Learning Platform"
    assert mapped.metadata.subject == "Canonical mapping"
    assert mapped.metadata.keywords == ["physics", "mechanics", "revision"]
    assert mapped.metadata.page_count == 1
    assert mapped.metadata.file_type == "pdf"
    assert mapped.pages[0].page_number == 1
    assert mapped.pages[0].geometry.width == pytest.approx(420)
    assert mapped.pages[0].geometry.height == pytest.approx(595)
    assert mapped.pages[0].geometry.rotation == 0
    assert mapped.pages[0].source_address.element_type == "page"
    assert mapped.pages[0].source_address.document_id == "metadata-fixture"
    assert mapped.nodes[0].source_addresses[0].provider == "pymupdf"


def test_maps_text_runs_lines_styles_and_geometry_without_rewriting_text() -> None:
    document = _new_document()
    page = document[0]
    page.insert_text((40, 60), "Regular source text", fontsize=12, fontname="helv")
    page.insert_text((40, 90), "Bold source text", fontsize=14, fontname="hebo")
    page.insert_text((40, 120), "Italic source text", fontsize=11, fontname="heit")
    try:
        mapped = map_pymupdf_document(document, document_id="text-fixture")
    finally:
        document.close()

    paragraphs = [node.content for node in mapped.nodes if isinstance(node.content, Paragraph)]
    assert len(paragraphs) == 3
    assert [item.text.plain_text for item in paragraphs] == [
        "Regular source text", "Bold source text", "Italic source text"
    ]
    assert all(item.lines for item in paragraphs)
    assert all(node.bounds is not None for node in mapped.nodes)
    assert paragraphs[0].text.runs[0].style.font.name
    assert paragraphs[1].text.runs[0].style.font.is_bold is True
    assert paragraphs[2].text.runs[0].style.font.is_italic is True
    assert paragraphs[0].lines[0].bbox.width > 0
    assert paragraphs[0].lines[0].bbox.height > 0


def test_text_block_nodes_have_deterministic_ids_and_native_source_positions() -> None:
    def map_once() -> CanonicalDocumentV1:
        doc = _new_document()
        doc[0].insert_text((40, 60), "Stable identity", fontsize=12)
        try:
            return map_pymupdf_document(doc, document_id="stable-fixture")
        finally:
            doc.close()

    first = map_once()
    second = map_once()

    assert [node.id for node in first.nodes] == [node.id for node in second.nodes]
    assert first.nodes[0].id == second.nodes[0].id
    assert first.nodes[0].source_addresses[0].stable_id == (
        second.nodes[0].source_addresses[0].stable_id
    )
    assert first.nodes[0].source_addresses[0].native_position == (0,)


def test_page_source_order_is_scoped_and_not_claimed_as_reading_order() -> None:
    document = _new_document(pages=2)
    document[0].insert_text((40, 60), "Page one first", fontsize=12)
    document[0].insert_text((40, 100), "Page one second", fontsize=12)
    document[1].insert_text((40, 60), "Page two first", fontsize=12)
    try:
        mapped = map_pymupdf_document(document, document_id="order-fixture")
    finally:
        document.close()

    assert mapped.reading_order.status == "not_established"
    assert mapped.reading_order.node_ids == []
    assert mapped.reading_order.root_ids == mapped.roots
    assert len(mapped.reading_order.sequences) == 2
    assert [sequence.page_number for sequence in mapped.reading_order.sequences] == [1, 2]
    for sequence in mapped.reading_order.sequences:
        assert sequence.scope == "page"
        assert sequence.status == "source_order"
        assert sequence.node_ids
        assert sequence.evidence["meaning"] == (
            "provider extraction sequence; not verified visual reading order"
        )
        assert all(node_id in mapped.roots for node_id in sequence.node_ids)


def test_rawdict_alignment_is_verified_only_when_count_type_and_geometry_match() -> None:
    document = _new_document()
    document[0].insert_text((40, 60), "Aligned one", fontsize=12)
    document[0].insert_text((40, 100), "Aligned two", fontsize=12)
    try:
        mapped = map_pymupdf_document(document, document_id="aligned-order")
    finally:
        document.close()

    sequence = mapped.reading_order.sequences[0]
    assert sequence.evidence["block_index_alignment"] is True
    assert sequence.origin == "pymupdf_rawdict_block_order"
    assert sequence.evidence["authoritative_api"] == "Page.get_text('rawdict')"


def test_rawdict_misalignment_is_explicit_and_does_not_become_reading_order() -> None:
    document = _new_document()
    page = document[0]
    page.insert_text((40, 60), "First block", fontsize=12)
    page.insert_text((40, 100), "Second block", fontsize=12)
    original = page.get_text("rawdict")

    def reverse_blocks(result: dict[str, Any]) -> dict[str, Any]:
        return {**result, "blocks": list(reversed(result["blocks"]))}

    proxy = DocumentProxy(document, [PageProxy(page, rawdict_transform=reverse_blocks)])
    try:
        mapped = map_pymupdf_document(proxy, document_id="misaligned-order")
    finally:
        document.close()

    sequence = mapped.reading_order.sequences[0]
    assert sequence.evidence["block_index_alignment"] is False
    assert sequence.origin == "pymupdf_dict_block_order_alignment_unverified"
    assert sequence.evidence["authoritative_api"] == "Page.get_text('dict')"
    assert mapped.reading_order.node_ids == []
    assert len(original["blocks"]) == len(sequence.node_ids)


def test_raw_character_word_text_trace_and_paint_observations_are_preserved() -> None:
    document = _new_document()
    page = document[0]
    page.insert_text((40, 60), "Character evidence", fontsize=12)
    page.draw_rect(pymupdf.Rect(35, 40, 220, 75), color=(0, 0, 0))
    try:
        mapped = map_pymupdf_document(document, document_id="native-text")
    finally:
        document.close()

    characters = _native(mapped, "character")
    words = _native(mapped, "word")
    text_traces = _native(mapped, "text_trace_paint_order")
    paint_ops = _native(mapped, "paint_operation_order")
    raw_blocks = _native(mapped, "rawdict_block_order")

    assert "".join(item.payload["character"] for item in characters).startswith("Character")
    assert any(item.payload["text"] == "Character" for item in words)
    assert text_traces
    assert all("paint_sequence_number" in item.payload for item in text_traces)
    assert paint_ops
    assert [item.payload["paint_index"] for item in paint_ops] == list(range(len(paint_ops)))
    assert raw_blocks
    assert all(item.disposition == "retained_as_source_observation" for item in text_traces)


def test_maps_embedded_image_content_and_resource_occurrence_provenance() -> None:
    document = _new_document()
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 8, 8), False)
    pixmap.clear_with(255)
    page = document[0]
    page.insert_image(pymupdf.Rect(50, 80, 130, 140), pixmap=pixmap)
    try:
        mapped = map_pymupdf_document(document, document_id="image-fixture")
    finally:
        document.close()

    figures = [node.content for node in mapped.nodes if isinstance(node.content, Figure)]
    assert len(figures) == 1
    assert figures[0].width == 8
    assert figures[0].height == 8
    assert figures[0].format
    assert figures[0].metadata["source_image"]["sha256"]
    assert figures[0].metadata["source_image"]["byte_length"] > 0
    resources = _native(mapped, "image_resource")
    assert len(resources) == 1
    occurrences = _native(mapped, "image_occurrence")
    assert len(occurrences) == 1
    assert occurrences[0].bounds is not None
    assert occurrences[0].payload["xref"] > 0
    assert resources[0].payload["xref"] == occurrences[0].payload["xref"]
    assert resources[0].disposition == "retained_as_source_observation"


def test_image_resource_without_confirmed_placement_is_not_fabricated_as_figure() -> None:
    class ImageOnlyPage(PageProxy):
        def get_images(self, full: bool = True) -> list[tuple[Any, ...]]:
            return [(42, 0, 8, 8, 8, "DeviceRGB", "", "Im1", "FlateDecode", 0)]

        def get_image_rects(self, xref: int) -> list[object]:
            return []

    document = _new_document()
    document[0].insert_text((40, 60), "Image resource test", fontsize=12)
    proxy = DocumentProxy(document, [ImageOnlyPage(document[0])])
    try:
        mapped = map_pymupdf_document(proxy, document_id="unplaced-image")
    finally:
        document.close()

    assert _native(mapped, "image_resource")
    assert not _native(mapped, "image_occurrence")
    assert not any(isinstance(node.content, Figure) for node in mapped.nodes)


def test_maps_links_as_native_observations_not_duplicate_content_nodes() -> None:
    document = _new_document()
    page = document[0]
    page.insert_text((40, 60), "Read the linked reference", fontsize=12)
    page.insert_link({
        "kind": pymupdf.LINK_URI,
        "from": pymupdf.Rect(40, 42, 190, 65),
        "uri": "https://example.org/reference",
    })
    pdf_bytes = document.tobytes()
    document.close()
    document = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    try:
        provider_links = document[0].get_links()
        assert len(provider_links) == 1
        assert provider_links[0]["uri"] == "https://example.org/reference"
        mapped = map_pymupdf_document(document, document_id="link-fixture")
    finally:
        document.close()

    links = _native(mapped, "link")
    assert len(links) == 1
    assert links[0].payload["uri"] == "https://example.org/reference"
    assert links[0].bounds is not None
    assert len(_plain_text(mapped)) == 1
    assert "Read the linked reference" in _plain_text(mapped)[0]


def test_maps_document_outline_as_a_toc_content_node() -> None:
    document = _new_document(pages=2)
    document.set_toc([[1, "Chapter One", 1], [2, "Section 1.1", 2]])
    try:
        mapped = map_pymupdf_document(document, document_id="toc-fixture")
    finally:
        document.close()

    toc_nodes = [node.content for node in mapped.nodes if isinstance(node.content, TableOfContents)]
    assert len(toc_nodes) == 1
    assert [(entry.label, entry.page_number, entry.indent_level) for entry in toc_nodes[0].entries] == [
        ("Chapter One", 1, 0),
        ("Section 1.1", 2, 1),
    ]
    assert toc_nodes[0].metadata["provider"] == "pymupdf"


def test_table_candidate_keeps_topology_and_text_ownership_unresolved_without_duplication() -> None:
    document = _new_document()
    page = document[0]
    page.insert_text((40, 60), "alpha cell text", fontsize=12)
    page.insert_text((40, 100), "beta cell text", fontsize=12)
    blocks = page.get_text("dict")["blocks"]
    table = _table_for_text_blocks(blocks)
    proxy = DocumentProxy(document, [PageProxy(page, tables=[table])])
    try:
        mapped = map_pymupdf_document(proxy, document_id="table-ownership")
    finally:
        document.close()

    candidates = _native(mapped, "table_candidate")
    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate.disposition == "unresolved_candidate"
    assert candidate.payload["topology_status"] == "native_candidate_not_adjudicated"
    assert candidate.payload["content_ownership_status"] == "unresolved"
    assert candidate.payload["candidate_row_count"] == 1
    assert candidate.payload["candidate_column_counts"] == [2]
    assert candidate.payload["candidate_cell_order_origin"] == (
        "pymupdf_table_rows_then_row_cells"
    )
    assert candidate.payload["native_text_projection"] == [
        ["provider-alpha", "provider-beta"]
    ]
    ownership = candidate.payload["text_ownership_candidates"]
    assert len(ownership) >= 2
    assert all(item["ownership_status"] == "unresolved_candidate_only" for item in ownership)
    assert all(item["candidate_cell_relations"] for item in ownership)

    # Canonical text remains represented once, from the original text blocks.
    canonical_text = "\n".join(_plain_text(mapped))
    assert canonical_text.count("alpha cell text") == 1
    assert canonical_text.count("beta cell text") == 1
    assert not any(content.type == "table" for content in (node.content for node in mapped.nodes))


def test_table_candidate_retains_blocks_that_intersect_table_but_not_a_cell() -> None:
    document = _new_document()
    page = document[0]
    page.insert_text((40, 60), "inside one", fontsize=12)
    page.insert_text((40, 100), "inside two", fontsize=12)
    page.insert_text((40, 160), "table region only", fontsize=12)
    blocks = page.get_text("dict")["blocks"]
    table = _table_for_text_blocks(blocks[:2])
    # Expand table region to include the third block but leave the cells unchanged.
    third = next(block["bbox"] for block in blocks if "table region only" in
                 "".join(span["text"] for line in block.get("lines", [])
                         for span in line.get("spans", [])))
    table.bbox = (
        table.bbox[0], table.bbox[1], max(table.bbox[2], third[2] + 2),
        max(table.bbox[3], third[3] + 2),
    )
    proxy = DocumentProxy(document, [PageProxy(page, tables=[table])])
    try:
        mapped = map_pymupdf_document(proxy, document_id="table-intersection")
    finally:
        document.close()

    candidate = _native(mapped, "table_candidate")[0]
    relation_records = candidate.payload["text_ownership_candidates"]
    unresolved_region_block = [
        item for item in relation_records
        if any("table region only" in text for text in _plain_text(mapped))
        and item["candidate_cell_relations"] == []
    ]
    assert unresolved_region_block
    assert all(item["ownership_status"] == "unresolved_candidate_only"
               for item in unresolved_region_block)


def test_table_candidate_extraction_failure_is_diagnostic_and_non_destructive() -> None:
    class BrokenTable:
        bbox = (10, 10, 300, 200)
        rows = []

        def extract(self) -> list[list[str]]:
            raise RuntimeError("provider table extraction failed")

    document = _new_document()
    page = document[0]
    page.insert_text((40, 60), "Keep original source text", fontsize=12)
    proxy = DocumentProxy(document, [PageProxy(page, tables=[BrokenTable()])])
    try:
        mapped = map_pymupdf_document(proxy, document_id="table-extract-failure")
    finally:
        document.close()

    assert len(_native(mapped, "table_candidate")) == 1
    assert _native(mapped, "table_candidate")[0].payload["native_text_projection"] == []
    assert any("table candidate 0 text projection failed" in item for item in mapped.diagnostics)
    assert _plain_text(mapped) == ["Keep original source text"]


def test_table_detection_failure_is_diagnostic_and_text_survives() -> None:
    document = _new_document()
    page = document[0]
    page.insert_text((40, 60), "Source text survives table detector failure", fontsize=12)
    proxy = DocumentProxy(document, [PageProxy(page, tables=RuntimeError("detector failed"))])
    try:
        mapped = map_pymupdf_document(proxy, document_id="table-detection-failure")
    finally:
        document.close()

    assert not _native(mapped, "table_candidate")
    assert _plain_text(mapped) == ["Source text survives table detector failure"]
    assert any("table detection failed" in item for item in mapped.diagnostics)


def test_maps_drawings_and_annotations_as_source_observations() -> None:
    document = _new_document()
    page = document[0]
    page.draw_rect(pymupdf.Rect(40, 80, 180, 150), color=(0, 0, 0), width=1)
    page.add_text_annot((60, 100), "Teacher annotation")
    try:
        mapped = map_pymupdf_document(document, document_id="drawing-annotation")
    finally:
        document.close()

    drawings = _native(mapped, "drawing")
    annotations = _native(mapped, "annotation")
    assert drawings
    assert drawings[0].bounds is not None
    assert annotations
    assert annotations[0].bounds is not None
    assert annotations[0].payload["info"]["content"] == "Teacher annotation"


def test_maps_form_widgets_with_field_identity_and_value() -> None:
    document = _new_document()
    page = document[0]
    widget = pymupdf.Widget()
    widget.field_name = "student_answer"
    widget.field_label = "Student answer"
    widget.field_type = pymupdf.PDF_WIDGET_TYPE_TEXT
    widget.field_value = "42"
    widget.rect = pymupdf.Rect(40, 80, 220, 110)
    page.add_widget(widget)
    try:
        mapped = map_pymupdf_document(document, document_id="widget-fixture")
    finally:
        document.close()

    widgets = _native(mapped, "widget")
    assert len(widgets) == 1
    assert widgets[0].payload["field_name"] == "student_answer"
    assert widgets[0].payload["field_value"] == "42"
    assert widgets[0].bounds is not None


def test_native_source_addresses_are_unique_and_json_serializable() -> None:
    document = _new_document()
    page = document[0]
    page.insert_text((40, 60), "Source address uniqueness", fontsize=12)
    page.draw_line((30, 90), (200, 90), color=(0, 0, 0))
    try:
        mapped = map_pymupdf_document(document, document_id="unique-addresses")
    finally:
        document.close()

    addresses = [item.source_address.stable_id for item in mapped.native_objects]
    addresses.extend(
        address.stable_id for node in mapped.nodes for address in node.source_addresses
    )
    assert len(addresses) == len(set(addresses))
    for item in mapped.native_objects:
        payload = item.model_dump(mode="json")
        json.dumps(payload)
        assert isinstance(item.source_address, SourceAddress)


def test_document_json_round_trip_preserves_all_mapped_evidence() -> None:
    document = _new_document()
    page = document[0]
    page.insert_text((40, 60), "Round trip content", fontsize=12)
    page.draw_rect(pymupdf.Rect(30, 40, 200, 80), color=(0, 0, 0))
    try:
        mapped = map_pymupdf_document(document, document_id="round-trip")
    finally:
        document.close()

    serialized = mapped.model_dump_json()
    restored = CanonicalDocumentV1.model_validate_json(serialized)

    assert mapped.model_dump(mode="json") == restored.model_dump(mode="json")
    assert mapped.nodes[0].content.text.runs[0].metadata["origin"] == [40.0, 60.0]
    assert restored == mapped
    assert restored.reading_order.status == "not_established"
    assert restored.native_objects
    assert restored.nodes[0].source_addresses[0].stable_id == (
        mapped.nodes[0].source_addresses[0].stable_id
    )


def test_model_rejects_duplicate_node_ids_and_inconsistent_roots() -> None:
    document = _new_document()
    document[0].insert_text((40, 60), "Graph invariant", fontsize=12)
    try:
        mapped = map_pymupdf_document(document, document_id="graph-invariant")
    finally:
        document.close()

    payload = mapped.model_dump(mode="python")
    payload["nodes"].append(payload["nodes"][0])
    with pytest.raises(ValueError, match="Canonical node IDs must be unique"):
        CanonicalDocumentV1.model_validate(payload)

    payload = mapped.model_dump(mode="python")
    payload["roots"] = []
    with pytest.raises(ValueError, match="roots must contain"):
        CanonicalDocumentV1.model_validate(payload)


def test_model_rejects_order_sequence_references_to_missing_nodes() -> None:
    document = _new_document()
    document[0].insert_text((40, 60), "Order reference invariant", fontsize=12)
    try:
        mapped = map_pymupdf_document(document, document_id="order-invariant")
    finally:
        document.close()

    payload = mapped.model_dump(mode="python")
    payload["reading_order"]["sequences"][0]["node_ids"] = [UUID(int=999999)]
    with pytest.raises(ValueError, match="order sequence .* references missing node"):
        CanonicalDocumentV1.model_validate(payload)


def test_model_rejects_duplicate_order_sequence_ids() -> None:
    document = _new_document(pages=2)
    document[0].insert_text((40, 60), "First page", fontsize=12)
    document[1].insert_text((40, 60), "Second page", fontsize=12)
    try:
        mapped = map_pymupdf_document(document, document_id="duplicate-sequence-id")
    finally:
        document.close()

    payload = mapped.model_dump(mode="python")
    payload["reading_order"]["sequences"][1]["sequence_id"] = (
        payload["reading_order"]["sequences"][0]["sequence_id"]
    )
    with pytest.raises(ValueError, match="Order sequence IDs must be unique"):
        CanonicalDocumentV1.model_validate(payload)


def test_mapper_recovers_from_optional_provider_api_failures() -> None:
    class FaultyPage(PageProxy):
        def get_texttrace(self) -> Any:
            raise RuntimeError("trace unavailable")

        def get_bboxlog(self) -> Any:
            raise RuntimeError("bboxlog unavailable")

        def get_links(self) -> Any:
            raise RuntimeError("links unavailable")

        def get_drawings(self) -> Any:
            raise RuntimeError("drawings unavailable")

    document = _new_document()
    page = document[0]
    page.insert_text((40, 60), "Optional APIs may fail", fontsize=12)
    proxy = DocumentProxy(document, [FaultyPage(page)])
    try:
        mapped = map_pymupdf_document(proxy, document_id="optional-api-failure")
    finally:
        document.close()

    assert _plain_text(mapped) == ["Optional APIs may fail"]
    assert any("text-trace capture failed" in item for item in mapped.diagnostics)
    assert any("paint-order capture failed" in item for item in mapped.diagnostics)
    assert any("link inventory failed" in item for item in mapped.diagnostics)
    assert any("drawing inventory failed" in item for item in mapped.diagnostics)


def test_mapper_records_page_load_failures_without_failing_other_pages() -> None:
    class PartialDocument:
        metadata = {"title": "Partial load"}
        page_count = 2

        def load_page(self, index: int) -> object:
            if index == 0:
                raise RuntimeError("page is unavailable")
            return page

        def get_toc(self) -> list[list[Any]]:
            return []

    document = _new_document()
    page = document[0]
    page.insert_text((40, 60), "Second page loaded", fontsize=12)
    try:
        mapped = map_pymupdf_document(PartialDocument(), document_id="partial-page-load")
    finally:
        document.close()

    assert len(mapped.pages) == 1
    assert mapped.pages[0].page_number == 2
    assert _plain_text(mapped) == ["Second page loaded"]
    assert any("page 1 could not be loaded" in item for item in mapped.diagnostics)




def test_public_model_and_mapper_package_exports_are_available() -> None:
    from learning_platform.models.v1 import (
        CanonicalDocument,
        CanonicalDocumentV1,
        DocumentNode,
        DocumentNodeV1,
        OrderSequence,
        PageGeometry,
        PageRecord,
        ReadingOrder,
        SpatialBounds,
    )
    from learning_platform.models.v1 import (
        NativeObjectRecord as ExportedNativeObjectRecord,
    )
    from learning_platform.models.v1 import (
        SourceAddress as ExportedSourceAddress,
    )
    from learning_platform.pipeline.document.mapper import (
        PdfMapperPmpToCdMapper as ExportedMapper,
    )
    from learning_platform.pipeline.document.mapper import (
        map_pymupdf_document as exported_map_function,
    )

    assert CanonicalDocument is CanonicalDocumentV1
    assert DocumentNode is DocumentNodeV1
    assert ExportedNativeObjectRecord is NativeObjectRecord
    assert ExportedSourceAddress is SourceAddress
    assert all(
        value is not None
        for value in (
            OrderSequence,
            PageGeometry,
            PageRecord,
            ReadingOrder,
            SpatialBounds,
            ExportedMapper,
            exported_map_function,
        )
    )


def test_page_rotation_and_media_crop_geometry_are_preserved() -> None:
    document = _new_document()
    page = document[0]
    page.set_rotation(90)
    page.insert_text((40, 60), "Rotated page geometry", fontsize=12)
    try:
        mapped = map_pymupdf_document(document, document_id="rotated-page")
    finally:
        document.close()

    geometry = mapped.pages[0].geometry
    assert geometry.rotation == 90
    assert geometry.width == pytest.approx(595)
    assert geometry.height == pytest.approx(420)
    assert geometry.media_box is not None
    assert geometry.crop_box is not None


def test_unknown_text_dictionary_block_is_preserved_as_native_observation() -> None:
    class UnknownBlockPage(PageProxy):
        def get_text(self, option: str = "text", *args: Any, **kwargs: Any) -> Any:
            result = super().get_text(option, *args, **kwargs)
            if option == "dict":
                return {
                    **result,
                    "blocks": [
                        *result["blocks"],
                        {"type": 42, "bbox": (250, 250, 300, 280), "provider_marker": "opaque"},
                    ],
                }
            return result

    document = _new_document()
    page = document[0]
    page.insert_text((40, 60), "Known text remains", fontsize=12)
    proxy = DocumentProxy(document, [UnknownBlockPage(page)])
    try:
        mapped = map_pymupdf_document(proxy, document_id="unknown-block")
    finally:
        document.close()

    unknown = _native(mapped, "pymupdf_text_dict_block_42")
    assert len(unknown) == 1
    assert unknown[0].payload["provider_marker"] == "opaque"
    assert unknown[0].bounds is not None
    assert _plain_text(mapped) == ["Known text remains"]
    assert mapped.reading_order.sequences[0].evidence["block_index_alignment"] is False

@pytest.mark.parametrize(
    "fixture_name",
    [
        "source_table_01.pdf",
        "source_table_02.pdf",
        "source_table_03.pdf",
        "source_table_04.pdf",
        "source_table_05.pdf",
        "source_table_06.pdf",
        "synth_dense_cell.pdf",
        "synth_lattice_three_col.pdf",
        "synth_picture_cell.pdf",
        "synth_radical_cell.pdf",
        "synth_separator_column.pdf",
        "synth_shaded_banner_no_table.pdf",
        "synth_split_pair_columns.pdf",
        "synth_stacked_fraction_vinculum.pdf",
        "synth_two_lane_cell_order.pdf",
        "synth_wide_box_cell.pdf",
        "table_x_stacked_equations.pdf",
    ],
)
def test_real_table_and_layout_corpus_preserves_source_text_without_table_duplication(
    fixture_name: str,
) -> None:
    from pathlib import Path

    fixture = Path(__file__).parent / "fixtures" / "pdfs" / fixture_name
    assert fixture.is_file(), f"Missing committed source fixture: {fixture}"

    source = pymupdf.open(fixture)
    try:
        mapped = map_pymupdf_document(
            source, document_id=f"corpus:{fixture_name}", source=str(fixture)
        )
    finally:
        source.close()

    assert mapped.pages
    assert mapped.metadata.page_count == len(mapped.pages)
    assert mapped.reading_order.node_ids == []
    assert mapped.reading_order.status == "not_established"
    assert all(sequence.status == "source_order"
               for sequence in mapped.reading_order.sequences)
    # Until cell ownership is adjudicated, no table candidate is also emitted
    # as canonical cell text. This is the no-duplication invariant.
    assert not any(getattr(node.content, "type", None) == "table" for node in mapped.nodes)
    for candidate in _native(mapped, "table_candidate"):
        assert candidate.disposition == "unresolved_candidate"
        assert candidate.payload["content_ownership_status"] == "unresolved"
        assert candidate.payload["canonical_text_policy"].startswith("original_page_text_blocks")
    # All canonical nodes must have valid provenance and be included in roots.
    assert len({node.id for node in mapped.nodes}) == len(mapped.nodes)
    assert set(mapped.roots) == {node.id for node in mapped.nodes if node.parent_id is None}
    assert all(node.source_addresses for node in mapped.nodes)
