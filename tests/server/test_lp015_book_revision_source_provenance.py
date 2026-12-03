"""PostgreSQL qualification for LP015 Book revision and semantic-edge provenance."""

from __future__ import annotations

import os
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from learning_platform.config import Settings
from learning_platform.infrastructure.persistence.engine import create_engine
from learning_platform.infrastructure.persistence.models.book_revision import (
    BookSemanticRelationshipRow,
)
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    LearningUnitIdentityRow,
)
from learning_platform.infrastructure.persistence.repositories.book import BookRepository
from learning_platform.infrastructure.persistence.repositories.concept import ConceptRepository
from learning_platform.infrastructure.persistence.repositories.document import DocumentRepository
from learning_platform.infrastructure.persistence.repositories.processing_run import (
    ProcessingRunRepository,
)
from learning_platform.models.book import BookSourceProvenance
from learning_platform.models.concept import Concept, ConceptCategory, ConceptMap
from learning_platform.models.document import CanonicalDocument, DocumentNode, Paragraph
from learning_platform.models.learning_unit import LearningUnit, UnitType
from learning_platform.stages.book_assembler.assembler import BookAssembler

pytestmark = pytest.mark.server


@pytest.fixture
async def migration_session_factory():
    database_url = os.environ.get("DATABASE_URL", "")
    if not database_url:
        raise RuntimeError("DATABASE_URL must be explicitly configured for LP015 qualification")
    settings = Settings(_env_file=None, database_url=database_url, environment="test")
    database = make_url(settings.database_url).database
    if database != "book_redesign_migration_test":
        raise RuntimeError(
            "LP015 PostgreSQL qualification is restricted to the dedicated "
            "book_redesign_migration_test database"
        )
    engine = create_engine(settings)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    yield factory
    await engine.dispose()


@pytest.mark.asyncio
async def test_lp015_postgres_roundtrip_and_rejects_cross_run_concept_storage(
    migration_session_factory,
) -> None:
    async with migration_session_factory() as session:
        current_database = await session.scalar(text("SELECT current_database()"))
        assert current_database == "book_redesign_migration_test"
        current_head = await session.scalar(text("SELECT version_num FROM alembic_version_lp"))
        assert current_head == "lp015"

        document_id = uuid4()
        source_node_id = uuid4()
        unit_id = uuid4()
        concept_id = uuid4()
        document = CanonicalDocument(
            id=document_id,
            source="synthetic-postgresql",
            title="LP015 FK qualification",
            nodes=[
                DocumentNode(
                    id=source_node_id,
                    page=1,
                    seq=0,
                    content=Paragraph(),
                )
            ],
        )
        unit = LearningUnit(
            id=unit_id,
            unit_type=UnitType.TOPIC,
            title="Concept unit",
            learning_objectives=["Explain the concept"],
            source_node_ids=[source_node_id],
        )
        concept_map = ConceptMap(
            concepts=[
                Concept(
                    id=concept_id,
                    name="synthetic concept",
                    category=ConceptCategory.CONCEPT,
                    source_node_ids=[source_node_id],
                )
            ]
        )
        try:
            session.add(
                CanonicalDocumentRow(
                    id=document_id,
                    source=document.source,
                    title=document.title,
                    metadata_json={},
                    nodes_json=[],
                )
            )
            await session.flush()
            run = await ProcessingRunRepository(session).create_run(document_id)
            snapshot = await DocumentRepository(session).stage_source_snapshot(
                document_id,
                run.id,
                document,
            )
            source_provenance = BookSourceProvenance(
                source_document_id=document_id,
                processing_run_id=run.id,
                source_snapshot_id=snapshot.id,
                source_snapshot_digest=snapshot.source_digest,
                source_type=snapshot.source_type,
                source_archive_id=snapshot.source_archive_id,
            )
            session.add(LearningUnitIdentityRow(id=unit_id, document_id=document_id))
            await session.flush()

            concept_repository = ConceptRepository(session)
            await concept_repository.save_concept_map(
                concept_map, document_id, processing_run_id=run.id
            )
            loaded_concepts, bindings = await concept_repository.find_by_run_with_version_bindings(
                document_id, run.id
            )
            revision = BookAssembler().assemble(
                [unit],
                document,
                concept_map=loaded_concepts,
                concept_version_bindings=bindings,
                processing_run_id=run.id,
                source_snapshot_id=snapshot.id,
                source_provenance=source_provenance,
            )
            repository = BookRepository(session)
            saved = await repository.save_revision(revision)
            loaded = await repository.find_revision_by_id(saved.id)
            assert loaded is not None
            assert loaded.semantic_relationships == revision.semantic_relationships
            concept_edges = [
                edge for edge in loaded.semantic_relationships if edge.concept is not None
            ]
            assert concept_edges
            assert all(edge.concept.processing_run_id == run.id for edge in concept_edges)

            other_run = await ProcessingRunRepository(session).create_run(document_id)
            edge = concept_edges[0]
            assert edge.book_target is not None
            invalid = BookSemanticRelationshipRow(
                id=uuid4(),
                book_revision_id=loaded.id,
                book_id=loaded.book_id,
                source_document_id=document_id,
                processing_run_id=other_run.id,
                revision_processing_run_id=loaded.manifest.processing_run_id,
                source_provenance_version=1,
                edge_key="f" * 64,
                relationship_type=edge.type.value,
                status=edge.status.value,
                confidence=edge.confidence,
                book_target_kind=edge.book_target.kind.value,
                book_target_key=edge.book_target.stable_key,
                content_block_key=(
                    edge.book_target.stable_key
                    if edge.book_target.kind.value == "content"
                    else None
                ),
                structure_node_key=(
                    edge.book_target.stable_key
                    if edge.book_target.kind.value == "structure"
                    else None
                ),
                concept_semantic_id=edge.concept.semantic_id,
                concept_storage_id=edge.concept.storage_id,
                concept_version_digest=edge.concept.version_digest,
                evidence_json=[item.model_dump(mode="json") for item in edge.evidence],
                provenance_json=edge.provenance,
                findings_json=[item.model_dump(mode="json") for item in edge.findings],
            )
            with pytest.raises(IntegrityError):
                async with session.begin_nested():
                    session.add(invalid)
                    await session.flush()
        finally:
            await session.rollback()
