"""Adjudicated real-PDF behavior for the P4 Stage 2 list candidate."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from uuid import UUID

import pymupdf

from learning_platform.models.v1.document import (
    CanonicalDocument,
    DocumentElement,
    ElementType,
    ListItemPayload,
    ListPayload,
    TextSegmentPayload,
)
from learning_platform.pipeline.v1.admission import ProcessingLimits, admit_source
from learning_platform.pipeline.v1.capture.archive import CaptureArchive, load_capture_archive
from learning_platform.pipeline.v1.capture.coordinator import capture_pdf_to_archive
from learning_platform.pipeline.v1.capture.pymupdf.profile import (
    create_pymupdf_capture_profile,
)
from learning_platform.pipeline.v1.integrity import build_claim_evidence_index
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    build_source_observation_index,
)
from learning_platform.pipeline.v1.mapper.archive_adapter import ArchiveToMapperAdapter
from learning_platform.pipeline.v1.mapper.canonical_document_mould import (
    CanonicalDocumentMould,
)
from learning_platform.pipeline.v1.mapper.pdfmapperpmp_to_cd_mapper import CapturedTextSpan
from learning_platform.pipeline.v1.specialists.list_reconstruction import (
    ListReconstructionInput,
    ListReconstructionSpecialist,
)
from learning_platform.pipeline.v1.specialists.text_flow import (
    TextFlowInput,
    TextFlowSpecialist,
)

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
TESTDATA = REPOSITORY_ROOT / "docs" / "chatgpt" / "testdata"
ADJUDICATION_PATH = TESTDATA / "p4_stage2_chem_p12_adjudication.json"


def _limits() -> ProcessingLimits:
    return ProcessingLimits(
        max_source_bytes=2_000_000,
        max_pages=2,
        max_text_bytes=1_000_000,
        max_drawings_per_page=10_000,
        max_image_bytes=10_000_000,
        max_image_width=10_000,
        max_image_height=10_000,
        max_image_pixels=100_000_000,
        max_page_seconds=120.0,
        max_worker_rss_bytes=1_000_000_000,
        max_document_seconds=240.0,
        max_document_worker_rss_bytes=2_000_000_000,
        max_total_rss_bytes=4_000_000_000,
        max_workers=1,
        max_queue_depth=1,
        max_temp_storage_bytes=20_000_000,
        max_retries=0,
        page_chunk_size=1,
    )


def _normalized(text: str) -> str:
    return " ".join(text.split())


def _rawdict_source_text(spans: Sequence[CapturedTextSpan]) -> str:
    ordered = sorted(spans, key=lambda span: span.source_address.native_position)
    pieces: list[str] = []
    previous: tuple[int, ...] | None = None
    for span in ordered:
        position = span.source_address.native_position
        if previous is not None:
            if position[:1] != previous[:1]:
                pieces.append("\n\n")
            elif position[:2] != previous[:2]:
                pieces.append("\n")
        pieces.append(span.text)
        previous = position
    return "".join(pieces)


def _layout_list_groups(archive: CaptureArchive) -> list[dict[str, Any]]:
    observations = archive.evidence.document_observations
    assert len(observations) == 1
    layout_records = observations[0]["layout_lists"]
    return [
        group
        for record in layout_records
        for group in record.get("lists", [])
    ]


def _inside(item_bbox: Sequence[float], span: CapturedTextSpan) -> bool:
    if span.bounds is None:
        return False
    x0, y0, x1, y1 = item_bbox
    sx0, sy0, sx1, sy1 = span.bounds
    tolerance = 1.0
    return (
        sx0 >= x0 - tolerance
        and sy0 >= y0 - tolerance
        and sx1 <= x1 + tolerance
        and sy1 <= y1 + tolerance
    )


def _source_spans_for_item(
    item: dict[str, Any],
    page_spans: Sequence[CapturedTextSpan],
) -> tuple[CapturedTextSpan, ...]:
    """Resolve item spans from the original bbox/text evidence and marker geometry."""
    selected = [span for span in page_spans if _inside(item["bbox"], span)]
    if not selected:
        return ()
    first = min(selected, key=lambda span: span.source_address.native_position)
    first_bounds = first.bounds
    if first_bounds is not None:
        marker_candidates: list[tuple[float, CapturedTextSpan]] = []
        for span in page_spans:
            if (
                span in selected
                or re.fullmatch(r"\s*(?:[•‣◦▪▫⁃]|\d{1,3}[.)])\s*", span.text) is None
                or span.source_address.native_position >= first.source_address.native_position
                or span.bounds is None
            ):
                continue
            bounds = span.bounds
            height = max(first_bounds[3] - first_bounds[1], bounds[3] - bounds[1], 1.0)
            vertical_overlap = min(first_bounds[3], bounds[3]) - max(
                first_bounds[1], bounds[1]
            )
            gap = first_bounds[0] - bounds[2]
            if vertical_overlap >= 0.5 * height and 0 <= gap <= max(18.0, 1.5 * height):
                marker_candidates.append((gap, span))
        marker_candidates.sort(key=lambda value: value[0])
        if marker_candidates and (
            len(marker_candidates) == 1
            or abs(marker_candidates[0][0] - marker_candidates[1][0]) > 0.5
        ):
            selected.append(marker_candidates[0][1])
    selected.sort(key=lambda span: span.source_address.native_position)

    expected_text = _normalized(str(item["text"]))
    if _normalized(_rawdict_source_text(selected)) == expected_text:
        return tuple(selected)

    ordered_page = sorted(page_spans, key=lambda span: span.source_address.native_position)
    first_position = selected[0].source_address.native_position
    first_index = next(
        index for index, span in enumerate(ordered_page)
        if span.source_address.native_position == first_position
    )
    candidate: list[CapturedTextSpan] = []
    for span in ordered_page[first_index:]:
        candidate.append(span)
        observed_text = _normalized(_rawdict_source_text(candidate))
        if observed_text == expected_text:
            return tuple(candidate)
        if len(observed_text) > len(expected_text) + 8:
            break
    return tuple(selected)


def _list_markers(
    node: DocumentElement,
    nodes_by_id: dict[UUID, DocumentElement],
) -> list[str | None] | None:
    if node.type != ElementType.LIST or not isinstance(node.payload, ListPayload):
        return None
    markers: list[str | None] = []
    for child_id in node.child_ids:
        child = nodes_by_id[child_id]
        if not isinstance(child.payload, ListItemPayload):
            return None
        markers.append(child.payload.marker)
    return markers


def _segment_text(node: DocumentElement) -> str:
    if not isinstance(node.payload, TextSegmentPayload):
        raise AssertionError("text segment node must have a text-segment payload")
    return node.payload.text


def test_chem_p12_real_pdf_stage2_candidate_preserves_adjudicated_items(
    tmp_path: Path,
) -> None:
    adjudication = json.loads(ADJUDICATION_PATH.read_text(encoding="utf-8"))
    source = adjudication["source"]
    candidate = adjudication["adjudication"]["stage2_candidate"]
    source_path = REPOSITORY_ROOT / source["path"]
    source_bytes = source_path.read_bytes()
    observed_sha256 = hashlib.sha256(source_bytes).hexdigest()
    assert observed_sha256 == source["sha256"]

    with pymupdf.open(stream=source_bytes, filetype="pdf") as original:  # type: ignore[no-untyped-call]
        assert original.page_count == 1
        assert original.get_page_labels() == source["pdf_page_labels"]
        assert source["physical_page_index"] == 0
        assert source["pdf_page_number"] == source["physical_page_index"] + 1
        rendered_page_text = original[source["physical_page_index"]].get_text()
    assert "Section" in rendered_page_text and "Assessment" in rendered_page_text
    assert "13" in rendered_page_text

    limits = _limits()
    admitted = admit_source(
        source_path,
        staging_directory=tmp_path / "staging",
        limits=limits,
        expected_sha256=source["sha256"],
    )
    capture_run = capture_pdf_to_archive(
        admitted,
        profile=create_pymupdf_capture_profile(limits),
        archive_directory=tmp_path / "archive",
    )
    archive = load_capture_archive(capture_run.archive_path)
    archive.verify()
    capture = ArchiveToMapperAdapter().to_mapper_input(archive)
    source_index = build_source_observation_index(archive)
    mould = CanonicalDocumentMould()
    baseline = mould.create_sealed_baseline(capture)
    mapping = mould.create_pipeline_document(capture)
    baseline_json = baseline.canonical_json

    assert len(capture.pages) == 1
    page = capture.pages[source["physical_page_index"]]
    assert page.page_number == source["pdf_page_number"]
    page_spans = tuple(span for block in page.text_blocks for span in block.spans)
    expected_items = candidate["items"]
    markers = [item["marker"] for item in expected_items]

    provider_groups = _layout_list_groups(archive)
    provider_candidates = [
        group for group in provider_groups
        if [
            _normalized(str(item.get("text", ""))).split(maxsplit=1)[0]
            for item in group.get("items", [])
            if str(item.get("text", "")).strip()
        ] == markers
    ]
    assert len(provider_candidates) == 1
    provider_items = provider_candidates[0]["items"]
    preceding_markers = ["11.", "12.", "13.", "14."]
    preceding_candidates = [
        group for group in provider_groups
        if [
            _normalized(str(item.get("text", ""))).split(maxsplit=1)[0]
            for item in group.get("items", [])
            if str(item.get("text", "")).strip()
        ] == preceding_markers
    ]
    assert len(preceding_candidates) == 1
    preceding_provider_items = preceding_candidates[0]["items"]
    assert _normalized(str(preceding_provider_items[-1]["text"])).endswith("at")
    preceding_spans_by_item = [
        _source_spans_for_item(item, page_spans)
        for item in preceding_provider_items
    ]
    assert all(preceding_spans_by_item)
    preceding_source_ids = {
        span.source_address.stable_id
        for spans in preceding_spans_by_item for span in spans
    }
    preceding_source_ids.update(
        span.source_address.stable_id
        for span in page_spans if span.text in preceding_markers
    )
    assert [
        _normalized(str(item["text"])) for item in provider_items
    ] == [
        _normalized(f"{item['marker']} {item['text']}")
        for item in expected_items
    ]

    candidate_spans_by_item = [
        _source_spans_for_item(item, page_spans)
        for item in provider_items
    ]
    assert all(candidate_spans_by_item)
    candidate_source_ids_by_item = [
        {span.source_address.stable_id for span in spans}
        for spans in candidate_spans_by_item
    ]
    candidate_source_ids = set().union(*candidate_source_ids_by_item)
    assert len(candidate_source_ids) == sum(map(len, candidate_source_ids_by_item))

    marker_spans_by_item = []
    for expected, spans in zip(expected_items, candidate_spans_by_item, strict=True):
        marker_spans = [span for span in spans if span.text == expected["marker"]]
        assert len(marker_spans) == 1
        assert marker_spans[0].text[
            expected["source_marker_span"]["start"]:
            expected["source_marker_span"]["end"]
        ] == expected["source_marker_span"]["text"]
        assert expected["source_marker_span"]["embedded"] is False
        marker_spans_by_item.append(marker_spans[0])

    text_flow = TextFlowSpecialist().run(TextFlowInput(
        archive=archive,
        source_index=source_index,
        baseline=baseline,
        mapping_report=mapping.mapping_report,
        capture=capture,
        working_document=mapping.document,
        page_number=source["pdf_page_number"],
    ))
    stage1_dispositions = text_flow.page_result.source_dispositions
    stage1_disposition_ids = [item.source_id for item in stage1_dispositions]
    assert len(stage1_disposition_ids) == len(set(stage1_disposition_ids))
    assert candidate_source_ids.issubset(
        set(text_flow.page_result.deferred_list_item_source_ids)
    )
    assert candidate_source_ids.issubset(
        {item.source_id for item in stage1_dispositions if item.disposition == "unresolved"}
    )
    assert preceding_source_ids.issubset(
        set(text_flow.page_result.deferred_list_item_source_ids)
    )
    assert not any(
        node.type in {ElementType.PARAGRAPH, ElementType.TEXT_SEGMENT}
        and candidate_source_ids.intersection(
            address.stable_id for address in node.source_addresses
        )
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
    result.page_result.model_validate(result.page_result.model_dump(mode="python"))
    stage2_dispositions = result.page_result.source_dispositions
    candidate_dispositions = [
        item for item in stage2_dispositions if item.source_id in candidate_source_ids
    ]
    assert len(candidate_dispositions) == len(candidate_source_ids)
    assert {item.source_id for item in candidate_dispositions} == candidate_source_ids
    assert all(item.disposition == "represented" for item in candidate_dispositions)
    stage2_disposition_ids = [item.source_id for item in stage2_dispositions]
    assert len(stage2_disposition_ids) == len(set(stage2_disposition_ids))
    assert set(stage2_disposition_ids) == set(text_flow.page_result.deferred_list_item_source_ids)
    preceding_dispositions = [
        item for item in stage2_dispositions if item.source_id in preceding_source_ids
    ]
    assert {item.source_id for item in preceding_dispositions} == preceding_source_ids
    assert all(item.disposition == "unresolved" for item in preceding_dispositions)
    assert all(
        "preceding candidate's final item cannot be established as complete" in item.reason
        for item in preceding_dispositions
    )
    assert any(
        finding.code == "LIST_GROUP_BOUNDARY_SOURCE_GAP"
        and preceding_source_ids.issubset(set(finding.source_ids))
        for finding in result.page_result.findings
    )

    nodes_by_id = {node.id: node for node in result.working_document.nodes}
    assert not any(
        node.type == ElementType.LIST
        and isinstance(node.payload, ListPayload)
        and node.payload.start == 11
        for node in result.working_document.nodes
    )
    matching_lists = [
        node for node in result.working_document.nodes
        if node.type == ElementType.LIST
        and isinstance(node.payload, ListPayload)
        and node.payload.start == candidate["list_start"]
        and _list_markers(node, nodes_by_id) == markers
    ]
    assert len(matching_lists) == 1
    candidate_list = matching_lists[0]
    assert isinstance(candidate_list.payload, ListPayload)
    assert candidate_list.payload.style == candidate["list_style"]
    candidate_items = [nodes_by_id[item_id] for item_id in candidate_list.child_ids]
    assert [
        item.payload.marker
        for item in candidate_items
        if isinstance(item.payload, ListItemPayload)
    ] == markers
    assert all(isinstance(item.payload, ListItemPayload) for item in candidate_items)

    segment_ids: set[str] = set()
    for expected, source_spans, marker_span, item in zip(
        expected_items,
        candidate_spans_by_item,
        marker_spans_by_item,
        candidate_items,
        strict=True,
    ):
        item_source_ids = {address.stable_id for address in item.source_addresses}
        expected_item_source_ids = {
            span.source_address.stable_id for span in source_spans
        }
        assert item_source_ids == expected_item_source_ids
        assert item.metadata["marker_source_ranges"] == [{
            "source_id": marker_span.source_address.stable_id,
            "start": expected["source_marker_span"]["start"],
            "end": expected["source_marker_span"]["end"],
        }]

        segments = [
            node for node in result.working_document.nodes
            if node.type == ElementType.TEXT_SEGMENT and node.parent_id == item.id
        ]
        assert all(isinstance(segment.payload, TextSegmentPayload) for segment in segments)
        content_spans = sorted(
            (span for span in source_spans if span is not marker_span),
            key=lambda span: span.source_address.native_position,
        )
        assert [segment.source_addresses[0].stable_id for segment in segments] == [
            span.source_address.stable_id for span in content_spans
        ]
        assert [_segment_text(segment) for segment in segments] == [
            span.text for span in content_spans
        ]
        assert marker_span.source_address.stable_id not in {
            address.stable_id
            for segment in segments
            for address in segment.source_addresses
        }
        assert _normalized(" ".join(_segment_text(segment) for segment in segments)) == (
            _normalized(expected["text"])
        )
        segment_ids.update(str(segment.id) for segment in segments)

    candidate_output_text = " ".join(
        _segment_text(segment)
        for segment in result.working_document.nodes
        if str(segment.id) in segment_ids
    )
    assert all(
        excluded not in candidate_output_text
        for excluded in (
            "constant pressure",
            "Charles’s law",
            "Charles’s theory",
        )
    )
    continuation_spans = [
        span for span in page_spans
        if "constant pressure" in span.text or "Charles’s law" in span.text
    ]
    assert continuation_spans
    continuation_source_ids = {
        span.source_address.stable_id for span in continuation_spans
    }
    assert not candidate_source_ids.intersection(continuation_source_ids)
    assert not continuation_source_ids.intersection(
        text_flow.page_result.deferred_list_item_source_ids
    )
    stage1_continuation_nodes = [
        node for node in text_flow.working_document.nodes
        if node.type in {ElementType.PARAGRAPH, ElementType.TEXT_SEGMENT}
        and continuation_source_ids.intersection(
            address.stable_id for address in node.source_addresses
        )
    ]
    assert stage1_continuation_nodes
    result_nodes_by_id = {node.id: node for node in result.working_document.nodes}
    assert all(
        result_nodes_by_id.get(node.id) == node for node in stage1_continuation_nodes
    )

    for source_id in candidate_source_ids:
        occurrences = sum(
            address.stable_id == source_id
            for item in candidate_items
            for address in item.source_addresses
        )
        assert occurrences == 1
    assert baseline.verify()
    assert baseline.canonical_json == baseline_json
    assert CanonicalDocument.model_validate(
        result.working_document.model_dump(mode="python")
    ) == result.working_document
    reloaded = CanonicalDocument.model_validate_json(
        result.working_document.model_dump_json()
    )
    assert reloaded == result.working_document
    reloaded_list = next(node for node in reloaded.nodes if node.id == candidate_list.id)
    assert isinstance(reloaded_list.payload, ListPayload)
    assert reloaded_list.payload.start == candidate["list_start"]
    reloaded_items = [
        next(node for node in reloaded.nodes if node.id == item_id)
        for item_id in reloaded_list.child_ids
    ]
    assert [
        item.payload.marker
        for item in reloaded_items
        if isinstance(item.payload, ListItemPayload)
    ] == markers
    assert all(isinstance(item.payload, ListItemPayload) for item in reloaded_items)
    assert {
        address.stable_id
        for item_id in reloaded_list.child_ids
        for address in next(node for node in reloaded.nodes if node.id == item_id).source_addresses
    } == candidate_source_ids

    evidence_index = build_claim_evidence_index(archive, source_index, result.claim_set)
    assert evidence_index == result.claim_evidence_index
    evidence_index.verify_binding(archive, source_index)
