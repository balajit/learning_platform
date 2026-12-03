"""Readiness-gated Book revision persistence and agent enqueue tests."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.agent_process import AgentProcessRow
from learning_platform.infrastructure.persistence.models.book import BookRow
from learning_platform.infrastructure.persistence.models.book_readiness_assessment import (
    BookReadinessAssessmentRow,
)
from learning_platform.infrastructure.persistence.models.book_revision import BookRevisionRow
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.learning_unit import LearningUnitRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    LearningUnitIdentityRow,
)
from learning_platform.infrastructure.persistence.repositories.agent_process import (
    AgentProcessActiveConflictError,
    AgentProcessRepository,
)
from learning_platform.infrastructure.persistence.repositories.book import BookRepository
from learning_platform.infrastructure.persistence.repositories.book_readiness_assessment import (
    BookReadinessAssessmentRepository,
)
from learning_platform.infrastructure.persistence.repositories.processing_run import (
    ProcessingRunRepository,
)
from learning_platform.infrastructure.persistence.repositories.sequence import StudyPlanRepository
from learning_platform.models.book import (
    EMPTY_BOOK_ASSEMBLY_CONFIGURATION_DIGEST,
    BookLearningUnitMapping,
    BookRevision,
    BookRevisionManifest,
    BookSourceDisposition,
    BookSourceProvenance,
    BookStructureNode,
    BookStructureType,
    BookValidationReport,
    LearningMappingEvidence,
    LearningMappingMethod,
    LearningMappingStatus,
    SourceDispositionType,
    semantic_relationship_digest,
)
from learning_platform.models.document import CanonicalDocument
from learning_platform.models.learning_unit import LearningUnit, UnitType
from learning_platform.models.sequence import Lesson, StudyPlan
from learning_platform.models.source_snapshot import (
    canonical_source_snapshot_digest,
    canonical_source_snapshot_digest_for_document,
)
from learning_platform.pipeline import book_pipeline
from learning_platform.pipeline.book_pipeline import BookPipeline
from learning_platform.services.book_studyplan_integrity import (
    validate_and_record_book_study_plan,
)
from learning_platform.services.pipeline_run import PipelineRunRecorder


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _revision(*, order_only: bool = False) -> tuple[BookRevision, LearningUnit, StudyPlan]:
    document_id, book_id, unit_id, source_id = (uuid4() for _ in range(4))
    revision_id = uuid4()
    report_id = uuid4()
    structure_key = "section:one"
    fingerprint = _digest(f"fingerprint:{revision_id}")
    unit = LearningUnit(
        id=unit_id,
        unit_type=UnitType.LESSON,
        title="Lesson",
        source_node_ids=[source_id],
    )
    plan = StudyPlan(lessons=[Lesson(unit_id=unit_id, title="Lesson")])
    root = BookStructureNode(
        stable_key="book:root",
        type=BookStructureType.BOOK,
        title="Book",
        order=0,
        children=[
            BookStructureNode(
                stable_key=structure_key,
                type=BookStructureType.SECTION,
                title="Section",
                order=0,
                source_node_ids=[source_id],
            )
        ],
    )
    mapping = BookLearningUnitMapping(
        learning_unit_id=unit_id,
        structural_node_key=structure_key,
        method=(
            LearningMappingMethod.ORDER_ONLY
            if order_only
            else LearningMappingMethod.STRUCTURAL_EVIDENCE
        ),
        evidence=(
            []
            if order_only
            else [
                LearningMappingEvidence(
                    kind="source-node",
                    reference=str(source_id),
                    grade="high",
                )
            ]
        ),
        status=(LearningMappingStatus.INFERRED if order_only else LearningMappingStatus.EXACT),
    )
    revision = BookRevision(
        id=revision_id,
        book_id=book_id,
        revision_number=1,
        revision_fingerprint=fingerprint,
        manifest=BookRevisionManifest(
            source_document_id=document_id,
            source_digest=_digest("source"),
            source_archive_id="archive",
            canonical_source_node_ids=[source_id],
            domain_schema_version="1",
            structural_analyzer_version="1",
            assembler_version="1",
            mapping_version="1",
            normalization_version="1",
            content_transformation_version="1",
            configuration_digest=EMPTY_BOOK_ASSEMBLY_CONFIGURATION_DIGEST,
            revision_fingerprint=fingerprint,
            learning_unit_mapping_digest=_digest("mapping"),
            learning_unit_mapping_inventory=[],
            eligible_learning_unit_ids=[unit_id],
            validation_report_id=report_id,
            created_at=datetime.now(UTC),
        ),
        validation_report=BookValidationReport(id=report_id),
        root=root,
        source_dispositions=[
            BookSourceDisposition(
                source_node_id=source_id,
                disposition=SourceDispositionType.INCLUDED,
                owning_structure_keys=[structure_key],
            )
        ],
        learning_unit_mappings=[mapping],
    )
    return revision, unit, plan


@pytest.fixture
def persistence_mocks(monkeypatch):
    current: BookRevision | None = None
    saved: list[BookRevision] = []
    plan_holder: list[StudyPlan | None] = [None]
    assessments = {}

    async def find_current(_repository, _document_id):
        return current

    async def save_revision(_repository, revision):
        nonlocal current
        if current is None:
            current = revision.model_copy(update={"is_current": True})
            saved.append(current)
        return current

    async def find_plan(_repository, _document_id):
        return plan_holder[0]

    async def find_assessment(
        _repository,
        processing_run_id,
        book_revision_id,
        study_plan_version_id,
        unit_set_digest,
        rules_version,
    ):
        return assessments.get(
            (
                processing_run_id,
                book_revision_id,
                study_plan_version_id,
                unit_set_digest,
                rules_version,
            )
        )

    async def save_assessment(_repository, assessment):
        key = (
            assessment.processing_run_id,
            assessment.book_revision_id,
            assessment.study_plan_version_id,
            assessment.unit_set_digest,
            assessment.rules_version,
        )
        assessments[key] = assessment
        return assessment

    def set_current(value: BookRevision | None) -> None:
        nonlocal current
        current = value

    monkeypatch.setattr(BookRepository, "find_current_revision_by_document", find_current)
    monkeypatch.setattr(BookRepository, "save_revision", save_revision)
    monkeypatch.setattr(StudyPlanRepository, "find_current_for_assessment", find_plan)
    monkeypatch.setattr(BookReadinessAssessmentRepository, "find_by_key", find_assessment)
    monkeypatch.setattr(BookReadinessAssessmentRepository, "save_assessment", save_assessment)
    monkeypatch.setattr(AgentProcessRepository, "create_entry", AsyncMock())
    monkeypatch.setattr(PipelineRunRecorder, "record_book_event", AsyncMock())
    return {
        "saved": saved,
        "plan_holder": plan_holder,
        "assessments": assessments,
        "set_current": set_current,
    }


@pytest.mark.asyncio
async def test_runless_current_revision_is_legacy_and_does_not_enqueue(
    persistence_mocks,
) -> None:
    revision, unit, plan = _revision()
    persistence_mocks["plan_holder"][0] = plan
    process_id = uuid4()

    saved = await validate_and_record_book_study_plan(
        object(),
        revision,
        [unit],
        source_label="synthetic",
        document_process_id=process_id,
    )

    assert saved.book_revision_id == revision.id
    assert saved.study_plan_version_id == plan.id
    assert saved.processing_run_id is None
    assert saved.legacy_non_authorizing
    assert not saved.authorization_eligible
    assert saved.readiness.learning_readiness.value == "blocked"
    assert "PROCESSING_RUN_REQUIRED" in {
        diagnostic.code for diagnostic in saved.readiness.diagnostics
    }
    assert len(persistence_mocks["saved"]) == 1
    AgentProcessRepository.create_entry.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("order_only", "plan_available", "expected_status"),
    [(True, True, "blocked"), (False, False, "blocked")],
)
async def test_blocked_or_unavailable_revision_is_retained_without_enqueue(
    persistence_mocks, order_only: bool, plan_available: bool, expected_status: str
) -> None:
    revision, unit, plan = _revision(order_only=order_only)
    persistence_mocks["plan_holder"][0] = plan if plan_available else None

    saved = await validate_and_record_book_study_plan(
        object(), revision, [unit], source_label="synthetic"
    )

    assert len(persistence_mocks["saved"]) == 1
    assert saved.readiness.learning_readiness.value == expected_status
    assert saved.legacy_non_authorizing
    assert not saved.authorization_eligible
    AgentProcessRepository.create_entry.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("enqueue_agent", [False, True], ids=["no-enqueue", "active-job-conflict"])
async def test_ready_validation_persists_assessment_independently_of_agent_enqueue(
    monkeypatch, enqueue_agent: bool
) -> None:
    from learning_platform.infrastructure.persistence.models.processing_run import (
        CanonicalSourceSnapshotRow,
        DocumentProcessingRunRow,
    )
    from learning_platform.models.book import LearningReadinessStatus
    from learning_platform.models.source_snapshot import canonical_source_snapshot_digest

    revision, unit, plan = _revision()
    processing_run_id = uuid4()
    snapshot_id = uuid4()
    raw_source_digest = _digest("validation-only-source")
    metadata = {
        "extraction": {
            "archive_id": "validation-only-archive",
            "source_sha256": raw_source_digest,
        }
    }
    document = CanonicalDocument(
        id=revision.manifest.source_document_id,
        source="synthetic",
        title="Synthetic",
        metadata=metadata,
    )
    metadata_json = document.metadata.model_dump(mode="json")
    snapshot_digest = canonical_source_snapshot_digest(
        source=document.source,
        source_type=None,
        title=document.title,
        metadata=metadata_json,
        nodes=[],
    )
    manifest = revision.manifest.model_copy(
        update={
            "source_provenance_version": 1,
            "processing_run_id": processing_run_id,
            "source_snapshot_id": snapshot_id,
            "source_snapshot_digest": snapshot_digest,
            "source_digest": raw_source_digest,
            "source_archive_id": "validation-only-archive",
        }
    )
    revision = revision.model_copy(update={"manifest": manifest})
    snapshot = SimpleNamespace(
        id=snapshot_id,
        document_id=revision.manifest.source_document_id,
        processing_run_id=processing_run_id,
        source=document.source,
        source_type=None,
        title=document.title,
        metadata_json=metadata_json,
        nodes_json=[],
        source_digest=snapshot_digest,
        source_archive_id="validation-only-archive",
    )
    artifact = SimpleNamespace(
        document_id=revision.manifest.source_document_id,
        book_id=revision.book_id,
        book_revision_id=revision.id,
        study_plan_version_id=plan.id,
        canonical_source_snapshot_id=snapshot_id,
        processing_run_id=processing_run_id,
    )
    run = SimpleNamespace(
        document_id=revision.manifest.source_document_id,
        status="running",
        detail_json={
            "pipeline_complete": True,
            "pipeline_stage_outcome": {
                "status": "complete",
                "units_completed": True,
                "required_artifacts": ["source_snapshot", "learning_units"],
                "artifact_outputs_persisted": ["source_snapshot", "learning_units"],
            },
        },
    )
    session = SimpleNamespace()

    async def get_row(model, _row_id):
        if model is DocumentProcessingRunRow:
            return run
        if model is CanonicalSourceSnapshotRow:
            return snapshot
        raise AssertionError(f"unexpected session.get model: {model}")

    session.get = AsyncMock(side_effect=get_row)
    book_repository = SimpleNamespace(
        save_revision=AsyncMock(return_value=revision),
        mark_current_revision_for_run=AsyncMock(),
    )
    assessment_repository = SimpleNamespace(
        find_run_artifact=AsyncMock(return_value=artifact),
        find_by_key=AsyncMock(return_value=None),
        save_assessment=AsyncMock(side_effect=lambda assessment: assessment),
        seal_candidate_artifact=AsyncMock(),
        find_current_run_artifact=AsyncMock(return_value=artifact),
    )
    run_repository = SimpleNamespace(
        find_run=AsyncMock(return_value=run),
        transition_run=AsyncMock(),
        publish_run=AsyncMock(return_value=True),
        find_current_pointer=AsyncMock(
            return_value=SimpleNamespace(processing_run_id=processing_run_id)
        ),
    )
    monkeypatch.setattr(
        "learning_platform.infrastructure.persistence.repositories.book.BookRepository",
        lambda _session: book_repository,
    )
    monkeypatch.setattr(
        "learning_platform.infrastructure.persistence.repositories.book_readiness_assessment.BookReadinessAssessmentRepository",
        lambda _session: assessment_repository,
    )
    monkeypatch.setattr(
        "learning_platform.infrastructure.persistence.repositories.sequence.StudyPlanRepository",
        lambda _session: SimpleNamespace(find_by_version=AsyncMock(return_value=plan)),
    )
    monkeypatch.setattr(
        "learning_platform.infrastructure.persistence.repositories.processing_run.ProcessingRunRepository",
        lambda _session: run_repository,
    )
    enqueue = AsyncMock(
        side_effect=(
            AgentProcessActiveConflictError("another active job owns this revision")
            if enqueue_agent
            else None
        )
    )
    monkeypatch.setattr(AgentProcessRepository, "create_entry", enqueue)
    monkeypatch.setattr(PipelineRunRecorder, "record_book_event", AsyncMock())

    assessment = await validate_and_record_book_study_plan(
        session,
        revision,
        [unit],
        source_label="synthetic",
        processing_run_id=processing_run_id,
        enqueue_agent=enqueue_agent,
    )

    assert assessment.readiness.learning_readiness == LearningReadinessStatus.READY
    assert assessment.authorization_eligible
    assert assessment.processing_run_id == processing_run_id
    assert assessment.book_revision_id == revision.id
    book_repository.save_revision.assert_awaited_once_with(revision)
    assessment_repository.save_assessment.assert_awaited_once()
    assessment_repository.seal_candidate_artifact.assert_awaited_once()
    if enqueue_agent:
        enqueue.assert_awaited_once()
    else:
        enqueue.assert_not_awaited()


@pytest.mark.asyncio
async def test_missing_study_plan_keeps_order_only_assessment_blocked(
    persistence_mocks,
) -> None:
    revision, unit, _plan = _revision(order_only=True)
    persistence_mocks["plan_holder"][0] = None

    saved = await validate_and_record_book_study_plan(
        object(), revision, [unit], source_label="synthetic"
    )

    assert saved.readiness.learning_readiness.value == "blocked"
    assert any(
        diagnostic.code == "ORDER_ONLY_MAPPING_DEGRADED"
        for diagnostic in saved.readiness.diagnostics
    )
    assert any(
        diagnostic.code == "STUDY_PLAN_UNAVAILABLE"
        for diagnostic in saved.validation_report.diagnostics
    )
    AgentProcessRepository.create_entry.assert_not_awaited()


@pytest.mark.asyncio
async def test_identical_legacy_assessment_is_reused_without_authorizing_enqueue(
    persistence_mocks,
) -> None:
    revision, unit, plan = _revision()
    persistence_mocks["plan_holder"][0] = plan
    current = revision.model_copy(update={"is_current": True})
    persistence_mocks["set_current"](current)

    first = await validate_and_record_book_study_plan(
        object(), revision, [unit], source_label="synthetic"
    )
    second = await validate_and_record_book_study_plan(
        object(), revision, [unit], source_label="synthetic"
    )

    assert first.id == second.id
    assert first.book_revision_id == current.id
    assert persistence_mocks["saved"] == []
    assert len(persistence_mocks["assessments"]) == 1
    assert first.legacy_non_authorizing
    assert not first.authorization_eligible
    assert first.readiness.learning_readiness.value == "blocked"
    AgentProcessRepository.create_entry.assert_not_awaited()


@pytest.mark.asyncio
async def test_study_plan_only_change_creates_assessment_without_new_book_revision(
    monkeypatch,
) -> None:
    from learning_platform.infrastructure.persistence.repositories.book_readiness_assessment import (
        BookReadinessAssessmentRepository,
    )
    from learning_platform.models.book import LearningReadinessStatus

    revision, unit, first_plan = _revision()
    second_plan = StudyPlan(
        id=uuid4(),
        lessons=[
            Lesson(unit_id=unit.id, title="Lesson"),
            Lesson(unit_id=uuid4(), title="New plan-only unit"),
        ],
    )
    plan_holder: list[StudyPlan | None] = [first_plan]
    current_revision: BookRevision | None = None
    stored_revisions: dict[UUID, BookRevision] = {}
    assessments: dict[tuple[UUID | None, UUID, UUID | None, str, str], object] = {}

    async def find_current_revision(_repository, _document_id):
        return current_revision

    async def save_revision(_repository, candidate):
        nonlocal current_revision
        if current_revision is None:
            current_revision = candidate.model_copy(update={"is_current": True})
            stored_revisions[current_revision.id] = current_revision
        return current_revision

    async def find_plan(_repository, _document_id):
        return plan_holder[0]

    async def find_assessment(
        _repository,
        processing_run_id,
        book_revision_id,
        study_plan_version_id,
        unit_set_digest,
        rules_version,
    ):
        return assessments.get(
            (
                processing_run_id,
                book_revision_id,
                study_plan_version_id,
                unit_set_digest,
                rules_version,
            )
        )

    async def save_assessment(_repository, assessment):
        key = (
            assessment.processing_run_id,
            assessment.book_revision_id,
            assessment.study_plan_version_id,
            assessment.unit_set_digest,
            assessment.rules_version,
        )
        assessments[key] = assessment
        return assessment

    monkeypatch.setattr(BookRepository, "find_current_revision_by_document", find_current_revision)
    monkeypatch.setattr(BookRepository, "save_revision", save_revision)
    monkeypatch.setattr(StudyPlanRepository, "find_current_for_assessment", find_plan)
    monkeypatch.setattr(BookReadinessAssessmentRepository, "find_by_key", find_assessment)
    monkeypatch.setattr(BookReadinessAssessmentRepository, "save_assessment", save_assessment)
    monkeypatch.setattr(AgentProcessRepository, "create_entry", AsyncMock())
    monkeypatch.setattr(PipelineRunRecorder, "record_book_event", AsyncMock())

    first = await validate_and_record_book_study_plan(
        object(), revision, [unit], source_label="synthetic"
    )
    first_snapshot = first.model_dump(mode="json")
    plan_holder[0] = second_plan
    second = await validate_and_record_book_study_plan(
        object(), revision, [unit], source_label="synthetic"
    )
    third = await validate_and_record_book_study_plan(
        object(), revision, [unit], source_label="synthetic"
    )

    assert len(stored_revisions) == 1
    assert first.book_revision_id == second.book_revision_id == third.book_revision_id
    assert first.book_revision_id == revision.id
    assert first.study_plan_version_id == first_plan.id
    assert second.study_plan_version_id == second_plan.id
    assert first.unit_set_digest != second.unit_set_digest
    assert first.id != second.id
    assert third.id == second.id
    assert first.readiness.learning_readiness == LearningReadinessStatus.BLOCKED
    assert second.readiness.learning_readiness == LearningReadinessStatus.BLOCKED
    assert first.legacy_non_authorizing and second.legacy_non_authorizing
    assert not first.authorization_eligible and not second.authorization_eligible
    assert len(assessments) == 2
    assert first.model_dump(mode="json") == first_snapshot
    assert not hasattr(stored_revisions[revision.id], "readiness")
    AgentProcessRepository.create_entry.assert_not_awaited()


def test_readiness_assessment_repository_does_not_take_transaction_ownership() -> None:
    """The focused repository rollback test verifies caller-owned rollback."""
    assert "commit" not in BookReadinessAssessmentRepository.save_assessment.__code__.co_names
    assert "rollback" not in BookReadinessAssessmentRepository.save_assessment.__code__.co_names


def test_loaded_legacy_ready_row_is_blocked_without_run_provenance() -> None:
    assessment_id, revision_id, plan_id, report_id = (uuid4() for _ in range(4))
    report = BookValidationReport(id=report_id)
    row = BookReadinessAssessmentRow(
        id=assessment_id,
        book_revision_id=revision_id,
        study_plan_version_id=plan_id,
        processing_run_id=None,
        unit_set_digest="a" * 64,
        rules_version="legacy-rules",
        assembly_status="assembled",
        structural_status="valid",
        source_fidelity_status="valid",
        learning_readiness="ready",
        publication_status="draft",
        validation_report_id=report_id,
        validation_report_json=report.model_dump(mode="json"),
        readiness_diagnostics_json=[],
        assessed_at=datetime.now(UTC),
    )

    loaded = BookReadinessAssessmentRepository._to_domain(row)

    assert loaded.id == assessment_id
    assert loaded.legacy_non_authorizing
    assert not loaded.authorization_eligible
    assert loaded.readiness.learning_readiness.value == "blocked"
    assert any(
        diagnostic.code == "PROCESSING_RUN_REQUIRED" for diagnostic in loaded.readiness.diagnostics
    )


@pytest.mark.asyncio
async def test_book_pipeline_assembles_exact_processing_run_with_next_revision(
    monkeypatch,
) -> None:
    from learning_platform.services.book_revision_readiness import (
        validate_book_revision_readiness,
    )

    revision, unit, plan = _revision()
    assessment = validate_book_revision_readiness(
        revision,
        processing_run_id=uuid4(),
        study_plan_version_id=plan.id,
        study_plan_unit_ids=[lesson.unit_id for lesson in plan.lessons],
        eligible_learning_unit_ids=[unit.id],
    )
    document = CanonicalDocument(source="synthetic", title="Synthetic")
    document = document.model_copy(update={"id": revision.manifest.source_document_id})
    document_process_id = uuid4()
    processing_run_id = uuid4()
    session = object()
    repo = Mock()
    repo.next_revision_number = AsyncMock(return_value=3)
    document_repo = Mock()
    document_repo.load_source_snapshot_by_run = AsyncMock(return_value=document)
    snapshot = SimpleNamespace(
        id=uuid4(),
        document_id=revision.manifest.source_document_id,
        processing_run_id=processing_run_id,
        source_digest=canonical_source_snapshot_digest_for_document(document, source_type=None),
        source_type=None,
        source_archive_id=None,
    )
    document_repo.find_source_snapshot_by_run = AsyncMock(return_value=snapshot)
    run = SimpleNamespace(
        document_id=revision.manifest.source_document_id,
        detail_json={
            "pipeline_complete": True,
            "pipeline_stage_outcome": {
                "status": "complete",
                "units_completed": True,
                "required_artifacts": ["source_snapshot", "learning_units"],
                "artifact_outputs_persisted": ["source_snapshot", "learning_units"],
            },
        },
    )
    run_repo = Mock()
    run_repo.find_run = AsyncMock(return_value=run)
    image_repo = Mock()
    image_repo.hydrate_snapshot_images_with_inventory = AsyncMock(return_value=(0, frozenset()))
    unit_repo = Mock()
    unit_repo.find_by_run = AsyncMock(return_value=[unit])
    concept_map = SimpleNamespace(concepts=[], relationships=[])
    concept_repo = Mock()
    concept_repo.find_by_run_with_version_bindings = AsyncMock(return_value=(concept_map, {}))
    assembler = Mock()
    assembler.assemble.return_value = revision
    validator = AsyncMock(return_value=assessment)

    monkeypatch.setattr(book_pipeline, "BookRepository", lambda _session: repo)
    monkeypatch.setattr(book_pipeline, "DocumentRepository", lambda _session: document_repo)
    monkeypatch.setattr(book_pipeline, "DocumentImageRepository", lambda _session: image_repo)
    monkeypatch.setattr(book_pipeline, "LearningUnitRepository", lambda _session: unit_repo)
    monkeypatch.setattr(book_pipeline, "ConceptRepository", lambda _session: concept_repo)
    monkeypatch.setattr(
        "learning_platform.infrastructure.persistence.repositories.processing_run.ProcessingRunRepository",
        lambda _session: run_repo,
    )
    monkeypatch.setattr(book_pipeline, "BookAssembler", lambda: assembler)
    monkeypatch.setattr(
        "learning_platform.services.book_studyplan_integrity.validate_and_record_book_study_plan",
        validator,
    )

    result = await BookPipeline(session).run(
        revision.manifest.source_document_id,
        document_process_id=document_process_id,
        processing_run_id=processing_run_id,
    )

    assert result is assessment
    assembler.assemble.assert_called_once_with(
        [unit],
        document,
        revision_number=3,
        verified_asset_source_node_ids=set(),
        source_snapshot_id=snapshot.id,
        source_provenance=BookSourceProvenance(
            source_document_id=snapshot.document_id,
            processing_run_id=snapshot.processing_run_id,
            source_snapshot_id=snapshot.id,
            source_snapshot_digest=snapshot.source_digest,
            source_type=snapshot.source_type,
            source_archive_id=snapshot.source_archive_id,
        ),
        concept_map=concept_map,
        concept_version_bindings={},
        processing_run_id=processing_run_id,
    )
    validator.assert_awaited_once_with(
        session,
        revision,
        [unit],
        source_label=document.source,
        source_full=document.source,
        document_process_id=document_process_id,
        processing_run_id=processing_run_id,
    )


@pytest.mark.asyncio
async def test_book_pipeline_refuses_unscoped_legacy_assembly() -> None:
    with pytest.raises(ValueError, match="requires an explicit ProcessingRun identity"):
        await BookPipeline(object()).run(uuid4())


@pytest.mark.asyncio
async def test_book_pipeline_stops_when_snapshot_image_hydration_fails(monkeypatch) -> None:
    document_id, processing_run_id, document_process_id = uuid4(), uuid4(), uuid4()
    document = CanonicalDocument(id=document_id, source="synthetic", title="Synthetic")
    snapshot = SimpleNamespace(id=uuid4())
    run = SimpleNamespace(
        document_id=document_id,
        detail_json={
            "pipeline_complete": True,
            "pipeline_stage_outcome": {
                "status": "complete",
                "units_completed": True,
                "required_artifacts": ["source_snapshot", "learning_units"],
                "artifact_outputs_persisted": ["source_snapshot", "learning_units"],
            },
        },
    )
    document_repo = Mock()
    document_repo.load_source_snapshot_by_run = AsyncMock(return_value=document)
    document_repo.find_source_snapshot_by_run = AsyncMock(return_value=snapshot)
    image_repo = Mock()
    image_repo.hydrate_snapshot_images_with_inventory = AsyncMock(
        side_effect=RuntimeError("image storage read failed")
    )
    run_repo = Mock()
    run_repo.find_run = AsyncMock(return_value=run)
    assembler = Mock()
    unit_repo = Mock()
    book_repo = Mock()

    monkeypatch.setattr(book_pipeline, "BookRepository", lambda _session: book_repo)
    monkeypatch.setattr(book_pipeline, "DocumentRepository", lambda _session: document_repo)
    monkeypatch.setattr(book_pipeline, "DocumentImageRepository", lambda _session: image_repo)
    monkeypatch.setattr(book_pipeline, "LearningUnitRepository", lambda _session: unit_repo)
    monkeypatch.setattr(book_pipeline, "BookAssembler", lambda: assembler)
    monkeypatch.setattr(
        "learning_platform.infrastructure.persistence.repositories.processing_run.ProcessingRunRepository",
        lambda _session: run_repo,
    )

    with pytest.raises(RuntimeError, match="image storage read failed"):
        await BookPipeline(object()).run(
            document_id,
            document_process_id=document_process_id,
            processing_run_id=processing_run_id,
        )

    assembler.assemble.assert_not_called()
    unit_repo.find_by_run.assert_not_called()


@pytest.mark.asyncio
async def test_caller_rollback_reverts_revision_and_legacy_assessment(monkeypatch) -> None:
    revision, unit, plan = _revision()
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def enable_foreign_keys(connection, _record) -> None:
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    monkeypatch.setattr(PipelineRunRecorder, "record_book_event", AsyncMock())
    try:
        async with factory() as session:
            session.add(
                CanonicalDocumentRow(
                    id=revision.manifest.source_document_id,
                    source="synthetic",
                    title="Synthetic",
                    metadata_json={
                        "extraction": {
                            "source_sha256": revision.manifest.source_digest,
                            "archive_id": "archive",
                        }
                    },
                    nodes_json=[],
                )
            )
            await session.flush()
            processing_run = await ProcessingRunRepository(session).create_run(
                revision.manifest.source_document_id
            )
            source_metadata = {
                "extraction": {
                    "source_sha256": revision.manifest.source_digest,
                    "archive_id": "archive",
                }
            }
            source_snapshot_digest = canonical_source_snapshot_digest(
                source="synthetic",
                source_type=None,
                title="Synthetic",
                metadata=source_metadata,
                nodes=[],
            )
            snapshot = await ProcessingRunRepository(session).create_source_snapshot(
                processing_run.id,
                source="synthetic",
                title="Synthetic",
                source_digest=source_snapshot_digest,
                metadata_json=source_metadata,
                nodes_json=[],
                source_archive_id="archive",
            )
            manifest = BookRevisionManifest.model_validate(
                {
                    **revision.manifest.model_dump(mode="python"),
                    "source_provenance_version": 1,
                    "processing_run_id": processing_run.id,
                    "source_snapshot_id": snapshot.id,
                    "source_snapshot_digest": source_snapshot_digest,
                    "semantic_relationship_version": 2,
                    "semantic_relationship_digest": semantic_relationship_digest([]),
                }
            )
            revision = BookRevision.model_validate(
                {**revision.model_dump(mode="python"), "manifest": manifest}
            )
            session.add(
                LearningUnitIdentityRow(
                    id=unit.id,
                    document_id=revision.manifest.source_document_id,
                )
            )
            await session.flush()
            session.add(
                LearningUnitRow(
                    id=unit.id,
                    document_id=revision.manifest.source_document_id,
                    identity_id=unit.id,
                    processing_run_id=processing_run.id,
                    unit_type=unit.unit_type.value,
                    title=unit.title,
                )
            )
            await session.flush()
            await StudyPlanRepository(session).save_plan(
                plan, revision.manifest.source_document_id
            )
            saved = await validate_and_record_book_study_plan(
                session,
                revision,
                [unit],
                source_label="synthetic",
            )
            assert saved.readiness.learning_readiness.value == "blocked"
            assert saved.legacy_non_authorizing
            assert len((await session.scalars(select(BookRevisionRow.id))).all()) == 1
            assert len((await session.scalars(select(BookReadinessAssessmentRow.id))).all()) == 1
            assert len((await session.scalars(select(AgentProcessRow.id))).all()) == 0
            await session.rollback()

        async with factory() as session:
            assert await session.get(BookRow, revision.book_id) is None
            assert await session.get(BookRevisionRow, revision.id) is None
            assert (await session.scalars(select(BookReadinessAssessmentRow.id))).all() == []
            assert (await session.scalars(select(AgentProcessRow.id))).all() == []
    finally:
        await engine.dispose()
