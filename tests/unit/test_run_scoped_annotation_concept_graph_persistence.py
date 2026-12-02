"""SQLite coverage for append-only, processing-run-scoped derived artifacts."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.annotation import AnnotationRow
from learning_platform.infrastructure.persistence.models.concept import (
    ConceptRelationshipRow,
    ConceptRow,
)
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.knowledge_graph import (
    GraphEdgeRow,
    GraphNodeRow,
    KnowledgeGraphRow,
)
from learning_platform.infrastructure.persistence.models.processing_run import (
    DocumentCurrentRunRow,
    DocumentProcessingRunRow,
)
from learning_platform.infrastructure.persistence.repositories.annotation import (
    AnnotationRepository,
)
from learning_platform.infrastructure.persistence.repositories.concept import ConceptRepository
from learning_platform.infrastructure.persistence.repositories.knowledge_graph import (
    KnowledgeGraphRepository,
)
from learning_platform.models.annotation import DefinitionAnnotation
from learning_platform.models.concept import (
    Concept,
    ConceptCategory,
    ConceptMap,
    ConceptRelationship,
    RelationType,
)
from learning_platform.models.knowledge_graph import (
    EdgeType,
    GraphEdge,
    GraphNode,
    KnowledgeGraph,
    NodeType,
)


@pytest.fixture
async def session_factory():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def enable_foreign_keys(connection, _record) -> None:
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    yield factory
    await engine.dispose()


async def _seed_document_and_runs(
    session: AsyncSession,
) -> tuple[UUID, UUID, UUID]:
    document_id = uuid4()
    run_ids = (uuid4(), uuid4())
    session.add(
        CanonicalDocumentRow(
            id=document_id,
            source="synthetic source",
            title="Synthetic document",
        )
    )
    for sequence, run_id in enumerate(run_ids, start=1):
        session.add(
            DocumentProcessingRunRow(
                id=run_id,
                document_id=document_id,
                run_sequence=sequence,
                status="running",
                provenance_json={"fixture": True},
                detail_json={},
            )
        )
    await session.flush()
    return document_id, run_ids[0], run_ids[1]


async def _seed_legacy_artifacts(
    session: AsyncSession,
    document_id: UUID,
    annotation: DefinitionAnnotation,
    concept_map: ConceptMap,
    graph: KnowledgeGraph,
) -> None:
    payload = annotation.model_dump(mode="json")
    for field in ("id", "type", "node_id", "confidence", "detector"):
        payload.pop(field, None)
    session.add(
        AnnotationRow(
            id=annotation.id,
            semantic_id=annotation.id,
            document_id=document_id,
            processing_run_id=None,
            type=annotation.type,
            node_id=annotation.node_id,
            confidence=annotation.confidence,
            detector=annotation.detector,
            payload=payload,
        )
    )
    for concept in concept_map.concepts:
        session.add(
            ConceptRow(
                id=concept.id,
                semantic_id=concept.id,
                document_id=document_id,
                processing_run_id=None,
                name=concept.name,
                category=concept.category.value,
                importance=concept.importance,
                mention_count=concept.mention_count,
                aliases_json=concept.aliases,
                source_node_ids_json=[str(uid) for uid in concept.source_node_ids],
                source_unit_ids_json=[str(uid) for uid in concept.source_unit_ids],
                metadata_json=concept.metadata,
            )
        )
    await session.flush()
    for relationship in concept_map.relationships:
        session.add(
            ConceptRelationshipRow(
                id=uuid4(),
                semantic_id=uuid4(),
                document_id=document_id,
                processing_run_id=None,
                source_concept_id=relationship.source_id,
                target_concept_id=relationship.target_id,
                relation_type=relationship.relation_type.value,
                weight=relationship.weight,
                metadata_json=relationship.metadata,
            )
        )

    graph_row_id = uuid4()
    session.add(
        KnowledgeGraphRow(
            id=graph_row_id,
            semantic_id=uuid4(),
            document_id=document_id,
            processing_run_id=None,
            metadata_json=graph.metadata,
        )
    )
    await session.flush()
    for node in graph.nodes:
        session.add(
            GraphNodeRow(
                id=node.id,
                semantic_id=node.id,
                graph_id=graph_row_id,
                processing_run_id=None,
                node_type=node.node_type.value,
                label=node.label,
                unit_id=node.unit_id,
                concept_id=node.concept_id,
                metadata_json=node.metadata,
            )
        )
    await session.flush()
    for edge in graph.edges:
        session.add(
            GraphEdgeRow(
                id=uuid4(),
                semantic_id=uuid4(),
                graph_id=graph_row_id,
                processing_run_id=None,
                source_node_id=edge.source_id,
                target_node_id=edge.target_id,
                edge_type=edge.edge_type.value,
                weight=edge.weight,
                metadata_json=edge.metadata,
            )
        )
    await session.flush()


def _annotation(semantic_id: UUID, node_id: UUID, revision: str) -> DefinitionAnnotation:
    return DefinitionAnnotation(
        id=semantic_id,
        node_id=node_id,
        term="shared term",
        definition_text=f"definition {revision}",
        detector="fixture",
    )


def _concept_map(first_id: UUID, second_id: UUID, revision: str) -> ConceptMap:
    first = Concept(
        id=first_id,
        name=f"Shared concept {revision}",
        category=ConceptCategory.CONCEPT,
        metadata={"revision": revision},
    )
    second = Concept(
        id=second_id,
        name="Shared related concept",
        category=ConceptCategory.SKILL,
    )
    return ConceptMap(
        concepts=[first, second],
        relationships=[
            ConceptRelationship(
                source_id=first_id,
                target_id=second_id,
                relation_type=RelationType.PREREQUISITE,
                weight=0.5 if revision == "one" else 0.9,
                metadata={"revision": revision},
            )
        ],
    )


def _graph(
    first_id: UUID,
    second_id: UUID,
    concept_id: UUID,
    revision: str,
) -> KnowledgeGraph:
    first = GraphNode(
        id=first_id,
        node_type=NodeType.UNIT,
        label=f"Shared unit {revision}",
    )
    second = GraphNode(
        id=second_id,
        node_type=NodeType.CONCEPT,
        label="Shared graph concept",
        concept_id=concept_id,
    )
    return KnowledgeGraph(
        nodes=[first, second],
        edges=[
            GraphEdge(
                source_id=first_id,
                target_id=second_id,
                edge_type=EdgeType.REFERENCES,
                weight=0.4 if revision == "one" else 0.8,
                metadata={"revision": revision},
            )
        ],
        metadata={"revision": revision},
    )


@pytest.mark.asyncio
async def test_two_run_versions_are_idempotent_and_retrievable_without_touching_legacy(
    session_factory,
) -> None:
    async with session_factory() as session:
        document_id, first_run_id, second_run_id = await _seed_document_and_runs(session)
        annotation_id, annotation_node_id = uuid4(), uuid4()
        concept_ids = (uuid4(), uuid4())
        node_ids = (uuid4(), uuid4())

        annotations = AnnotationRepository(session)
        concepts = ConceptRepository(session)
        graphs = KnowledgeGraphRepository(session)

        # A null-provenance row predating run tracking remains independently addressable.
        legacy_annotation = _annotation(annotation_id, annotation_node_id, "legacy")
        legacy_concepts = _concept_map(*concept_ids, "legacy")
        legacy_graph = _graph(*node_ids, concept_ids[0], "legacy")
        await _seed_legacy_artifacts(
            session,
            document_id,
            legacy_annotation,
            legacy_concepts,
            legacy_graph,
        )

        first_annotation = _annotation(annotation_id, annotation_node_id, "one")
        first_map = _concept_map(*concept_ids, "one")
        first_graph = _graph(*node_ids, concept_ids[0], "one")
        second_annotation = _annotation(annotation_id, annotation_node_id, "two")
        second_map = _concept_map(*concept_ids, "two")
        second_graph = _graph(*node_ids, concept_ids[0], "two")

        for run_id, annotation, concept_map, graph in (
            (first_run_id, first_annotation, first_map, first_graph),
            (second_run_id, second_annotation, second_map, second_graph),
        ):
            await annotations.save_all_annotations(
                [annotation], document_id, processing_run_id=run_id
            )
            await concepts.save_concept_map(
                concept_map, document_id, processing_run_id=run_id
            )
            graph_id = await graphs.save_graph(
                graph, document_id, processing_run_id=run_id
            )

            # Exact same-run replays are no-ops, not duplicates or updates.
            await annotations.save_all_annotations(
                [annotation], document_id, processing_run_id=run_id
            )
            await concepts.save_concept_map(
                concept_map, document_id, processing_run_id=run_id
            )
            repeated_graph_id = await graphs.save_graph(
                graph, document_id, processing_run_id=run_id
            )
            assert repeated_graph_id == graph_id

        annotation_rows = (
            await session.execute(
                select(AnnotationRow).where(AnnotationRow.document_id == document_id)
            )
        ).scalars().all()
        assert len(annotation_rows) == 3
        assert len({row.id for row in annotation_rows}) == 3
        assert len({row.semantic_id for row in annotation_rows if row.semantic_id}) == 1

        concept_rows = (
            await session.execute(
                select(ConceptRow).where(
                    ConceptRow.document_id == document_id,
                    ConceptRow.semantic_id.in_(concept_ids),
                )
            )
        ).scalars().all()
        assert len(concept_rows) == 6
        storage_ids_by_run = {
            run_id: {
                row.semantic_id: row.id
                for row in concept_rows
                if row.processing_run_id == run_id
            }
            for run_id in (first_run_id, second_run_id)
        }
        assert storage_ids_by_run[first_run_id] != storage_ids_by_run[second_run_id]

        relationship_rows = (
            await session.execute(
                select(ConceptRelationshipRow).where(
                    ConceptRelationshipRow.document_id == document_id
                )
            )
        ).scalars().all()
        assert len(relationship_rows) == 3
        for run_id in (first_run_id, second_run_id):
            row = next(item for item in relationship_rows if item.processing_run_id == run_id)
            assert row.source_concept_id == storage_ids_by_run[run_id][concept_ids[0]]
            assert row.target_concept_id == storage_ids_by_run[run_id][concept_ids[1]]

        graph_rows = (
            await session.execute(
                select(KnowledgeGraphRow).where(
                    KnowledgeGraphRow.document_id == document_id
                )
            )
        ).scalars().all()
        assert len(graph_rows) == 3
        graph_by_run = {
            row.processing_run_id: row for row in graph_rows if row.processing_run_id
        }
        assert graph_by_run[first_run_id].id != graph_by_run[second_run_id].id

        node_rows = (
            await session.execute(
                select(GraphNodeRow).where(GraphNodeRow.graph_id.in_([r.id for r in graph_rows]))
            )
        ).scalars().all()
        assert len(node_rows) == 6
        for run_id in (first_run_id, second_run_id):
            current_nodes = [row for row in node_rows if row.processing_run_id == run_id]
            assert len(current_nodes) == 2
            assert {row.semantic_id for row in current_nodes} == set(node_ids)

        edge_rows = (
            await session.execute(
                select(GraphEdgeRow).where(GraphEdgeRow.graph_id.in_([r.id for r in graph_rows]))
            )
        ).scalars().all()
        assert len(edge_rows) == 3
        for run_id in (first_run_id, second_run_id):
            graph_row = graph_by_run[run_id]
            current_nodes = {
                row.semantic_id: row.id
                for row in node_rows
                if row.graph_id == graph_row.id
            }
            current_edge = next(row for row in edge_rows if row.processing_run_id == run_id)
            assert current_edge.source_node_id == current_nodes[node_ids[0]]
            assert current_edge.target_node_id == current_nodes[node_ids[1]]

        for run_id, revision in ((first_run_id, "one"), (second_run_id, "two")):
            run_annotations = await annotations.find_by_run(document_id, run_id)
            assert len(run_annotations) == 1
            assert run_annotations[0].id == annotation_id
            assert run_annotations[0].definition_text == f"definition {revision}"

            run_concepts = await concepts.find_by_run(document_id, run_id)
            concepts_by_id = {concept.id: concept for concept in run_concepts.concepts}
            assert set(concepts_by_id) == set(concept_ids)
            assert concepts_by_id[concept_ids[0]].name == f"Shared concept {revision}"
            assert len(run_concepts.relationships) == 1
            assert run_concepts.relationships[0].source_id == concept_ids[0]
            assert run_concepts.relationships[0].target_id == concept_ids[1]
            assert run_concepts.relationships[0].weight == (
                0.5 if revision == "one" else 0.9
            )
            assert run_concepts.relationships[0].metadata == {"revision": revision}

            run_graph = await graphs.find_by_run(document_id, run_id)
            assert run_graph is not None
            nodes_by_id = {node.id: node for node in run_graph.nodes}
            assert set(nodes_by_id) == set(node_ids)
            assert nodes_by_id[node_ids[0]].label == f"Shared unit {revision}"
            assert nodes_by_id[node_ids[1]].concept_id == concept_ids[0]
            assert len(run_graph.edges) == 1
            assert run_graph.edges[0].source_id == node_ids[0]
            assert run_graph.edges[0].target_id == node_ids[1]
            assert run_graph.edges[0].edge_type == EdgeType.REFERENCES
            assert run_graph.edges[0].weight == (0.4 if revision == "one" else 0.8)
            assert run_graph.edges[0].metadata == {"revision": revision}

        # With no current pointer, document reads remain legacy-only even though
        # both historical runs already have rows.
        legacy_annotations = await annotations.find_by_document(document_id)
        assert len(legacy_annotations) == 1
        assert legacy_annotations[0].definition_text == "definition legacy"
        legacy_map = await concepts.find_by_document(document_id)
        assert len(legacy_map.concepts) == 2
        legacy_concepts_by_id = {concept.id: concept for concept in legacy_map.concepts}
        assert legacy_concepts_by_id[concept_ids[0]].name == "Shared concept legacy"
        legacy_loaded_graph = await graphs.find_by_document(document_id)
        assert legacy_loaded_graph is not None
        assert legacy_loaded_graph.metadata == {"revision": "legacy"}

        # Publishing a run switches document-level reads to that exact run;
        # explicit history APIs above continue to address either run.
        session.add(
            DocumentCurrentRunRow(
                document_id=document_id,
                processing_run_id=second_run_id,
            )
        )
        await session.flush()
        current_annotations = await annotations.find_by_document(document_id)
        assert len(current_annotations) == 1
        assert current_annotations[0].definition_text == "definition two"
        current_map = await concepts.find_by_document(document_id)
        assert len(current_map.concepts) == 2
        current_concepts_by_id = {concept.id: concept for concept in current_map.concepts}
        assert current_concepts_by_id[concept_ids[0]].name == "Shared concept two"
        assert len(current_map.relationships) == 1
        current_graph = await graphs.find_by_document(document_id)
        assert current_graph is not None
        assert current_graph.metadata == {"revision": "two"}
        assert len(current_graph.nodes) == 2
        assert len(current_graph.edges) == 1
        assert {node.id for node in current_graph.nodes} == set(node_ids)

        # Existing cleanup entry points are safe no-ops; no run or legacy history is removed.
        assert await annotations.delete_by_document(document_id) == 0
        assert await concepts.delete_map_by_document(document_id) is None
        assert await graphs.delete_by_document(document_id) == 0
        assert len(
            (
                await session.execute(
                    select(AnnotationRow).where(AnnotationRow.document_id == document_id)
                )
            ).scalars().all()
        ) == 3
        for model in (
            ConceptRow,
            ConceptRelationshipRow,
            KnowledgeGraphRow,
            GraphNodeRow,
            GraphEdgeRow,
        ):
            rows = (
                await session.execute(
                    select(model).where(model.document_id == document_id)
                    if model is not GraphNodeRow and model is not GraphEdgeRow
                    else select(model).where(
                        model.graph_id.in_([graph.id for graph in graph_rows])
                    )
                )
            ).scalars().all()
            expected_counts = {
                ConceptRow: 6,
                ConceptRelationshipRow: 3,
                KnowledgeGraphRow: 3,
                GraphNodeRow: 6,
                GraphEdgeRow: 3,
            }
            assert len(rows) == expected_counts[model]


@pytest.mark.asyncio
async def test_conflicting_annotation_replay_raises_without_inserting_or_mutating(
    session_factory,
) -> None:
    async with session_factory() as session:
        document_id, run_id, _ = await _seed_document_and_runs(session)
        repository = AnnotationRepository(session)
        annotation_id, node_id = uuid4(), uuid4()
        original = _annotation(annotation_id, node_id, "original")
        await repository.save_annotation(original, document_id, processing_run_id=run_id)

        extra = _annotation(uuid4(), uuid4(), "new")
        conflict = _annotation(annotation_id, node_id, "changed")
        with pytest.raises(ValueError, match="Conflicting annotation payload"):
            await repository.save_all_annotations(
                [extra, conflict], document_id, processing_run_id=run_id
            )

        rows = (
            await session.execute(
                select(AnnotationRow).where(
                    AnnotationRow.document_id == document_id,
                    AnnotationRow.processing_run_id == run_id,
                )
            )
        ).scalars().all()
        assert len(rows) == 1
        persisted = await repository.find_by_run(document_id, run_id)
        assert len(persisted) == 1
        assert persisted[0].id == annotation_id
        assert persisted[0].definition_text == "definition original"


@pytest.mark.asyncio
async def test_conflicting_concept_replay_is_rejected_before_other_concepts_are_inserted(
    session_factory,
) -> None:
    async with session_factory() as session:
        document_id, run_id, _ = await _seed_document_and_runs(session)
        repository = ConceptRepository(session)
        concept_ids = (uuid4(), uuid4())
        original = _concept_map(*concept_ids, "original")
        await repository.save_concept_map(
            original, document_id, processing_run_id=run_id
        )

        conflict = _concept_map(*concept_ids, "changed")
        conflict.concepts.append(
            Concept(
                id=uuid4(),
                name="Must not be inserted",
                category=ConceptCategory.FACT,
            )
        )
        with pytest.raises(ValueError, match="Conflicting concept payload"):
            await repository.save_concept_map(
                conflict, document_id, processing_run_id=run_id
            )

        concept_rows = (
            await session.execute(
                select(ConceptRow).where(
                    ConceptRow.document_id == document_id,
                    ConceptRow.processing_run_id == run_id,
                )
            )
        ).scalars().all()
        relationship_rows = (
            await session.execute(
                select(ConceptRelationshipRow).where(
                    ConceptRelationshipRow.document_id == document_id,
                    ConceptRelationshipRow.processing_run_id == run_id,
                )
            )
        ).scalars().all()
        assert len(concept_rows) == 2
        assert len(relationship_rows) == 1
        persisted = await repository.find_by_run(document_id, run_id)
        concepts_by_id = {concept.id: concept for concept in persisted.concepts}
        assert concepts_by_id[concept_ids[0]].name == "Shared concept original"


@pytest.mark.asyncio
async def test_conflicting_relationship_replay_raises_without_mutating_rows(
    session_factory,
) -> None:
    async with session_factory() as session:
        document_id, run_id, _ = await _seed_document_and_runs(session)
        repository = ConceptRepository(session)
        concept_ids = (uuid4(), uuid4())
        original = _concept_map(*concept_ids, "original")
        await repository.save_concept_map(
            original, document_id, processing_run_id=run_id
        )

        conflict = _concept_map(*concept_ids, "original")
        conflict.relationships[0].weight += 0.25
        with pytest.raises(ValueError, match="Conflicting concept relationship"):
            await repository.save_concept_map(
                conflict, document_id, processing_run_id=run_id
            )

        persisted = await repository.find_by_run(document_id, run_id)
        assert len(persisted.relationships) == 1
        assert persisted.relationships[0].weight == 0.9
        assert persisted.relationships[0].metadata == {"revision": "original"}


@pytest.mark.asyncio
@pytest.mark.parametrize("conflict_kind", ["graph", "node", "edge"])
async def test_conflicting_graph_node_or_edge_replay_is_rejected_without_mutation(
    session_factory,
    conflict_kind: str,
) -> None:
    async with session_factory() as session:
        document_id, run_id, _ = await _seed_document_and_runs(session)
        concept_ids = (uuid4(), uuid4())
        await ConceptRepository(session).save_concept_map(
            _concept_map(*concept_ids, "original"),
            document_id,
            processing_run_id=run_id,
        )
        repository = KnowledgeGraphRepository(session)
        node_ids = (uuid4(), uuid4())
        original = _graph(*node_ids, concept_ids[0], "original")
        await repository.save_graph(original, document_id, processing_run_id=run_id)

        if conflict_kind == "graph":
            conflicting = original.model_copy(
                update={"metadata": {"revision": "changed"}}
            )
        elif conflict_kind == "node":
            changed_node = original.nodes[0].model_copy(update={"label": "changed node"})
            conflicting = original.model_copy(
                update={"nodes": [changed_node, original.nodes[1]]}
            )
        else:
            changed_edge = original.edges[0].model_copy(
                update={"weight": original.edges[0].weight + 0.25}
            )
            conflicting = original.model_copy(update={"edges": [changed_edge]})

        with pytest.raises(ValueError, match="Conflicting knowledge graph"):
            await repository.save_graph(
                conflicting, document_id, processing_run_id=run_id
            )

        graph_rows = (
            await session.execute(
                select(KnowledgeGraphRow).where(
                    KnowledgeGraphRow.document_id == document_id,
                    KnowledgeGraphRow.processing_run_id == run_id,
                )
            )
        ).scalars().all()
        node_rows = (
            await session.execute(
                select(GraphNodeRow).where(GraphNodeRow.processing_run_id == run_id)
            )
        ).scalars().all()
        edge_rows = (
            await session.execute(
                select(GraphEdgeRow).where(GraphEdgeRow.processing_run_id == run_id)
            )
        ).scalars().all()
        assert len(graph_rows) == 1
        assert len(node_rows) == 2
        assert len(edge_rows) == 1
        persisted = await repository.find_by_run(document_id, run_id)
        assert persisted is not None
        assert KnowledgeGraphRepository._graph_signature(persisted) == (
            KnowledgeGraphRepository._graph_signature(original)
        )
