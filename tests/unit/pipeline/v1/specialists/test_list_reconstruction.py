"""P4 Stage 2 behavioral tests for archive-backed list reconstruction."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pymupdf

from learning_platform.models.v1.document import (
    CanonicalDocument,
    ElementType,
    SourceAddress,
)
from learning_platform.pipeline.v1.admission import ProcessingLimits, admit_source
from learning_platform.pipeline.v1.admission.source_admission import AdmittedSource
from learning_platform.pipeline.v1.capture.archive import load_capture_archive
from learning_platform.pipeline.v1.capture.contracts import CaptureProfile
from learning_platform.pipeline.v1.capture.coordinator import capture_pdf_to_archive
from learning_platform.pipeline.v1.capture.pymupdf.document_session import (
    IsolatedDocumentCapture,
    PyMuPDFDocumentSession,
)
from learning_platform.pipeline.v1.capture.pymupdf.profile import create_pymupdf_capture_profile
from learning_platform.pipeline.v1.integrity import build_claim_evidence_index
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    build_source_observation_index,
)
from learning_platform.pipeline.v1.mapper.archive_adapter import ArchiveToMapperAdapter
from learning_platform.pipeline.v1.mapper.canonical_document_mould import CanonicalDocumentMould
from learning_platform.pipeline.v1.mapper.pdfmapperpmp_to_cd_mapper import CapturedTextSpan
from learning_platform.pipeline.v1.specialists.list_reconstruction import (
    ListReconstructionInput,
    ListReconstructionSpecialist,
    _captured_source_text,
    _classify_group,
    _groups_are_consecutive_numbered,
    _groups_follow_source_order,
    _has_nested_or_irregular_structure,
    _intervening_source_ids,
    _item_text_projections,
    _map_item,
    _MappedItem,
    _marker_info,
    _marker_info_for_spans,
    _spans_match_provider_text,
    _validate_group_source_order,
)
from learning_platform.pipeline.v1.specialists.text_flow import (
    TextFlowInput,
    TextFlowSpecialist,
    _layout_list_span_ids,
)
from learning_platform.pipeline.v1.specialists.text_flow import (
    _captured_source_text as _text_flow_captured_source_text,
)


def _limits() -> ProcessingLimits:
    return ProcessingLimits(
        max_source_bytes=1_000_000,
        max_pages=5,
        max_text_bytes=100_000,
        max_drawings_per_page=100,
        max_image_bytes=100_000,
        max_image_width=2_000,
        max_image_height=2_000,
        max_image_pixels=4_000_000,
        max_page_seconds=30.0,
        max_worker_rss_bytes=512_000_000,
        max_document_seconds=60.0,
        max_document_worker_rss_bytes=1_000_000_000,
        max_total_rss_bytes=4_000_000_000,
        max_workers=1,
        max_queue_depth=1,
        max_temp_storage_bytes=5_000_000,
        max_retries=0,
        page_chunk_size=1,
    )

class _FakeChunkedDocument:
    diagnostics = {"chunk_count": 1, "page_count": 1}

    def __init__(self, items: list[dict[str, Any]]) -> None:
        self._items = items

    def to_dicts(self, *, include_tagged: bool = True) -> list[dict[str, Any]]:
        assert include_tagged is False
        return [{
            "id": "provider-chunk-trace-only",
            "text": "provider chunk text is not archived",
            "metadata": {
                "page_start": 1,
                "page_end": 1,
                "bboxes": [],
                "types": ["list"],
                "element_ids": [],
                "lists": [{"items": self._items, "bboxes": []}],
            },
        }]

def _rawdict_list_items(document: pymupdf.Document) -> list[dict[str, Any]]:
    rawdict = document[0].get_text("rawdict")
    items: list[dict[str, Any]] = []
    for block in rawdict["blocks"]:
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            text = "".join(
                character["c"]
                for span in line.get("spans", [])
                for character in span.get("chars", [])
            )
            if text.strip():
                items.append({
                    "text": text,
                    "page": 1,
                    "bbox": list(line["bbox"]),
                })
    return items

def _capture_pipeline(
    source_path: Path,
    monkeypatch,
    tmp_path: Path,
    *,
    item_override: list[dict[str, Any]] | None = None,
):
    def fake_to_chunks(document: pymupdf.Document) -> _FakeChunkedDocument:
        return _FakeChunkedDocument(
            item_override if item_override is not None else _rawdict_list_items(document)
        )

    monkeypatch.setattr(
        pymupdf.Document,
        "to_chunks",
        fake_to_chunks,
        raising=False,
    )
    limits = _limits()
    admitted = admit_source(
        source_path,
        staging_directory=tmp_path / "staging",
        limits=limits,
    )

    def capture_document_in_process(
        source: AdmittedSource,
        profile: CaptureProfile,
        *,
        max_result_bytes: int | None = None,
    ) -> IsolatedDocumentCapture:
        with PyMuPDFDocumentSession(source, profile) as session:
            observations, native_objects, facets = session.capture_document_facts()
            return IsolatedDocumentCapture(
                page_count=session.page_count,
                document_id=session.document_id,
                source_name=session.source_name,
                observations=observations,
                native_objects=native_objects,
                facets=facets,
            )

    monkeypatch.setattr(
        "learning_platform.pipeline.v1.capture.coordinator.capture_document_isolated",
        capture_document_in_process,
    )
    archive_run = capture_pdf_to_archive(
        admitted,
        profile=create_pymupdf_capture_profile(limits),
        archive_directory=tmp_path / "archive",
    )
    archive = load_capture_archive(archive_run.archive_path)
    capture = ArchiveToMapperAdapter().to_mapper_input(archive)
    source_index = build_source_observation_index(archive)
    mould = CanonicalDocumentMould()
    baseline = mould.create_sealed_baseline(capture)
    mapping = mould.create_pipeline_document(capture)
    text_flow = TextFlowSpecialist().run(TextFlowInput(
        archive=archive,
        source_index=source_index,
        baseline=baseline,
        mapping_report=mapping.mapping_report,
        capture=capture,
        working_document=mapping.document,
        page_number=1,
    ))
    return archive, capture, source_index, baseline, mapping, text_flow

def _make_numbered_pdf(path: Path) -> None:
    document = pymupdf.open()
    page = document.new_page(width=300, height=400)
    page.insert_text((40, 60), "1. First item", fontsize=12)
    page.insert_text((40, 90), "2. Second item", fontsize=12)
    document.save(path)
    document.close()

def _span(
    block: int,
    line: int,
    span: int,
    text: str,
    bounds: tuple[float, float, float, float],
) -> CapturedTextSpan:
    return CapturedTextSpan(
        source_address=SourceAddress(
            provider="pymupdf",
            document_id="doc",
            page_number=1,
            element_type="text_span",
            native_position=(block, line, span),
            stable_id=f"span-{block}-{line}-{span}",
        ),
        text=text,
        bounds=bounds,
    )

def test_separate_marker_span_is_reconciled_without_splitting_source_identity() -> None:
    marker = _span(0, 0, 0, "1.", (20.0, 20.0, 31.0, 30.0))
    content = _span(1, 0, 0, "First item", (35.0, 20.0, 90.0, 30.0))
    mapped = _map_item(
        {"text": "1. First item", "page": 1, "bbox": [35.0, 20.0, 95.0, 30.0]},
        {"page_start": 1, "page_end": 1},
        1,
        (marker, content),
        {marker.source_address.stable_id, content.source_address.stable_id},
    )
    assert mapped == (marker, content)
    assert mapped[0].source_address.stable_id == "span-0-0-0"
    assert mapped[1].source_address.stable_id == "span-1-0-0"


def test_stage2_rejects_bbox_only_mapping_without_provider_item_text() -> None:
    span = _span(0, 0, 0, "1. First item", (20.0, 20.0, 90.0, 30.0))
    assert _map_item(
        {"page": 1, "bbox": [20.0, 20.0, 95.0, 35.0]},
        {"page_start": 1, "page_end": 1},
        1,
        (span,),
        {span.source_address.stable_id},
    ) is None


def test_stage1_reserves_all_wrapped_spans_when_bbox_only_covers_first_line() -> None:
    first = _span(0, 0, 0, "1. First line", (20.0, 20.0, 100.0, 30.0))
    continuation = _span(0, 1, 0, "continued item", (35.0, 36.0, 110.0, 46.0))
    reserved = _layout_list_span_ids(
        [{
            "page_start": 1,
            "page_end": 1,
            "types": ["list"],
            "lists": [{
                "items": [{
                    "text": "1. First line continued item",
                    "page": 1,
                    "bbox": [20.0, 20.0, 105.0, 32.0],
                }],
            }],
        }],
        1,
        (first, continuation),
    )
    assert reserved == {
        first.source_address.stable_id,
        continuation.source_address.stable_id,
    }


def test_embedded_marker_and_decimal_sequence_rules_are_conservative() -> None:
    assert _marker_info("1. First item") == ("1.", "numbered", 1)
    assert _marker_info("• First item") == ("•", "bullet", None)
    assert _marker_info("A. A sentence") == ("", "unsupported", None)
    assert _marker_info("IV. Roman item") == ("", "unsupported", None)
    assert _marker_info("☐ Checkbox item") == ("", "unsupported", None)

    bullet = _MappedItem((), "•", "bullet", None)
    assert _classify_group((bullet,)) is not None

    first = _MappedItem((), "1.", "numbered", 1)
    second = _MappedItem((), "2.", "numbered", 2)
    gap = _MappedItem((), "4.", "numbered", 4)
    assert _classify_group((first, second)) is not None
    assert _classify_group((first, gap)) is None
    unmarked = _MappedItem((), None, None, None)
    assert _classify_group((unmarked, unmarked)) is None

def test_stage2_reconstructs_numbered_list_directly_and_preserves_archive_lineage(
    monkeypatch, tmp_path
) -> None:
    source_path = tmp_path / "numbered-list.pdf"
    _make_numbered_pdf(source_path)
    archive, capture, source_index, baseline, mapping, text_flow = _capture_pipeline(
        source_path, monkeypatch, tmp_path
    )
    baseline_json = baseline.canonical_json
    page_spans = [
        span for block in capture.pages[0].text_blocks for span in block.spans
    ]
    expected_source_ids = {span.source_address.stable_id for span in page_spans}
    assert set(text_flow.page_result.deferred_list_item_source_ids) == expected_source_ids
    assert not any(
        element.type in {ElementType.PARAGRAPH, ElementType.TEXT_SEGMENT}
        and any(address.stable_id in expected_source_ids for address in element.source_addresses)
        for element in text_flow.working_document.nodes
    )

    result = ListReconstructionSpecialist().run(ListReconstructionInput(
        archive=archive,
        source_index=source_index,
        baseline=baseline,
        mapping_report=mapping.mapping_report,
        capture=capture,
        text_flow_result=text_flow,
    ))

    assert result.page_result.status == "completed"
    assert result.page_result.unresolved_source_ids == ()

    # Rebuild B independently from the same sealed archive: source-derived IDs
    # must not depend on object identity, root index, or prior worker execution.
    repeat_mapping = CanonicalDocumentMould().create_pipeline_document(capture)
    repeat_text_flow = TextFlowSpecialist().run(TextFlowInput(
        archive=archive,
        source_index=source_index,
        baseline=baseline,
        mapping_report=repeat_mapping.mapping_report,
        capture=capture,
        working_document=repeat_mapping.document,
        page_number=1,
    ))
    repeat_result = ListReconstructionSpecialist().run(ListReconstructionInput(
        archive=archive,
        source_index=source_index,
        baseline=baseline,
        mapping_report=repeat_mapping.mapping_report,
        capture=capture,
        text_flow_result=repeat_text_flow,
    ))
    assert repeat_result.page_result.output_element_ids == result.page_result.output_element_ids
    assert repeat_result.working_document.nodes == result.working_document.nodes
    assert {item.source_id for item in result.page_result.source_dispositions} == expected_source_ids
    assert all(item.disposition == "represented" for item in result.page_result.source_dispositions)

    lists = [item for item in result.working_document.nodes if item.type == ElementType.LIST]
    items = [item for item in result.working_document.nodes if item.type == ElementType.LIST_ITEM]
    segments = [item for item in result.working_document.nodes if item.type == ElementType.TEXT_SEGMENT]
    assert len(lists) == 1
    assert len(items) == 2
    assert lists[0].payload.style == "numbered"
    assert lists[0].payload.start == 1
    assert lists[0].child_ids == [item.id for item in items]
    assert [item.payload.marker for item in items] == ["1.", "2."]
    assert all(item.parent_id == lists[0].id for item in items)
    assert all(
        next(node for node in result.working_document.nodes if node.id == segment.parent_id).type
        == ElementType.LIST_ITEM
        for segment in segments
    )
    expected_text = [
        projection[3]
        for item in sorted(items, key=lambda value: value.sequence)
        for projection in _item_text_projections(_MappedItem(
            spans=tuple(
                span for span in page_spans
                if span.source_address.stable_id in {
                    address.stable_id for address in item.source_addresses
                }
            ),
            marker=item.payload.marker,
            marker_family="numbered",
            marker_number=item.sequence + 1,
        )) or ()
    ]
    assert [segment.payload.text for segment in segments] == expected_text
    assert all(segment.payload.text.strip() for segment in segments)
    assert all(item.metadata["marker_source_ranges"] for item in items)
    assert all(
        marker_range["start"] == 0
        and marker_range["end"] <= len(next(
            span.text for span in page_spans
            if span.source_address.stable_id == marker_range["source_id"]
        ))
        for item in items
        for marker_range in item.metadata["marker_source_ranges"]
    )
    assert not any(
        element.type == ElementType.PARAGRAPH
        and any(address.stable_id in expected_source_ids for address in element.source_addresses)
        for element in result.working_document.nodes
    )

    inventory = next(
        item for item in result.working_document.page_element_inventory
        if item.page_number == 1
    )
    assert {
        item.source_id for item in inventory.elements
        if item.source_id in expected_source_ids and item.status == "consumed"
    } == expected_source_ids
    assert result.working_document.reading_order.sequences
    assert lists[0].id in result.working_document.reading_order.root_ids
    assert baseline.verify()
    assert baseline.canonical_json == baseline_json

    assert {claim.claim_type for claim in result.claim_set.claims} == {
        "list_grouping",
        "list_item_membership",
        "list_marker_interpretation",
    }
    correlation_bases = {
        group.basis
        for claim in result.claim_set.claims
        for group in claim.evidence_correlation_groups
    }
    assert "same_source_observation" in correlation_bases
    assert "same_text_page" in correlation_bases
    assert "same_layout_analysis" not in correlation_bases
    evidence_index = build_claim_evidence_index(archive, source_index, result.claim_set)
    assert evidence_index == result.claim_evidence_index
    evidence_index.verify_binding(archive, source_index)
    reloaded = CanonicalDocument.model_validate_json(
        result.working_document.model_dump_json()
    )
    assert reloaded == result.working_document
    reloaded_evidence = type(evidence_index).model_validate_json(
        evidence_index.model_dump_json()
    )
    reloaded_evidence.verify_binding(archive, source_index)

def test_unmappable_provider_item_remains_unresolved_and_unconsumed(
    monkeypatch, tmp_path
) -> None:
    source_path = tmp_path / "unmappable-list.pdf"
    _make_numbered_pdf(source_path)
    archive, capture, source_index, baseline, mapping, text_flow = _capture_pipeline(
        source_path,
        monkeypatch,
        tmp_path,
        item_override=[{
            "text": "text that is not on this page",
            "page": 1,
            "bbox": [200.0, 200.0, 250.0, 230.0],
        }],
    )
    deferred_ids = set(text_flow.page_result.deferred_list_item_source_ids)
    assert deferred_ids

    result = ListReconstructionSpecialist().run(ListReconstructionInput(
        archive=archive,
        source_index=source_index,
        baseline=baseline,
        mapping_report=mapping.mapping_report,
        capture=capture,
        text_flow_result=text_flow,
    ))

    assert result.page_result.status == "partial"
    assert set(result.page_result.unresolved_source_ids) == deferred_ids
    assert all(item.disposition == "unresolved" for item in result.page_result.source_dispositions)
    assert not any(
        element.type in {ElementType.LIST, ElementType.LIST_ITEM}
        for element in result.working_document.nodes
    )
    inventory = next(
        item for item in result.working_document.page_element_inventory
        if item.page_number == 1
    )
    assert all(
        item.status == "pending"
        for item in inventory.elements if item.source_id in deferred_ids
    )

def test_list_probe_distinguishes_absent_metadata_from_unavailable_metadata() -> None:
    from types import SimpleNamespace

    specialist = ListReconstructionSpecialist()
    absent = SimpleNamespace(
        entries=[],
        coverage=[SimpleNamespace(
            scope_kind="document", facet_name="layout_lists", status="checked_absent",
        )],
    )
    unavailable = SimpleNamespace(
        entries=[],
        coverage=[SimpleNamespace(
            scope_kind="document", facet_name="layout_lists", status="capture_failed",
        )],
    )
    assert specialist.probe(absent, 1).status == "not_applicable"
    assert specialist.probe(unavailable, 1).status == "unavailable"
    document_facet = SimpleNamespace(
        entries=[
            SimpleNamespace(
                reference_kind="facet_collection",
                facet_name="layout_lists",
                source_address=None,
            ),
            SimpleNamespace(
                reference_kind="source_address",
                facet_name=None,
                source_address=SimpleNamespace(
                    page_number=1, element_type="text_span", stable_id="span-1",
                ),
            ),
        ],
        coverage=[],
    )
    assert specialist.probe(document_facet, 1).status == "ambiguous"

def test_nested_or_indented_provider_groups_are_not_flattened() -> None:
    assert _has_nested_or_irregular_structure(
        [{"level": 1, "bbox": [20.0, 20.0, 100.0, 30.0]}],
        1,
    )
    assert _has_nested_or_irregular_structure(
        [
            {"bbox": [20.0, 20.0, 100.0, 30.0]},
            {"bbox": [40.0, 40.0, 120.0, 50.0]},
        ],
        1,
    )
    assert not _has_nested_or_irregular_structure(
        [
            {"bbox": [20.0, 20.0, 100.0, 30.0]},
            {"bbox": [21.0, 40.0, 120.0, 50.0]},
        ],
        1,
    )

def test_wrapped_item_projects_multiple_original_spans_under_one_list_item(
    monkeypatch, tmp_path
) -> None:
    source_path = tmp_path / "wrapped-list.pdf"
    document = pymupdf.open()
    page = document.new_page(width=300, height=400)
    page.insert_text((40, 60), "1. First line", fontsize=12)
    page.insert_text((55, 76), "continued item", fontsize=12)
    page.insert_text((40, 110), "2. Second item", fontsize=12)
    document.save(source_path)
    document.close()

    with pymupdf.open(source_path) as captured:
        rawdict = captured[0].get_text("rawdict")
    lines = [
        line
        for block in rawdict["blocks"] if block.get("type") == 0
        for line in block.get("lines", [])
    ]
    assert len(lines) == 3

    def line_text(line: dict[str, Any]) -> str:
        return "".join(
            character["c"]
            for span in line.get("spans", [])
            for character in span.get("chars", [])
        )

    first_bounds = lines[0]["bbox"]
    second_bounds = lines[2]["bbox"]
    item_override = [
        {
            "text": f"{line_text(lines[0])} {line_text(lines[1])}",
            "page": 1,
            "bbox": list(first_bounds),
        },
        {
            "text": line_text(lines[2]),
            "page": 1,
            "bbox": list(second_bounds),
        },
    ]
    archive, capture, source_index, baseline, mapping, text_flow = _capture_pipeline(
        source_path, monkeypatch, tmp_path, item_override=item_override
    )
    page_spans = tuple(
        span for block in capture.pages[0].text_blocks for span in block.spans
    )
    expected_source_ids = {span.source_address.stable_id for span in page_spans}
    assert set(text_flow.page_result.deferred_list_item_source_ids) == expected_source_ids
    stage1_dispositions = [
        item for item in text_flow.page_result.source_dispositions
        if item.source_id in expected_source_ids
    ]
    assert len(stage1_dispositions) == len(expected_source_ids)
    assert {item.source_id for item in stage1_dispositions} == expected_source_ids
    assert all(item.disposition == "unresolved" for item in stage1_dispositions)
    assert not any(
        node.type in {ElementType.PARAGRAPH, ElementType.TEXT_SEGMENT}
        and any(address.stable_id in expected_source_ids for address in node.source_addresses)
        for node in text_flow.working_document.nodes
    )
    result = ListReconstructionSpecialist().run(ListReconstructionInput(
        archive=archive,
        source_index=source_index,
        baseline=baseline,
        mapping_report=mapping.mapping_report,
        capture=capture,
        text_flow_result=text_flow,
    ))

    assert result.page_result.status == "completed"
    list_node = next(
        element for element in result.working_document.nodes
        if element.type == ElementType.LIST
    )
    list_items = [
        element for element in result.working_document.nodes
        if element.type == ElementType.LIST_ITEM
    ]
    assert len(list_items) == 2
    stage2_dispositions = result.page_result.source_dispositions
    assert len(stage2_dispositions) == len(expected_source_ids)
    assert {item.source_id for item in stage2_dispositions} == expected_source_ids
    assert all(item.disposition == "represented" for item in stage2_dispositions)
    first_item = next(
        element for element in list_items if element.id == list_node.child_ids[0]
    )
    assert first_item.payload.marker == "1."
    assert len(first_item.child_ids) == 2
    first_item_segments = [
        next(element for element in result.working_document.nodes if element.id == child_id)
        for child_id in first_item.child_ids
    ]
    first_line_span = next(span for span in page_spans if span.text == line_text(lines[0]))
    continuation_span = next(span for span in page_spans if span.text == line_text(lines[1]))
    assert [segment.payload.text for segment in first_item_segments] == [
        line_text(lines[0])[len(first_item.payload.marker):],
        line_text(lines[1]),
    ]
    assert [segment.source_addresses[0].stable_id for segment in first_item_segments] == [
        first_line_span.source_address.stable_id,
        continuation_span.source_address.stable_id,
    ]
    assert first_item.metadata["marker_source_ranges"] == [{
        "source_id": first_line_span.source_address.stable_id,
        "start": 0,
        "end": len(first_item.payload.marker),
    }]
    assert first_line_span.text == line_text(lines[0])
    assert continuation_span.text == line_text(lines[1])

def test_list_root_is_inserted_into_existing_page_source_order_without_replacing_paragraphs(
    monkeypatch, tmp_path
) -> None:
    source_path = tmp_path / "mixed-prose-and-list.pdf"
    document = pymupdf.open()
    page = document.new_page(width=300, height=400)
    page.insert_text((40, 40), "Introductory prose.", fontsize=12)
    page.insert_text((40, 75), "1. First item", fontsize=12)
    page.insert_text((40, 105), "2. Second item", fontsize=12)
    page.insert_text((40, 140), "Closing prose.", fontsize=12)
    document.save(source_path)
    document.close()

    with pymupdf.open(source_path) as captured:
        rawdict = captured[0].get_text("rawdict")
    lines = [
        line
        for block in rawdict["blocks"] if block.get("type") == 0
        for line in block.get("lines", [])
    ]
    assert len(lines) == 4

    def line_text(line: dict[str, Any]) -> str:
        return "".join(
            character["c"]
            for span in line.get("spans", [])
            for character in span.get("chars", [])
        )

    item_override = [
        {
            "text": line_text(line),
            "page": 1,
            "bbox": list(line["bbox"]),
        }
        for line in lines[1:3]
    ]
    archive, capture, source_index, baseline, mapping, text_flow = _capture_pipeline(
        source_path, monkeypatch, tmp_path, item_override=item_override
    )
    paragraphs_before = [
        element.id for element in text_flow.working_document.nodes
        if element.type == ElementType.PARAGRAPH
    ]
    assert len(paragraphs_before) == 2

    result = ListReconstructionSpecialist().run(ListReconstructionInput(
        archive=archive,
        source_index=source_index,
        baseline=baseline,
        mapping_report=mapping.mapping_report,
        capture=capture,
        text_flow_result=text_flow,
    ))

    roots = [
        next(element for element in result.working_document.nodes if element.id == root_id)
        for root_id in result.working_document.roots
    ]
    assert [element.type for element in roots] == [
        ElementType.PARAGRAPH,
        ElementType.LIST,
        ElementType.PARAGRAPH,
    ]
    paragraphs_after = [
        element.id for element in result.working_document.nodes
        if element.type == ElementType.PARAGRAPH
    ]
    assert paragraphs_after == paragraphs_before
    assert result.working_document.reading_order.root_ids == result.working_document.roots
    page_sequence = next(
        sequence for sequence in result.working_document.reading_order.sequences
        if sequence.scope == "page" and sequence.page_number == 1
        and sequence.origin == "rawdict_source_order_with_list_projection"
    )
    assert page_sequence.node_ids == result.working_document.roots


def test_source_text_joining_never_invents_same_line_spaces() -> None:
    first = _span(0, 0, 0, "accel", (20.0, 20.0, 40.0, 30.0))
    second = _span(0, 0, 1, "eration", (40.0, 20.0, 65.0, 30.0))
    next_line = _span(0, 1, 0, "continued", (20.0, 35.0, 70.0, 45.0))
    assert _captured_source_text((first, second)) == "acceleration"
    assert _captured_source_text((first, second, next_line)) == "acceleration\ncontinued"


def test_text_flow_list_reservation_uses_source_faithful_span_joining() -> None:
    first = _span(0, 0, 0, "accel", (20.0, 20.0, 40.0, 30.0))
    second = _span(0, 0, 1, "eration", (40.0, 20.0, 65.0, 30.0))
    assert _text_flow_captured_source_text((first, second)) == "acceleration"


def test_embedded_marker_is_owned_by_list_item_not_text_segment() -> None:
    span = _span(0, 0, 0, "1. First item", (20.0, 20.0, 90.0, 30.0))
    projections = _item_text_projections(_MappedItem((span,), "1.", "numbered", 1))
    assert projections == ((span, 2, len(span.text), " First item"),)


def test_separate_marker_span_has_provenance_but_no_content_projection() -> None:
    marker = _span(0, 0, 0, "1.", (20.0, 20.0, 31.0, 30.0))
    content = _span(0, 0, 1, "First item", (35.0, 20.0, 90.0, 30.0))
    projections = _item_text_projections(_MappedItem((marker, content), "1.", "numbered", 1))
    assert projections == ((content, 0, len(content.text), "First item"),)


def test_consecutive_numbered_groups_reject_source_gap() -> None:
    first = _span(0, 0, 0, "11. First", (20.0, 20.0, 80.0, 30.0))
    second = _span(0, 1, 0, "12. Second", (20.0, 35.0, 80.0, 45.0))
    continuation = _span(0, 2, 0, "Continuation text", (20.0, 50.0, 180.0, 60.0))
    third = _span(0, 3, 0, "13. Third", (20.0, 65.0, 80.0, 75.0))
    fourth = _span(0, 4, 0, "14. Fourth", (20.0, 80.0, 80.0, 90.0))
    left = _classify_group((
        _MappedItem((first,), "11.", "numbered", 11),
        _MappedItem((second,), "12.", "numbered", 12),
    ))
    right = _classify_group((
        _MappedItem((third,), "13.", "numbered", 13),
        _MappedItem((fourth,), "14.", "numbered", 14),
    ))
    assert left is not None and right is not None
    assert _groups_are_consecutive_numbered(left, right)
    intervening_ids = _intervening_source_ids(
        left, right, (first, second, continuation, third, fourth)
    )
    assert intervening_ids == {continuation.source_address.stable_id}


def test_consecutive_numbered_groups_allow_contiguous_boundary() -> None:
    first = _span(0, 0, 0, "11. First", (20.0, 20.0, 80.0, 30.0))
    second = _span(0, 1, 0, "12. Second", (20.0, 35.0, 80.0, 45.0))
    third = _span(0, 2, 0, "13. Third", (20.0, 50.0, 80.0, 60.0))
    fourth = _span(0, 3, 0, "14. Fourth", (20.0, 65.0, 80.0, 75.0))
    left = _classify_group((
        _MappedItem((first,), "11.", "numbered", 11),
        _MappedItem((second,), "12.", "numbered", 12),
    ))
    right = _classify_group((
        _MappedItem((third,), "13.", "numbered", 13),
        _MappedItem((fourth,), "14.", "numbered", 14),
    ))
    assert left is not None and right is not None
    assert _groups_are_consecutive_numbered(left, right)
    assert not _intervening_source_ids(left, right, (first, second, third, fourth))


def test_adjacent_provider_groups_reject_reverse_rawdict_order() -> None:
    first = _span(0, 0, 0, "1. First", (20.0, 20.0, 80.0, 30.0))
    second = _span(0, 1, 0, "2. Second", (20.0, 35.0, 80.0, 45.0))
    left = _classify_group((
        _MappedItem((second,), "2.", "numbered", 2),
        _MappedItem((_span(0, 1, 1, "3. Third", (20.0, 35.0, 80.0, 45.0)),), "3.", "numbered", 3),
    ))
    right = _classify_group((
        _MappedItem((first,), "1.", "numbered", 1),
        _MappedItem((_span(0, 0, 1, "2. Second", (20.0, 20.0, 80.0, 30.0)),), "2.", "numbered", 2),
    ))
    assert left is not None and right is not None
    assert not _groups_follow_source_order(left, right)


def test_intervening_source_ids_report_raw_gap_for_nonconsecutive_groups() -> None:
    first = _span(0, 0, 0, "11. First", (20.0, 20.0, 80.0, 30.0))
    second = _span(0, 1, 0, "12. Second", (20.0, 35.0, 80.0, 45.0))
    gap = _span(0, 2, 0, "Unrelated paragraph", (20.0, 50.0, 140.0, 60.0))
    third = _span(0, 3, 0, "15. Fifth", (20.0, 65.0, 80.0, 75.0))
    fourth = _span(0, 4, 0, "16. Sixth", (20.0, 80.0, 80.0, 90.0))
    left = _classify_group((
        _MappedItem((first,), "11.", "numbered", 11),
        _MappedItem((second,), "12.", "numbered", 12),
    ))
    right = _classify_group((
        _MappedItem((third,), "15.", "numbered", 15),
        _MappedItem((fourth,), "16.", "numbered", 16),
    ))
    assert left is not None and right is not None
    assert not _groups_are_consecutive_numbered(left, right)
    # This helper reports physical source spans between groups independently
    # of whether their markers establish a continuation relationship.
    assert _intervening_source_ids(
        left, right, (first, second, gap, third, fourth)
    ) == {gap.source_address.stable_id}


def test_group_source_order_rejects_interleaved_unrelated_text() -> None:
    first = _span(0, 0, 0, "1. First", (20.0, 20.0, 80.0, 30.0))
    unrelated = _span(0, 1, 0, "Unrelated paragraph", (20.0, 35.0, 110.0, 45.0))
    second = _span(0, 2, 0, "2. Second", (20.0, 50.0, 90.0, 60.0))
    group = _classify_group((
        _MappedItem((first,), "1.", "numbered", 1),
        _MappedItem((second,), "2.", "numbered", 2),
    ))
    assert group is not None
    assert not _validate_group_source_order(group, (first, unrelated, second))


def test_group_source_order_accepts_contiguous_ordered_items() -> None:
    first = _span(0, 0, 0, "1. First", (20.0, 20.0, 80.0, 30.0))
    second = _span(0, 1, 0, "2. Second", (20.0, 35.0, 90.0, 45.0))
    group = _classify_group((
        _MappedItem((first,), "1.", "numbered", 1),
        _MappedItem((second,), "2.", "numbered", 2),
    ))
    assert group is not None
    assert _validate_group_source_order(group, (first, second))


def test_separate_marker_span_reconciles_without_inserting_a_space() -> None:
    marker = _span(0, 0, 0, "1.", (20.0, 20.0, 31.0, 30.0))
    content = _span(0, 0, 1, "First item", (35.0, 20.0, 90.0, 30.0))
    spans = (marker, content)
    assert _captured_source_text(spans) == "1.First item"
    assert _marker_info_for_spans(spans) == ("1.", "numbered", 1)
    assert _spans_match_provider_text(spans, "1. First item")
    assert _map_item(
        {"text": "1. First item", "page": 1},
        {"page_start": 1, "page_end": 1},
        1,
        spans,
        {marker.source_address.stable_id, content.source_address.stable_id},
    ) == spans


def test_stage1_reserves_separate_marker_and_content_without_synthetic_space() -> None:
    marker = _span(0, 0, 0, "1.", (20.0, 20.0, 31.0, 30.0))
    content = _span(0, 0, 1, "First item", (35.0, 20.0, 90.0, 30.0))
    reserved = _layout_list_span_ids(
        [{
            "page_start": 1,
            "page_end": 1,
            "types": ["list"],
            "lists": [{
                "items": [{
                    "text": "1. First item",
                    "page": 1,
                    "bbox": [35.0, 20.0, 95.0, 30.0],
                }],
            }],
        }],
        1,
        (marker, content),
    )
    assert reserved == {
        marker.source_address.stable_id,
        content.source_address.stable_id,
    }


def test_group_source_order_rejects_provider_items_in_reverse_source_order() -> None:
    first = _span(0, 0, 0, "• First", (20.0, 20.0, 80.0, 30.0))
    second = _span(0, 1, 0, "• Second", (20.0, 35.0, 90.0, 45.0))
    group = _classify_group((
        _MappedItem((second,), "•", "bullet", None),
        _MappedItem((first,), "•", "bullet", None),
    ))
    assert group is not None
    assert not _validate_group_source_order(group, (first, second))


def test_item_projection_rejects_multiple_marker_source_ranges() -> None:
    first = _span(0, 0, 0, "1.", (20.0, 20.0, 31.0, 30.0))
    second = _span(0, 0, 1, "1. content", (35.0, 20.0, 90.0, 30.0))
    projections = _item_text_projections(
        _MappedItem((first, second), "1.", "numbered", 1)
    )
    assert projections is None
