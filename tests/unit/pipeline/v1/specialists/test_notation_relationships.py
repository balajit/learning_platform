from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from uuid import UUID, uuid4

import pymupdf
import pytest

from learning_platform.models.v1.document import (
    CanonicalDocument,
    DocumentElement,
    DocumentMetadata,
    ElementType,
    ExtractionBinding,
    OrderSequence,
    PageRecord,
    ReadingOrder,
    TextSegmentPayload,
)
from learning_platform.pipeline.v1.admission import ProcessingLimits, admit_source
from learning_platform.pipeline.v1.capture.archive import (
    CaptureArchive,
    load_capture_archive,
)
from learning_platform.pipeline.v1.capture.coordinator import capture_pdf_to_archive
from learning_platform.pipeline.v1.capture.pymupdf.profile import create_pymupdf_capture_profile
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    build_source_observation_index,
)
from learning_platform.pipeline.v1.mapper.archive_adapter import ArchiveToMapperAdapter
from learning_platform.pipeline.v1.mapper.pdfmapperpmp_to_cd_mapper import CapturedTextSpan
from learning_platform.pipeline.v1.specialists.notation_evidence import (
    PageSpatialMap,
    build_page_spatial_map,
)
from learning_platform.pipeline.v1.specialists.page_layout import (
    PageLayoutReview,
    ReviewedPageColumn,
    ReviewedPageRegion,
    apply_page_layout_review,
    build_page_layout_map,
)
from learning_platform.pipeline.v1.specialists.notation_relationships import (
    NotationScopeQualification,
    build_notation_relationship_graph,
    require_global_resolution_scope,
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
    document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = document.new_page(width=360, height=220)
    page.insert_text((30, 50), "x = y + 2", fontsize=12)
    page.insert_text((30, 100), "a = b + 3", fontsize=12)
    page.draw_line((30, 120), (160, 120), color=(0, 0, 0), width=1)
    document.save(path)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.


def _document_with_owners(archive: CaptureArchive, *, one_owner: bool) -> CanonicalDocument:
    capture = ArchiveToMapperAdapter().to_mapper_input(archive)
    page = capture.pages[0]
    spans: list[CapturedTextSpan] = [
        span
        for block in page.text_blocks
        for span in block.spans
    ]
    grouped: dict[tuple[int, int], list[CapturedTextSpan]] = defaultdict(list)
    for span in spans:
        position = span.source_address.native_position
        grouped[(position[0], position[1])].append(span)

    owner_groups = [spans] if one_owner else list(grouped.values())
    nodes: list[DocumentElement] = []
    roots: list[UUID] = []
    for group_index, owner_spans in enumerate(owner_groups):
        owner_id = uuid4()
        child_ids: list[UUID] = []
        paragraph = DocumentElement(
            id=owner_id,
            type=ElementType.PARAGRAPH,
            page_number=page.page_number,
            sequence=group_index,
            child_ids=[],
        )
        for sequence, span in enumerate(owner_spans):
            child_id = uuid4()
            child_ids.append(child_id)
            nodes.append(DocumentElement(
                id=child_id,
                type=ElementType.TEXT_SEGMENT,
                parent_id=owner_id,
                page_number=page.page_number,
                sequence=sequence,
                payload=TextSegmentPayload(text=span.text),
                source_addresses=[span.source_address],
            ))
        paragraph.child_ids = child_ids
        nodes.append(paragraph)
        roots.append(owner_id)

    return CanonicalDocument(
        document_id=capture.document_id,
        metadata=DocumentMetadata(
            extraction=ExtractionBinding(archive_id=archive.archive_id)
        ),
        pages=[PageRecord(
            page_number=page.page_number,
            geometry=page.geometry,
            source_address=page.source_address,
        )],
        roots=roots,
        nodes=nodes,
        reading_order=ReadingOrder(root_ids=roots),
    )


def _captured_map(tmp_path: Path) -> tuple[CaptureArchive, PageSpatialMap]:
    source = tmp_path / "notation-relationships.pdf"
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
    spatial_map = build_page_spatial_map(archive, source_index, 1)
    return archive, spatial_map


def test_relationship_graph_is_deterministic_and_keeps_neutral_measurements(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)

    result = build_notation_relationship_graph(spatial_map, document)
    repeated = build_notation_relationship_graph(spatial_map, document)

    assert result == repeated
    assert result.graph_id == repeated.graph_id
    assert result.script_positions
    assert result.candidates
    assert result.scope_qualification.page_boundary_status == "established"
    assert result.scope_qualification.canonical_owner_boundary_status == "established"
    assert result.scope_qualification.region_boundary_status == "not_established"
    assert result.scope_qualification.column_boundary_status == "not_established"
    assert result.scope_qualification.layout_review_trust_status == "not_provided"
    assert result.scope_qualification.reading_order_status == document.reading_order.status
    assert not result.scope_qualification.global_resolution_eligible
    assert result.scope_qualification.blocking_reasons == (
        "page_region_membership_not_established",
        "page_column_membership_not_established",
        "page_layout_review_artifact_not_trusted",
    )
    with pytest.raises(ValueError, match="global notation resolution is blocked"):
        require_global_resolution_scope(result)
    assert any(item.relationship_kind == "provider_sequence" for item in result.candidates)
    assert any(
        item.candidate_basis == "non_line_of_sight_geometry"
        for item in result.candidates
    )
    trace_ids = {
        item.observation_id
        for item in spatial_map.observations
        if item.kind == "text_trace_character"
    }
    assert trace_ids
    assert trace_ids.issubset(set(result.unowned_observation_ids))
    assert all(
        item.source_observation_id not in trace_ids
        and item.target_observation_id not in trace_ids
        for item in result.candidates
    )
    assert all(item.owner_path for item in result.candidates)
    assert type(result).model_validate_json(result.model_dump_json()) == result


def test_relationship_candidates_never_cross_existing_paragraph_owners(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=False)

    result = build_notation_relationship_graph(spatial_map, document)

    assert result.candidates
    assert all(
        item.owner_path[0].element_type == "paragraph"
        for item in result.candidates
    )
    assert all(
        item.owner_path[0].element_id
        for item in result.candidates
    )
    assert not any(
        item.relationship_kind == "cross_line_projection_overlap"
        for item in result.candidates
    )


def test_relationship_candidate_limit_fails_without_returning_partial_graph(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)

    with pytest.raises(ValueError, match="no partial graph was returned"):
        build_notation_relationship_graph(
            spatial_map, document, max_candidate_edges=1
        )


def test_layout_map_must_match_exact_spatial_observation_inventory(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    observations = list(spatial_map.observations)
    observations[0] = observations[0].model_copy(
        update={"observation_id": "9" * 64}
    )
    mismatched_spatial_map = spatial_map.model_copy(
        update={"observations": tuple(observations)}
    )

    with pytest.raises(ValueError, match="observation inventory differs"):
        build_notation_relationship_graph(
            mismatched_spatial_map, document, layout_map=layout_map
        )


def test_layout_map_must_match_exact_spatial_page_frame(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    assert spatial_map.page_frame is not None
    changed_frame = spatial_map.page_frame.model_copy(
        update={"rotation_degrees": 90}
    )
    mismatched_spatial_map = spatial_map.model_copy(
        update={"page_frame": changed_frame}
    )

    with pytest.raises(ValueError, match="page frame differs"):
        build_notation_relationship_graph(
            mismatched_spatial_map, document, layout_map=layout_map
        )


def test_generic_reading_order_region_id_does_not_establish_column_scope(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    document.reading_order.sequences.append(OrderSequence(
        sequence_id="source-order-with-unqualified-region",
        scope="page",
        page_number=1,
        region_id="column-left",
        node_ids=list(document.roots),
        origin="test_fixture",
        status="source_order",
    ))

    result = build_notation_relationship_graph(spatial_map, document)

    assert result.scope_qualification.column_boundary_status == "not_established"
    assert not result.scope_qualification.global_resolution_eligible


def test_scope_qualification_requires_region_and_column_evidence() -> None:
    with pytest.raises(ValueError, match="scope blocking reasons"):
        NotationScopeQualification(
            region_boundary_status="not_established",
            column_boundary_status="not_established",
            reading_order_status="not_established",
            global_resolution_eligible=True,
            blocking_reasons=(),
        )



def test_untrusted_page_layout_review_cannot_unlock_global_scope(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    candidate_only_graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    assert not candidate_only_graph.scope_qualification.global_resolution_eligible
    assert candidate_only_graph.scope_qualification.blocking_reasons == (
        "page_region_membership_not_established",
        "page_column_membership_not_established",
        "page_layout_review_artifact_not_trusted",
    )
    observation_ids = tuple(
        item.observation_id for item in spatial_map.observations
    )
    visual_evidence_id = "source-visual-review:fixture-page-1"
    review = PageLayoutReview(
        review_id="fixture-review-1",
        page_layout_id=layout_map.page_layout_id,
        archive_id=layout_map.archive_id,
        source_index_sha256=layout_map.source_index_sha256,
        page_number=layout_map.page_number,
        source_visual_evidence_id=visual_evidence_id,
        disposition="supported_region_map",
        regions=(ReviewedPageRegion(
            region_id="fixture-region",
            region_role="content",
            component_observation_ids=observation_ids,
            disposition="supported",
            evidence_ids=(visual_evidence_id,),
        ),),
        columns=(ReviewedPageColumn(
            column_id="fixture-column",
            region_ids=("fixture-region",),
            component_observation_ids=observation_ids,
            disposition="supported",
            evidence_ids=(visual_evidence_id,),
        ),),
    )
    reviewed_layout = apply_page_layout_review(layout_map, review)

    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=reviewed_layout
    )

    assert graph.layout_map_id == reviewed_layout.page_layout_id
    assert (
        graph.layout_review_digest
        == graph.scope_qualification.layout_review_digest
    )
    assert graph.layout_review_digest is not None
    assert graph.scope_qualification.layout_review_trust_status == "unverified"
    assert graph.scope_qualification.region_boundary_status == "not_established"
    assert graph.scope_qualification.column_boundary_status == "not_established"
    assert not graph.scope_qualification.global_resolution_eligible
    assert graph.scope_qualification.blocking_reasons == (
        "page_region_membership_not_established",
        "page_column_membership_not_established",
        "page_layout_review_artifact_not_trusted",
    )
    with pytest.raises(ValueError, match="global notation resolution is blocked"):
        require_global_resolution_scope(graph)

    changed_review = review.model_copy(update={"review_id": "fixture-review-2"})
    changed_layout = apply_page_layout_review(layout_map, changed_review)
    changed_graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=changed_layout
    )
    assert changed_graph.graph_id != graph.graph_id
