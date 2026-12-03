"""Tests for ``FullTreeTriageReportingService`` graph traversal."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.agentic_ops.reporting.full_triage_reporting_service import (
    FullTreeTriageReportingService,
)
from learning_platform.agentic_ops.reporting.mcp_reporting_model import TraversalConfig


async def _seed_revisioned_book(session: AsyncSession) -> dict[str, str]:
    from learning_platform.infrastructure.persistence.models import (
        BookContentBlockRow,
        BookLearningUnitMappingRow,
        BookRevisionRow,
        BookRow,
        BookSourceDispositionRow,
        BookStructureNodeRow,
        CanonicalDocumentRow,
        LearningUnitRow,
    )
    from learning_platform.infrastructure.persistence.models.processing_run import (
        LearningUnitIdentityRow,
    )
    from learning_platform.infrastructure.persistence.repositories.processing_run import (
        ProcessingRunRepository,
    )
    from learning_platform.models.source_snapshot import canonical_source_snapshot_digest

    document_id = uuid.uuid4()
    document = CanonicalDocumentRow(id=document_id, source="uploads/test.pdf", title="Doc")
    session.add(document)
    await session.flush()

    run_repository = ProcessingRunRepository(session)
    run = await run_repository.create_run(document_id)
    snapshot_digest = canonical_source_snapshot_digest(
        source=document.source,
        source_type=None,
        title=document.title,
        metadata={},
        nodes=[],
    )
    snapshot = await run_repository.create_source_snapshot(
        run.id,
        source=document.source,
        source_type=None,
        title=document.title,
        source_digest=snapshot_digest,
        metadata_json={},
        nodes_json=[],
        source_archive_id="archive-1",
    )

    book = BookRow(id=uuid.uuid4(), document_id=document_id, title="Doc")
    session.add(book)
    await session.flush()

    source_node_id = uuid.uuid4()
    revision = BookRevisionRow(
        id=uuid.uuid4(),
        book_id=book.id,
        source_document_id=document_id,
        processing_run_id=run.id,
        source_snapshot_id=snapshot.id,
        source_snapshot_digest=snapshot_digest,
        source_provenance_version=1,
        revision_number=1,
        revision_fingerprint="a" * 64,
        source_digest="b" * 64,
        source_archive_id="archive-1",
        domain_schema_version="1",
        structural_analyzer_version="1",
        assembler_version="1",
        mapping_version="1",
        normalization_version="1",
        content_transformation_version="1",
        configuration_digest="c" * 64,
        eligible_learning_unit_ids_json=[],
        learning_unit_mapping_digest="d" * 64,
        canonical_source_node_ids_json=[str(source_node_id)],
        validation_report_id=uuid.uuid4(),
        validation_report_json={},
        is_current=True,
    )
    session.add(revision)
    await session.flush()

    root = BookStructureNodeRow(
        id=uuid.uuid4(),
        book_revision_id=revision.id,
        parent_id=None,
        stable_key="book/root",
        node_type="book",
        title="Doc",
        order=0,
        source_node_ids_json=[],
        metadata_json={},
    )
    section = BookStructureNodeRow(
        id=uuid.uuid4(),
        book_revision_id=revision.id,
        parent_id=root.id,
        stable_key="book/section-1",
        node_type="section",
        title="Section 1",
        order=0,
        source_node_ids_json=[str(source_node_id)],
        metadata_json={},
    )
    content = BookContentBlockRow(
        id=uuid.uuid4(),
        book_revision_id=revision.id,
        stable_key="content/1",
        content_type="paragraph",
        payload_json={"type": "paragraph", "text": "Content"},
        metadata_json={},
    )
    source_disposition = BookSourceDispositionRow(
        id=uuid.uuid4(),
        book_revision_id=revision.id,
        source_node_id=source_node_id,
        disposition="included",
        findings_json=[],
    )
    processing_run = await ProcessingRunRepository(session).create_run(document_id)
    learning_unit_id = uuid.uuid4()
    learning_unit = LearningUnitRow(
        id=learning_unit_id,
        document_id=document_id,
        identity_id=learning_unit_id,
        processing_run_id=processing_run.id,
        unit_type="lesson",
        title="Unit",
    )
    session.add(LearningUnitIdentityRow(id=learning_unit_id, document_id=document_id))
    session.add_all([root, section, content, source_disposition, learning_unit])
    await session.flush()
    mapping = BookLearningUnitMappingRow(
        id=uuid.uuid4(),
        book_revision_id=revision.id,
        learning_unit_id=learning_unit.id,
        structure_node_id=section.id,
        content_block_id=None,
        method="explicit",
        evidence_json=[{"kind": "test", "reference": "test"}],
        status="exact",
        candidate_alternatives_json=[],
        findings_json=[],
    )
    session.add(mapping)
    await session.commit()
    return {
        "document_id": document_id.hex,
        "revision_id": revision.id.hex,
        "structure_node_id": section.id.hex,
        "content_block_id": content.id.hex,
    }


async def test_fetch_raises_before_boot_up(graph_session_factory) -> None:
    service = FullTreeTriageReportingService()
    async with graph_session_factory() as session:
        with pytest.raises(RuntimeError, match="graph has not been loaded"):
            await service.fetch_full_tree_context(
                session=session,
                start_table="lp_documents",
                start_ids=["abc"],
            )


async def test_fetch_raises_for_unknown_table(graph_service, graph_session) -> None:
    service = graph_service._full_service
    with pytest.raises(ValueError, match="does not exist in the metadata graph"):
        await service.fetch_full_tree_context(
            session=graph_session,
            start_table="no_such_table",
            start_ids=["abc"],
        )


async def test_downstream_sweep_populates_revisioned_book_graph(
    graph_service, graph_session
) -> None:
    service = graph_service._full_service
    chain = await _seed_revisioned_book(graph_session)

    payload = await service.fetch_full_tree_context(
        session=graph_session,
        start_table="lp_documents",
        start_ids=[chain["document_id"]],
    )

    assert payload["status"] == "completed"
    upstream = payload["upstream_data"]
    downstream = payload["downstream_data"]
    assert upstream == {"lp_documents": upstream["lp_documents"]}
    assert downstream["lp_documents"]["trace_status"] == "populated"
    assert downstream["lp_books"]["trace_status"] == "populated"
    assert downstream["lp_book_revision"]["trace_status"] == "populated"
    assert downstream["lp_book_structure_node"]["row_count"] == 2
    assert downstream["lp_book_content_block"]["row_count"] == 1
    assert downstream["lp_book_source_disposition"]["row_count"] == 1
    assert downstream["lp_book_learning_unit_mapping"]["row_count"] == 1
    assert not {
        "lp_book_chapter",
        "lp_book_lesson",
        "lp_book_page",
        "lp_book_item",
    }.intersection(downstream)


async def test_upstream_sweep_from_revision_content(graph_service, graph_session) -> None:
    service = graph_service._full_service
    chain = await _seed_revisioned_book(graph_session)

    payload = await service.fetch_full_tree_context(
        session=graph_session,
        start_table="lp_book_content_block",
        start_ids=[chain["content_block_id"]],
    )

    upstream = payload["upstream_data"]
    downstream = payload["downstream_data"]
    assert upstream["lp_book_content_block"]["trace_status"] == "populated"
    assert upstream["lp_book_revision"]["trace_status"] == "populated"
    assert upstream["lp_books"]["trace_status"] == "populated"
    assert upstream["lp_documents"]["trace_status"] == "populated"
    assert set(downstream) == {
        "lp_book_content_block",
        "lp_book_content_reference",
        "lp_book_content_source_lineage",
        "lp_book_learning_unit_mapping",
        "lp_book_semantic_relationship",
    }


async def test_allow_list_limits_downstream(graph_service, graph_session) -> None:
    service = graph_service._full_service
    chain = await _seed_revisioned_book(graph_session)

    payload = await service.fetch_full_tree_context(
        session=graph_session,
        start_table="lp_documents",
        start_ids=[chain["document_id"]],
        config=TraversalConfig(allow_list={"lp_documents", "lp_books"}),
    )

    downstream = payload["downstream_data"]
    assert downstream["lp_books"]["trace_status"] == "populated"
    assert downstream["lp_book_revision"]["trace_status"] == "skipped_by_config"
    assert "lp_book_structure_node" not in downstream


async def test_block_list_skips_tables(graph_service, graph_session) -> None:
    service = graph_service._full_service
    chain = await _seed_revisioned_book(graph_session)

    payload = await service.fetch_full_tree_context(
        session=graph_session,
        start_table="lp_documents",
        start_ids=[chain["document_id"]],
        config=TraversalConfig(block_list={"lp_book_content_block"}),
    )

    downstream = payload["downstream_data"]
    assert downstream["lp_books"]["trace_status"] == "populated"
    assert downstream["lp_book_content_block"]["trace_status"] == "skipped_by_config"


async def test_max_depth_limits_traversal(graph_service, graph_session) -> None:
    service = graph_service._full_service
    chain = await _seed_revisioned_book(graph_session)

    payload = await service.fetch_full_tree_context(
        session=graph_session,
        start_table="lp_documents",
        start_ids=[chain["document_id"]],
        config=TraversalConfig(max_depth=0),
    )

    downstream = payload["downstream_data"]
    assert downstream["lp_documents"]["trace_status"] == "populated"
    assert downstream["lp_books"]["trace_status"] == "skipped_by_config"


async def test_empty_start_ids_marks_empty_data(graph_service, graph_session) -> None:
    await _seed_revisioned_book(graph_session)
    payload = await graph_service._full_service.fetch_full_tree_context(
        session=graph_session,
        start_table="lp_documents",
        start_ids=[],
    )

    downstream = payload["downstream_data"]
    assert downstream["lp_documents"]["trace_status"] == "empty_data"
    assert downstream["lp_documents"]["row_count"] == 0


async def test_default_initial_column_used(graph_service, graph_session) -> None:
    chain = await _seed_revisioned_book(graph_session)
    payload = await graph_service._full_service.fetch_full_tree_context(
        session=graph_session,
        start_table="lp_documents",
        start_ids=[chain["document_id"]],
        config=TraversalConfig(default_initial_column="id"),
    )

    downstream = payload["downstream_data"]
    assert downstream["lp_documents"]["queried_with_column"] == "id"
    assert downstream["lp_documents"]["queried_with_values"] == [chain["document_id"]]


async def test_query_mismatch_marks_empty_data(graph_service, graph_session) -> None:
    await _seed_revisioned_book(graph_session)
    payload = await graph_service._full_service.fetch_full_tree_context(
        session=graph_session,
        start_table="lp_documents",
        start_ids=["11111111111111111111111111111111"],
    )

    downstream = payload["downstream_data"]
    assert downstream["lp_documents"]["trace_status"] == "empty_data"
    assert downstream["lp_documents"]["row_count"] == 0
