"""SQLite-only tests for run-scoped DocumentPersister writes."""

from __future__ import annotations

from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from learning_platform.core.source_identity import stable_doc_id
from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.knowledge_graph import (
    KnowledgeGraphRow,
)
from learning_platform.infrastructure.persistence.models.learning_unit import LearningUnitRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    CanonicalSourceSnapshotRow,
    DocumentProcessingRunArtifactRow,
    DocumentProcessingRunRow,
    DocumentProcessingRunUnitRow,
    LearningUnitLineageRow,
)
from learning_platform.infrastructure.persistence.repositories.book_process import (
    BookProcessRepository,
)
from learning_platform.infrastructure.persistence.repositories.document import DocumentRepository
from learning_platform.infrastructure.persistence.repositories.document_process import (
    DocumentProcessRepository,
)
from learning_platform.infrastructure.persistence.repositories.learning_unit import (
    LearningUnitRepository,
)
from learning_platform.infrastructure.persistence.repositories.processing_run import (
    ProcessingRunRepository,
)
from learning_platform.infrastructure.persistence.repositories.sequence import StudyPlanRepository
from learning_platform.models.concept import Concept, ConceptCategory, ConceptMap
from learning_platform.models.document import (
    CanonicalDocument,
    DocumentNode,
    Paragraph,
    StyledText,
    TextRun,
)
from learning_platform.models.knowledge_graph import GraphNode, KnowledgeGraph, NodeType
from learning_platform.models.learning_unit import LearningUnit, UnitType
from learning_platform.models.sequence import Lesson, StudyPlan
from learning_platform.pipeline.document_loop import LoopDocumentOutput
from learning_platform.pipeline.orchestrator import PipelineResult
from learning_platform.service import LearningPlatformService
from learning_platform.services.book_studyplan_integrity import require_complete_pipeline_run
from learning_platform.services.document_persister import DocumentPersister


@pytest.fixture
async def session_factory():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_foreign_keys(connection, _connection_record) -> None:
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    yield factory
    await engine.dispose()


def _result(
    source: str,
    *,
    title: str = "Synthetic",
    description: str = "v1",
    source_node_id: UUID | None = None,
    unit_id: UUID | None = None,
    concept_unit_ids: list[UUID] | None = None,
) -> PipelineResult:
    node_id = source_node_id or uuid4()
    document = CanonicalDocument(
        source=source,
        title=title,
        nodes=[
            DocumentNode(
                id=node_id,
                content=Paragraph(text=StyledText(runs=[TextRun(text=title)])),
            )
        ],
    )
    unit = LearningUnit(
        id=unit_id or uuid4(),
        unit_type=UnitType.LESSON,
        title="Synthetic lesson",
        description=description,
        source_node_ids=[node_id],
    )
    concept = Concept(
        name=f"concept-{title}",
        category=ConceptCategory.CONCEPT,
        importance=0.5,
        source_unit_ids=concept_unit_ids or [],
    )
    graph = KnowledgeGraph(
        nodes=[GraphNode(node_type=NodeType.UNIT, label="lesson", unit_id=unit.id)]
    )
    plan = StudyPlan(
        title="Synthetic plan",
        lessons=[Lesson(unit_id=unit.id, title=unit.title)],
    )
    output = LoopDocumentOutput(
        document=document,
        pages=[],
        units=[unit],
        concepts=ConceptMap(concepts=[concept]),
        graph=graph,
        study_plan=plan,
        annotations=[],
    )
    return PipelineResult(
        document=document,
        annotations=[],
        units=[unit],
        concepts=output.concepts,
        graph=graph,
        study_plan=plan,
        pages=[],
        documents=[output],
    )


async def _publish_seeded_run(
    session: AsyncSession, document_id: UUID, processing_run_id: UUID
) -> None:
    repository = ProcessingRunRepository(session)
    await repository.transition_run(processing_run_id, "completed")
    assert await repository.publish_run(document_id, processing_run_id)


@pytest.mark.asyncio
async def test_full_rerun_retains_prior_unit_graph_and_run_history(session_factory) -> None:
    document_id = uuid4()
    async with session_factory() as session:
        first = _result("synthetic://source", title="First", description="first")
        await DocumentPersister().persist(session, first, first.document.source, document_id)
        first_run = await session.scalar(
            select(DocumentProcessingRunRow).where(
                DocumentProcessingRunRow.document_id == document_id
            )
        )
        assert first_run is not None
        first_run_id = first_run.id
        assert first_run.status == "running"
        assert await ProcessingRunRepository(session).find_current_run(document_id) is None
        await _publish_seeded_run(session, document_id, first_run_id)
        current_before = await ProcessingRunRepository(session).find_current_run(document_id)
        assert current_before is not None and current_before.id == first_run_id
        projection_before = await session.get(CanonicalDocumentRow, document_id)
        assert projection_before is not None
        projection_snapshot = (
            projection_before.source,
            projection_before.title,
            projection_before.metadata_json,
            projection_before.nodes_json,
            projection_before.owner_sub,
        )
        await session.commit()

        second = _result("synthetic://source", title="Second", description="second")
        await DocumentPersister().persist(session, second, second.document.source, document_id)
        current = await ProcessingRunRepository(session).find_current_run(document_id)
        candidate = await session.scalar(
            select(DocumentProcessingRunRow).where(
                DocumentProcessingRunRow.document_id == document_id,
                DocumentProcessingRunRow.id != first_run_id,
            )
        )
        projection_after = await session.get(CanonicalDocumentRow, document_id)
        unit_versions = list(
            (
                await session.scalars(
                    select(LearningUnitRow).where(LearningUnitRow.document_id == document_id)
                )
            ).all()
        )
        graph_versions = list(
            (
                await session.scalars(
                    select(KnowledgeGraphRow).where(KnowledgeGraphRow.document_id == document_id)
                )
            ).all()
        )

        assert current is not None and current.id == first_run_id
        assert candidate is not None and candidate.status == "running"
        assert candidate.detail_json["pipeline_complete"] is True
        assert projection_after is not None
        assert (
            projection_after.source,
            projection_after.title,
            projection_after.metadata_json,
            projection_after.nodes_json,
            projection_after.owner_sub,
        ) == projection_snapshot
        assert len(unit_versions) == 2
        assert {row.processing_run_id for row in unit_versions} == {
            first_run_id,
            candidate.id,
        }
        assert len(graph_versions) == 2
        assert {row.processing_run_id for row in graph_versions} == {
            first_run_id,
            candidate.id,
        }
        assert current.detail_json["pipeline_complete"] is True
        require_complete_pipeline_run(current)
        job = await BookProcessRepository(session).find_by_document_and_run(
            document_id, candidate.id
        )
        assert job is not None and job.status == "pending"
        assert job.processing_run_id == candidate.id
        current_after_readiness = await ProcessingRunRepository(session).find_current_run(
            document_id
        )
        assert current_after_readiness is not None and current_after_readiness.id == first_run_id


@pytest.mark.asyncio
async def test_rebased_study_plan_uses_new_lineage_identity_and_retains_old_plan(
    session_factory,
) -> None:
    document_id = uuid4()
    source_node_id = uuid4()
    async with session_factory() as session:
        first = _result(
            "synthetic://lineage-plan",
            title="First",
            description="original unit version",
            source_node_id=source_node_id,
        )
        await DocumentPersister().persist(session, first, first.document.source, document_id)
        first_run = await session.scalar(
            select(DocumentProcessingRunRow).where(
                DocumentProcessingRunRow.document_id == document_id
            )
        )
        assert first_run is not None
        await _publish_seeded_run(session, document_id, first_run.id)
        assert await ProcessingRunRepository(session).find_current_run(document_id) is not None
        first_units = await LearningUnitRepository(session).find_by_run(first_run.id)
        assert len(first_units) == 1
        predecessor_identity_id = first_units[0].id
        first_artifact = await session.scalar(
            select(DocumentProcessingRunArtifactRow).where(
                DocumentProcessingRunArtifactRow.processing_run_id == first_run.id
            )
        )
        assert first_artifact is not None and first_artifact.study_plan_version_id is not None
        plan_repo = StudyPlanRepository(session)
        prior_plan = await plan_repo.find_by_version(first_artifact.study_plan_version_id)
        assert prior_plan is not None
        assert prior_plan.lessons[0].unit_id == predecessor_identity_id

        # Reuse the prior logical ID as the candidate identity and preserve the
        # exact anchor, but change unit content. The resolver must assign a new
        # logical ID rather than treating changed content as unchanged.
        second = _result(
            "synthetic://lineage-plan",
            title="Second",
            description="changed unit version",
            source_node_id=source_node_id,
            unit_id=predecessor_identity_id,
            concept_unit_ids=[predecessor_identity_id],
        )
        await DocumentPersister().persist(session, second, second.document.source, document_id)
        second_run = await session.scalar(
            select(DocumentProcessingRunRow).where(
                DocumentProcessingRunRow.document_id == document_id,
                DocumentProcessingRunRow.id != first_run.id,
            )
        )
        assert second_run is not None and second_run.id != first_run.id
        assert second_run.status == "running"
        current_before_readiness = await ProcessingRunRepository(session).find_current_run(
            document_id
        )
        assert current_before_readiness is not None and current_before_readiness.id == first_run.id
        second_units = await LearningUnitRepository(session).find_by_run(second_run.id)
        assert len(second_units) == 1
        resolved_identity_id = second_units[0].id
        assert resolved_identity_id != predecessor_identity_id

        second_artifact = await session.scalar(
            select(DocumentProcessingRunArtifactRow).where(
                DocumentProcessingRunArtifactRow.processing_run_id == second_run.id
            )
        )
        assert second_artifact is not None
        assert second_artifact.study_plan_version_id is not None
        current_plan = await plan_repo.find_by_version(second_artifact.study_plan_version_id)
        assert current_plan is not None
        assert [lesson.unit_id for lesson in current_plan.lessons] == [resolved_identity_id]
        from learning_platform.infrastructure.persistence.repositories.concept import (
            ConceptRepository,
        )

        current_concepts = await ConceptRepository(session).find_by_run(document_id, second_run.id)
        assert current_concepts.concepts[0].source_unit_ids == [resolved_identity_id]

        preserved_prior_plan = await plan_repo.find_by_version(prior_plan.id)
        assert preserved_prior_plan is not None
        assert [lesson.unit_id for lesson in preserved_prior_plan.lessons] == [
            predecessor_identity_id
        ]
        current_after_readiness = await ProcessingRunRepository(session).find_current_run(
            document_id
        )
        assert current_after_readiness is not None and current_after_readiness.id == first_run.id


@pytest.mark.asyncio
async def test_unit_membership_change_versions_new_plan_and_retains_old_selection(
    session_factory,
) -> None:
    document_id = uuid4()
    prior_source_node_id = uuid4()
    new_source_node_id = uuid4()
    async with session_factory() as session:
        prior_result = _result(
            "synthetic://membership-change",
            title="Prior content",
            source_node_id=prior_source_node_id,
        )
        await DocumentPersister().persist(
            session,
            prior_result,
            prior_result.document.source,
            document_id,
        )
        prior_run = await session.scalar(
            select(DocumentProcessingRunRow).where(
                DocumentProcessingRunRow.document_id == document_id
            )
        )
        assert prior_run is not None
        await _publish_seeded_run(session, document_id, prior_run.id)
        prior_unit = (await LearningUnitRepository(session).find_by_run(prior_run.id))[0]
        prior_artifact = await session.scalar(
            select(DocumentProcessingRunArtifactRow).where(
                DocumentProcessingRunArtifactRow.processing_run_id == prior_run.id
            )
        )
        assert prior_artifact is not None and prior_artifact.study_plan_version_id is not None
        plan_repo = StudyPlanRepository(session)
        prior_plan = await plan_repo.find_by_version(prior_artifact.study_plan_version_id)
        assert prior_plan is not None
        assert [lesson.unit_id for lesson in prior_plan.lessons] == [prior_unit.id]

        # A distinct source anchor represents membership removal plus creation.
        # The conservative resolver must retain explicit unresolved lineage,
        # not infer continuity from title or order.
        new_result = _result(
            "synthetic://membership-change",
            title="New content",
            description="different unit",
            source_node_id=new_source_node_id,
            concept_unit_ids=[prior_unit.id],
        )
        await DocumentPersister().persist(
            session,
            new_result,
            new_result.document.source,
            document_id,
        )
        new_run = await session.scalar(
            select(DocumentProcessingRunRow).where(
                DocumentProcessingRunRow.document_id == document_id,
                DocumentProcessingRunRow.id != prior_run.id,
            )
        )
        assert new_run is not None and new_run.status == "running"
        current_pointer = await ProcessingRunRepository(session).find_current_run(document_id)
        assert current_pointer is not None and current_pointer.id == prior_run.id

        new_units = await LearningUnitRepository(session).find_by_run(new_run.id)
        assert len(new_units) == 1
        new_unit_id = new_units[0].id
        assert new_unit_id != prior_unit.id
        selections = list(
            (
                await session.scalars(
                    select(DocumentProcessingRunUnitRow).where(
                        DocumentProcessingRunUnitRow.processing_run_id == new_run.id
                    )
                )
            ).all()
        )
        assert [item.identity_id for item in selections] == [new_unit_id]

        lineage = list(
            (
                await session.scalars(
                    select(LearningUnitLineageRow).where(
                        LearningUnitLineageRow.processing_run_id == new_run.id
                    )
                )
            ).all()
        )
        assert any(
            item.relation_type == "UNRESOLVED"
            and item.predecessor_identity_id == prior_unit.id
            and item.successor_identity_id is None
            for item in lineage
        )
        assert any(
            item.relation_type == "UNRESOLVED"
            and item.predecessor_identity_id is None
            and item.successor_identity_id == new_unit_id
            for item in lineage
        )

        new_artifact = await session.scalar(
            select(DocumentProcessingRunArtifactRow).where(
                DocumentProcessingRunArtifactRow.processing_run_id == new_run.id
            )
        )
        assert new_artifact is not None and new_artifact.study_plan_version_id is not None
        assert new_artifact.study_plan_version_id != prior_artifact.study_plan_version_id
        new_plan = await plan_repo.find_by_version(new_artifact.study_plan_version_id)
        assert new_plan is not None
        assert [lesson.unit_id for lesson in new_plan.lessons] == [new_unit_id]
        retained_prior_plan = await plan_repo.find_by_version(prior_plan.id)
        assert retained_prior_plan is not None
        assert [lesson.unit_id for lesson in retained_prior_plan.lessons] == [prior_unit.id]


@pytest.mark.asyncio
async def test_targeted_stage_appends_only_requested_run_and_does_not_publish(
    session_factory,
) -> None:
    document_id = uuid4()
    async with session_factory() as session:
        baseline = _result("synthetic://targeted", title="Baseline")
        await DocumentPersister().persist(session, baseline, baseline.document.source, document_id)
        baseline_run = await session.scalar(
            select(DocumentProcessingRunRow).where(
                DocumentProcessingRunRow.document_id == document_id
            )
        )
        assert baseline_run is not None
        await _publish_seeded_run(session, document_id, baseline_run.id)
        current_before = await ProcessingRunRepository(session).find_current_run(document_id)
        assert current_before is not None and current_before.id == baseline_run.id

        candidate = await ProcessingRunRepository(session).create_run(document_id)
        state = SimpleNamespace(
            document=baseline.document,
            pages=[],
            units=baseline.units,
            annotations=[],
            concepts=ConceptMap(
                concepts=[
                    Concept(
                        name="target-only",
                        category=ConceptCategory.CONCEPT,
                        importance=0.9,
                    )
                ]
            ),
            graph=baseline.graph,
            study_plan=baseline.study_plan,
        )
        await DocumentPersister().persist_stage_tables(
            session,
            state,
            document_id,
            ["concept_extractor"],
            processing_run_id=candidate.id,
        )

        current_after = await ProcessingRunRepository(session).find_current_run(document_id)
        saved_candidate = await ProcessingRunRepository(session).find_run(candidate.id)
        assert current_after is not None and current_after.id == current_before.id
        assert saved_candidate is not None and saved_candidate.status == "failed"
        assert saved_candidate.detail_json["pipeline_complete"] is False
        with pytest.raises(ValueError, match="operationally incomplete"):
            require_complete_pipeline_run(saved_candidate)
        from learning_platform.pipeline.book_pipeline import BookPipeline

        with pytest.raises(ValueError, match="operationally incomplete"):
            await BookPipeline(session).run(document_id, processing_run_id=candidate.id)


@pytest.mark.asyncio
async def test_targeted_unit_stage_appends_version_and_lineage_without_publication(
    session_factory,
) -> None:
    document_id = uuid4()
    async with session_factory() as session:
        baseline = _result("synthetic://targeted-unit", title="Baseline")
        await DocumentPersister().persist(session, baseline, baseline.document.source, document_id)
        baseline_run = await session.scalar(
            select(DocumentProcessingRunRow).where(
                DocumentProcessingRunRow.document_id == document_id
            )
        )
        assert baseline_run is not None
        await _publish_seeded_run(session, document_id, baseline_run.id)
        current_before = await ProcessingRunRepository(session).find_current_run(document_id)
        assert current_before is not None and current_before.id == baseline_run.id
        prior_units = await LearningUnitRepository(session).find_by_run(current_before.id)
        assert len(prior_units) == 1

        candidate = await ProcessingRunRepository(session).create_run(document_id)
        changed_unit = prior_units[0].model_copy(
            update={
                "version_id": None,
                "processing_run_id": None,
                "description": "changed in targeted unit stage",
            }
        )
        state = SimpleNamespace(
            document=baseline.document,
            pages=[],
            units=[changed_unit],
            annotations=[],
            concepts=baseline.concepts,
            graph=baseline.graph,
            study_plan=baseline.study_plan,
        )
        await DocumentPersister().persist_stage_tables(
            session,
            state,
            document_id,
            ["unit_builder"],
            processing_run_id=candidate.id,
        )

        current_after = await ProcessingRunRepository(session).find_current_run(document_id)
        all_versions = list(
            (
                await session.scalars(
                    select(LearningUnitRow).where(LearningUnitRow.document_id == document_id)
                )
            ).all()
        )
        candidate_lineage = list(
            (
                await session.scalars(
                    select(LearningUnitLineageRow).where(
                        LearningUnitLineageRow.processing_run_id == candidate.id
                    )
                )
            ).all()
        )
        assert current_after is not None and current_after.id == current_before.id
        assert len(all_versions) == 2
        assert {version.processing_run_id for version in all_versions} == {
            current_before.id,
            candidate.id,
        }
        assert candidate_lineage
        assert all(item.relation_type == "UNRESOLVED" for item in candidate_lineage)


@pytest.mark.asyncio
async def test_persistence_failure_fails_candidate_without_changing_current_pointer(
    session_factory,
) -> None:
    document_id = uuid4()
    async with session_factory() as session:
        baseline = _result("synthetic://failure", title="Baseline")
        await DocumentPersister().persist(session, baseline, baseline.document.source, document_id)
        baseline_run = await session.scalar(
            select(DocumentProcessingRunRow).where(
                DocumentProcessingRunRow.document_id == document_id
            )
        )
        assert baseline_run is not None
        await _publish_seeded_run(session, document_id, baseline_run.id)
        current_before = await ProcessingRunRepository(session).find_current_run(document_id)
        assert current_before is not None and current_before.id == baseline_run.id
        current_id = current_before.id

        broken = _result("synthetic://failure", title="Broken")
        broken.graph.nodes = []
        broken.graph.edges = []
        # A graph whose edge points to an absent node is rejected by the
        # run-scoped repository after the candidate has staged earlier outputs.
        from learning_platform.models.knowledge_graph import EdgeType, GraphEdge

        broken.graph.edges = [
            GraphEdge(
                source_id=uuid4(),
                target_id=uuid4(),
                edge_type=EdgeType.REFERENCES,
            )
        ]
        with pytest.raises(ValueError, match="references a node outside the graph"):
            await DocumentPersister().persist(session, broken, broken.document.source, document_id)

        current_after = await ProcessingRunRepository(session).find_current_run(document_id)
        failed_runs = list(
            (
                await session.scalars(
                    select(DocumentProcessingRunRow).where(
                        DocumentProcessingRunRow.document_id == document_id,
                        DocumentProcessingRunRow.id != current_id,
                    )
                )
            ).all()
        )
        assert current_after is not None and current_after.id == current_id
        assert len(failed_runs) == 1
        assert failed_runs[0].status == "failed"
        assert failed_runs[0].detail_json["pipeline_complete"] is False


@pytest.mark.asyncio
async def test_book_enqueue_failure_fails_candidate_and_propagates(
    session_factory, monkeypatch
) -> None:
    document_id = uuid4()
    async with session_factory() as session:
        baseline = _result("synthetic://enqueue-failure", title="Baseline")
        await DocumentPersister().persist(session, baseline, baseline.document.source, document_id)
        baseline_run = await session.scalar(
            select(DocumentProcessingRunRow).where(
                DocumentProcessingRunRow.document_id == document_id
            )
        )
        assert baseline_run is not None
        await _publish_seeded_run(session, document_id, baseline_run.id)

        async def _reject_enqueue(*_args, **_kwargs):
            raise RuntimeError("synthetic BookProcess enqueue failure")

        monkeypatch.setattr(BookProcessRepository, "create_entry", _reject_enqueue)
        candidate = _result("synthetic://enqueue-failure", title="Candidate")
        with pytest.raises(RuntimeError, match="BookProcess enqueue failure"):
            await DocumentPersister().persist(
                session, candidate, candidate.document.source, document_id
            )

        current = await ProcessingRunRepository(session).find_current_run(document_id)
        candidates = list(
            (
                await session.scalars(
                    select(DocumentProcessingRunRow).where(
                        DocumentProcessingRunRow.document_id == document_id,
                        DocumentProcessingRunRow.id != baseline_run.id,
                    )
                )
            ).all()
        )
        assert current is not None and current.id == baseline_run.id
        assert len(candidates) == 1
        assert candidates[0].status == "failed"
        assert candidates[0].detail_json["pipeline_complete"] is False


@pytest.mark.asyncio
async def test_partitioned_outputs_get_document_local_runs_snapshots_and_jobs(
    session_factory,
) -> None:
    primary_id = uuid4()
    async with session_factory() as session:
        primary = _result("synthetic://partitioned/primary", title="Primary")
        secondary = _result("synthetic://partitioned/secondary", title="Secondary")
        await DocumentRepository(session).save_document(primary.document, doc_id=primary_id)
        process = await DocumentProcessRepository(session).create_entry(
            source="partitioned primary",
            abs_path=primary.document.source,
        )
        primary_run_id = process.processing_run_id
        assert primary_run_id is not None

        combined = PipelineResult(
            document=primary.document,
            annotations=primary.annotations,
            units=primary.units,
            concepts=primary.concepts,
            graph=primary.graph,
            study_plan=primary.study_plan,
            pages=[],
            documents=[primary.documents[0], secondary.documents[0]],
        )
        seen_ids = await DocumentPersister().persist(
            session,
            combined,
            primary.document.source,
            primary_id,
            document_process_id=process.id,
            processing_run_id=primary_run_id,
        )

        secondary_id = UUID(stable_doc_id(secondary.document.source)[:32])
        assert seen_ids == {primary_id, secondary_id}
        run_repository = ProcessingRunRepository(session)
        primary_run = await run_repository.find_run(primary_run_id)
        assert primary_run is not None and primary_run.document_id == primary_id
        primary_job = await BookProcessRepository(session).find_by_document_and_run(
            primary_id, primary_run_id
        )
        assert primary_job is not None and primary_job.processing_run_id == primary_run_id
        secondary_job = await BookProcessRepository(session).find_by_document_id(secondary_id)
        assert secondary_job is not None and secondary_job.processing_run_id is not None
        secondary_run = await run_repository.find_run(secondary_job.processing_run_id)
        assert secondary_run is not None and secondary_run.document_id == secondary_id
        assert secondary_run.id != primary_run.id
        assert secondary_run.provenance_json["originating_document_process_id"] == str(process.id)
        assert secondary_run.provenance_json["originating_document_id"] == str(primary_id)
        assert await run_repository.find_current_run(primary_id) is None
        assert await run_repository.find_current_run(secondary_id) is None

        artifacts = list(
            (
                await session.scalars(
                    select(DocumentProcessingRunArtifactRow).where(
                        DocumentProcessingRunArtifactRow.processing_run_id.in_(
                            [primary_run.id, secondary_run.id]
                        )
                    )
                )
            ).all()
        )
        assert {artifact.document_id for artifact in artifacts} == {primary_id, secondary_id}
        snapshots = {
            snapshot.id: snapshot
            for snapshot in (
                await session.scalars(
                    select(CanonicalSourceSnapshotRow).where(
                        CanonicalSourceSnapshotRow.processing_run_id.in_(
                            [primary_run.id, secondary_run.id]
                        )
                    )
                )
            ).all()
        }
        assert all(
            snapshots[artifact.canonical_source_snapshot_id].document_id == artifact.document_id
            for artifact in artifacts
        )
        run_units = list(
            (
                await session.scalars(
                    select(DocumentProcessingRunUnitRow).where(
                        DocumentProcessingRunUnitRow.processing_run_id.in_(
                            [primary_run.id, secondary_run.id]
                        )
                    )
                )
            ).all()
        )
        assert {item.document_id for item in run_units} == {primary_id, secondary_id}

        book_repo = BookProcessRepository(session)
        secondary_job = await book_repo.find_by_document_and_run(secondary_id, secondary_run.id)
        assert primary_job is not None and primary_job.document_process_id == process.id
        assert secondary_job is not None and secondary_job.document_process_id is None
        assert secondary_job.processing_run_id == secondary_run.id

        with pytest.raises(ValueError, match="does not belong to this processing run"):
            await ProcessingRunRepository(session).select_artifact(
                primary_run.id,
                next(
                    snapshot_id
                    for snapshot_id, snapshot in snapshots.items()
                    if snapshot.document_id == secondary_id
                ),
            )


@pytest.mark.asyncio
async def test_retry_queue_entry_reuses_the_original_processing_run(session_factory) -> None:
    async with session_factory() as session:
        document_id = uuid4()
        document_result = _result("synthetic://retry")
        from learning_platform.infrastructure.persistence.repositories.document import (
            DocumentRepository,
        )

        await DocumentRepository(session).save_document(
            document_result.document, doc_id=document_id
        )
        run = await ProcessingRunRepository(session).create_run(document_id)
        repository = DocumentProcessRepository(session)
        original = await repository.create_entry(
            source="synthetic retry",
            abs_path=document_result.document.source,
            processing_run_id=run.id,
        )
        await repository.mark_failed(original, "synthetic failure")

        retry = await repository.create_retry_entry(original)
        assert retry.processing_run_id == run.id


@pytest.mark.asyncio
async def test_direct_service_call_persists_a_run_without_a_queue_row(session_factory) -> None:
    document_id = uuid4()
    result = _result("synthetic://direct-call")

    class _Orchestrator:
        _event_bus = None

        def run(self, _file_path: str) -> PipelineResult:
            return result

    class _FailingOrchestrator:
        _event_bus = None

        def run(self, _file_path: str) -> PipelineResult:
            raise RuntimeError("synthetic direct-call failure")

    async with session_factory() as session:
        await LearningPlatformService().process(
            result.document.source,
            session=session,
            orchestrator=_Orchestrator(),
            doc_id=document_id,
            dedupe_by_source=False,
        )
        successful_run = await session.scalar(
            select(DocumentProcessingRunRow).where(
                DocumentProcessingRunRow.document_id == document_id
            )
        )
        assert successful_run is not None
        assert successful_run.status == "running"
        assert successful_run.detail_json["pipeline_complete"] is True
        job = await BookProcessRepository(session).find_by_document_and_run(
            document_id, successful_run.id
        )
        assert job is not None
        assert job.processing_run_id == successful_run.id
        assert job.document_process_id is None
        assert await ProcessingRunRepository(session).find_current_run(document_id) is None

        with pytest.raises(RuntimeError, match="synthetic direct-call failure"):
            await LearningPlatformService().process(
                result.document.source,
                session=session,
                orchestrator=_FailingOrchestrator(),
                doc_id=document_id,
                dedupe_by_source=False,
            )
        runs = list(
            (
                await session.scalars(
                    select(DocumentProcessingRunRow).where(
                        DocumentProcessingRunRow.document_id == document_id
                    )
                )
            ).all()
        )
        assert len(runs) == 2
        failed = next(run for run in runs if run.id != successful_run.id)
        assert failed.status == "failed"
        assert failed.detail_json["pipeline_complete"] is False
        assert failed.id != successful_run.id
        assert await ProcessingRunRepository(session).find_current_run(document_id) is None


@pytest.mark.asyncio
async def test_direct_persistence_failure_commits_failed_run_without_pointer_advance(
    session_factory, monkeypatch
) -> None:
    document_id = uuid4()
    baseline = _result("synthetic://direct-persist-failure", title="Baseline")
    candidate_result = _result("synthetic://direct-persist-failure", title="Candidate")

    class _Orchestrator:
        _event_bus = None

        def run(self, _file_path: str) -> PipelineResult:
            return candidate_result

    async with session_factory() as session:
        await DocumentPersister().persist(session, baseline, baseline.document.source, document_id)
        baseline_run = await session.scalar(
            select(DocumentProcessingRunRow).where(
                DocumentProcessingRunRow.document_id == document_id
            )
        )
        assert baseline_run is not None
        await _publish_seeded_run(session, document_id, baseline_run.id)
        projection_before = await session.get(CanonicalDocumentRow, document_id)
        assert projection_before is not None
        projection_content = (
            projection_before.source,
            projection_before.title,
            projection_before.metadata_json,
            projection_before.nodes_json,
        )

        async def _reject_enqueue(*_args, **_kwargs):
            raise RuntimeError("synthetic direct enqueue failure")

        monkeypatch.setattr(BookProcessRepository, "create_entry", _reject_enqueue)
        with pytest.raises(RuntimeError, match="direct enqueue failure"):
            await LearningPlatformService().process(
                candidate_result.document.source,
                session=session,
                orchestrator=_Orchestrator(),
                doc_id=document_id,
                dedupe_by_source=False,
            )

        current = await ProcessingRunRepository(session).find_current_run(document_id)
        failed_runs = list(
            (
                await session.scalars(
                    select(DocumentProcessingRunRow).where(
                        DocumentProcessingRunRow.document_id == document_id,
                        DocumentProcessingRunRow.id != baseline_run.id,
                    )
                )
            ).all()
        )
        projection_after = await session.get(CanonicalDocumentRow, document_id)
        assert current is not None and current.id == baseline_run.id
        assert len(failed_runs) == 1
        assert failed_runs[0].status == "failed"
        assert failed_runs[0].detail_json["pipeline_complete"] is False
        assert projection_after is not None
        assert (
            projection_after.source,
            projection_after.title,
            projection_after.metadata_json,
            projection_after.nodes_json,
        ) == projection_content
        staged = await LearningUnitRepository(session).find_by_run(failed_runs[0].id)
        assert staged


@pytest.mark.asyncio
async def test_identity_owner_update_never_overwrites_canonical_projection(
    session_factory,
) -> None:
    document_id = uuid4()
    conflict_document_id = uuid4()
    async with session_factory() as session:
        old_projection = _result("synthetic://owned", title="Existing projection")
        repository = DocumentRepository(session)
        await repository.save_document(old_projection.document, doc_id=document_id)
        projection = await session.get(CanonicalDocumentRow, document_id)
        assert projection is not None
        original_content = (
            projection.source,
            projection.title,
            projection.metadata_json,
            projection.nodes_json,
        )

        new_output = _result("synthetic://owned", title="Candidate content")
        await DocumentPersister().persist(
            session,
            new_output,
            new_output.document.source,
            document_id,
            owner_sub="owner-a",
        )
        projection_after = await session.get(CanonicalDocumentRow, document_id)
        assert projection_after is not None
        assert (
            projection_after.source,
            projection_after.title,
            projection_after.metadata_json,
            projection_after.nodes_json,
        ) == original_content
        assert projection_after.owner_sub == "owner-a"

        conflict_projection = _result("synthetic://owner-conflict", title="Protected")
        await repository.save_document(
            conflict_projection.document,
            doc_id=conflict_document_id,
            owner_sub="owner-a",
        )
        conflict_before = await session.get(CanonicalDocumentRow, conflict_document_id)
        assert conflict_before is not None
        conflict_content = (
            conflict_before.source,
            conflict_before.title,
            conflict_before.metadata_json,
            conflict_before.nodes_json,
        )
        candidate = _result("synthetic://owner-conflict", title="Unauthorized update")
        with pytest.raises(ValueError, match="owned by a different subject"):
            await DocumentPersister().persist(
                session,
                candidate,
                candidate.document.source,
                conflict_document_id,
                owner_sub="owner-b",
            )
        conflict_after = await session.get(CanonicalDocumentRow, conflict_document_id)
        assert conflict_after is not None
        assert (
            conflict_after.source,
            conflict_after.title,
            conflict_after.metadata_json,
            conflict_after.nodes_json,
        ) == conflict_content
        assert conflict_after.owner_sub == "owner-a"
