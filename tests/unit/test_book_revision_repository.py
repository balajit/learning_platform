"""Focused persistence and reload tests for semantic Book revisions."""

from __future__ import annotations

import hashlib
import json
import time
import tracemalloc
from datetime import UTC, datetime
from io import BytesIO
from unittest.mock import AsyncMock
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

import pytest
from sqlalchemy import event, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.agent_process import AgentProcessRow
from learning_platform.infrastructure.persistence.models.book import BookRow
from learning_platform.infrastructure.persistence.models.book_revision import (
    BookContentBlockRow,
    BookRevisionRow,
    BookStructureNodeRow,
)
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.learning_unit import LearningUnitRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    CanonicalSourceSnapshotRow,
    DocumentProcessingRunArtifactRow,
    DocumentProcessingRunUnitRow,
    LearningUnitIdentityRow,
)
from learning_platform.infrastructure.persistence.repositories.book import (
    _BOOK_ROW_BATCH_SIZE,
    BookRepository,
)
from learning_platform.infrastructure.persistence.repositories.concept import ConceptRepository
from learning_platform.infrastructure.persistence.repositories.document import DocumentRepository
from learning_platform.infrastructure.persistence.repositories.processing_run import (
    ProcessingRunRepository,
)
from learning_platform.infrastructure.persistence.repositories.sequence import StudyPlanRepository
from learning_platform.models.book import (
    EMPTY_BOOK_ASSEMBLY_CONFIGURATION_DIGEST,
    BookCandidateDecision,
    BookContentBlock,
    BookContentReference,
    BookLearningUnitMapping,
    BookRevision,
    BookRevisionManifest,
    BookSemanticRelationshipStatus,
    BookSemanticRelationshipType,
    BookSourceDisposition,
    BookSourceLocation,
    BookSourceProvenance,
    BookStructuralCandidate,
    BookStructureNode,
    BookStructureType,
    BookValidationReport,
    CandidateEvidence,
    DiagnosticSeverity,
    EvidenceGrade,
    LearningMappingEvidence,
    LearningMappingMethod,
    LearningMappingStatus,
    LearningReadinessStatus,
    LearningUnitMappingInput,
    Paragraph,
    SourceDispositionType,
    UnknownBookContent,
    ValidationDiagnostic,
    canonical_learning_unit_mapping_inventory_digest,
    semantic_relationship_binding_digest,
    semantic_relationship_digest,
)
from learning_platform.models.concept import (
    Concept,
    ConceptCategory,
    ConceptMap,
    ConceptRelationship,
    RelationType,
)
from learning_platform.models.document import (
    Callout,
    CanonicalDocument,
    CanTableCell,
    CodeBlock,
    Definition,
    DocumentNode,
    Equation,
    Exercise,
    Figure,
    FormAreaBlock,
    Heading,
    LinedFieldGroupBlock,
    Link,
    ListBlock,
    ListItem,
    MetadataBlock,
    Note,
    Question,
    Reference,
    SourceLocation,
    StyledText,
    TableBlock,
    TableRow,
    TextItem,
    TextRun,
    WorkedExample,
)
from learning_platform.models.learning_unit import LearningUnit, UnitType
from learning_platform.models.sequence import Lesson, StudyPlan
from learning_platform.models.source_snapshot import (
    book_source_digest_for_document,
)
from learning_platform.services.book_navigation_projection import project_book_navigation
from learning_platform.stages.book_assembler.assembler import BookAssembler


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
    yield factory, engine
    await engine.dispose()


def _fingerprint(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _diagnostic(code: str) -> ValidationDiagnostic:
    return ValidationDiagnostic(
        code=code,
        severity=DiagnosticSeverity.WARNING,
        message=f"Diagnostic for {code}",
        entity_key="chapter-1",
        details={"phase": code},
    )


def _fixture_source_ids(document_id: UUID) -> tuple[UUID, UUID, UUID]:
    return tuple(
        uuid5(NAMESPACE_URL, f"book-repository-source:{document_id}:{index}") for index in range(3)
    )


def _fixture_source_document(document_id: UUID) -> CanonicalDocument:
    nodes = [
        DocumentNode(
            id=source_id,
            page=page,
            seq=index,
            source=SourceLocation(file="source.pdf", page=page, offset=index * 10, length=5),
            content=Paragraph(text=StyledText(runs=[TextRun(text=f"source {index}")])),
        )
        for index, (source_id, page) in enumerate(
            zip(_fixture_source_ids(document_id), (2, 1, 3), strict=True)
        )
    ]
    return CanonicalDocument(
        id=document_id,
        source="synthetic",
        title="Synthetic",
        metadata={
            "extraction": {
                "source_sha256": _fingerprint(f"source:{document_id}"),
                "archive_id": "archive-1",
            }
        },
        nodes=nodes,
    )


def _make_revision(
    document_id: UUID,
    book_id: UUID,
    learning_unit_ids: tuple[UUID, UUID],
    *,
    source_provenance: BookSourceProvenance,
    revision_number: int = 1,
    fingerprint: str | None = None,
) -> BookRevision:
    source_one, source_two, source_three = _fixture_source_ids(document_id)
    node_id, child_id = uuid4(), uuid4()
    first_content_id, second_content_id = uuid4(), uuid4()
    first_key, second_key = "content:worked-example", "content:future-type"
    source_digest = book_source_digest_for_document(_fixture_source_document(document_id))
    fingerprint = fingerprint or _fingerprint(
        f"revision-{revision_number}:{source_provenance.processing_run_id}:"
        f"{source_provenance.source_snapshot_id}:{source_provenance.source_snapshot_digest}"
    )
    report_id = uuid4()
    mapping_inventory = [
        LearningUnitMappingInput(learning_unit_id=unit_id, unit_type=UnitType.LESSON)
        for unit_id in sorted(learning_unit_ids, key=str)
    ]

    first_content = BookContentBlock(
        id=first_content_id,
        stable_key=first_key,
        payload=Paragraph(),
        source_node_ids=[source_one],
        source_locations=[
            {
                "source_node_id": str(source_one),
                "location": {"file": "source.pdf", "page": 2, "offset": 10, "length": 20},
            },
        ],
        transformation_lineage=["extract", "normalize"],
        metadata={"reviewed": True},
    )
    second_content = BookContentBlock(
        id=second_content_id,
        stable_key=second_key,
        payload=UnknownBookContent(
            original_type="future_widget", original_payload={"type": "future_widget", "x": 3}
        ),
        source_node_ids=[source_three],
        transformation_lineage=["preserve-unknown"],
    )
    child = BookStructureNode(
        id=child_id,
        stable_key="chapter:one",
        type=BookStructureType.CHAPTER,
        title="Chapter One",
        order=0,
        source_node_ids=[source_one, source_three],
        metadata={"heading_level": 1},
    )
    root = BookStructureNode(
        id=node_id,
        stable_key="book:root",
        type=BookStructureType.BOOK,
        title="Revisioned Book",
        order=0,
        children=[child],
        content_references=[
            BookContentReference(
                content_block_key=first_key,
                order=0,
                shared_content_evidence="shared source text",
            ),
            BookContentReference(content_block_key=second_key, order=1),
        ],
    )
    candidate = BookStructuralCandidate(
        candidate_key="candidate:chapter-one",
        proposed_type=BookStructureType.CHAPTER,
        source_node_ids=[source_one],
        heading_text="Chapter One",
        numbering_evidence=[
            CandidateEvidence(
                kind="numbering",
                description="Numbered heading",
                source_node_ids=[source_one],
                grade=EvidenceGrade.HIGH,
                details={"token": "1"},
            )
        ],
        toc_evidence=[],
        layout_evidence=[],
        neighboring_hierarchy=["book:root"],
        confidence=0.93,
        conflicts=["none"],
        decision=BookCandidateDecision.ACCEPTED,
        resolved_structure_key="chapter:one",
        findings=[_diagnostic("candidate-reviewed")],
    )
    dispositions = [
        BookSourceDisposition(
            source_node_id=source_one,
            disposition=SourceDispositionType.INCLUDED,
            owning_structure_keys=["chapter:one"],
            findings=[_diagnostic("included")],
        ),
        BookSourceDisposition(
            source_node_id=source_two,
            disposition=SourceDispositionType.INTENTIONALLY_EXCLUDED,
            reason="Duplicate source extract",
            findings=[_diagnostic("excluded")],
        ),
        BookSourceDisposition(
            source_node_id=source_three,
            disposition=SourceDispositionType.INCLUDED,
            owning_structure_keys=["chapter:one"],
            findings=[_diagnostic("included-unknown-payload")],
        ),
    ]
    mappings = [
        BookLearningUnitMapping(
            learning_unit_id=learning_unit_ids[0],
            structural_node_key="chapter:one",
            method=LearningMappingMethod.STRUCTURAL_EVIDENCE,
            evidence=[
                LearningMappingEvidence(
                    kind="heading",
                    reference="Chapter One",
                    grade=EvidenceGrade.HIGH,
                    details={"source": str(source_one)},
                )
            ],
            status=LearningMappingStatus.SUPPORTED,
            confidence=0.88,
            candidate_alternatives=[uuid4()],
            findings=[_diagnostic("mapping-review")],
        ),
        BookLearningUnitMapping(
            learning_unit_id=learning_unit_ids[1],
            content_block_key=second_key,
            method=LearningMappingMethod.EXPLICIT,
            evidence=[],
            status=LearningMappingStatus.EXACT,
        ),
    ]
    return BookRevision(
        book_id=book_id,
        revision_number=revision_number,
        revision_fingerprint=fingerprint,
        manifest=BookRevisionManifest(
            source_document_id=document_id,
            source_provenance_version=1,
            processing_run_id=source_provenance.processing_run_id,
            source_snapshot_id=source_provenance.source_snapshot_id,
            source_snapshot_digest=source_provenance.source_snapshot_digest,
            source_digest=source_digest,
            source_archive_id=source_provenance.source_archive_id or f"unbound:{source_digest}",
            canonical_source_node_ids=[source_one, source_two, source_three],
            domain_schema_version="book-v1",
            structural_analyzer_version="structure-v2",
            assembler_version="assembler-v3",
            mapping_version="mapping-v4",
            normalization_version="normalize-v5",
            content_transformation_version="content-v6",
            configuration_digest=EMPTY_BOOK_ASSEMBLY_CONFIGURATION_DIGEST,
            learning_unit_mapping_digest=canonical_learning_unit_mapping_inventory_digest(
                mapping_inventory
            ),
            learning_unit_mapping_inventory=mapping_inventory,
            semantic_relationship_digest=semantic_relationship_digest([], schema_version=2),
            semantic_relationship_binding_digest=semantic_relationship_binding_digest([]),
            semantic_relationship_version=2,
            eligible_learning_unit_ids=list(learning_unit_ids),
            revision_fingerprint=fingerprint,
            validation_report_id=report_id,
            created_at=datetime(2026, 12, 1, 12, 30, tzinfo=UTC),
        ),
        validation_report=BookValidationReport(
            id=report_id,
            diagnostics=[_diagnostic("validation")],
            validated_at=datetime(2026, 12, 1, 12, 25, tzinfo=UTC),
        ),
        root=root,
        content_blocks=[first_content, second_content],
        structural_candidates=[candidate],
        source_dispositions=dispositions,
        learning_unit_mappings=mappings,
    )


async def _seed_document_and_units(
    session: AsyncSession,
    *,
    source_document: CanonicalDocument | None = None,
    learning_unit_ids: tuple[UUID, UUID] | None = None,
    learning_units: list[LearningUnit] | None = None,
    select_learning_units: bool = True,
) -> tuple[UUID, UUID, tuple[UUID, UUID], BookSourceProvenance]:
    document_id = source_document.id if source_document is not None else uuid4()
    source_document = source_document or _fixture_source_document(document_id)
    book_id = uuid4()
    if learning_units is not None:
        if len(learning_units) != 2:
            raise ValueError("test seed expects exactly two LearningUnits")
        learning_unit_ids = tuple(unit.id for unit in learning_units)
    learning_unit_ids = learning_unit_ids or (uuid4(), uuid4())
    identity_ids = learning_unit_ids
    unit_by_id = {unit.id: unit for unit in learning_units or []}
    session.add(
        CanonicalDocumentRow(
            id=document_id,
            source=source_document.source,
            title=source_document.title,
            metadata_json=source_document.metadata.model_dump(mode="json"),
            nodes_json=DocumentRepository._serialize_nodes(source_document.nodes),
        )
    )
    session.add_all(
        [
            LearningUnitIdentityRow(id=identity_id, document_id=document_id)
            for identity_id in identity_ids
        ]
    )
    await session.flush()
    processing_run = await ProcessingRunRepository(session).create_run(document_id)
    session.add_all(
        [
            LearningUnitRow(
                id=unit_id,
                document_id=document_id,
                identity_id=identity_id,
                processing_run_id=processing_run.id,
                unit_type=(
                    unit_by_id[identity_id].unit_type.value
                    if identity_id in unit_by_id
                    else "lesson"
                ),
                source_node_ids_json=(
                    [str(value) for value in unit_by_id[identity_id].source_node_ids]
                    if identity_id in unit_by_id
                    else []
                ),
            )
            for index, (unit_id, identity_id) in enumerate(
                zip(learning_unit_ids, identity_ids, strict=True), start=1
            )
        ]
    )
    await session.flush()
    if select_learning_units:
        session.add_all(
            [
                DocumentProcessingRunUnitRow(
                    document_id=document_id,
                    processing_run_id=processing_run.id,
                    identity_id=identity_id,
                    learning_unit_version_id=unit_id,
                )
                for unit_id, identity_id in zip(learning_unit_ids, identity_ids, strict=True)
            ]
        )
        await session.flush()
    snapshot = await DocumentRepository(session).stage_source_snapshot(
        document_id,
        processing_run.id,
        source_document,
        source_archive_id=(
            source_document.metadata.extraction.archive_id
            if source_document.metadata.extraction is not None
            else None
        ),
    )
    provenance = BookSourceProvenance(
        source_document_id=document_id,
        processing_run_id=processing_run.id,
        source_snapshot_id=snapshot.id,
        source_snapshot_digest=snapshot.source_digest,
        source_type=snapshot.source_type,
        source_archive_id=snapshot.source_archive_id,
    )
    return document_id, book_id, learning_unit_ids, provenance


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("mismatch", "message"),
    [
        ("run", "ProcessingRun is missing or belongs to another document"),
        ("snapshot", "not the exact snapshot for its ProcessingRun"),
    ],
)
async def test_repository_rejects_source_run_or_snapshot_from_another_document(
    session_factory, mismatch, message
) -> None:
    factory, _engine = session_factory
    async with factory() as session:
        document_a, book_a, units_a, provenance_a = await _seed_document_and_units(session)
        _document_b, _book_b, _units_b, provenance_b = await _seed_document_and_units(session)
        provenance = (
            provenance_b
            if mismatch == "run"
            else BookSourceProvenance(
                source_document_id=document_a,
                processing_run_id=provenance_a.processing_run_id,
                source_snapshot_id=provenance_b.source_snapshot_id,
                source_snapshot_digest=provenance_b.source_snapshot_digest,
                source_type=provenance_b.source_type,
                source_archive_id=provenance_b.source_archive_id,
            )
        )
        revision = _make_revision(
            document_a,
            book_a,
            units_a,
            source_provenance=provenance,
        )

        with pytest.raises(ValueError, match=message):
            await BookRepository(session).save_revision(revision)

        await session.rollback()


@pytest.mark.asyncio
async def test_repository_hydration_rejects_tampered_source_snapshot_digest(
    session_factory,
) -> None:
    factory, _engine = session_factory
    async with factory() as session:
        document_id, book_id, unit_ids, provenance = await _seed_document_and_units(session)
        revision = _make_revision(
            document_id,
            book_id,
            unit_ids,
            source_provenance=provenance,
        )
        saved = await BookRepository(session).save_revision(revision)
        await session.commit()

    async with factory() as session:
        snapshot = await session.get(CanonicalSourceSnapshotRow, provenance.source_snapshot_id)
        assert snapshot is not None
        snapshot.source_digest = "f" * 64
        await session.commit()

    async with factory() as session:
        with pytest.raises(ValueError, match="source snapshot digest verification failed"):
            await BookRepository(session).find_revision_by_id(saved.id)


@pytest.mark.asyncio
async def test_save_revision_rejects_nonempty_configuration_digest(session_factory) -> None:
    factory, _engine = session_factory
    async with factory() as session:
        document_id, book_id, unit_ids, provenance = await _seed_document_and_units(session)
        revision = _make_revision(
            document_id,
            book_id,
            unit_ids,
            source_provenance=provenance,
        )
        invalid_manifest = revision.manifest.model_copy(
            update={"configuration_digest": _fingerprint("non-empty configuration")}
        )
        invalid_revision = revision.model_copy(update={"manifest": invalid_manifest})

        with pytest.raises(ValueError, match="non-empty Book assembly configuration"):
            await BookRepository(session).save_revision(invalid_revision)


@pytest.mark.asyncio
async def test_revision_hydration_rejects_tampered_configuration_digest(session_factory) -> None:
    factory, _engine = session_factory
    async with factory() as session:
        document_id, book_id, unit_ids, provenance = await _seed_document_and_units(session)
        revision = _make_revision(
            document_id,
            book_id,
            unit_ids,
            source_provenance=provenance,
        )
        saved = await BookRepository(session).save_revision(revision)
        await session.commit()

    async with factory() as session:
        row = await session.get(BookRevisionRow, saved.id)
        assert row is not None
        row.configuration_digest = _fingerprint("tampered configuration")
        await session.commit()

    async with factory() as session:
        with pytest.raises(ValueError, match="non-empty Book assembly configuration"):
            await BookRepository(session).find_revision_by_id(saved.id)


@pytest.mark.asyncio
@pytest.mark.parametrize("extra_count", [0, 517, 1517], ids=["small", "medium", "large"])
async def test_save_revision_bounds_pending_rows_for_synthetic_per_book_scale(
    session_factory,
    extra_count: int,
) -> None:
    factory, _engine = session_factory
    async with factory() as session:
        document_id, book_id, unit_ids, source_provenance = await _seed_document_and_units(session)
        revision = _make_revision(
            document_id,
            book_id,
            unit_ids,
            source_provenance=source_provenance,
        )
        source_node_id = revision.content_blocks[0].source_node_ids[0]
        content_blocks = list(revision.content_blocks)
        content_references = list(revision.root.content_references)
        structure_children = list(revision.root.children)
        for index in range(extra_count):
            stable_key = f"content:scale:{index}"
            content_blocks.append(
                BookContentBlock(
                    id=uuid4(),
                    stable_key=stable_key,
                    payload=Paragraph(),
                    source_node_ids=[source_node_id],
                    transformation_lineage=["synthetic-scale"],
                )
            )
            content_references.append(
                BookContentReference(
                    content_block_key=stable_key,
                    order=len(content_references),
                )
            )
            structure_children.append(
                BookStructureNode(
                    id=uuid4(),
                    stable_key=f"chapter:scale:{index}",
                    type=BookStructureType.CHAPTER,
                    title=f"Synthetic Chapter {index}",
                    order=len(structure_children),
                    source_node_ids=[source_node_id],
                )
            )
        revision = revision.model_copy(
            update={
                "content_blocks": content_blocks,
                "root": revision.root.model_copy(
                    update={
                        "children": structure_children,
                        "content_references": content_references,
                    }
                ),
            }
        )

        max_pending_rows = 0

        def track_pending_rows(sync_session, _flush_context, _instances) -> None:
            nonlocal max_pending_rows
            max_pending_rows = max(max_pending_rows, len(sync_session.new))

        event.listen(session.sync_session, "before_flush", track_pending_rows)
        tracemalloc.start()
        started_at = time.perf_counter()
        try:
            await BookRepository(session).save_revision(revision)
            elapsed_seconds = time.perf_counter() - started_at
            _current_bytes, peak_traced_bytes = tracemalloc.get_traced_memory()
            persisted_content_count = await session.scalar(
                select(func.count())
                .select_from(BookContentBlockRow)
                .where(BookContentBlockRow.book_revision_id == revision.id)
            )
            persisted_structure_count = await session.scalar(
                select(func.count())
                .select_from(BookStructureNodeRow)
                .where(BookStructureNodeRow.book_revision_id == revision.id)
            )
        finally:
            tracemalloc.stop()
            event.remove(session.sync_session, "before_flush", track_pending_rows)

        assert persisted_content_count == len(content_blocks)
        assert persisted_structure_count == len(structure_children) + 1
        assert max_pending_rows <= _BOOK_ROW_BATCH_SIZE
        print(
            "synthetic per-Book persistence: "
            f"extra_rows={extra_count}, "
            f"content_rows={persisted_content_count}, "
            f"structure_rows={persisted_structure_count}, "
            f"max_pending_rows={max_pending_rows}, "
            f"elapsed_seconds={elapsed_seconds:.4f}, "
            f"peak_traced_bytes={peak_traced_bytes}"
        )


@pytest.mark.asyncio
async def test_save_and_reload_revision_preserves_normalized_payloads_and_lineage(
    session_factory,
) -> None:
    factory, engine = session_factory
    async with factory() as session:
        document_id, book_id, unit_ids, source_provenance = await _seed_document_and_units(session)
        revision = _make_revision(
            document_id,
            book_id,
            unit_ids,
            source_provenance=source_provenance,
        )
        repository = BookRepository(session)
        saved = await repository.save_revision(revision, shelf_id=uuid4())

        assert session.in_transaction()
        assert not saved.is_current
        await session.commit()

    statement_count = 0

    def count_statements(_connection, _cursor, statement, _parameters, _context, _many) -> None:
        nonlocal statement_count
        if statement.lstrip().upper().startswith("SELECT"):
            statement_count += 1

    event.listen(engine.sync_engine, "before_cursor_execute", count_statements)
    try:
        async with factory() as session:
            repository = BookRepository(session)
            loaded = await repository.find_revision_by_id(revision.id)
            assert loaded is not None
            expected = revision.model_copy(update={"is_current": False})
            loaded_dump = loaded.model_dump(mode="json")
            expected_dump = expected.model_dump(mode="json")
            loaded_dump["learning_unit_mappings"] = sorted(
                loaded_dump["learning_unit_mappings"], key=lambda mapping: mapping["id"]
            )
            expected_dump["learning_unit_mappings"] = sorted(
                expected_dump["learning_unit_mappings"], key=lambda mapping: mapping["id"]
            )
            assert loaded_dump == expected_dump
            assert statement_count == 14
            assert isinstance(loaded.content_blocks[1].payload, UnknownBookContent)
            assert (
                loaded.content_blocks[0].source_node_ids
                == revision.content_blocks[0].source_node_ids
            )
            assert [ref.order for ref in loaded.root.content_references] == [0, 1]
            assert loaded.source_dispositions[0].owning_structure_keys == ["chapter:one"]
            assert loaded.structural_candidates[0].resolved_structure_key == "chapter:one"
            structural_mapping = next(
                mapping
                for mapping in loaded.learning_unit_mappings
                if mapping.structural_node_key is not None
            )
            assert structural_mapping.structural_node_key == "chapter:one"
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", count_statements)

    async with factory() as session:
        book_row = await session.scalar(select(BookRow).where(BookRow.document_id == document_id))
        assert book_row is not None
        assert book_row.id == book_id
        assert book_row.book_shelf_id is not None


@pytest.mark.asyncio
async def test_many_to_many_assembler_mappings_are_order_independent_and_round_trip(
    session_factory,
) -> None:
    factory, _engine = session_factory
    source_nodes = [
        DocumentNode(
            id=uuid4(),
            page=page,
            seq=index,
            source=SourceLocation(file="many-to-many.pdf", page=page, offset=index * 10, length=5),
            content=Paragraph(text=StyledText(runs=[TextRun(text=f"evidence {index}")])),
        )
        for index, page in enumerate((1, 2, 2))
    ]
    document = CanonicalDocument(
        id=uuid4(),
        source="synthetic-many-to-many",
        title="Mapping round trip",
        nodes=source_nodes,
    )
    first_unit = LearningUnit(
        id=uuid4(),
        unit_type=UnitType.LESSON,
        title="Shared and second target",
        source_node_ids=[source_nodes[0].id, source_nodes[1].id],
    )
    second_unit = LearningUnit(
        id=uuid4(),
        unit_type=UnitType.LESSON,
        title="Shared target",
        source_node_ids=[source_nodes[0].id],
    )
    async with factory() as session:
        document_id, _book_id, _unit_ids, source_provenance = await _seed_document_and_units(
            session,
            source_document=document,
            learning_unit_ids=(first_unit.id, second_unit.id),
            learning_units=[first_unit, second_unit],
        )

        def edge_set(revision: BookRevision) -> set[tuple[UUID, str | None, str | None]]:
            return {
                (
                    mapping.learning_unit_id,
                    mapping.structural_node_key,
                    mapping.content_block_key,
                )
                for mapping in revision.learning_unit_mappings
            }

        unit_by_id = {first_unit.id: first_unit, second_unit.id: second_unit}
        first_plan = StudyPlan(
            lessons=[Lesson(unit_id=first_unit.id), Lesson(unit_id=second_unit.id)]
        )
        reversed_plan = StudyPlan(
            lessons=[Lesson(unit_id=second_unit.id), Lesson(unit_id=first_unit.id)]
        )
        first_revision = BookAssembler().assemble(
            [unit_by_id[lesson.unit_id] for lesson in first_plan.lessons],
            document,
            source_snapshot_id=source_provenance.source_snapshot_id,
            source_provenance=source_provenance,
            processing_run_id=source_provenance.processing_run_id,
        )
        reordered_revision = BookAssembler().assemble(
            [unit_by_id[lesson.unit_id] for lesson in reversed_plan.lessons],
            document,
            source_snapshot_id=source_provenance.source_snapshot_id,
            source_provenance=source_provenance,
            processing_run_id=source_provenance.processing_run_id,
        )
        expected_edges = edge_set(first_revision)
        expected_projection = project_book_navigation(first_revision)
        assert expected_edges == edge_set(reordered_revision)
        assert len(expected_edges) == 3
        first_targets = {
            (structure_key, content_key)
            for unit_id, structure_key, content_key in expected_edges
            if unit_id == first_unit.id
        }
        shared_targets = {
            (structure_key, content_key)
            for unit_id, structure_key, content_key in expected_edges
            if unit_id == second_unit.id
        }
        assert len(first_targets) == 2
        assert len(shared_targets) == 1
        assert first_targets & shared_targets

        repository = BookRepository(session)
        saved = await repository.save_revision(first_revision)
        await session.commit()

    async with factory() as session:
        repository = BookRepository(session)
        hydrated = await repository.find_revision_by_id(saved.id)
        assert hydrated is not None
        assert edge_set(hydrated) == expected_edges
        assert len(hydrated.learning_unit_mappings) == 3
        hydrated_projection = project_book_navigation(hydrated)
        assert hydrated_projection == expected_projection
        content_targets = [
            target for target in hydrated_projection.targets if target.kind.value == "content"
        ]
        assert {page for target in content_targets for page in target.page_numbers} == {1, 2}
        assert all(
            location.source_node_id in target.source_node_ids
            for target in content_targets
            for location in target.source_locations
        )
        saved_reordered = await repository.save_revision(reordered_revision)
        assert saved_reordered.id == saved.id


@pytest.mark.asyncio
async def test_navigation_projection_round_trips_multi_page_content_locations(
    session_factory,
) -> None:
    factory, _engine = session_factory
    async with factory() as session:
        document_id, book_id, unit_ids, source_provenance = await _seed_document_and_units(session)
        base_revision = _make_revision(
            document_id, book_id, unit_ids, source_provenance=source_provenance
        )
        source_one, source_two, _source_three = base_revision.manifest.canonical_source_node_ids
        spanning_block = base_revision.content_blocks[0].model_copy(
            update={
                "source_node_ids": [source_one, source_two],
                "source_locations": [
                    BookSourceLocation(
                        source_node_id=source_one,
                        location=SourceLocation(
                            file="synthetic.pdf", page=2, offset=10, length=20
                        ),
                    ),
                    BookSourceLocation(
                        source_node_id=source_two,
                        location=SourceLocation(
                            file="synthetic.pdf", page=3, offset=40, length=25
                        ),
                    ),
                ],
            }
        )
        dispositions = [
            disposition.model_copy(
                update={
                    "disposition": SourceDispositionType.INCLUDED,
                    "owning_structure_keys": ["chapter:one"],
                    "reason": None,
                }
            )
            if disposition.source_node_id == source_two
            else disposition
            for disposition in base_revision.source_dispositions
        ]
        updated_revision = base_revision.model_copy(
            update={
                "content_blocks": [spanning_block, base_revision.content_blocks[1]],
                "source_dispositions": dispositions,
            }
        )
        revision = BookRevision.model_validate(updated_revision.model_dump(mode="python"))
        expected_projection = project_book_navigation(revision)
        expected_content = next(
            target
            for target in expected_projection.targets
            if target.stable_key == spanning_block.stable_key
        )
        assert expected_content.page_numbers == (2, 3)
        assert {item.source_node_id for item in expected_content.source_locations} == {
            source_one,
            source_two,
        }

        saved = await BookRepository(session).save_revision(revision)
        await session.commit()

    async with factory() as session:
        hydrated = await BookRepository(session).find_revision_by_id(saved.id)
        assert hydrated is not None
        hydrated_projection = project_book_navigation(hydrated)
        assert hydrated_projection == expected_projection
        hydrated_content = next(
            target
            for target in hydrated_projection.targets
            if target.stable_key == spanning_block.stable_key
        )
        assert hydrated_content.page_numbers == (2, 3)
        assert {item.source_node_id for item in hydrated_content.source_locations} == {
            source_one,
            source_two,
        }


@pytest.mark.asyncio
async def test_all_supported_content_and_asset_relationships_round_trip(session_factory) -> None:
    from PIL import Image

    factory, _engine = session_factory
    document_id = uuid4()
    image_buffer = BytesIO()
    Image.new("RGB", (2, 2), (25, 50, 75)).save(image_buffer, format="PNG")
    image_bytes = image_buffer.getvalue()

    def node(
        content: object, order: int, *, metadata: dict[str, object] | None = None
    ) -> DocumentNode:
        return DocumentNode(
            id=uuid4(),
            page=1,
            seq=order,
            content=content,  # type: ignore[arg-type]
            metadata=metadata or {},
        )

    paragraph = node(Paragraph(), 0)
    heading = node(Heading(), 1)
    definition = node(Definition(term="term", definition="meaning"), 2)
    note = node(Note(), 3)
    callout = node(Callout(), 4)
    reference = node(Reference(), 5)
    exercise = node(Exercise(), 6)
    question = node(Question(), 7)
    worked_example = node(WorkedExample(title="Worked", problem="P", solution="S"), 8)
    table = node(
        TableBlock(rows=[TableRow(cells=[CanTableCell(row_span=2, col_span=3, header=True)])]),
        9,
    )
    equation = node(Equation(latex=r"x^2", mathml="<math/>", label="eq. 1"), 10)
    code = node(
        CodeBlock(code="print(1)", language="python", filename="example.py"),
        11,
        metadata={"source_span_id": "listing-1"},
    )
    prior_list = node(ListBlock(items=[ListItem()]), 12)
    nested_list = node(ListBlock(items=[ListItem()]), 14)
    list_block = node(ListBlock(items=[ListItem()], continues_from_node_id=prior_list.id), 13)
    nested_list.parent_id = list_block.id
    list_block.children = [nested_list]
    flat_parent = node(ListBlock(items=[ListItem()]), 26)
    flat_child = node(ListBlock(items=[ListItem()]), 27)
    flat_child.parent_id = flat_parent.id
    form_child = node(TextItem(), 16)
    form = node(FormAreaBlock(display_hint="word_bank"), 15)
    form_child.parent_id = form.id
    form.children = [form_child]
    caption = node(Paragraph(), 18)
    figure = node(
        Figure(
            image_base64=image_bytes,
            format="PNG",
            mimetype="image/png",
            alt_text="diagram",
            caption_node_id=caption.id,
        ),
        17,
    )
    reference.content.target_id = figure.id
    repeated_figure = node(Figure(image_base64=image_bytes, format="PNG"), 19)
    unsupported_metadata = node(MetadataBlock(key="visible", value="value"), 20)
    unsupported_lined_fields = node(LinedFieldGroupBlock(headers=["answer"]), 21)
    link = node(Link(link_type="internal", target_id=figure.id), 22)
    unknown_future = DocumentNode.model_validate(
        {
            "id": str(uuid4()),
            "page": 1,
            "seq": 23,
            "content": {"type": "future_widget", "payload": {"answer": 42}},
        }
    )
    missing_reference_target, missing_link_target = uuid4(), uuid4()
    dangling_reference = node(Reference(target_id=missing_reference_target), 24)
    dangling_link = node(Link(link_type="internal", target_id=missing_link_target), 25)
    nodes = [
        paragraph,
        heading,
        definition,
        note,
        callout,
        reference,
        exercise,
        question,
        worked_example,
        table,
        equation,
        code,
        prior_list,
        list_block,
        nested_list,
        flat_parent,
        flat_child,
        form,
        form_child,
        figure,
        caption,
        repeated_figure,
        unsupported_metadata,
        unsupported_lined_fields,
        link,
        unknown_future,
        dangling_reference,
        dangling_link,
    ]
    document = CanonicalDocument(
        id=document_id, source="synthetic", title="Content round trip", nodes=nodes
    )

    async with factory() as session:
        document_id, _book_id, _unit_ids, source_provenance = await _seed_document_and_units(
            session, source_document=document, select_learning_units=False
        )
        revision = BookAssembler().assemble(
            [],
            document,
            verified_asset_source_node_ids={figure.id, repeated_figure.id},
            source_snapshot_id=source_provenance.source_snapshot_id,
            source_provenance=source_provenance,
            processing_run_id=source_provenance.processing_run_id,
        )
        repository = BookRepository(session)
        await repository.save_revision(revision)
        await session.commit()

    async with factory() as session:
        loaded = await BookRepository(session).find_revision_by_id(revision.id)
        assert loaded is not None
        expected_by_source = {block.source_node_ids[0]: block for block in revision.content_blocks}
        loaded_by_source = {block.source_node_ids[0]: block for block in loaded.content_blocks}
        assert set(loaded_by_source) == set(expected_by_source)
        for source_id, expected in expected_by_source.items():
            actual = loaded_by_source[source_id]
            assert actual.payload.model_dump(mode="json") == expected.payload.model_dump(
                mode="json"
            )
            assert [item.model_dump(mode="json") for item in actual.relationships] == [
                item.model_dump(mode="json") for item in expected.relationships
            ]
            assert actual.source_locations == expected.source_locations
            assert actual.metadata == expected.metadata
            assert actual.transformation_lineage == expected.transformation_lineage
        assert loaded_by_source[exercise.id].payload.type == "exercise"
        assert loaded_by_source[question.id].payload.type == "question"
        assert loaded_by_source[worked_example.id].payload.type == "worked_example"
        assert isinstance(loaded_by_source[unsupported_metadata.id].payload, UnknownBookContent)
        assert isinstance(
            loaded_by_source[unsupported_lined_fields.id].payload, UnknownBookContent
        )
        assert isinstance(loaded_by_source[unknown_future.id].payload, UnknownBookContent)
        assert loaded_by_source[unknown_future.id].payload.original_type == "future_widget"
        assert loaded_by_source[unknown_future.id].payload.original_payload == {
            "type": "future_widget",
            "payload": {"answer": 42},
        }
        assert (
            loaded_by_source[dangling_reference.id].payload.target_id == missing_reference_target
        )
        assert loaded_by_source[dangling_link.id].payload.target_id == missing_link_target
        assert loaded.validation_report.status.value == "invalid"
        dangling_target_findings = [
            item
            for item in loaded.validation_report.diagnostics
            if item.code == "CONTENT_REFERENCE_TARGET_UNRESOLVED"
        ]
        assert {item.details["target_source_node_id"] for item in dangling_target_findings} == {
            str(missing_reference_target),
            str(missing_link_target),
        }
        assert loaded_by_source[unsupported_metadata.id].payload.original_type == "metadata_block"
        assert (
            loaded_by_source[unsupported_lined_fields.id].payload.original_type
            == "lined_field_group"
        )
        assert (
            loaded_by_source[figure.id].payload.asset.source_snapshot_id
            == source_provenance.source_snapshot_id
        )
        assert loaded_by_source[figure.id].relationships[0].relation.value == "caption"
        assert loaded_by_source[reference.id].relationships[0].relation.value == "figure_reference"
        assert loaded_by_source[link.id].relationships[0].relation.value == "figure_reference"
        assert {item.relation.value for item in loaded_by_source[list_block.id].relationships} == {
            "nested",
            "continuation",
        }
        assert [
            (item.target_source_node_id, item.order)
            for item in loaded_by_source[flat_parent.id].relationships
        ] == [(flat_child.id, 0)]
        from learning_platform.services.book_revision_readiness import (
            validate_book_revision_readiness,
        )

        readiness = validate_book_revision_readiness(
            loaded,
            processing_run_id=uuid4(),
            study_plan_version_id=uuid4(),
            study_plan_unit_ids=[],
            eligible_learning_unit_ids=[],
        )
        assert readiness.readiness.learning_readiness.value != "ready"
        assert (
            loaded_by_source[figure.id].payload.asset.asset_id
            == loaded_by_source[repeated_figure.id].payload.asset.asset_id
        )
        assert "image_base64" not in repr(loaded_by_source[figure.id].model_dump(mode="json"))


@pytest.mark.asyncio
async def test_semantic_relationship_round_trip_pins_exact_concept_rows_per_run(
    session_factory,
) -> None:
    factory, _engine = session_factory
    document_id = uuid4()
    first_source = DocumentNode(
        id=uuid4(),
        page=1,
        seq=0,
        source=SourceLocation(file="synthetic", page=1, offset=0, length=5),
        content=Paragraph(text=StyledText(runs=[TextRun(text="force")])),
    )
    second_source = DocumentNode(
        id=uuid4(),
        page=1,
        seq=1,
        source=SourceLocation(file="synthetic", page=1, offset=5, length=8),
        content=Paragraph(text=StyledText(runs=[TextRun(text="acceleration uses force")])),
    )
    document = CanonicalDocument(
        id=document_id,
        source="synthetic",
        title="Semantic edge round trip",
        nodes=[first_source, second_source],
    )
    first_unit_id, second_unit_id, missing_prerequisite_unit_id = uuid4(), uuid4(), uuid4()
    units = [
        LearningUnit(
            id=first_unit_id,
            unit_type=UnitType.TOPIC,
            title="Force",
            learning_objectives=["Explain force"],
            source_node_ids=[first_source.id],
        ),
        LearningUnit(
            id=second_unit_id,
            unit_type=UnitType.TOPIC,
            title="Acceleration",
            learning_objectives=["Explain acceleration"],
            prerequisite_ids=[first_unit_id, missing_prerequisite_unit_id],
            source_node_ids=[second_source.id],
        ),
    ]
    prerequisite_concept = Concept(
        id=uuid4(),
        name="force",
        category=ConceptCategory.CONCEPT,
        source_node_ids=[first_source.id],
    )
    dependent_concept = Concept(
        id=uuid4(),
        name="acceleration",
        category=ConceptCategory.CONCEPT,
        source_node_ids=[second_source.id],
    )
    concept_map = ConceptMap(
        concepts=[prerequisite_concept, dependent_concept],
        relationships=[
            ConceptRelationship(
                source_id=prerequisite_concept.id,
                target_id=dependent_concept.id,
                relation_type=RelationType.PREREQUISITE,
                weight=0.6,
                metadata={
                    "evidence_kind": "named_concept_in_dependent_source_nodes",
                    "evidence_source_node_ids": [str(second_source.id)],
                    "direction": "prerequisite_to_dependent",
                },
            )
        ],
    )

    async with factory() as session:
        document_id, _book_id, _unit_ids, first_provenance = await _seed_document_and_units(
            session,
            source_document=document,
            learning_unit_ids=(first_unit_id, second_unit_id),
            learning_units=units,
        )
        first_run_id = first_provenance.processing_run_id
        concept_repository = ConceptRepository(session)
        await concept_repository.save_concept_map(
            concept_map, document_id, processing_run_id=first_run_id
        )
        (
            first_concept_map,
            first_bindings,
        ) = await concept_repository.find_by_run_with_version_bindings(document_id, first_run_id)
        first_revision = BookAssembler().assemble(
            units,
            document,
            concept_map=first_concept_map,
            concept_version_bindings=first_bindings,
            processing_run_id=first_run_id,
            source_snapshot_id=first_provenance.source_snapshot_id,
            source_provenance=first_provenance,
        )
        first_saved = await BookRepository(session).save_revision(first_revision)
        await session.commit()

    async with factory() as session:
        first_loaded = await BookRepository(session).find_revision_by_id(first_saved.id)
        assert first_loaded is not None
        assert first_loaded.semantic_relationships == first_revision.semantic_relationships
        unresolved_prerequisite = next(
            relationship
            for relationship in first_loaded.semantic_relationships
            if relationship.prerequisite_learning_unit_id == missing_prerequisite_unit_id
        )
        assert unresolved_prerequisite.status == BookSemanticRelationshipStatus.UNRESOLVED
        assert not unresolved_prerequisite.eligible_for_downstream
        assert (
            first_loaded.manifest.semantic_relationship_digest
            == first_revision.manifest.semantic_relationship_digest
        )
        assert (
            first_loaded.manifest.semantic_relationship_binding_digest
            == first_revision.manifest.semantic_relationship_binding_digest
        )
        first_concept_endpoints = [
            endpoint
            for relationship in first_loaded.semantic_relationships
            for endpoint in (
                relationship.concept,
                relationship.prerequisite_concept,
                relationship.dependent_concept,
            )
            if endpoint is not None and endpoint.storage_id is not None
        ]
        assert first_concept_endpoints
        assert {endpoint.processing_run_id for endpoint in first_concept_endpoints} == {
            first_run_id
        }
        first_storage_ids = {endpoint.storage_id for endpoint in first_concept_endpoints}
        assert first_storage_ids == {binding.storage_id for binding in first_bindings.values()}

    async with factory() as session:
        second_provenance = await _stage_source_provenance(session, document, learning_units=units)
        second_run_id = second_provenance.processing_run_id
        concept_repository = ConceptRepository(session)
        await concept_repository.save_concept_map(
            concept_map, document_id, processing_run_id=second_run_id
        )
        (
            second_concept_map,
            second_bindings,
        ) = await concept_repository.find_by_run_with_version_bindings(document_id, second_run_id)
        second_revision = BookAssembler().assemble(
            units,
            document,
            concept_map=second_concept_map,
            concept_version_bindings=second_bindings,
            processing_run_id=second_run_id,
            source_snapshot_id=second_provenance.source_snapshot_id,
            source_provenance=second_provenance,
        )
        assert (
            second_revision.manifest.semantic_relationship_digest
            == first_revision.manifest.semantic_relationship_digest
        )
        assert (
            second_revision.manifest.semantic_relationship_binding_digest
            != first_revision.manifest.semantic_relationship_binding_digest
        )
        assert second_revision.revision_fingerprint != first_revision.revision_fingerprint
        second_saved = await BookRepository(session).save_revision(second_revision)
        await session.commit()

    assert second_saved.id != first_saved.id

    unresolved_candidate = BookAssembler().assemble(
        units,
        document,
        concept_map=second_concept_map,
        concept_version_bindings={},
        processing_run_id=second_run_id,
        source_snapshot_id=second_provenance.source_snapshot_id,
        source_provenance=second_provenance,
        assembler_version="test-unbound-concept-endpoints",
    )
    unresolved_concept_edges = [
        relationship
        for relationship in unresolved_candidate.semantic_relationships
        if relationship.type
        in {
            BookSemanticRelationshipType.COVERS_CONCEPT,
            BookSemanticRelationshipType.CONCEPT_PREREQUISITE_OF,
        }
    ]
    assert unresolved_concept_edges
    assert all(
        relationship.status == BookSemanticRelationshipStatus.UNRESOLVED
        and not relationship.eligible_for_downstream
        for relationship in unresolved_concept_edges
    )
    async with factory() as session:
        unresolved_saved = await BookRepository(session).save_revision(unresolved_candidate)
        await session.commit()
    async with factory() as session:
        unresolved_loaded = await BookRepository(session).find_revision_by_id(unresolved_saved.id)
        assert unresolved_loaded is not None
        unresolved_loaded_concept_edges = [
            relationship
            for relationship in unresolved_loaded.semantic_relationships
            if relationship.type
            in {
                BookSemanticRelationshipType.COVERS_CONCEPT,
                BookSemanticRelationshipType.CONCEPT_PREREQUISITE_OF,
            }
        ]
        assert len(unresolved_loaded_concept_edges) == len(unresolved_concept_edges)
        assert all(
            relationship.status == BookSemanticRelationshipStatus.UNRESOLVED
            and not relationship.eligible_for_downstream
            for relationship in unresolved_loaded_concept_edges
        )

    async with factory() as session:
        reloaded_first = await BookRepository(session).find_revision_by_id(first_saved.id)
        reloaded_second = await BookRepository(session).find_revision_by_id(second_saved.id)
        assert reloaded_first is not None and reloaded_second is not None
        first_pins = {
            endpoint.storage_id
            for relationship in reloaded_first.semantic_relationships
            for endpoint in (
                relationship.concept,
                relationship.prerequisite_concept,
                relationship.dependent_concept,
            )
            if endpoint is not None and endpoint.storage_id is not None
        }
        second_pins = {
            endpoint.storage_id
            for relationship in reloaded_second.semantic_relationships
            for endpoint in (
                relationship.concept,
                relationship.prerequisite_concept,
                relationship.dependent_concept,
            )
            if endpoint is not None and endpoint.storage_id is not None
        }
        assert first_pins == {binding.storage_id for binding in first_bindings.values()}
        assert second_pins == {binding.storage_id for binding in second_bindings.values()}
        assert first_pins.isdisjoint(second_pins)
        assert {
            endpoint.processing_run_id
            for relationship in reloaded_first.semantic_relationships
            for endpoint in (
                relationship.concept,
                relationship.prerequisite_concept,
                relationship.dependent_concept,
            )
            if endpoint is not None and endpoint.storage_id is not None
        } == {first_run_id}
        assert {
            endpoint.processing_run_id
            for relationship in reloaded_second.semantic_relationships
            for endpoint in (
                relationship.concept,
                relationship.prerequisite_concept,
                relationship.dependent_concept,
            )
            if endpoint is not None and endpoint.storage_id is not None
        } == {second_run_id}

    anchor_source_candidate = BookAssembler().assemble(
        units,
        document,
        concept_map=second_concept_map,
        concept_version_bindings=second_bindings,
        processing_run_id=second_run_id,
        source_snapshot_id=second_provenance.source_snapshot_id,
        source_provenance=second_provenance,
        assembler_version="test-wrong-concept-relationship-source-anchor",
    )
    concept_prerequisite = next(
        relationship
        for relationship in anchor_source_candidate.semantic_relationships
        if relationship.type == BookSemanticRelationshipType.CONCEPT_PREREQUISITE_OF
    )
    corrupted_evidence = concept_prerequisite.evidence[0].model_copy(
        update={"source_node_ids": [first_source.id]}
    )
    corrupted_relationship = concept_prerequisite.model_copy(
        update={"evidence": [corrupted_evidence]}
    )
    corrupted_relationships = [
        corrupted_relationship if item.id == concept_prerequisite.id else item
        for item in anchor_source_candidate.semantic_relationships
    ]
    corrupted_manifest = BookRevisionManifest.model_validate(
        {
            **anchor_source_candidate.manifest.model_dump(mode="python"),
            "semantic_relationship_digest": semantic_relationship_digest(
                corrupted_relationships, schema_version=2
            ),
        }
    )
    corrupted_anchor_candidate = BookRevision.model_validate(
        {
            **anchor_source_candidate.model_dump(mode="python"),
            "manifest": corrupted_manifest,
            "semantic_relationships": corrupted_relationships,
        }
    )
    async with factory() as session:
        with pytest.raises(ValueError, match="anchors do not match the exact run-scoped"):
            await BookRepository(session).save_revision(corrupted_anchor_candidate)
        await session.rollback()

    bad_bindings = {
        semantic_id: binding.model_copy(update={"storage_id": uuid4()})
        for semantic_id, binding in second_bindings.items()
    }
    bad_candidate = BookAssembler().assemble(
        units,
        document,
        concept_map=second_concept_map,
        concept_version_bindings=bad_bindings,
        processing_run_id=second_run_id,
        source_snapshot_id=second_provenance.source_snapshot_id,
        source_provenance=second_provenance,
    )
    async with factory() as session:
        with pytest.raises(ValueError, match="exact version"):
            await BookRepository(session).save_revision(bad_candidate)
        await session.rollback()

    async with factory() as session:
        assert await BookRepository(session).find_revision_by_id(bad_candidate.id) is None

    semantic_ids = list(second_bindings)
    swapped_bindings = {
        semantic_id: second_bindings[semantic_id].model_copy(
            update={"storage_id": second_bindings[semantic_ids[1 - index]].storage_id}
        )
        for index, semantic_id in enumerate(semantic_ids)
    }
    bad_semantic_binding_candidate = BookAssembler().assemble(
        units,
        document,
        concept_map=second_concept_map,
        concept_version_bindings=swapped_bindings,
        processing_run_id=second_run_id,
        source_snapshot_id=second_provenance.source_snapshot_id,
        source_provenance=second_provenance,
        assembler_version="test-wrong-semantic-storage-binding",
    )
    async with factory() as session:
        with pytest.raises(ValueError, match="exact version"):
            await BookRepository(session).save_revision(bad_semantic_binding_candidate)
        await session.rollback()
    async with factory() as session:
        assert (
            await BookRepository(session).find_revision_by_id(bad_semantic_binding_candidate.id)
            is None
        )

    async with factory() as session:
        stored_first = await session.get(BookRevisionRow, first_saved.id)
        assert stored_first is not None
        stored_first.semantic_relationship_digest = "f" * 64
        await session.commit()
    async with factory() as session:
        with pytest.raises(ValueError, match="digest verification failed"):
            await BookRepository(session).find_revision_by_id(first_saved.id)
    async with factory() as session:
        stored_second = await session.get(BookRevisionRow, second_saved.id)
        assert stored_second is not None
        stored_second.semantic_relationship_binding_digest = "0" * 64
        await session.commit()
    async with factory() as session:
        with pytest.raises(ValueError, match="digest verification failed"):
            await BookRepository(session).find_revision_by_id(second_saved.id)


async def _publish_revision_for_test(session: AsyncSession, revision: BookRevision) -> UUID:
    run_repository = ProcessingRunRepository(session)
    run_id = revision.manifest.processing_run_id
    snapshot_id = revision.manifest.source_snapshot_id
    assert run_id is not None and snapshot_id is not None
    run = await run_repository.find_run(run_id)
    assert run is not None
    if run.status == "queued":
        await run_repository.transition_run(run.id, "running")
    await run_repository.select_artifact(
        run.id,
        snapshot_id,
        book_id=revision.book_id,
        book_revision_id=revision.id,
    )
    if run.status != "completed":
        await run_repository.transition_run(run.id, "completed")
    assert await run_repository.publish_run(revision.manifest.source_document_id, run.id)
    return run.id


async def _stage_source_provenance(
    session: AsyncSession,
    document: CanonicalDocument,
    *,
    learning_units: list[LearningUnit] | None = None,
) -> BookSourceProvenance:
    run = await ProcessingRunRepository(session).create_run(document.id)
    if learning_units:
        version_ids = {unit.id: uuid4() for unit in learning_units}
        if any(unit.parent_id is not None for unit in learning_units):
            raise ValueError("test source-provenance helper only supports root LearningUnits")
        session.add_all(
            [
                LearningUnitRow(
                    id=version_ids[unit.id],
                    document_id=document.id,
                    identity_id=unit.id,
                    processing_run_id=run.id,
                    unit_type=unit.unit_type.value,
                    title=unit.title,
                    description=unit.description,
                    difficulty=unit.difficulty.value,
                    estimated_study_time_minutes=unit.estimated_study_time_minutes,
                    learning_objectives_json=unit.learning_objectives,
                    content_references_json=[
                        item.model_dump(mode="json") for item in unit.content_references
                    ],
                    definitions_json=[item.model_dump(mode="json") for item in unit.definitions],
                    examples_json=[item.model_dump(mode="json") for item in unit.examples],
                    figures_json=[item.model_dump(mode="json") for item in unit.figures],
                    tables_json=[item.model_dump(mode="json") for item in unit.tables],
                    equations_json=[item.model_dump(mode="json") for item in unit.equations],
                    exercises_json=[item.model_dump(mode="json") for item in unit.exercises],
                    source_node_ids_json=[str(item) for item in unit.source_node_ids],
                    children_ids_json=[str(item) for item in unit.children_ids],
                    prerequisite_ids_json=[str(item) for item in unit.prerequisite_ids],
                    metadata_json=unit.metadata,
                )
                for unit in learning_units
            ]
        )
        await session.flush()
        session.add_all(
            [
                DocumentProcessingRunUnitRow(
                    document_id=document.id,
                    processing_run_id=run.id,
                    identity_id=unit.id,
                    learning_unit_version_id=version_ids[unit.id],
                )
                for unit in learning_units
            ]
        )
        await session.flush()
    source_archive_id = (
        document.metadata.extraction.archive_id
        if document.metadata.extraction is not None
        else None
    )
    snapshot = await DocumentRepository(session).stage_source_snapshot(
        document.id,
        run.id,
        document,
        source_archive_id=source_archive_id,
    )
    return BookSourceProvenance(
        source_document_id=document.id,
        processing_run_id=run.id,
        source_snapshot_id=snapshot.id,
        source_snapshot_digest=snapshot.source_digest,
        source_type=snapshot.source_type,
        source_archive_id=snapshot.source_archive_id,
    )


async def _stage_no_book_run_for_test(session: AsyncSession, document_id: UUID) -> UUID:
    run_repository = ProcessingRunRepository(session)
    run = await run_repository.create_run(document_id)
    await run_repository.transition_run(run.id, "running")
    snapshot = await run_repository.create_source_snapshot(
        run.id,
        source="synthetic no-book publication source",
        title="No Book",
        source_digest=_fingerprint("no-book-source"),
    )
    await run_repository.select_artifact(run.id, snapshot.id)
    await run_repository.transition_run(run.id, "completed")
    return run.id


@pytest.mark.asyncio
async def test_staged_revisions_remain_append_only_until_run_publication(session_factory) -> None:
    factory, _engine = session_factory
    async with factory() as session:
        document_id, book_id, unit_ids, source_provenance = await _seed_document_and_units(session)
        repository = BookRepository(session)
        first = _make_revision(document_id, book_id, unit_ids, source_provenance=source_provenance)
        saved_first = await repository.save_revision(first)
        assert not saved_first.is_current
        assert await repository.next_revision_number(document_id) == 2
        assert await repository.find_current_revision_by_document(document_id) is None

        same_fingerprint = _make_revision(
            document_id,
            book_id,
            unit_ids,
            source_provenance=source_provenance,
            revision_number=99,
            fingerprint=first.revision_fingerprint,
        )
        same_fingerprint = same_fingerprint.model_copy(
            update={
                "root": same_fingerprint.root.model_copy(update={"title": "Ignored reassembly"})
            }
        )
        idempotent = await repository.save_revision(same_fingerprint, shelf_id=uuid4())
        assert idempotent.id == saved_first.id
        assert idempotent.revision_number == first.revision_number
        assert not idempotent.is_current
        book_row = await session.get(BookRow, book_id)
        assert book_row is not None
        assert book_row.title == first.root.title
        assert book_row.book_shelf_id is None

        first_run_id = await _publish_revision_for_test(session, first)
        selected_first = await repository.find_current_revision_by_document(document_id)
        assert selected_first is not None and selected_first.id == first.id
        assert selected_first.is_current

        second_provenance = await _stage_source_provenance(
            session,
            _fixture_source_document(document_id),
            learning_units=[
                LearningUnit(
                    id=unit_id,
                    unit_type=UnitType.LESSON,
                    title=f"Unit {index}",
                )
                for index, unit_id in enumerate(unit_ids, start=1)
            ],
        )
        second = _make_revision(
            document_id,
            book_id,
            unit_ids,
            source_provenance=second_provenance,
            revision_number=99,
        )
        saved_second = await repository.save_revision(second)
        assert not saved_second.is_current
        still_current = await repository.find_current_revision_by_document(document_id)
        assert still_current is not None and still_current.id == first.id
        first_before_publish = await repository.find_revision_by_id(first.id)
        assert first_before_publish is not None and first_before_publish.is_current

        second_run_id = await _publish_revision_for_test(session, second)
        selected_second = await repository.find_current_revision_by_document(document_id)
        historical_first = await repository.find_revision_by_processing_run_id(first_run_id)
        historical_second = await repository.find_revision_by_processing_run_id(second_run_id)
        assert selected_second is not None and selected_second.id == second.id
        assert selected_second.is_current
        assert historical_first is not None and historical_first.id == first.id
        assert not historical_first.is_current
        assert historical_second is not None and historical_second.id == second.id
        assert historical_second.is_current
        assert await repository.find_revision_by_processing_run_id(uuid4()) is None
        await session.commit()


@pytest.mark.asyncio
async def test_no_book_publication_clears_legacy_current_marker_after_cas(session_factory) -> None:
    factory, _engine = session_factory
    async with factory() as session:
        document_id, book_id, unit_ids, source_provenance = await _seed_document_and_units(session)
        repository = BookRepository(session)
        revision = await repository.save_revision(
            _make_revision(document_id, book_id, unit_ids, source_provenance=source_provenance)
        )
        await _publish_revision_for_test(session, revision)
        before_publication = await repository.find_revision_by_id(revision.id)
        assert before_publication is not None and before_publication.is_current

        no_book_run_id = await _stage_no_book_run_for_test(session, document_id)
        with pytest.raises(ValueError, match="published current run"):
            await repository.mark_current_revision_for_run(no_book_run_id)
        before_cas = await repository.find_revision_by_id(revision.id)
        assert before_cas is not None and before_cas.is_current

        run_repository = ProcessingRunRepository(session)
        assert await run_repository.publish_run(document_id, no_book_run_id)
        before_marker_sync = await repository.find_revision_by_id(revision.id)
        assert before_marker_sync is not None and not before_marker_sync.is_current

        after_publication = await repository.find_revision_by_id(revision.id)
        assert after_publication is not None and not after_publication.is_current
        assert await repository.find_current_revision_by_document(document_id) is None
        assert await repository.find_revision_by_processing_run_id(no_book_run_id) is None
        await session.commit()


@pytest.mark.asyncio
async def test_save_revision_does_not_commit_and_caller_can_rollback(session_factory) -> None:
    factory, _engine = session_factory
    async with factory() as session:
        document_id, book_id, unit_ids, source_provenance = await _seed_document_and_units(session)
        revision = _make_revision(
            document_id, book_id, unit_ids, source_provenance=source_provenance
        )
        await BookRepository(session).save_revision(revision)
        assert session.in_transaction()
        await session.rollback()

    async with factory() as session:
        assert await session.get(BookRow, book_id) is None
        assert await BookRepository(session).find_revision_by_id(revision.id) is None


def _ready_revision(
    document_id: UUID,
    book_id: UUID,
    unit_ids: tuple[UUID, UUID],
    source_provenance: BookSourceProvenance,
) -> BookRevision:
    revision = _make_revision(document_id, book_id, unit_ids, source_provenance=source_provenance)
    return revision.model_copy(
        update={
            "is_current": True,
            "content_blocks": [
                revision.content_blocks[0],
                revision.content_blocks[1].model_copy(update={"payload": Paragraph()}),
            ],
            "learning_unit_mappings": [
                revision.learning_unit_mappings[0],
                revision.learning_unit_mappings[1].model_copy(
                    update={
                        "evidence": [
                            LearningMappingEvidence(
                                kind="content",
                                reference="explicit unit-to-content link",
                                grade=EvidenceGrade.HIGH,
                            )
                        ]
                    }
                ),
            ],
        }
    )


def _domain_units(unit_ids: tuple[UUID, UUID]) -> list[LearningUnit]:
    return [
        LearningUnit(id=unit_id, unit_type=UnitType.LESSON, title=f"Unit {index}")
        for index, unit_id in enumerate(unit_ids, start=1)
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("plan_kind", "expected_readiness"),
    [
        ("missing", LearningReadinessStatus.BLOCKED),
        ("mismatch", LearningReadinessStatus.BLOCKED),
    ],
)
async def test_non_ready_revision_is_persisted_without_agent_enqueue(
    session_factory, monkeypatch, plan_kind, expected_readiness
) -> None:
    from learning_platform.infrastructure.persistence.repositories.agent_process import (
        AgentProcessRepository,
    )
    from learning_platform.services.book_studyplan_integrity import (
        validate_and_record_book_study_plan,
    )
    from learning_platform.services.pipeline_run import PipelineRunRecorder

    factory, _engine = session_factory
    enqueue = AsyncMock()
    monkeypatch.setattr(AgentProcessRepository, "create_entry", enqueue)
    monkeypatch.setattr(PipelineRunRecorder, "record_book_event", AsyncMock())
    async with factory() as session:
        document_id, book_id, unit_ids, source_provenance = await _seed_document_and_units(session)
        if plan_kind == "missing":
            plan = None
        else:
            plan = StudyPlan(lessons=[Lesson(unit_id=unit_ids[0], title="Only one unit")])
            await StudyPlanRepository(session).save_plan(plan, document_id)
        revision = _ready_revision(document_id, book_id, unit_ids, source_provenance)
        saved = await validate_and_record_book_study_plan(
            session,
            revision,
            _domain_units(unit_ids),
            source_label="synthetic",
            enqueue_agent=True,
        )

        assert saved.readiness.learning_readiness == expected_readiness
        assert session.in_transaction()
        current = await BookRepository(session).find_current_revision_by_document(document_id)
        assert current is None
        codes = {diagnostic.code for diagnostic in saved.validation_report.diagnostics}
        assert "REVISION_NOT_CURRENT" in codes
        enqueue.assert_not_awaited()


@pytest.mark.asyncio
async def test_study_plan_change_persists_a_new_assessment_without_new_book_revision(
    session_factory, monkeypatch
) -> None:
    from learning_platform.infrastructure.persistence.models.book_readiness_assessment import (
        BookReadinessAssessmentRow,
    )
    from learning_platform.infrastructure.persistence.repositories.book_readiness_assessment import (
        BookReadinessAssessmentRepository,
    )
    from learning_platform.services.book_studyplan_integrity import (
        validate_and_record_book_study_plan,
    )
    from learning_platform.services.pipeline_run import PipelineRunRecorder

    factory, _engine = session_factory
    monkeypatch.setattr(PipelineRunRecorder, "record_book_event", AsyncMock())

    async with factory() as session:
        document_id, book_id, unit_ids, source_provenance = await _seed_document_and_units(session)
        plan = StudyPlan(
            lessons=[
                Lesson(unit_id=unit_id, title=f"Plan unit {index}")
                for index, unit_id in enumerate(unit_ids)
            ]
        )
        await StudyPlanRepository(session).save_plan(plan, document_id)
        revision = _ready_revision(document_id, book_id, unit_ids, source_provenance)
        process_id = uuid4()
        first = await validate_and_record_book_study_plan(
            session,
            revision,
            _domain_units(unit_ids),
            source_label="synthetic",
            document_process_id=process_id,
        )
        second = await validate_and_record_book_study_plan(
            session,
            revision,
            _domain_units(unit_ids),
            source_label="synthetic",
            document_process_id=process_id,
        )
        first_readiness = first.readiness
        first_report = first.validation_report

        replacement = StudyPlan(
            lessons=[Lesson(unit_id=unit_ids[0], title="Changed plan version")]
        )
        await StudyPlanRepository(session).save_plan(replacement, document_id)
        changed = await validate_and_record_book_study_plan(
            session,
            revision,
            _domain_units(unit_ids),
            source_label="synthetic",
            document_process_id=process_id,
        )

        assert first.readiness.learning_readiness == LearningReadinessStatus.BLOCKED
        assert first.id == second.id
        assert changed.readiness.learning_readiness == LearningReadinessStatus.BLOCKED
        assert changed.book_revision_id == first.book_revision_id == revision.id
        assert changed.study_plan_version_id is None
        assert changed.id == first.id
        assert await BookRepository(session).next_revision_number(document_id) == 2
        old_plan = await StudyPlanRepository(session).find_by_version(plan.id)
        assert old_plan is not None
        assert await StudyPlanRepository(session).find_by_document(document_id) is None
        persisted_old = await BookReadinessAssessmentRepository(session).find_by_id(first.id)
        assert persisted_old is not None
        assert persisted_old.readiness == first_readiness
        assert persisted_old.validation_report == first_report
        assessments = (await session.scalars(select(BookReadinessAssessmentRow))).all()
        assert len(assessments) == 1
        rows = (await session.scalars(select(AgentProcessRow))).all()
        assert rows == []
        assert session.in_transaction()


async def _stage_candidate_run(
    session: AsyncSession,
    revision: BookRevision,
    plan: StudyPlan,
    *,
    complete: bool = True,
    required_artifacts: list[str] | None = None,
    persisted_artifacts: list[str] | None = None,
):
    required = required_artifacts or [
        "source_snapshot",
        "learning_units",
        "annotations",
        "concepts",
        "knowledge_graph",
        "study_plan",
    ]
    persisted = persisted_artifacts if persisted_artifacts is not None else required
    run_repository = ProcessingRunRepository(session)
    run = await run_repository.create_run(
        revision.manifest.source_document_id,
        detail_json={
            "pipeline_complete": complete,
            "pipeline_stage_outcome": {
                "status": "complete" if complete else "incomplete",
                "units_completed": complete,
                "required_artifacts": required,
                "artifact_outputs_persisted": persisted,
            },
        },
    )
    await run_repository.transition_run(run.id, "running")
    metadata_json = {"extraction": {"source_sha256": revision.manifest.source_digest}}
    snapshot_payload = {
        "source": "synthetic staged source",
        "source_type": None,
        "title": revision.root.title,
        "metadata": metadata_json,
        "nodes": [],
    }
    snapshot_digest = hashlib.sha256(
        json.dumps(
            snapshot_payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode("utf-8")
    ).hexdigest()
    snapshot = await run_repository.create_source_snapshot(
        run.id,
        source="synthetic staged source",
        title=revision.root.title,
        source_digest=snapshot_digest,
        metadata_json=metadata_json,
        source_archive_id=revision.manifest.source_archive_id,
    )
    await run_repository.select_artifact(
        run.id,
        snapshot.id,
        study_plan_version_id=plan.id,
    )
    return run


@pytest.mark.asyncio
async def test_same_revision_and_plan_are_run_scoped_and_stale_ready_run_is_rejected(
    session_factory, monkeypatch
) -> None:
    from learning_platform.infrastructure.persistence.repositories.agent_process import (
        AgentProcessRepository,
        AgentRevisionNotEligibleError,
    )
    from learning_platform.infrastructure.persistence.repositories.book_readiness_assessment import (
        BookReadinessAssessmentRepository,
    )
    from learning_platform.services.book_studyplan_integrity import (
        validate_and_record_book_study_plan,
    )
    from learning_platform.services.pipeline_run import PipelineRunRecorder

    factory, _engine = session_factory
    monkeypatch.setattr(PipelineRunRecorder, "record_book_event", AsyncMock())
    async with factory() as session:
        document_id, book_id, unit_ids, source_provenance = await _seed_document_and_units(session)
        plan = StudyPlan(lessons=[Lesson(unit_id=unit_id) for unit_id in unit_ids])
        await StudyPlanRepository(session).save_plan(plan, document_id)
        revision = _ready_revision(document_id, book_id, unit_ids, source_provenance)
        pagewise_artifacts = ["source_snapshot", "learning_units", "study_plan"]
        winner = await _stage_candidate_run(
            session,
            revision,
            plan,
            required_artifacts=pagewise_artifacts,
        )
        stale = await _stage_candidate_run(
            session,
            revision,
            plan,
            required_artifacts=pagewise_artifacts,
        )
        winner_artifact = await session.scalar(
            select(DocumentProcessingRunArtifactRow).where(
                DocumentProcessingRunArtifactRow.processing_run_id == winner.id
            )
        )
        assert winner_artifact is not None
        winner_snapshot = await session.get(
            CanonicalSourceSnapshotRow, winner_artifact.canonical_source_snapshot_id
        )
        assert winner_snapshot is not None
        assert winner_snapshot.source_digest != revision.manifest.source_digest

        first = await validate_and_record_book_study_plan(
            session,
            revision,
            _domain_units(unit_ids),
            source_label="synthetic",
            processing_run_id=winner.id,
        )
        second = await validate_and_record_book_study_plan(
            session,
            revision,
            _domain_units(unit_ids),
            source_label="synthetic",
            processing_run_id=stale.id,
        )

        assert first.readiness.learning_readiness == LearningReadinessStatus.READY
        assert second.readiness.learning_readiness == LearningReadinessStatus.READY
        assert first.book_revision_id == second.book_revision_id == revision.id
        assert first.study_plan_version_id == second.study_plan_version_id == plan.id
        assert first.unit_set_digest == second.unit_set_digest
        assert first.id != second.id
        assert winner.status == "published"
        assert stale.status == "superseded"

        pointer = await ProcessingRunRepository(session).find_current_pointer(document_id)
        assert pointer is not None and pointer.processing_run_id == winner.id
        rows = (await session.scalars(select(AgentProcessRow))).all()
        assert len(rows) == 1
        assert rows[0].processing_run_id == winner.id
        assert rows[0].readiness_assessment_id == first.id
        with pytest.raises(AgentRevisionNotEligibleError, match="current run artifact"):
            await AgentProcessRepository(session).require_ready_current_assessment(
                document_id,
                revision.id,
                plan.id,
                second.id,
                stale.id,
            )
        current_assessment = await BookReadinessAssessmentRepository(
            session
        ).find_current_for_document(document_id)
        assert current_assessment is not None and current_assessment.id == first.id


@pytest.mark.asyncio
@pytest.mark.parametrize("mismatch", ["canonical", "raw"])
async def test_readiness_rejects_snapshot_digest_mismatch(
    session_factory, monkeypatch, mismatch
) -> None:
    from learning_platform.services.book_studyplan_integrity import (
        _canonical_snapshot_digest,
        validate_and_record_book_study_plan,
    )
    from learning_platform.services.pipeline_run import PipelineRunRecorder

    factory, _engine = session_factory
    monkeypatch.setattr(PipelineRunRecorder, "record_book_event", AsyncMock())
    async with factory() as session:
        document_id, book_id, unit_ids, source_provenance = await _seed_document_and_units(session)
        plan = StudyPlan(lessons=[Lesson(unit_id=unit_id) for unit_id in unit_ids])
        await StudyPlanRepository(session).save_plan(plan, document_id)
        revision = _ready_revision(document_id, book_id, unit_ids, source_provenance)
        run = await _stage_candidate_run(session, revision, plan)
        artifact = await session.scalar(
            select(DocumentProcessingRunArtifactRow).where(
                DocumentProcessingRunArtifactRow.processing_run_id == run.id
            )
        )
        assert artifact is not None
        snapshot = await session.get(
            CanonicalSourceSnapshotRow, artifact.canonical_source_snapshot_id
        )
        assert snapshot is not None
        if mismatch == "canonical":
            snapshot.source_digest = "f" * 64
        else:
            snapshot.metadata_json = {"extraction": {"source_sha256": "f" * 64}}
            snapshot.source_digest = _canonical_snapshot_digest(snapshot)

        with pytest.raises(ValueError, match="raw-source and archive provenance"):
            await validate_and_record_book_study_plan(
                session,
                revision,
                _domain_units(unit_ids),
                source_label="synthetic",
                processing_run_id=run.id,
            )

        assert await ProcessingRunRepository(session).find_current_pointer(document_id) is None


@pytest.mark.asyncio
async def test_complete_blocked_candidate_publishes_without_agent_enqueue(
    session_factory, monkeypatch
) -> None:
    from learning_platform.infrastructure.persistence.repositories.book_readiness_assessment import (
        BookReadinessAssessmentRepository,
    )
    from learning_platform.services.book_studyplan_integrity import (
        validate_and_record_book_study_plan,
    )
    from learning_platform.services.pipeline_run import PipelineRunRecorder

    factory, _engine = session_factory
    monkeypatch.setattr(PipelineRunRecorder, "record_book_event", AsyncMock())
    async with factory() as session:
        document_id, book_id, unit_ids, source_provenance = await _seed_document_and_units(session)
        plan = StudyPlan(lessons=[Lesson(unit_id=unit_ids[0])])
        await StudyPlanRepository(session).save_plan(plan, document_id)
        revision = _ready_revision(document_id, book_id, unit_ids, source_provenance)
        run = await _stage_candidate_run(session, revision, plan)

        assessment = await validate_and_record_book_study_plan(
            session,
            revision,
            _domain_units(unit_ids),
            source_label="synthetic",
            processing_run_id=run.id,
        )

        assert assessment.readiness.learning_readiness == LearningReadinessStatus.BLOCKED
        assert run.status == "published"
        pointer = await ProcessingRunRepository(session).find_current_pointer(document_id)
        assert pointer is not None and pointer.processing_run_id == run.id
        persisted = await BookReadinessAssessmentRepository(session).find_current_for_document(
            document_id
        )
        assert persisted is not None and persisted.id == assessment.id
        assert (await session.scalars(select(AgentProcessRow))).all() == []


@pytest.mark.asyncio
@pytest.mark.parametrize("missing_artifact", ["source_snapshot", "learning_units"])
async def test_incomplete_candidate_does_not_replace_current_run_or_enqueue(
    session_factory, monkeypatch, missing_artifact
) -> None:
    from learning_platform.services.book_studyplan_integrity import (
        validate_and_record_book_study_plan,
    )
    from learning_platform.services.pipeline_run import PipelineRunRecorder

    factory, _engine = session_factory
    monkeypatch.setattr(PipelineRunRecorder, "record_book_event", AsyncMock())
    async with factory() as session:
        document_id, book_id, unit_ids, source_provenance = await _seed_document_and_units(session)
        plan = StudyPlan(lessons=[Lesson(unit_id=unit_id) for unit_id in unit_ids])
        await StudyPlanRepository(session).save_plan(plan, document_id)
        revision = _ready_revision(document_id, book_id, unit_ids, source_provenance)
        current_run = await _stage_candidate_run(session, revision, plan)
        await validate_and_record_book_study_plan(
            session,
            revision,
            _domain_units(unit_ids),
            source_label="synthetic",
            processing_run_id=current_run.id,
        )
        required_artifacts = ["source_snapshot", "learning_units", "study_plan"]
        candidate = await _stage_candidate_run(
            session,
            revision,
            plan,
            required_artifacts=required_artifacts,
            persisted_artifacts=[item for item in required_artifacts if item != missing_artifact],
        )

        with pytest.raises(ValueError, match="operationally incomplete"):
            await validate_and_record_book_study_plan(
                session,
                revision,
                _domain_units(unit_ids),
                source_label="synthetic",
                processing_run_id=candidate.id,
            )

        pointer = await ProcessingRunRepository(session).find_current_pointer(document_id)
        assert pointer is not None and pointer.processing_run_id == current_run.id
        rows = (await session.scalars(select(AgentProcessRow))).all()
        assert len(rows) == 1
        assert rows[0].processing_run_id == current_run.id
