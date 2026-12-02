"""Repository for knowledge graphs, graph nodes, and graph edges."""

from __future__ import annotations

import json
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.concept import ConceptRow
from learning_platform.infrastructure.persistence.models.knowledge_graph import (
    GraphEdgeRow,
    GraphNodeRow,
    KnowledgeGraphRow,
)
from learning_platform.infrastructure.persistence.models.processing_run import (
    DocumentCurrentRunRow,
)
from learning_platform.infrastructure.persistence.repositories.base import BaseRepository
from learning_platform.models.knowledge_graph import (
    EdgeType,
    GraphEdge,
    GraphNode,
    KnowledgeGraph,
    NodeType,
)


class KnowledgeGraphRepository(BaseRepository[KnowledgeGraphRow]):
    """Persists and retrieves ``KnowledgeGraph`` instances."""

    model_class = KnowledgeGraphRow

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)
        self._node_repo = GraphNodeRepository(session)
        self._edge_repo = GraphEdgeRepository(session)

    async def save_graph(
        self,
        graph: KnowledgeGraph,
        document_id: UUID,
        *,
        processing_run_id: UUID,
    ) -> UUID:
        """Persist one immutable graph per processing run.

        An exact replay is a no-op. Any difference from the full graph already
        stored for this run is rejected before the row set is changed.
        """
        graph = self._unique_graph(graph)
        result = await self._session.execute(
            select(KnowledgeGraphRow).where(
                KnowledgeGraphRow.document_id == document_id,
                KnowledgeGraphRow.processing_run_id == processing_run_id,
            )
        )
        graph_row = result.scalars().first()

        if graph_row is not None:
            stored_graph = await self._find_for_run(document_id, processing_run_id)
            if stored_graph is not None and self._graph_signature(stored_graph) == self._graph_signature(graph):
                return graph_row.id
            raise ValueError(
                f"Conflicting knowledge graph for document {document_id} "
                f"in processing run {processing_run_id}"
            )

        concept_ids_by_semantic: dict[UUID, UUID] = {}
        result = await self._session.execute(
            select(ConceptRow).where(
                ConceptRow.document_id == document_id,
                ConceptRow.processing_run_id == processing_run_id,
            )
        )
        concept_ids_by_semantic = {
            row.semantic_id: row.id for row in result.scalars().all()
        }
        for node in graph.nodes:
            if node.concept_id is not None and node.concept_id not in concept_ids_by_semantic:
                raise ValueError(
                    f"Graph concept node {node.id} references a concept not persisted "
                    f"in processing run {processing_run_id}"
                )
        node_semantic_ids = {node.id for node in graph.nodes}
        for edge in graph.edges:
            if edge.source_id not in node_semantic_ids or edge.target_id not in node_semantic_ids:
                raise ValueError(
                    f"Graph edge {edge.source_id}->{edge.target_id} references a node "
                    "outside the graph"
                )

        graph_row = KnowledgeGraphRow(
            semantic_id=self._semantic_graph_id(document_id),
            document_id=document_id,
            processing_run_id=processing_run_id,
            metadata_json=graph.metadata,
        )
        await self.save(graph_row)

        node_ids_by_semantic = await self._node_repo.upsert_nodes(
            graph.nodes,
            graph_row.id,
            processing_run_id=processing_run_id,
            concept_ids_by_semantic=concept_ids_by_semantic,
        )
        await self._edge_repo.upsert_edges(
            graph.edges,
            graph_row.id,
            processing_run_id=processing_run_id,
            node_ids_by_semantic=node_ids_by_semantic,
        )
        return graph_row.id

    @classmethod
    def _unique_graph(cls, graph: KnowledgeGraph) -> KnowledgeGraph:
        nodes_by_id: dict[UUID, GraphNode] = {}
        for node in graph.nodes:
            prior = nodes_by_id.setdefault(node.id, node)
            if cls._json_signature(prior.model_dump(mode="json")) != cls._json_signature(
                node.model_dump(mode="json")
            ):
                raise ValueError(f"Conflicting graph nodes for semantic ID {node.id}")

        edges_by_semantic: dict[UUID, GraphEdge] = {}
        for edge in graph.edges:
            semantic_id = GraphEdgeRepository._semantic_edge_id(edge)
            prior = edges_by_semantic.setdefault(semantic_id, edge)
            if cls._json_signature(prior.model_dump(mode="json")) != cls._json_signature(
                edge.model_dump(mode="json")
            ):
                raise ValueError(f"Conflicting graph edges for semantic ID {semantic_id}")

        return KnowledgeGraph(
            nodes=list(nodes_by_id.values()),
            edges=list(edges_by_semantic.values()),
            metadata=graph.metadata,
        )

    @classmethod
    def _graph_signature(cls, graph: KnowledgeGraph) -> tuple[object, ...]:
        return (
            cls._json_signature(graph.metadata),
            tuple(
                sorted(cls._json_signature(node.model_dump(mode="json")) for node in graph.nodes)
            ),
            tuple(
                sorted(cls._json_signature(edge.model_dump(mode="json")) for edge in graph.edges)
            ),
        )

    @staticmethod
    def _json_signature(value: object) -> str:
        return json.dumps(value, sort_keys=True, separators=(",", ":"))

    async def find_by_document(
        self,
        document_id: UUID,
    ) -> KnowledgeGraph | None:
        """Load the published graph, or legacy rows when no run is published."""
        return await self._find_for_run(document_id, await self._current_run_id(document_id))

    async def find_by_legacy_document(self, document_id: UUID) -> KnowledgeGraph | None:
        """Load only the legacy null-provenance graph."""
        return await self._find_for_run(document_id, None)

    async def _find_for_run(
        self,
        document_id: UUID,
        processing_run_id: UUID | None,
    ) -> KnowledgeGraph | None:
        stmt = select(KnowledgeGraphRow).where(
            KnowledgeGraphRow.document_id == document_id,
            KnowledgeGraphRow.processing_run_id == processing_run_id,
        )
        result = await self._session.execute(stmt)
        graph_row = result.scalars().first()
        if graph_row is None:
            return None

        concept_ids_by_storage: dict[UUID, UUID] = {}
        if processing_run_id is not None:
            concept_result = await self._session.execute(
                select(ConceptRow).where(
                    ConceptRow.document_id == document_id,
                    ConceptRow.processing_run_id == processing_run_id,
                )
            )
            concept_ids_by_storage = {
                row.id: row.semantic_id for row in concept_result.scalars().all()
            }

        node_rows = await self._node_repo.find_rows_by_graph(
            graph_row.id,
            processing_run_id=processing_run_id,
        )
        semantic_ids_by_storage = {
            row.id: row.semantic_id or row.id for row in node_rows
        }
        nodes = [
            self._node_repo._to_domain(row, concept_ids_by_storage)
            for row in node_rows
        ]
        edges = await self._edge_repo.find_by_graph(
            graph_row.id,
            processing_run_id=processing_run_id,
            semantic_ids_by_storage=semantic_ids_by_storage,
        )
        return KnowledgeGraph(
            nodes=nodes,
            edges=edges,
            metadata=graph_row.metadata_json or {},
        )

    async def find_by_run(self, document_id: UUID, processing_run_id: UUID) -> KnowledgeGraph | None:
        """Load the graph belonging to one processing run."""
        return await self._find_for_run(document_id, processing_run_id)

    async def _current_run_id(self, document_id: UUID) -> UUID | None:
        result = await self._session.execute(
            select(DocumentCurrentRunRow.processing_run_id).where(
                DocumentCurrentRunRow.document_id == document_id
            )
        )
        return result.scalar_one_or_none()

    @staticmethod
    def _semantic_graph_id(document_id: UUID) -> UUID:
        return uuid5(NAMESPACE_URL, f"knowledge-graph:{document_id}")

    async def delete_by_document(self, document_id: UUID) -> int:
        """Compatibility no-op: graph history is append-only."""
        _ = document_id
        return 0


class GraphNodeRepository(BaseRepository[GraphNodeRow]):
    """Persists and retrieves ``GraphNode`` instances."""

    model_class = GraphNodeRow

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def upsert_nodes(
        self,
        nodes: list[GraphNode],
        graph_id: UUID,
        *,
        processing_run_id: UUID,
        concept_ids_by_semantic: dict[UUID, UUID],
    ) -> dict[UUID, UUID]:
        """Insert new nodes or accept exact same-run replays; never update rows."""
        result = await self._session.execute(
            select(GraphNodeRow).where(
                GraphNodeRow.graph_id == graph_id,
                GraphNodeRow.processing_run_id == processing_run_id,
            )
        )
        existing = {row.semantic_id: row for row in result.scalars().all()}

        unique_nodes: dict[UUID, GraphNode] = {}
        for node in nodes:
            previous = unique_nodes.setdefault(node.id, node)
            if KnowledgeGraphRepository._json_signature(
                previous.model_dump(mode="json")
            ) != KnowledgeGraphRepository._json_signature(node.model_dump(mode="json")):
                raise ValueError(f"Conflicting graph nodes for semantic ID {node.id}")

        node_ids_by_semantic: dict[UUID, UUID] = {}
        new_rows: list[GraphNodeRow] = []
        for node in unique_nodes.values():
            row = existing.get(node.id)
            concept_id = node.concept_id
            if concept_id is not None:
                try:
                    concept_id = concept_ids_by_semantic[concept_id]
                except KeyError as exc:
                    raise ValueError(
                        "Graph concept nodes must reference concepts persisted in the same run"
                    ) from exc

            expected = self._node_row_signature(
                node,
                concept_id,
                graph_id=graph_id,
                processing_run_id=processing_run_id,
            )
            if row is not None:
                if self._row_signature(row) != expected:
                    raise ValueError(
                        f"Conflicting graph node {node.id} "
                        f"in processing run {processing_run_id}"
                    )
                node_ids_by_semantic[node.id] = row.id
            else:
                row = GraphNodeRow(
                    id=uuid4(),
                    semantic_id=node.id,
                    graph_id=graph_id,
                    processing_run_id=processing_run_id,
                    node_type=node.node_type.value,
                    label=node.label,
                    unit_id=node.unit_id,
                    concept_id=concept_id,
                    metadata_json=node.metadata,
                )
                new_rows.append(row)
                node_ids_by_semantic[node.id] = row.id
        if new_rows:
            await self.save_all(new_rows)
        return node_ids_by_semantic

    @staticmethod
    def _node_row_signature(
        node: GraphNode,
        concept_id: UUID | None,
        *,
        graph_id: UUID,
        processing_run_id: UUID,
    ) -> tuple[object, ...]:
        return (
            graph_id,
            processing_run_id,
            node.node_type.value,
            node.label,
            node.unit_id,
            concept_id,
            node.metadata,
        )

    @staticmethod
    def _row_signature(row: GraphNodeRow) -> tuple[object, ...]:
        return (
            row.graph_id,
            row.processing_run_id,
            row.node_type,
            row.label,
            row.unit_id,
            row.concept_id,
            row.metadata_json or {},
        )

    async def find_rows_by_graph(
        self,
        graph_id: UUID,
        *,
        processing_run_id: UUID | None,
    ) -> list[GraphNodeRow]:
        stmt = select(GraphNodeRow).where(
            GraphNodeRow.graph_id == graph_id,
            GraphNodeRow.processing_run_id == processing_run_id,
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def delete_by_graph(self, graph_id: UUID) -> None:
        """Compatibility no-op: graph node history is append-only."""
        _ = graph_id

    @staticmethod
    def _to_domain(
        row: GraphNodeRow,
        concept_ids_by_storage: dict[UUID, UUID],
    ) -> GraphNode:
        return GraphNode(
            id=row.semantic_id or row.id,
            node_type=NodeType(row.node_type),
            label=row.label,
            unit_id=row.unit_id,
            concept_id=(
                concept_ids_by_storage.get(row.concept_id, row.concept_id)
                if row.concept_id is not None
                else None
            ),
            metadata=row.metadata_json or {},
        )


class GraphEdgeRepository(BaseRepository[GraphEdgeRow]):
    """Persists and retrieves ``GraphEdge`` instances."""

    model_class = GraphEdgeRow

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def upsert_edges(
        self,
        edges: list[GraphEdge],
        graph_id: UUID,
        *,
        processing_run_id: UUID,
        node_ids_by_semantic: dict[UUID, UUID],
    ) -> None:
        """Insert new edges or accept exact same-run replays; never update rows."""
        unique_edges: dict[UUID, GraphEdge] = {}
        for edge in edges:
            semantic_id = self._semantic_edge_id(edge)
            previous = unique_edges.setdefault(semantic_id, edge)
            if KnowledgeGraphRepository._json_signature(
                previous.model_dump(mode="json")
            ) != KnowledgeGraphRepository._json_signature(edge.model_dump(mode="json")):
                raise ValueError(f"Conflicting graph edges for semantic ID {semantic_id}")

        result = await self._session.execute(
            select(GraphEdgeRow).where(
                GraphEdgeRow.graph_id == graph_id,
                GraphEdgeRow.processing_run_id == processing_run_id,
            )
        )
        existing = {row.semantic_id: row for row in result.scalars().all()}
        new_rows: list[GraphEdgeRow] = []
        for semantic_id, edge in unique_edges.items():
            source_id = node_ids_by_semantic.get(edge.source_id)
            target_id = node_ids_by_semantic.get(edge.target_id)
            if source_id is None or target_id is None:
                raise ValueError("Graph edges must reference nodes persisted in the same run")

            row = existing.get(semantic_id)
            expected = self._edge_row_signature(
                edge,
                source_id,
                target_id,
                graph_id=graph_id,
                processing_run_id=processing_run_id,
            )
            if row is None:
                new_rows.append(
                    GraphEdgeRow(
                        semantic_id=semantic_id,
                        graph_id=graph_id,
                        processing_run_id=processing_run_id,
                        source_node_id=source_id,
                        target_node_id=target_id,
                        edge_type=edge.edge_type.value,
                        weight=edge.weight,
                        metadata_json=edge.metadata,
                    )
                )
            elif self._row_signature(row) != expected:
                raise ValueError(
                    f"Conflicting graph edge {semantic_id} "
                    f"in processing run {processing_run_id}"
                )
        if new_rows:
            await self.save_all(new_rows)

    @staticmethod
    def _edge_row_signature(
        edge: GraphEdge,
        source_id: UUID,
        target_id: UUID,
        *,
        graph_id: UUID,
        processing_run_id: UUID,
    ) -> tuple[object, ...]:
        return (
            graph_id,
            processing_run_id,
            source_id,
            target_id,
            edge.edge_type.value,
            edge.weight,
            edge.metadata,
        )

    @staticmethod
    def _row_signature(row: GraphEdgeRow) -> tuple[object, ...]:
        return (
            row.graph_id,
            row.processing_run_id,
            row.source_node_id,
            row.target_node_id,
            row.edge_type,
            row.weight,
            row.metadata_json or {},
        )

    @staticmethod
    def _semantic_edge_id(edge: GraphEdge) -> UUID:
        return uuid5(
            NAMESPACE_URL,
            f"graph-edge:{edge.source_id}:{edge.edge_type.value}:{edge.target_id}",
        )

    async def find_by_graph(
        self,
        graph_id: UUID,
        *,
        processing_run_id: UUID | None,
        semantic_ids_by_storage: dict[UUID, UUID],
    ) -> list[GraphEdge]:
        stmt = select(GraphEdgeRow).where(
            GraphEdgeRow.graph_id == graph_id,
            GraphEdgeRow.processing_run_id == processing_run_id,
        )
        result = await self._session.execute(stmt)
        return [
            self._to_domain(row, semantic_ids_by_storage)
            for row in result.scalars().all()
        ]

    async def delete_by_graph(self, graph_id: UUID) -> None:
        """Compatibility no-op: graph edge history is append-only."""
        _ = graph_id

    @staticmethod
    def _to_domain(
        row: GraphEdgeRow,
        semantic_ids_by_storage: dict[UUID, UUID],
    ) -> GraphEdge:
        return GraphEdge(
            source_id=semantic_ids_by_storage.get(row.source_node_id, row.source_node_id),
            target_id=semantic_ids_by_storage.get(row.target_node_id, row.target_node_id),
            edge_type=EdgeType(row.edge_type),
            weight=row.weight,
            metadata=row.metadata_json or {},
        )
