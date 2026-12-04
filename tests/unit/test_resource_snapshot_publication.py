"""Unit coverage for atomic Resource snapshot publication."""

from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.document_process import DocumentProcessRow
from learning_platform.infrastructure.persistence.models.learning_resource import (
    ResourceRevisionRow,
)
from learning_platform.infrastructure.persistence.models.organization import OrganizationRow
from learning_platform.infrastructure.persistence.models.principal import PrincipalRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    CanonicalSourceSnapshotRow,
    DocumentProcessingRunArtifactRow,
)
from learning_platform.infrastructure.persistence.models.sequence import StudyPlanRow
from learning_platform.infrastructure.persistence.repositories.learning_resource import (
    LearningResourceRepository,
)
from learning_platform.infrastructure.persistence.repositories.processing_run import (
    ProcessingRunRepository,
)
from learning_platform.services.resource_snapshot_publication import (
    ResourceSnapshotPublicationService,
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
    factory = async_sessionmaker(engine, expire_on_commit=False)
    yield factory
    await engine.dispose()


async def _seed_resource_candidate(
    session,
    *,
    document_id,
    organization_id,
    principal_id,
    run_sequence: int,
):
    owner_sub = "resource-owner"
    document = CanonicalDocumentRow(
        id=document_id,
        source=f"synthetic://resource/{document_id}",
        title="Resource source",
        owner_sub=owner_sub,
        metadata_json={},
        nodes_json=[],
    )
    session.add(document)
    if await session.get(OrganizationRow, organization_id) is None:
        session.add(
            OrganizationRow(
                id=organization_id,
                slug=f"resource-org-{organization_id.hex[:8]}",
                name="Resource Org",
                status="active",
            )
        )
    if await session.get(PrincipalRow, principal_id) is None:
        session.add(PrincipalRow(id=principal_id, status="active"))
    await session.flush()

    resources = LearningResourceRepository(session)
    resource = await resources.create(
        owner_sub=owner_sub,
        title="Resource",
        organization_id=organization_id,
        created_by_principal_id=principal_id,
    )
    await session.flush()
    await resources.attach_document_for_organization(
        resource.id, organization_id, document_id
    )

    plan = StudyPlanRow(
        id=uuid4(),
        document_id=document_id,
        title="Resource study plan",
        is_current=False,
    )
    session.add(plan)
    await session.flush()

    provenance = {
        "operation_type": "learning_resource",
        "resource_operation": "initial_process",
        "resource_id": str(resource.id),
        "organization_id": str(organization_id),
        "initiating_principal_id": str(principal_id),
        "initiating_issuer": "https://identity.example.test",
        "initiating_subject": "resource-actor",
    }
    runs = ProcessingRunRepository(session)
    run = await runs.create_run(document_id, provenance_json=provenance)
    assert run.run_sequence == run_sequence
    await runs.transition_run(run.id, "running")
    snapshot = await runs.create_source_snapshot(
        run.id,
        source=document.source,
        title=document.title,
        source_digest=(f"{run_sequence:x}" * 64)[:64],
        metadata_json={},
        nodes_json=[],
    )
    await runs.select_artifact(
        run.id, snapshot.id, study_plan_version_id=plan.id
    )
    run.detail_json = {
        "pipeline_complete": True,
        "pipeline_stage_outcome": {
            "status": "complete",
            "units_completed": True,
            "required_artifacts": [
                "source_snapshot",
                "learning_units",
                "annotations",
                "concepts",
                "knowledge_graph",
                "study_plan",
            ],
            "artifact_outputs_persisted": [
                "source_snapshot",
                "learning_units",
                "annotations",
                "concepts",
                "knowledge_graph",
                "study_plan",
            ],
        },
    }
    await session.flush()
    return resource, run, snapshot, plan


@pytest.mark.asyncio
async def test_resource_publication_is_atomic_idempotent_and_records_actor(
    session_factory,
):
    document_id, organization_id, principal_id = uuid4(), uuid4(), uuid4()
    async with session_factory() as session:
        resource, run, snapshot, plan = await _seed_resource_candidate(
            session,
            document_id=document_id,
            organization_id=organization_id,
            principal_id=principal_id,
            run_sequence=1,
        )
        service = ResourceSnapshotPublicationService(session)
        assert await service.publish_for_run(document_id, run.id, snapshot.id)
        assert await service.publish_for_run(document_id, run.id, snapshot.id)

        revisions = (
            await session.scalars(
                select(ResourceRevisionRow).where(
                    ResourceRevisionRow.resource_id == resource.id
                )
            )
        ).all()
        assert len(revisions) == 1
        assert revisions[0].created_by_principal_id == principal_id
        assert revisions[0].created_by_sub == "resource-actor"
        assert revisions[0].canonical_source_snapshot_id == snapshot.id
        assert run.status == "published"
        assert plan.is_current is True


@pytest.mark.asyncio
async def test_pending_resource_queue_row_reconciles_after_publication(session_factory):
    from learning_platform.poller import FilePoller

    document_id, organization_id, principal_id = uuid4(), uuid4(), uuid4()
    async with session_factory() as session:
        resource, run, snapshot, _ = await _seed_resource_candidate(
            session,
            document_id=document_id,
            organization_id=organization_id,
            principal_id=principal_id,
            run_sequence=1,
        )
        process_id = uuid4()
        run_provenance = dict(run.provenance_json)
        run_provenance["document_process_id"] = str(process_id)
        run.provenance_json = run_provenance
        process = DocumentProcessRow(
            id=process_id,
            document_id=document_id,
            source=f"synthetic://resource/{document_id}",
            abs_path=f"synthetic://resource/{document_id}",
            status="pending",
            processing_run_id=run.id,
        )
        session.add(process)
        await session.flush()
        assert await ResourceSnapshotPublicationService(session).publish_for_run(
            document_id, run.id, snapshot.id
        )
        await session.commit()

    async with session_factory() as session:
        process = await session.get(DocumentProcessRow, process_id)
        assert process is not None and process.status == "pending"
        poller = FilePoller("unused", session_factory, service=object())
        reconciled = await poller._reconcile_resource_processing_row(session, process)
        assert reconciled is True
        await session.commit()
        assert process.status == "completed"


@pytest.mark.asyncio
async def test_resource_cas_loser_creates_no_revision(session_factory):
    document_id, organization_id, principal_id = uuid4(), uuid4(), uuid4()
    async with session_factory() as session:
        resource, first, first_snapshot, _ = await _seed_resource_candidate(
            session,
            document_id=document_id,
            organization_id=organization_id,
            principal_id=principal_id,
            run_sequence=1,
        )
        # A second candidate captures the same current predecessor before either
        # candidate publishes. It must lose the existing ProcessingRun CAS.
        resources = LearningResourceRepository(session)
        second = await ProcessingRunRepository(session).create_run(
            document_id,
            provenance_json={
                "operation_type": "learning_resource",
                "resource_operation": "reprocess",
                "resource_id": str(resource.id),
                "organization_id": str(organization_id),
                "initiating_principal_id": str(principal_id),
                "initiating_issuer": "https://identity.example.test",
                "initiating_subject": "resource-actor",
            },
        )
        await ProcessingRunRepository(session).transition_run(second.id, "running")
        second_snapshot = await ProcessingRunRepository(session).create_source_snapshot(
            second.id,
            source=f"synthetic://resource/{document_id}",
            title="Resource source",
            source_digest="b" * 64,
            metadata_json={},
            nodes_json=[],
        )
        plan = await session.scalar(
            select(StudyPlanRow).where(StudyPlanRow.document_id == document_id)
        )
        await ProcessingRunRepository(session).select_artifact(
            second.id, second_snapshot.id, study_plan_version_id=plan.id
        )
        second.detail_json = first.detail_json
        await session.flush()

        service = ResourceSnapshotPublicationService(session)
        assert await service.publish_for_run(document_id, first.id, first_snapshot.id)
        assert not await service.publish_for_run(document_id, second.id, second_snapshot.id)
        assert second.status == "superseded"
        assert await resources.find_revision_for_run(resource.id, first.id) is not None
        assert await resources.find_revision_for_run(resource.id, second.id) is None


@pytest.mark.asyncio
async def test_revision_failure_rolls_back_snapshot_artifact_and_publication(
    session_factory, monkeypatch
):
    document_id, organization_id, principal_id = uuid4(), uuid4(), uuid4()
    owner_sub = "resource-owner"
    provenance = {
        "operation_type": "learning_resource",
        "resource_operation": "initial_process",
        "resource_id": None,
        "organization_id": str(organization_id),
        "initiating_principal_id": str(principal_id),
        "initiating_issuer": "https://identity.example.test",
        "initiating_subject": "resource-actor",
    }
    async with session_factory() as session:
        session.add_all(
            [
                OrganizationRow(
                    id=organization_id,
                    slug=f"resource-rollback-{organization_id.hex[:8]}",
                    name="Resource rollback",
                    status="active",
                ),
                PrincipalRow(id=principal_id, status="active"),
                CanonicalDocumentRow(
                    id=document_id,
                    source="synthetic://resource-rollback",
                    title="Resource rollback",
                    owner_sub=owner_sub,
                    metadata_json={},
                    nodes_json=[],
                ),
            ]
        )
        await session.flush()
        resources = LearningResourceRepository(session)
        resource = await resources.create(
            owner_sub=owner_sub,
            title="Rollback Resource",
            organization_id=organization_id,
            created_by_principal_id=principal_id,
        )
        await resources.attach_document_for_organization(
            resource.id, organization_id, document_id
        )
        provenance["resource_id"] = str(resource.id)
        run = await ProcessingRunRepository(session).create_run(
            document_id, provenance_json=provenance
        )
        await ProcessingRunRepository(session).transition_run(run.id, "running")
        run_id, resource_id = run.id, resource.id
        await session.commit()

    async def fail_revision(*_args, **_kwargs):
        raise RuntimeError("injected ResourceRevision insert failure")

    monkeypatch.setattr(
        LearningResourceRepository, "create_revision_for_snapshot", fail_revision
    )
    async with session_factory() as session:
        plan = StudyPlanRow(
            id=uuid4(),
            document_id=document_id,
            title="Rollback StudyPlan",
            is_current=False,
        )
        session.add(plan)
        await session.flush()
        run = await ProcessingRunRepository(session).find_run(run_id)
        assert run is not None
        snapshot = await ProcessingRunRepository(session).create_source_snapshot(
            run_id,
            source="synthetic://resource-rollback",
            title="Resource rollback",
            source_digest="d" * 64,
            metadata_json={},
            nodes_json=[],
        )
        await ProcessingRunRepository(session).select_artifact(
            run_id, snapshot.id, study_plan_version_id=plan.id
        )
        run.detail_json = {
            "pipeline_complete": True,
            "pipeline_stage_outcome": {
                "status": "complete",
                "units_completed": True,
                "required_artifacts": [
                    "source_snapshot",
                    "learning_units",
                    "annotations",
                    "concepts",
                    "knowledge_graph",
                    "study_plan",
                ],
                "artifact_outputs_persisted": [
                    "source_snapshot",
                    "learning_units",
                    "annotations",
                    "concepts",
                    "knowledge_graph",
                    "study_plan",
                ],
            },
        }
        await session.flush()
        with pytest.raises(RuntimeError, match="injected"):
            await ResourceSnapshotPublicationService(session).publish_for_run(
                document_id, run_id, snapshot.id
            )
        await session.rollback()

    async with session_factory() as session:
        run = await ProcessingRunRepository(session).find_run(run_id)
        pointer = await ProcessingRunRepository(session).find_current_pointer(document_id)
        snapshot = await session.scalar(
            select(CanonicalSourceSnapshotRow).where(
                CanonicalSourceSnapshotRow.processing_run_id == run_id
            )
        )
        artifact = await session.scalar(
            select(DocumentProcessingRunArtifactRow).where(
                DocumentProcessingRunArtifactRow.processing_run_id == run_id
            )
        )
        revision = await LearningResourceRepository(session).find_revision_for_run(
            resource_id, run_id
        )
        plan = await session.scalar(
            select(StudyPlanRow).where(StudyPlanRow.document_id == document_id)
        )
        assert run is not None and run.status == "running"
        assert pointer is None
        assert snapshot is None
        assert artifact is None
        assert revision is None
        assert plan is None

