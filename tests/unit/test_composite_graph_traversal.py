from __future__ import annotations

import networkx as nx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.agentic_ops.reporting.full_triage_reporting_service import (
    FullTreeTriageReportingService,
)


async def _seed_composite_tables(session: AsyncSession) -> None:
    await session.execute(
        text(
            "CREATE TABLE lp_reporting_parent ("
            "id TEXT PRIMARY KEY, revision_id TEXT NOT NULL, "
            "UNIQUE (revision_id, id))"
        )
    )
    await session.execute(
        text(
            "CREATE TABLE lp_reporting_child ("
            "id TEXT PRIMARY KEY, revision_id TEXT NOT NULL, parent_id TEXT NOT NULL, "
            "FOREIGN KEY (revision_id, parent_id) "
            "REFERENCES lp_reporting_parent (revision_id, id))"
        )
    )
    await session.execute(
        text(
            "INSERT INTO lp_reporting_parent (id, revision_id) VALUES "
            "('parent-a', 'revision-a'), ('parent-b', 'revision-b')"
        )
    )
    await session.execute(
        text(
            "INSERT INTO lp_reporting_child (id, revision_id, parent_id) VALUES "
            "('child-a', 'revision-a', 'parent-a'), "
            "('child-wrong-revision', 'revision-b', 'parent-a')"
        )
    )


def _set_composite_graph(service: FullTreeTriageReportingService) -> None:
    graph = nx.DiGraph()
    graph.add_edge(
        "lp_reporting_parent",
        "lp_reporting_child",
        parent_pk=["revision_id", "id"],
        child_fk=["revision_id", "parent_id"],
    )
    service.graph = graph


async def test_downstream_traversal_matches_all_composite_fk_columns(
    graph_service, graph_session
) -> None:
    await _seed_composite_tables(graph_session)
    service = graph_service._full_service
    _set_composite_graph(service)

    payload = await service.fetch_full_tree_context(
        session=graph_session,
        start_table="lp_reporting_parent",
        start_ids=["parent-a"],
    )

    child_data = payload["downstream_data"]["lp_reporting_child"]
    assert child_data["trace_status"] == "populated"
    assert child_data["row_count"] == 1
    assert child_data["queried_with_column"] == "revision_id,parent_id"
    assert child_data["data"][0]["row_data"]["id"] == "child-a"


async def test_upstream_traversal_matches_all_composite_fk_columns(
    graph_service, graph_session
) -> None:
    await _seed_composite_tables(graph_session)
    service = graph_service._full_service
    _set_composite_graph(service)

    payload = await service.fetch_full_tree_context(
        session=graph_session,
        start_table="lp_reporting_child",
        start_ids=["child-a"],
    )

    parent_data = payload["upstream_data"]["lp_reporting_parent"]
    assert parent_data["trace_status"] == "populated"
    assert parent_data["row_count"] == 1
    assert parent_data["queried_with_column"] == "revision_id,id"
    assert parent_data["data"][0]["row_data"]["id"] == "parent-a"
