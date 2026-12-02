"""Repository for concepts and concept relationships."""

from __future__ import annotations

from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.concept import (
    ConceptRelationshipRow,
    ConceptRow,
)
from learning_platform.infrastructure.persistence.models.processing_run import (
    DocumentCurrentRunRow,
)
from learning_platform.infrastructure.persistence.repositories.base import BaseRepository
from learning_platform.models.concept import (
    Concept,
    ConceptCategory,
    ConceptMap,
    ConceptRelationship,
    ConceptVersionBinding,
    RelationType,
    concept_version_digest,
)


class ConceptRepository(BaseRepository[ConceptRow]):
    """Persists and retrieves ``ConceptMap`` data."""

    model_class = ConceptRow

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)
        self._rel_repo = ConceptRelationshipRepository(session)

    async def save_concept_map(
        self,
        concept_map: ConceptMap,
        document_id: UUID,
        *,
        processing_run_id: UUID,
    ) -> None:
        """Persist immutable concepts and relationships for one processing run.

        Domain concept IDs are stored separately from storage primary keys so
        the same semantic concept can have an independent row in each run.
        Exact replays are no-ops; conflicts are rejected before any row is added.
        """
        result = await self._session.execute(
            select(ConceptRow).where(
                ConceptRow.document_id == document_id,
                ConceptRow.processing_run_id == processing_run_id,
            )
        )
        concept_rows = {row.semantic_id: row for row in result.scalars().all()}
        incoming_concepts: dict[UUID, Concept] = {}
        for concept in concept_map.concepts:
            previous = incoming_concepts.setdefault(concept.id, concept)
            if self._concept_signature(previous) != self._concept_signature(concept):
                raise ValueError(
                    f"Conflicting concept payload for semantic ID {concept.id} "
                    f"in processing run {processing_run_id}"
                )
            existing = concept_rows.get(concept.id)
            if existing is not None and self._row_signature(existing) != self._concept_signature(
                concept
            ):
                raise ValueError(
                    f"Conflicting concept payload for semantic ID {concept.id} "
                    f"in processing run {processing_run_id}"
                )

        semantic_to_storage = {row.semantic_id: row.id for row in concept_rows.values()}
        new_concept_rows: list[ConceptRow] = []
        for concept in incoming_concepts.values():
            row = concept_rows.get(concept.id)
            if row is None:
                row = self._concept_to_row(
                    concept,
                    document_id,
                    storage_id=uuid4(),
                    processing_run_id=processing_run_id,
                )
                new_concept_rows.append(row)
                semantic_to_storage[concept.id] = row.id

        result = await self._session.execute(
            select(ConceptRelationshipRow).where(
                ConceptRelationshipRow.document_id == document_id,
                ConceptRelationshipRow.processing_run_id == processing_run_id,
            )
        )
        existing_relationships = {
            row.semantic_id: row for row in result.scalars().all()
        }
        incoming_relationships: dict[UUID, tuple[ConceptRelationship, UUID, UUID]] = {}
        new_relationship_rows: list[ConceptRelationshipRow] = []
        for relationship in concept_map.relationships:
            source_id = semantic_to_storage.get(relationship.source_id)
            target_id = semantic_to_storage.get(relationship.target_id)
            if source_id is None or target_id is None:
                raise ValueError(
                    "Concept relationship endpoints must be persisted in the same run"
                )
            semantic_id = self._rel_repo._semantic_relationship_id(
                relationship.source_id,
                relationship.target_id,
                relationship.relation_type.value,
            )
            candidate = (relationship, source_id, target_id)
            previous = incoming_relationships.setdefault(semantic_id, candidate)
            if self._relationship_signature(*previous) != self._relationship_signature(
                *candidate
            ):
                raise ValueError(
                    f"Conflicting concept relationship {semantic_id} "
                    f"in processing run {processing_run_id}"
                )

            existing = existing_relationships.get(semantic_id)
            if existing is not None and not self._relationship_row_matches(
                existing, relationship, source_id, target_id
            ):
                raise ValueError(
                    f"Conflicting concept relationship {semantic_id} "
                    f"in processing run {processing_run_id}"
                )

        for semantic_id, (relationship, source_id, target_id) in incoming_relationships.items():
            if semantic_id not in existing_relationships:
                new_relationship_rows.append(
                    ConceptRelationshipRow(
                        semantic_id=semantic_id,
                        document_id=document_id,
                        processing_run_id=processing_run_id,
                        source_concept_id=source_id,
                        target_concept_id=target_id,
                        relation_type=relationship.relation_type.value,
                        weight=relationship.weight,
                        metadata_json=relationship.metadata,
                    )
                )

        if new_concept_rows:
            await self.save_all(new_concept_rows)
        if new_relationship_rows:
            await self._rel_repo.save_all(new_relationship_rows)

    async def delete_map_by_document(self, document_id: UUID) -> None:
        """Compatibility no-op: concept history is append-only."""
        _ = document_id

    async def find_by_document(
        self,
        document_id: UUID,
    ) -> ConceptMap:
        """Load the published run's map, or legacy rows if unpublished."""
        return await self._find_for_run(document_id, await self._current_run_id(document_id))

    async def find_by_legacy_document(self, document_id: UUID) -> ConceptMap:
        """Load only null-provenance concepts and relationships."""
        return await self._find_for_run(document_id, None)

    async def _find_for_run(
        self,
        document_id: UUID,
        processing_run_id: UUID | None,
    ) -> ConceptMap:
        stmt = select(ConceptRow).where(
            ConceptRow.document_id == document_id,
            ConceptRow.processing_run_id == processing_run_id,
        )
        result = await self._session.execute(stmt)
        concept_rows = result.scalars().all()
        concepts = [self._to_concept(row) for row in concept_rows]
        semantic_ids_by_storage = {
            row.id: row.semantic_id or row.id for row in concept_rows
        }

        rels = await self._rel_repo._find_for_run(
            document_id,
            processing_run_id,
            semantic_ids_by_storage=semantic_ids_by_storage,
        )
        return ConceptMap(concepts=concepts, relationships=rels)

    async def find_by_run(self, document_id: UUID, processing_run_id: UUID) -> ConceptMap:
        """Load concepts and relationships belonging to one processing run."""
        return await self._find_for_run(document_id, processing_run_id)

    async def find_by_run_with_version_bindings(
        self, document_id: UUID, processing_run_id: UUID
    ) -> tuple[ConceptMap, dict[UUID, ConceptVersionBinding]]:
        """Load a run's semantic Concepts and exact immutable storage-row bindings."""
        concept_map = await self._find_for_run(document_id, processing_run_id)
        result = await self._session.execute(
            select(ConceptRow).where(
                ConceptRow.document_id == document_id,
                ConceptRow.processing_run_id == processing_run_id,
            )
        )
        bindings: dict[UUID, ConceptVersionBinding] = {}
        for row in result.scalars().all():
            concept = self._to_concept(row)
            binding = ConceptVersionBinding(
                semantic_id=concept.id,
                storage_id=row.id,
                processing_run_id=processing_run_id,
                version_digest=concept_version_digest(concept),
            )
            if binding.semantic_id in bindings:
                raise ValueError("a ProcessingRun contains duplicate Concept semantic identities")
            bindings[binding.semantic_id] = binding
        return concept_map, bindings

    async def _current_run_id(self, document_id: UUID) -> UUID | None:
        result = await self._session.execute(
            select(DocumentCurrentRunRow.processing_run_id).where(
                DocumentCurrentRunRow.document_id == document_id
            )
        )
        return result.scalar_one_or_none()

    async def delete_by_document(self, document_id: UUID) -> int:
        """Compatibility no-op: concept history is append-only."""
        _ = document_id
        return 0

    @staticmethod
    def _to_concept(row: ConceptRow) -> Concept:
        return Concept(
            id=row.semantic_id or row.id,
            name=row.name,
            category=ConceptCategory(row.category),
            importance=row.importance,
            mention_count=row.mention_count,
            aliases=row.aliases_json or [],
            source_node_ids=[UUID(u) for u in (row.source_node_ids_json or [])],
            source_unit_ids=[UUID(u) for u in (row.source_unit_ids_json or [])],
            metadata=row.metadata_json or {},
        )

    @staticmethod
    def _concept_to_row(
        concept: Concept,
        document_id: UUID,
        *,
        storage_id: UUID,
        processing_run_id: UUID,
    ) -> ConceptRow:
        return ConceptRow(
            id=storage_id,
            semantic_id=concept.id,
            document_id=document_id,
            processing_run_id=processing_run_id,
            name=concept.name,
            category=concept.category.value,
            importance=concept.importance,
            mention_count=concept.mention_count,
            aliases_json=concept.aliases,
            source_node_ids_json=[str(uid) for uid in concept.source_node_ids],
            source_unit_ids_json=[str(uid) for uid in concept.source_unit_ids],
            metadata_json=concept.metadata,
        )

    @staticmethod
    def _concept_signature(concept: Concept) -> tuple[object, ...]:
        return (
            concept.name,
            concept.category.value,
            concept.importance,
            concept.mention_count,
            tuple(concept.aliases),
            tuple(str(uid) for uid in concept.source_node_ids),
            tuple(str(uid) for uid in concept.source_unit_ids),
            concept.metadata,
        )

    @staticmethod
    def _row_signature(row: ConceptRow) -> tuple[object, ...]:
        return (
            row.name,
            row.category,
            row.importance,
            row.mention_count,
            tuple(row.aliases_json or []),
            tuple(row.source_node_ids_json or []),
            tuple(row.source_unit_ids_json or []),
            row.metadata_json or {},
        )

    @staticmethod
    def _relationship_signature(
        relationship: ConceptRelationship,
        source_id: UUID,
        target_id: UUID,
    ) -> tuple[object, ...]:
        return (
            source_id,
            target_id,
            relationship.relation_type.value,
            relationship.weight,
            relationship.metadata,
        )

    @classmethod
    def _relationship_row_matches(
        cls,
        row: ConceptRelationshipRow,
        relationship: ConceptRelationship,
        source_id: UUID,
        target_id: UUID,
    ) -> bool:
        return (
            row.source_concept_id,
            row.target_concept_id,
            row.relation_type,
            row.weight,
            row.metadata_json or {},
        ) == cls._relationship_signature(relationship, source_id, target_id)


class ConceptRelationshipRepository(BaseRepository[ConceptRelationshipRow]):
    """Persists and retrieves concept-to-concept relationships."""

    model_class = ConceptRelationshipRow

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def upsert_relationship(
        self,
        rel: ConceptRelationship,
        document_id: UUID,
        *,
        source_concept_id: UUID,
        target_concept_id: UUID,
        processing_run_id: UUID,
    ) -> ConceptRelationshipRow:
        semantic_id = self._semantic_relationship_id(
            rel.source_id, rel.target_id, rel.relation_type.value
        )
        result = await self._session.execute(
            select(ConceptRelationshipRow).where(
                ConceptRelationshipRow.document_id == document_id,
                ConceptRelationshipRow.processing_run_id == processing_run_id,
                ConceptRelationshipRow.semantic_id == semantic_id,
            )
        )
        row = result.scalars().first()

        if row is None:
            row = ConceptRelationshipRow(
                semantic_id=semantic_id,
                document_id=document_id,
                processing_run_id=processing_run_id,
                source_concept_id=source_concept_id,
                target_concept_id=target_concept_id,
                relation_type=rel.relation_type.value,
                weight=rel.weight,
                metadata_json=rel.metadata,
            )
            await self.save(row)
        elif not ConceptRepository._relationship_row_matches(
            row, rel, source_concept_id, target_concept_id
        ):
            raise ValueError(
                f"Conflicting concept relationship {semantic_id} "
                f"in processing run {processing_run_id}"
            )
        return row

    @staticmethod
    def _semantic_relationship_id(source_id: UUID, target_id: UUID, relation_type: str) -> UUID:
        return uuid5(
            NAMESPACE_URL,
            f"concept-relationship:{source_id}:{relation_type}:{target_id}",
        )

    async def find_by_document(
        self,
        document_id: UUID,
    ) -> list[ConceptRelationship]:
        """Return relationships from the current run or the legacy scope."""
        current_result = await self._session.execute(
            select(DocumentCurrentRunRow.processing_run_id).where(
                DocumentCurrentRunRow.document_id == document_id
            )
        )
        processing_run_id = current_result.scalar_one_or_none()
        return await self._find_for_run(document_id, processing_run_id)

    async def _find_for_run(
        self,
        document_id: UUID,
        processing_run_id: UUID | None,
        *,
        semantic_ids_by_storage: dict[UUID, UUID] | None = None,
    ) -> list[ConceptRelationship]:
        stmt = select(ConceptRelationshipRow).where(
            ConceptRelationshipRow.document_id == document_id,
            ConceptRelationshipRow.processing_run_id == processing_run_id,
        )
        result = await self._session.execute(stmt)
        rows = result.scalars().all()
        if semantic_ids_by_storage is None:
            concept_result = await self._session.execute(
                select(ConceptRow).where(
                    ConceptRow.document_id == document_id,
                    ConceptRow.processing_run_id == processing_run_id,
                )
            )
            semantic_ids_by_storage = {
                concept.id: concept.semantic_id or concept.id
                for concept in concept_result.scalars().all()
            }
        return [self._to_domain(row, semantic_ids_by_storage) for row in rows]

    async def find_by_run(
        self, document_id: UUID, processing_run_id: UUID
    ) -> list[ConceptRelationship]:
        """Return relationships belonging to one processing run."""
        return await self._find_for_run(document_id, processing_run_id)

    async def find_by_legacy_document(
        self, document_id: UUID
    ) -> list[ConceptRelationship]:
        """Return only null-provenance relationships."""
        return await self._find_for_run(document_id, None)

    async def delete_by_document(self, document_id: UUID) -> int:
        """Compatibility no-op: relationship history is append-only."""
        _ = document_id
        return 0

    @staticmethod
    def _to_domain(
        row: ConceptRelationshipRow,
        semantic_ids_by_storage: dict[UUID, UUID],
    ) -> ConceptRelationship:
        return ConceptRelationship(
            source_id=semantic_ids_by_storage.get(row.source_concept_id, row.source_concept_id),
            target_id=semantic_ids_by_storage.get(row.target_concept_id, row.target_concept_id),
            relation_type=RelationType(row.relation_type),
            weight=row.weight,
            metadata=row.metadata_json or {},
        )
