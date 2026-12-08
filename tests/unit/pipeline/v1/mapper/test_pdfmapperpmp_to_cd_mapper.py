"""Certification tests for the V1 PyMuPDF-to-CanonicalDocument adapter."""
from __future__ import annotations

import json
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pymupdf
import pytest

from learning_platform.models.v1.document import (
    CanonicalDocument,
    DocumentElement,
    ElementType,
    ImagePayload,
    NativeObjectRecord,
    SourceAddress,
    TableOfContentsPayload,
    TextSegmentPayload,
)
from learning_platform.pipeline.v1.mapper import (
    PdfMapperPmpToCdMapper,
    map_pymupdf_document,
)


def _new_document(*, pages: int = 1) -> pymupdf.Document:
    document = pymupdf.open()
    for _ in range(pages):
        document.new_page(width=420, height=595)
    return document


def _native(document: CanonicalDocument, kind: str) -> list[NativeObjectRecord]:
    return [record for record in document.native_objects if record.kind == kind]


def _elements(document: CanonicalDocument) -> dict[UUID, DocumentElement]:
    return {element.id: element for element in document.nodes}


def _paragraph_texts(document: CanonicalDocument) -> list[str]:
    by_id = _elements(document)
    result: list[str] = []
    for element in document.nodes:
        if element.type is ElementType.PARAGRAPH:
            result.append("".join(
                by_id[child_id].payload.text
                for child_id in element.child_ids
                if isinstance(by_id[child_id].payload, TextSegmentPayload)
            ))
    return result


class PageProxy:
    def __init__(
        self, page: object, *, tables: list[object] | Exception | None = None,
        rawdict_transform: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    ) -> None:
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

    def get_toc(self, *args: Any, **kwargs: Any) -> list[list[Any]]:
        return self._document.get_toc(*args, **kwargs)


def _table_for_text_blocks(blocks: list[dict[str, Any]]) -> SimpleNamespace:
    text_blocks = [block for block in blocks if block.get("type") == 0]
    assert len(text_blocks) >= 2
    first, second = text_blocks[0]["bbox"], text_blocks[1]["bbox"]

    def expanded(box: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
        return (box[0] - 2, box[1] - 2, box[2] + 2, box[3] + 2)

    cell_a, cell_b = expanded(first), expanded(second)
    table_box = (
        min(cell_a[0], cell_b[0]) - 2, min(cell_a[1], cell_b[1]) - 2,
        max(cell_a[2], cell_b[2]) + 2, max(cell_a[3], cell_b[3]) + 2,
    )
    return SimpleNamespace(
        bbox=table_box,
        rows=[SimpleNamespace(cells=[cell_a, cell_b])],
        extract=lambda: [["provider-alpha", "provider-beta"]],
    )


def test_mapper_requires_stable_document_identity() -> None:
    with pytest.raises(ValueError, match="document_id or a stable source"):
        PdfMapperPmpToCdMapper()


def test_empty_pdf_maps_to_valid_canonical_document() -> None:
    document = pymupdf.open()
    try:
        mapped = map_pymupdf_document(document, document_id="empty-pdf")
    finally:
        document.close()
    assert isinstance(mapped, CanonicalDocument)
    assert mapped.document_id == "empty-pdf"
    assert mapped.pages == mapped.nodes == mapped.roots == []
    assert mapped.reading_order.status == "not_established"


def test_metadata_geometry_and_v1_text_graph_are_preserved() -> None:
    document = _new_document()
    page = document[0]
    page.insert_text((40, 60), "Regular source text", fontsize=12, fontname="helv")
    page.insert_text((40, 90), "Bold source text", fontsize=14, fontname="hebo")
    document.set_metadata({
        "title": "Mapper certification", "author": "Learning Platform",
        "subject": "Canonical mapping", "keywords": "physics, mechanics",
    })
    try:
        mapped = map_pymupdf_document(
            document, document_id="metadata-fixture", source="fixtures/metadata.pdf"
        )
    finally:
        document.close()

    assert mapped.source == "fixtures/metadata.pdf"
    assert mapped.metadata.title == "Mapper certification"
    assert mapped.metadata.keywords == ["physics", "mechanics"]
    assert mapped.metadata.page_count == 1
    assert mapped.pages[0].geometry.width == pytest.approx(420)
    assert mapped.pages[0].geometry.height == pytest.approx(595)
    paragraphs = [e for e in mapped.nodes if e.type is ElementType.PARAGRAPH]
    assert _paragraph_texts(mapped) == ["Regular source text", "Bold source text"]
    assert paragraphs[0].bounds is not None
    by_id = _elements(mapped)
    regular = by_id[paragraphs[0].child_ids[0]].payload
    bold = by_id[paragraphs[1].child_ids[0]].payload
    assert isinstance(regular, TextSegmentPayload)
    assert isinstance(bold, TextSegmentPayload)
    assert regular.style["font"]
    assert bold.style["bold"] is True
    assert paragraphs[0].metadata["line_geometry"]
    assert paragraphs[0].metadata["projection_status"] == "provisional_source_text_block"
    assert paragraphs[0].metadata["semantic_classification"] == "not_established"


def test_page_source_order_references_roots_not_claimed_reading_order() -> None:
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
    assert [s.page_number for s in mapped.reading_order.sequences] == [1, 2]
    for sequence in mapped.reading_order.sequences:
        assert sequence.scope == "page"
        assert sequence.status == "source_order"
        assert sequence.node_ids
        assert all(node_id in mapped.roots for node_id in sequence.node_ids)


def test_rawdict_misalignment_is_explicit() -> None:
    document = _new_document()
    page = document[0]
    page.insert_text((40, 60), "First block", fontsize=12)
    page.insert_text((40, 100), "Second block", fontsize=12)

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
    assert mapped.reading_order.node_ids == []


def test_native_text_and_paint_observations_are_retained() -> None:
    document = _new_document()
    page = document[0]
    page.insert_text((40, 60), "Character evidence", fontsize=12)
    page.draw_rect(pymupdf.Rect(35, 40, 220, 75), color=(0, 0, 0))
    try:
        mapped = map_pymupdf_document(document, document_id="native-text")
    finally:
        document.close()
    assert _native(mapped, "character")
    assert any(x.payload["text"] == "Character" for x in _native(mapped, "word"))
    assert _native(mapped, "text_trace_paint_order")
    paint = _native(mapped, "paint_operation_order")
    assert paint
    assert [x.payload["paint_index"] for x in paint] == list(range(len(paint)))


def test_image_block_becomes_figure_container_with_typed_image_child() -> None:
    document = _new_document()
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 8, 8), False)
    pixmap.clear_with(255)
    document[0].insert_image(pymupdf.Rect(50, 80, 130, 140), pixmap=pixmap)
    try:
        mapped = map_pymupdf_document(document, document_id="image-fixture")
    finally:
        document.close()
    by_id = _elements(mapped)
    figures = [e for e in mapped.nodes if e.type is ElementType.FIGURE]
    assert len(figures) == 1
    image = by_id[figures[0].child_ids[0]]
    assert image.type is ElementType.IMAGE
    assert isinstance(image.payload, ImagePayload)
    assert figures[0].metadata["source_image"]["sha256"]
    assert _native(mapped, "image_resource")
    assert _native(mapped, "image_occurrence")


def test_toc_is_a_typed_container_with_typed_entries() -> None:
    document = _new_document(pages=2)
    document.set_toc([[1, "Chapter One", 1], [2, "Section 1.1", 2]])
    try:
        mapped = map_pymupdf_document(document, document_id="toc-fixture")
    finally:
        document.close()
    toc = [e for e in mapped.nodes if e.type is ElementType.TABLE_OF_CONTENTS]
    assert len(toc) == 1
    assert isinstance(toc[0].payload, TableOfContentsPayload)
    entries = [_elements(mapped)[i] for i in toc[0].child_ids]
    assert [e.payload.label for e in entries] == ["Chapter One", "Section 1.1"]
    assert [e.metadata["indent_level"] for e in entries] == [0, 1]


def test_table_candidates_remain_unresolved_and_do_not_duplicate_text() -> None:
    document = _new_document()
    page = document[0]
    page.insert_text((40, 60), "alpha cell text", fontsize=12)
    page.insert_text((40, 100), "beta cell text", fontsize=12)
    table = _table_for_text_blocks(page.get_text("dict")["blocks"])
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
    assert len(candidate.payload["text_ownership_candidates"]) >= 2
    assert _paragraph_texts(mapped) == ["alpha cell text", "beta cell text"]
    assert not any(e.type is ElementType.TABLE for e in mapped.nodes)


def test_source_addresses_are_unique_and_document_round_trips() -> None:
    document = _new_document()
    document[0].insert_text((40, 60), "Round trip content", fontsize=12)
    document[0].draw_rect(pymupdf.Rect(30, 40, 200, 80), color=(0, 0, 0))
    try:
        mapped = map_pymupdf_document(document, document_id="round-trip")
    finally:
        document.close()
    addresses = [x.source_address.stable_id for x in mapped.native_objects]
    addresses.extend(a.stable_id for e in mapped.nodes for a in e.source_addresses)
    assert len(addresses) == len(set(addresses))
    for item in mapped.native_objects:
        json.dumps(item.model_dump(mode="json"))
        assert isinstance(item.source_address, SourceAddress)
    restored = CanonicalDocument.model_validate_json(mapped.model_dump_json())
    assert restored.model_dump(mode="json") == mapped.model_dump(mode="json")
    assert restored.reading_order.status == "not_established"


def test_provider_failures_are_diagnostic_without_losing_text() -> None:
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
    assert _paragraph_texts(mapped) == ["Optional APIs may fail"]
    assert any("text-trace capture failed" in x for x in mapped.diagnostics)
    assert any("paint-order capture failed" in x for x in mapped.diagnostics)
    assert any("link inventory failed" in x for x in mapped.diagnostics)
    assert any("drawing inventory failed" in x for x in mapped.diagnostics)


def test_mapper_records_page_load_failure_and_continues() -> None:
    document = _new_document()
    page = document[0]
    page.insert_text((40, 60), "Second page loaded", fontsize=12)

    class PartialDocument:
        metadata = {"title": "Partial load"}
        page_count = 2

        def load_page(self, index: int) -> object:
            if index == 0:
                raise RuntimeError("page unavailable")
            return page

        def get_toc(self) -> list[list[Any]]:
            return []

    try:
        mapped = map_pymupdf_document(PartialDocument(), document_id="partial-page-load")
    finally:
        document.close()
    assert [p.page_number for p in mapped.pages] == [2]
    assert _paragraph_texts(mapped) == ["Second page loaded"]
    assert any("page 1 could not be loaded" in x for x in mapped.diagnostics)
