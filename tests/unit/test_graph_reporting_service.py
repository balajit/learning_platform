"""Tests for the graph-backed ``GraphReportService`` reporting contract."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.agentic_ops.contracts.mcp import ForeignKeyGap, ReportScope
from learning_platform.agentic_ops.reporting.mcp_reporting_model import (
    DataRow,
    TableData,
)
from learning_platform.agentic_ops.reporting.scope import ScopeSeed


async def _seed_doc_chain(session: AsyncSession) -> dict[str, Any]:
    """Insert one document with a current revision and related semantic rows."""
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

    doc_uuid = uuid.uuid4()
    document = CanonicalDocumentRow(id=doc_uuid, source="uploads/test.pdf", title="Doc")
    session.add(document)
    await session.flush()

    book = BookRow(id=uuid.uuid4(), document_id=doc_uuid, title="Doc")
    session.add(book)
    await session.flush()

    source_node_id = uuid.uuid4()
    revision = BookRevisionRow(
        id=uuid.uuid4(),
        book_id=book.id,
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
        stable_key="book/root",
        node_type="book",
        title="Doc",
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
    processing_run = await ProcessingRunRepository(session).create_run(doc_uuid)
    learning_unit_id = uuid.uuid4()
    learning_unit = LearningUnitRow(
        id=learning_unit_id,
        document_id=doc_uuid,
        identity_id=learning_unit_id,
        processing_run_id=processing_run.id,
        unit_type="lesson",
        title="Unit",
    )
    session.add(LearningUnitIdentityRow(id=learning_unit_id, document_id=doc_uuid))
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
        "document_id": doc_uuid,
        "document_id_hex": doc_uuid.hex,
        "book_id": book.id,
        "revision_id": revision.id,
        "structure_node_id": section.id,
        "content_block_id": content.id,
        "source_disposition_id": source_disposition.id,
        "mapping_id": mapping.id,
    }


async def test_global_scope_report_full_contract(graph_service, graph_session) -> None:
    await _seed_doc_chain(graph_session)

    page = await graph_service.report_all_entries(
        scope=ReportScope(kind="global"),
        cursor=None,
        page_size=100,
        include_rows=False,
    )

    assert page.report_id == "triage-report:global"
    assert page.next_cursor is None
    assert page.missing_entry_tables == []

    tables = {table.table_name: table for table in page.tables}
    assert "lp_documents" in tables
    assert tables["lp_documents"].row_count == 1
    assert tables["lp_books"].row_count == 1
    assert tables["lp_book_revision"].row_count == 1
    assert tables["lp_book_structure_node"].row_count == 2
    assert tables["lp_book_content_block"].row_count == 1
    assert tables["lp_book_source_disposition"].row_count == 1
    assert tables["lp_book_learning_unit_mapping"].row_count == 1
    assert not {
        "lp_book_chapter",
        "lp_book_lesson",
        "lp_book_page",
        "lp_book_item",
    }.intersection(tables)
    assert all(not table.is_expected_non_empty for table in page.tables)


async def test_global_scope_missing_entries_empty_database(graph_service, graph_session) -> None:
    _ = graph_session
    missing = await graph_service.report_missing_entries(scope=ReportScope(kind="global"))
    assert missing == []


async def test_course_scope_missing_entry_when_course_empty(graph_service, graph_session) -> None:
    _ = graph_session
    missing = await graph_service.report_missing_entries(
        scope=ReportScope(kind="course", course_id=1)
    )
    assert [entry.table_name for entry in missing] == ["lp_courses"]
    assert missing[0].severity == "warning"
    assert missing[0].expected_rule == "table_non_empty"
    assert missing[0].observed_row_count == 0


async def test_document_scope_missing_entry_when_document_empty(
    graph_service, graph_session
) -> None:
    _ = graph_session
    missing = await graph_service.report_missing_entries(
        scope=ReportScope(kind="document", document_id="missing-doc")
    )
    assert [entry.table_name for entry in missing] == ["lp_documents"]
    assert missing[0].severity == "warning"


async def test_document_scope_report_with_matching_document(graph_service, graph_session) -> None:
    chain = await _seed_doc_chain(graph_session)

    page = await graph_service.report_all_entries(
        scope=ReportScope(kind="document", document_id=chain["document_id_hex"]),
        cursor=None,
        page_size=100,
        include_rows=False,
    )

    assert page.report_id == f"triage-report:document:{chain['document_id_hex']}"
    tables = {table.table_name: table for table in page.tables}
    assert tables["lp_documents"].row_count == 1
    lp_documents = next(table for table in page.tables if table.table_name == "lp_documents")
    assert lp_documents.is_expected_non_empty is True


async def test_report_all_entries_paginates_tables(graph_service, graph_session) -> None:
    await _seed_doc_chain(graph_session)

    collected: dict[str, int] = {}
    cursor: str | None = None
    page_index = 0
    while True:
        page = await graph_service.report_all_entries(
            scope=ReportScope(kind="global"),
            cursor=cursor,
            page_size=3,
            include_rows=False,
        )
        page_index += 1
        for table in page.tables:
            collected[table.table_name] = page_index
        if page.next_cursor is None:
            break
        cursor = page.next_cursor
        root_count = len(graph_service._full_service.graph.nodes)
        assert page_index <= max(1, (root_count + 2) // 3)

    assert len(collected) >= 5
    assert "lp_documents" in collected


async def test_report_all_entries_rejects_out_of_range_cursor(
    graph_service, graph_session
) -> None:
    await _seed_doc_chain(graph_session)
    with pytest.raises(ValueError, match="Cursor is out of range"):
        await graph_service.report_all_entries(
            scope=ReportScope(kind="global"),
            cursor="999",
            page_size=100,
            include_rows=False,
        )


async def test_report_all_entries_rejects_invalid_cursor(graph_service) -> None:
    with pytest.raises(ValueError, match="Invalid cursor"):
        await graph_service.report_all_entries(
            scope=ReportScope(kind="global"),
            cursor="abc",
            page_size=100,
            include_rows=False,
        )


async def test_report_all_entries_rejects_negative_cursor(graph_service) -> None:
    with pytest.raises(ValueError, match="Cursor must be >= 0"):
        await graph_service.report_all_entries(
            scope=ReportScope(kind="global"),
            cursor="-1",
            page_size=100,
            include_rows=False,
        )


async def test_report_all_entries_include_rows_samples(graph_service, graph_session) -> None:
    chain = await _seed_doc_chain(graph_session)

    page = await graph_service.report_all_entries(
        scope=ReportScope(kind="document", document_id=chain["document_id_hex"]),
        cursor=None,
        page_size=100,
        include_rows=True,
    )

    tables = {table.table_name: table for table in page.tables}
    assert len(tables["lp_documents"].rows) == 1
    assert tables["lp_documents"].rows[0].row_data["id"] == chain["document_id_hex"]


async def test_report_table_page_rows_and_pagination(graph_service, graph_session) -> None:
    await _seed_doc_chain(graph_session)

    first = await graph_service.report_table_page(
        scope=ReportScope(kind="global"),
        table_name="lp_book_content_block",
        cursor=None,
        page_size=500,
    )

    assert first["table_name"] == "lp_book_content_block"
    assert first["row_count"] == 1
    assert first["next_cursor"] is None
    assert len(first["rows"]) == 1
    assert first["rows"][0]["row_data"]["stable_key"] == "content/1"


async def test_report_table_page_rejects_unknown_table(graph_service) -> None:
    with pytest.raises(ValueError, match="not in the reachable report scope"):
        await graph_service.report_table_page(
            scope=ReportScope(kind="global"),
            table_name="no_such_table",
            cursor=None,
            page_size=100,
        )


async def test_required_column_stats_derived_from_edges(graph_service, graph_session) -> None:
    chain = await _seed_doc_chain(graph_session)
    _ = chain

    page = await graph_service.report_all_entries(
        scope=ReportScope(kind="global"),
        cursor=None,
        page_size=100,
        include_rows=False,
    )

    tables = {table.table_name: table for table in page.tables}
    structure_stats = {
        stat.column_name: stat for stat in tables["lp_book_structure_node"].required_column_stats
    }
    assert "book_revision_id" in structure_stats
    assert structure_stats["book_revision_id"].required is True
    assert structure_stats["book_revision_id"].null_count == 0
    assert "parent_id" in structure_stats
    assert "id" in structure_stats


async def test_foreign_key_gaps_detect_orphaned_child(graph_service, graph_session) -> None:
    chain = await _seed_doc_chain(graph_session)
    _ = chain

    merged: dict[str, TableData] = {
        "lp_book_revision": TableData(
            name="lp_book_revision",
            trace_status="populated",
            queried_with_column="id",
            queried_with_values=[],
            row_count=1,
            data=[DataRow(row_data={"id": "aaa"})],
        ),
        "lp_book_structure_node": TableData(
            name="lp_book_structure_node",
            trace_status="populated",
            queried_with_column="book_revision_id",
            queried_with_values=[],
            row_count=2,
            data=[
                DataRow(row_data={"id": "n1", "book_revision_id": "aaa"}),
                DataRow(row_data={"id": "n2", "book_revision_id": "orphan-000"}),
            ],
        ),
    }

    gaps = graph_service._foreign_key_gaps(
        table_name="lp_book_structure_node",
        merged=merged,
    )

    assert gaps == [
        ForeignKeyGap(
            relation_name="lp_book_revision.id -> lp_book_structure_node.book_revision_id",
            child_table="lp_book_structure_node",
            parent_table="lp_book_revision",
            orphan_count=1,
            sample_orphans=[{"book_revision_id": "orphan-000"}],
        )
    ]


async def test_foreign_key_gaps_empty_for_clean_data(graph_service, graph_session) -> None:
    chain = await _seed_doc_chain(graph_session)
    _ = chain

    merged: dict[str, TableData] = {
        "lp_book_revision": TableData(
            name="lp_book_revision",
            trace_status="populated",
            queried_with_column="id",
            queried_with_values=[],
            row_count=1,
            data=[DataRow(row_data={"id": "aaa"})],
        ),
        "lp_book_structure_node": TableData(
            name="lp_book_structure_node",
            trace_status="populated",
            queried_with_column="book_revision_id",
            queried_with_values=[],
            row_count=1,
            data=[DataRow(row_data={"id": "n1", "book_revision_id": "aaa"})],
        ),
    }

    gaps = graph_service._foreign_key_gaps(
        table_name="lp_book_structure_node",
        merged=merged,
    )
    assert gaps == []


async def test_scope_resolver_document_seed(graph_service, graph_session) -> None:
    chain = await _seed_doc_chain(graph_session)

    seeds = await graph_service._scope_resolver.resolve(
        session=graph_session,
        scope=ReportScope(kind="document", document_id=chain["document_id_hex"]),
        graph=graph_service._full_service.graph,
    )

    assert seeds == [
        ScopeSeed(
            start_table="lp_documents",
            start_column="id",
            start_ids=[chain["document_id_hex"]],
        )
    ]


async def test_scope_resolver_course_seed(graph_service, graph_session) -> None:
    seeds = await graph_service._scope_resolver.resolve(
        session=graph_session,
        scope=ReportScope(kind="course", course_id=7),
        graph=graph_service._full_service.graph,
    )

    assert seeds == [ScopeSeed(start_table="lp_courses", start_column="id", start_ids=[7])]


async def test_scope_resolver_global_seeds_root_tables(graph_service, graph_session) -> None:
    seeds = await graph_service._scope_resolver.resolve(
        session=graph_session,
        scope=ReportScope(kind="global"),
        graph=graph_service._full_service.graph,
    )

    start_tables = {seed.start_table for seed in seeds}
    # Roots have no incoming lp_ edges.
    assert "lp_documents" in start_tables
    assert "lp_principal" in start_tables
    assert "lp_courses" not in start_tables
    # DocumentProcess is now a child of ProcessingRun through its provenance FK.
    assert "lp_document_process" not in start_tables
    from learning_platform.infrastructure.persistence.models import Base

    for seed in seeds:
        assert seed.start_column in Base.metadata.tables[seed.start_table].columns


async def test_fetch_full_tree_context_passthrough(graph_service, graph_session) -> None:
    chain = await _seed_doc_chain(graph_session)

    payload = await graph_service.fetch_full_tree_context(
        start_table="lp_documents",
        start_ids=[chain["document_id_hex"]],
    )

    assert payload["status"] == "completed"
    assert payload["start_node"] == "lp_documents"
    assert payload["downstream_data"]["lp_book_learning_unit_mapping"]["row_count"] == 1
