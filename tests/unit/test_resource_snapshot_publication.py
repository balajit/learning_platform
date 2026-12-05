"""Unit coverage for atomic and complete Resource snapshot publication."""

from __future__ import annotations

import hashlib
import json
from uuid import uuid4

import pytest
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.document_process import DocumentProcessRow
from learning_platform.infrastructure.persistence.models.document_units import (
    DocumentPageRow,
    DocumentUnitRow,
    UnitStageStatusRow,
)
from learning_platform.infrastructure.persistence.models.knowledge_graph import (
    GraphEdgeRow,
    GraphNodeRow,
    KnowledgeGraphRow,
)
from learning_platform.infrastructure.persistence.models.learning_resource import (
    ResourceRevisionRow,
    ResourceSourceUploadRow,
)
from learning_platform.infrastructure.persistence.models.learning_unit import LearningUnitRow
from learning_platform.infrastructure.persistence.models.organization import OrganizationRow
from learning_platform.infrastructure.persistence.models.principal import PrincipalRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    CanonicalSourceSnapshotRow,
    DocumentProcessingRunArtifactRow,
    DocumentProcessingRunUnitRow,
    LearningUnitIdentityRow,
)
from learning_platform.infrastructure.persistence.models.sequence import (
    LessonRow,
    StudyPlanRow,
)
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


async def _seed_pipeline_evidence(
    session,
    resource,
    run,
    document_id,
    *,
    operation,
    plan,
    idempotency_key_digest: str | None = None,
):
    process_id = uuid4()
    provenance = dict(run.provenance_json)
    provenance["document_process_id"] = str(process_id)
    provenance["resource_operation"] = operation
    provenance["source_integrity"] = {"policy": "legacy_unverified"}
    run.provenance_json = provenance

    source = f"synthetic://resource/{document_id}"
    request_fingerprint = hashlib.sha256(
        json.dumps(
            {"operation": operation, "document_id": str(document_id)},
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    process = DocumentProcessRow(
        id=process_id,
        document_id=document_id,
        processing_run_id=run.id,
        source=source,
        abs_path=source,
        status="pending",
        resource_id=resource.id,
        organization_id=resource.organization_id,
        resource_operation=operation,
        idempotency_key_sha256=idempotency_key_digest
        or ("1" if operation == "initial_process" else "2") * 64,
        request_fingerprint_sha256=request_fingerprint,
    )
    session.add(process)
    # This fixture intentionally uses scalar FK IDs rather than ORM
    # relationships. Flush each parent before adding its dependent rows so
    # SQLite's immediate FK enforcement does not depend on unit-of-work
    # ordering between unrelated pending objects.
    await session.flush()

    document_unit = DocumentUnitRow(
        id=uuid4(),
        process_id=process_id,
        seq=0,
        kind="unit",
        title="Extracted unit",
        page_start=1,
        page_end=1,
        status="complete",
    )
    session.add(document_unit)
    await session.flush()

    session.add(
        DocumentPageRow(
            id=uuid4(),
            process_id=process_id,
            unit_id=document_unit.id,
            document_id=document_id,
            page_no=1,
            depth="full",
            nodes_json={"layout": {}, "extraction": {}},
        )
    )
    session.add_all(
        UnitStageStatusRow(
            id=uuid4(),
            unit_id=document_unit.id,
            stage=stage,
            status="complete",
        )
        for stage in ("segment", "detect", "resolve", "verify")
    )

    # GraphNodeRow.unit_id is the logical LearningUnit identity. Its
    # version row has a separate storage ID; keep them distinct so this
    # fixture detects any schema that incorrectly constrains unit_id to
    # lp_learning_units.id as well as lp_learning_unit_identity.id.
    identity_id, version_id = uuid4(), uuid4()
    assert identity_id != version_id
    session.add(
        LearningUnitIdentityRow(id=identity_id, document_id=document_id)
    )
    await session.flush()
    session.add(
        LearningUnitRow(
            id=version_id,
            document_id=document_id,
            identity_id=identity_id,
            processing_run_id=run.id,
            unit_type="lesson",
            title="Persisted lesson",
        )
    )
    await session.flush()
    session.add(
        DocumentProcessingRunUnitRow(
            document_id=document_id,
            processing_run_id=run.id,
            identity_id=identity_id,
            learning_unit_version_id=version_id,
        )
    )
    # GraphNodeRow has a composite FK to this run-unit identity mapping.
    # Persist the mapping before staging the dependent graph node so SQLite's
    # immediate FK enforcement does not depend on unit-of-work insert order.
    await session.flush()
    session.add(
        LessonRow(
            id=uuid4(),
            study_plan_id=plan.id,
            plan_item_id=uuid4(),
            unit_id=identity_id,
            order=0,
            title="Persisted lesson",
        )
    )
    plan.total_lessons = 1
    graph = KnowledgeGraphRow(
        id=uuid4(),
        semantic_id=uuid4(),
        document_id=document_id,
        processing_run_id=run.id,
        metadata_json={},
    )
    session.add(graph)
    # GraphNodeRow also has a composite FK to the graph container. Persist the
    # graph before staging its dependent node for SQLite's immediate checks.
    await session.flush()
    session.add(
        GraphNodeRow(
            id=uuid4(),
            semantic_id=uuid4(),
            graph_id=graph.id,
            processing_run_id=run.id,
            node_type="unit",
            label="Persisted lesson",
            unit_id=identity_id,
            metadata_json={},
        )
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
    return process, document_unit


async def _seed_resource_candidate(
    session,
    *,
    document_id,
    organization_id,
    principal_id,
    run_sequence: int,
    operation: str = "initial_process",
):
    owner_sub = "resource-actor"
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
        "resource_operation": operation,
        "resource_id": str(resource.id),
        "organization_id": str(organization_id),
        "initiating_principal_id": str(principal_id),
        "initiating_issuer": "https://identity.example.test",
        "initiating_subject": owner_sub,
        "source_integrity": {"policy": "legacy_unverified"},
    }
    runs = ProcessingRunRepository(session)
    run = await runs.create_run(document_id, provenance_json=provenance)
    assert run.run_sequence == run_sequence
    await runs.transition_run(run.id, "running")
    process, document_unit = await _seed_pipeline_evidence(
        session, resource, run, document_id, operation=operation, plan=plan
    )
    snapshot = await runs.create_source_snapshot(
        run.id,
        source=document.source,
        title=document.title,
        source_digest=(f"{run_sequence:x}" * 64)[:64],
        source_archive_id=f"resource-archive-{run_sequence}",
        metadata_json={},
        nodes_json=[],
    )
    await runs.select_artifact(
        run.id, snapshot.id, study_plan_version_id=plan.id
    )
    await session.flush()
    return resource, run, snapshot, plan, process, document_unit


@pytest.mark.asyncio
async def test_resource_publication_is_atomic_idempotent_and_records_actor(
    session_factory,
):
    document_id, organization_id, principal_id = uuid4(), uuid4(), uuid4()
    async with session_factory() as session:
        resource, run, snapshot, plan, _process, _unit = await _seed_resource_candidate(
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
        resource, run, snapshot, _plan, process, _unit = await _seed_resource_candidate(
            session,
            document_id=document_id,
            organization_id=organization_id,
            principal_id=principal_id,
            run_sequence=1,
        )
        assert await ResourceSnapshotPublicationService(session).publish_for_run(
            document_id, run.id, snapshot.id
        )
        await session.commit()

    async with session_factory() as session:
        process = await session.get(DocumentProcessRow, process.id)
        assert process is not None and process.status == "pending"
        poller = FilePoller("unused", session_factory, service=object())
        reconciled = await poller._reconcile_resource_processing_row(session, process)
        assert reconciled is True
        await session.commit()
        assert process.status == "completed"



@pytest.mark.asyncio
async def test_failed_resource_queue_row_cannot_publish_complete_run(session_factory):
    document_id, organization_id, principal_id = uuid4(), uuid4(), uuid4()
    async with session_factory() as session:
        resource, run, snapshot, _plan, process, _unit = await _seed_resource_candidate(
            session,
            document_id=document_id,
            organization_id=organization_id,
            principal_id=principal_id,
            run_sequence=1,
        )
        process.status = "failed"
        run.status = "failed"
        await session.flush()
        with pytest.raises(ValueError, match="no publishable DocumentProcess"):
            await ResourceSnapshotPublicationService(session).publish_for_run(
                document_id, run.id, snapshot.id
            )
        assert run.status == "failed"
        assert await LearningResourceRepository(session).find_revision_for_run(
            resource.id, run.id
        ) is None


@pytest.mark.asyncio
async def test_completed_resource_run_is_published_during_restart_reconciliation(
    session_factory,
):
    from learning_platform.poller import FilePoller

    document_id, organization_id, principal_id = uuid4(), uuid4(), uuid4()
    async with session_factory() as session:
        resource, run, snapshot, _plan, process, _unit = await _seed_resource_candidate(
            session,
            document_id=document_id,
            organization_id=organization_id,
            principal_id=principal_id,
            run_sequence=1,
        )
        await ProcessingRunRepository(session).transition_run(run.id, "completed")
        await session.commit()
        run_id = run.id
        process_id = process.id
        resource_id = resource.id

    async with session_factory() as session:
        process = await session.get(DocumentProcessRow, process_id)
        assert process is not None and process.status == "pending"
        poller = FilePoller("unused", session_factory, service=object())
        reconciled = await poller._reconcile_resource_processing_row(session, process)
        assert reconciled is True
        await session.commit()

    async with session_factory() as session:
        process = await session.get(DocumentProcessRow, process_id)
        run = await ProcessingRunRepository(session).find_run(run_id)
        revision = await LearningResourceRepository(session).find_revision_for_run(
            resource_id, run_id
        )
        assert process is not None and process.status == "completed"
        assert run is not None and run.status == "published"
        assert revision is not None and revision.canonical_source_snapshot_id == snapshot.id

@pytest.mark.asyncio
async def test_incomplete_reprocess_preserves_previous_published_revision(session_factory):
    document_id, organization_id, principal_id = uuid4(), uuid4(), uuid4()
    async with session_factory() as session:
        resource, first_run, first_snapshot, _first_plan, first_process, _first_unit = (
            await _seed_resource_candidate(
                session,
                document_id=document_id,
                organization_id=organization_id,
                principal_id=principal_id,
                run_sequence=1,
            )
        )
        publication = ResourceSnapshotPublicationService(session)
        assert await publication.publish_for_run(
            document_id, first_run.id, first_snapshot.id
        )
        first_process.status = "completed"
        await session.commit()

        second_plan = StudyPlanRow(
            id=uuid4(),
            document_id=document_id,
            title="Incomplete reprocess StudyPlan",
            is_current=False,
        )
        session.add(second_plan)
        await session.flush()
        second_run = await ProcessingRunRepository(session).create_run(
            document_id,
            provenance_json={
                "operation_type": "learning_resource",
                "resource_operation": "reprocess",
                "resource_id": str(resource.id),
                "organization_id": str(organization_id),
                "initiating_principal_id": str(principal_id),
                "initiating_issuer": "https://identity.example.test",
                "initiating_subject": "resource-actor",
                "source_integrity": {"policy": "legacy_unverified"},
            },
        )
        await ProcessingRunRepository(session).transition_run(second_run.id, "running")
        second_process, second_unit = await _seed_pipeline_evidence(
            session,
            resource,
            second_run,
            document_id,
            operation="reprocess",
            plan=second_plan,
        )
        second_snapshot = await ProcessingRunRepository(session).create_source_snapshot(
            second_run.id,
            source=f"synthetic://resource/{document_id}",
            title="Incomplete reprocess source",
            source_digest="f" * 64,
            source_archive_id="resource-archive-incomplete-reprocess",
            metadata_json={},
            nodes_json=[],
        )
        await ProcessingRunRepository(session).select_artifact(
            second_run.id,
            second_snapshot.id,
            study_plan_version_id=second_plan.id,
        )
        second_process.status = "processing"
        second_unit.status = "failed"
        await session.flush()

        with pytest.raises(ValueError, match="missing or failed document units"):
            await publication.publish_for_run(
                document_id, second_run.id, second_snapshot.id
            )

        pointer = await ProcessingRunRepository(session).find_current_pointer(document_id)
        revisions = (
            await session.scalars(
                select(ResourceRevisionRow).where(
                    ResourceRevisionRow.resource_id == resource.id
                )
            )
        ).all()
        assert pointer is not None and pointer.processing_run_id == first_run.id
        assert len(revisions) == 1
        assert revisions[0].processing_run_id == first_run.id
        assert revisions[0].canonical_source_snapshot_id == first_snapshot.id
        assert second_run.status == "running"
        assert await LearningResourceRepository(session).find_revision_for_run(
            resource.id, second_run.id
        ) is None


@pytest.mark.asyncio
async def test_resource_cas_loser_creates_no_revision(session_factory):
    document_id, organization_id, principal_id = uuid4(), uuid4(), uuid4()
    async with session_factory() as session:
        resource, first, first_snapshot, _plan, first_process, _unit = await _seed_resource_candidate(
            session,
            document_id=document_id,
            organization_id=organization_id,
            principal_id=principal_id,
            run_sequence=1,
        )
        # The active-path uniqueness constraint permits only one pending or
        # processing queue row for a canonical source. The CAS loser is a
        # second run created after the first queue row is no longer active.
        first_process.status = "completed"
        first.status = "completed"
        await session.flush()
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
                "source_integrity": {"policy": "legacy_unverified"},
            },
        )
        await ProcessingRunRepository(session).transition_run(second.id, "running")
        second_plan = StudyPlanRow(
            id=uuid4(),
            document_id=document_id,
            title="Second Resource study plan",
            is_current=False,
        )
        session.add(second_plan)
        await session.flush()
        _second_process, _second_unit = await _seed_pipeline_evidence(
            session,
            resource,
            second,
            document_id,
            operation="reprocess",
            plan=second_plan,
        )
        second_snapshot = await ProcessingRunRepository(session).create_source_snapshot(
            second.id,
            source=f"synthetic://resource/{document_id}",
            title="Resource source",
            source_digest="b" * 64,
            source_archive_id="resource-archive-second",
            metadata_json={},
            nodes_json=[],
        )
        await ProcessingRunRepository(session).select_artifact(
            second.id, second_snapshot.id, study_plan_version_id=second_plan.id
        )
        await session.flush()

        service = ResourceSnapshotPublicationService(session)
        assert await service.publish_for_run(document_id, first.id, first_snapshot.id)
        assert not await service.publish_for_run(document_id, second.id, second_snapshot.id)
        assert second.status == "superseded"
        resources = LearningResourceRepository(session)
        assert await resources.find_revision_for_run(resource.id, first.id) is not None
        assert await resources.find_revision_for_run(resource.id, second.id) is None

        from learning_platform.poller import FilePoller

        poller = FilePoller("unused", session_factory, service=object())
        assert await poller._reconcile_resource_processing_row(
            session, _second_process
        ) is True
        assert _second_process.status == "completed"


@pytest.mark.asyncio
async def test_published_resource_run_without_revision_fails_recovery_closed(
    session_factory,
):
    from learning_platform.poller import FilePoller

    document_id, organization_id, principal_id = uuid4(), uuid4(), uuid4()
    async with session_factory() as session:
        _resource, run, _snapshot, _plan, process, _unit = await _seed_resource_candidate(
            session,
            document_id=document_id,
            organization_id=organization_id,
            principal_id=principal_id,
            run_sequence=1,
        )
        run.status = "published"
        await session.flush()
        poller = FilePoller("unused", session_factory, service=object())
        with pytest.raises(ValueError, match="no exact ResourceRevision"):
            await poller._reconcile_resource_processing_row(session, process)


@pytest.mark.asyncio
async def test_incomplete_resource_evidence_cannot_publish(session_factory):
    document_id, organization_id, principal_id = uuid4(), uuid4(), uuid4()
    async with session_factory() as session:
        resource, run, snapshot, _plan, _process, unit = await _seed_resource_candidate(
            session,
            document_id=document_id,
            organization_id=organization_id,
            principal_id=principal_id,
            run_sequence=1,
        )
        unit.status = "failed"
        await session.flush()

        with pytest.raises(ValueError, match="missing or failed document units"):
            await ResourceSnapshotPublicationService(session).publish_for_run(
                document_id, run.id, snapshot.id
            )
        assert run.status == "running"
        assert await LearningResourceRepository(session).find_revision_for_run(
            resource.id, run.id
        ) is None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "evidence_gap",
    [
        "missing_page",
        "degraded_verify",
        "missing_learning_unit",
        "missing_graph",
        "missing_graph_node",
        "missing_archive",
        "missing_plan_lesson",
        "incomplete_outcome",
    ],
)
async def test_resource_publication_rejects_missing_persisted_evidence(
    session_factory, evidence_gap
):
    document_id, organization_id, principal_id = uuid4(), uuid4(), uuid4()
    async with session_factory() as session:
        resource, run, snapshot, _plan, process, unit = await _seed_resource_candidate(
            session,
            document_id=document_id,
            organization_id=organization_id,
            principal_id=principal_id,
            run_sequence=1,
        )
        if evidence_gap == "missing_page":
            page = await session.scalar(
                select(DocumentPageRow).where(
                    DocumentPageRow.process_id == process.id
                )
            )
            await session.delete(page)
        elif evidence_gap == "degraded_verify":
            stage = await session.scalar(
                select(UnitStageStatusRow).where(
                    UnitStageStatusRow.unit_id == unit.id,
                    UnitStageStatusRow.stage == "verify",
                )
            )
            stage.status = "degraded"
        elif evidence_gap == "missing_learning_unit":
            graph_nodes = list(
                (
                    await session.scalars(
                        select(GraphNodeRow).where(
                            GraphNodeRow.processing_run_id == run.id
                        )
                    )
                ).all()
            )
            for graph_node in graph_nodes:
                await session.delete(graph_node)
            graph_edges = list(
                (
                    await session.scalars(
                        select(GraphEdgeRow).where(
                            GraphEdgeRow.processing_run_id == run.id
                        )
                    )
                ).all()
            )
            for graph_edge in graph_edges:
                await session.delete(graph_edge)
            await session.flush()
            selection = await session.scalar(
                select(DocumentProcessingRunUnitRow).where(
                    DocumentProcessingRunUnitRow.processing_run_id == run.id
                )
            )
            await session.delete(selection)
            await session.flush()
            learning_units = list(
                (
                    await session.scalars(
                        select(LearningUnitRow).where(
                            LearningUnitRow.processing_run_id == run.id
                        )
                    )
                ).all()
            )
            for learning_unit in learning_units:
                await session.delete(learning_unit)
            await session.flush()
        elif evidence_gap in {"missing_graph", "missing_graph_node"}:
            graph_nodes = list(
                (
                    await session.scalars(
                        select(GraphNodeRow).where(
                            GraphNodeRow.processing_run_id == run.id
                        )
                    )
                ).all()
            )
            for graph_node in graph_nodes:
                await session.delete(graph_node)
            await session.flush()
            if evidence_gap == "missing_graph":
                graph = await session.scalar(
                    select(KnowledgeGraphRow).where(
                        KnowledgeGraphRow.processing_run_id == run.id
                    )
                )
                await session.delete(graph)
        elif evidence_gap == "missing_archive":
            snapshot.source_archive_id = None
        elif evidence_gap == "missing_plan_lesson":
            lesson = await session.scalar(
                select(LessonRow).where(
                    LessonRow.study_plan_id == _plan.id
                )
            )
            await session.delete(lesson)
        else:
            run.detail_json = {
                **run.detail_json,
                "pipeline_complete": False,
                "pipeline_stage_outcome": {
                    **run.detail_json["pipeline_stage_outcome"],
                    "units_completed": False,
                },
            }
        await session.flush()

        with pytest.raises(ValueError):
            await ResourceSnapshotPublicationService(session).publish_for_run(
                document_id, run.id, snapshot.id
            )
        assert run.status == "running"
        assert await LearningResourceRepository(session).find_revision_for_run(
            resource.id, run.id
        ) is None



@pytest.mark.asyncio
async def test_receipt_backed_resource_snapshot_must_match_verified_digest(session_factory):
    document_id, organization_id, principal_id = uuid4(), uuid4(), uuid4()
    async with session_factory() as session:
        resource, run, snapshot, _plan, _process, _unit = await _seed_resource_candidate(
            session,
            document_id=document_id,
            organization_id=organization_id,
            principal_id=principal_id,
            run_sequence=1,
        )
        receipt_id = uuid4()
        session.add(
            ResourceSourceUploadRow(
                id=receipt_id,
                resource_id=resource.id,
                organization_id=organization_id,
                document_id=document_id,
                upload_id=uuid4(),
                idempotency_key_sha256="a" * 64,
                content_sha256="e" * 64,
                filename="resource.pdf",
                media_type="application/pdf",
                created_by_principal_id=principal_id,
            )
        )
        run.provenance_json = {
            **run.provenance_json,
            "source_integrity": {
                "policy": "receipt_sha256",
                "receipt_id": str(receipt_id),
                "expected_sha256": "e" * 64,
            },
        }
        snapshot.metadata_json = {"extraction": {"source_sha256": "1" * 64}}
        await session.flush()

        with pytest.raises(ValueError, match="source-byte digest does not match"):
            await ResourceSnapshotPublicationService(session).publish_for_run(
                document_id, run.id, snapshot.id
            )
        assert run.status == "running"
        assert await LearningResourceRepository(session).find_revision_for_run(
            resource.id, run.id
        ) is None

@pytest.mark.asyncio
async def test_revision_failure_rolls_back_snapshot_artifact_and_publication(
    session_factory, monkeypatch
):
    document_id, organization_id, principal_id = uuid4(), uuid4(), uuid4()
    async with session_factory() as session:
        resource, run, _snapshot, _plan, _process, _unit = await _seed_resource_candidate(
            session,
            document_id=document_id,
            organization_id=organization_id,
            principal_id=principal_id,
            run_sequence=1,
        )
        run_id, resource_id = run.id, resource.id
        # The candidate helper staged a snapshot and plan; remove those records
        # before commit so the failure-injection transaction below owns them.
        artifact = await session.scalar(
            select(DocumentProcessingRunArtifactRow).where(
                DocumentProcessingRunArtifactRow.processing_run_id == run_id
            )
        )
        snapshot = await session.scalar(
            select(CanonicalSourceSnapshotRow).where(
                CanonicalSourceSnapshotRow.processing_run_id == run_id
            )
        )
        plan = await session.scalar(
            select(StudyPlanRow).where(StudyPlanRow.document_id == document_id)
        )
        await session.delete(artifact)
        await session.flush()
        await session.delete(snapshot)
        lessons = list(
            (
                await session.scalars(
                    select(LessonRow).where(LessonRow.study_plan_id == plan.id)
                )
            ).all()
        )
        for lesson in lessons:
            await session.delete(lesson)
        await session.delete(plan)
        await session.flush()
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
            total_lessons=1,
            is_current=False,
        )
        session.add(plan)
        await session.flush()
        selection = await session.scalar(
            select(DocumentProcessingRunUnitRow).where(
                DocumentProcessingRunUnitRow.processing_run_id == run_id
            )
        )
        assert selection is not None
        session.add(
            LessonRow(
                id=uuid4(),
                study_plan_id=plan.id,
                plan_item_id=uuid4(),
                unit_id=selection.identity_id,
                order=0,
                title="Rollback lesson",
            )
        )
        await session.flush()
        snapshot = await ProcessingRunRepository(session).create_source_snapshot(
            run_id,
            source=f"synthetic://resource/{document_id}",
            title="Resource source",
            source_digest="d" * 64,
            source_archive_id="resource-archive-rollback",
            metadata_json={},
            nodes_json=[],
        )
        await ProcessingRunRepository(session).select_artifact(
            run_id, snapshot.id, study_plan_version_id=plan.id
        )
        run = await ProcessingRunRepository(session).find_run(run_id)
        assert run is not None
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


@pytest.mark.asyncio
async def test_resource_revision_insert_failure_preserves_prior_revision_and_run_evidence(
    session_factory, monkeypatch
):
    """A failed final publication rolls back only its transaction, not page evidence."""
    document_id, organization_id, principal_id = uuid4(), uuid4(), uuid4()
    async with session_factory() as session:
        resource, first_run, first_snapshot, _plan, first_process, _unit = (
            await _seed_resource_candidate(
                session,
                document_id=document_id,
                organization_id=organization_id,
                principal_id=principal_id,
                run_sequence=1,
            )
        )
        assert await ResourceSnapshotPublicationService(session).publish_for_run(
            document_id, first_run.id, first_snapshot.id
        )
        first_process.status = "completed"
        await session.commit()
        resource_id, first_run_id = resource.id, first_run.id

    # Stage the second attempt's independently committed pagewise evidence.
    async with session_factory() as session:
        resource = await LearningResourceRepository(session).find_by_id_for_organization(
            resource_id, organization_id
        )
        assert resource is not None
        second_plan = StudyPlanRow(
            id=uuid4(),
            document_id=document_id,
            title="B5 failed publication reprocess",
            is_current=False,
        )
        session.add(second_plan)
        await session.flush()
        second_run = await ProcessingRunRepository(session).create_run(
            document_id,
            provenance_json={
                "operation_type": "learning_resource",
                "resource_operation": "reprocess",
                "resource_id": str(resource_id),
                "organization_id": str(organization_id),
                "initiating_principal_id": str(principal_id),
                "initiating_issuer": "https://identity.example.test",
                "initiating_subject": "resource-actor",
                "source_integrity": {"policy": "legacy_unverified"},
            },
        )
        await ProcessingRunRepository(session).transition_run(second_run.id, "running")
        second_process, _second_unit = await _seed_pipeline_evidence(
            session,
            resource,
            second_run,
            document_id,
            operation="reprocess",
            plan=second_plan,
        )
        second_process_id, second_run_id = second_process.id, second_run.id
        await session.commit()

    async def fail_revision(*_args, **_kwargs):
        raise RuntimeError("injected ResourceRevision insert failure")

    monkeypatch.setattr(
        LearningResourceRepository, "create_revision_for_snapshot", fail_revision
    )

    # Snapshot/artifact and CAS changes belong to the final caller-owned
    # publication transaction. Pagewise evidence above is already committed.
    async with session_factory() as session:
        second_snapshot = await ProcessingRunRepository(session).create_source_snapshot(
            second_run_id,
            source=f"synthetic://resource/{document_id}",
            title="Resource source",
            source_digest="e" * 64,
            source_archive_id="resource-archive-b5-failure",
            metadata_json={},
            nodes_json=[],
        )
        await ProcessingRunRepository(session).select_artifact(
            second_run_id, second_snapshot.id, study_plan_version_id=second_plan.id
        )
        second_snapshot_id = second_snapshot.id
        with pytest.raises(RuntimeError, match="injected ResourceRevision"):
            await ResourceSnapshotPublicationService(session).publish_for_run(
                document_id, second_run_id, second_snapshot_id
            )
        await session.rollback()

    # Verify from a new transaction: prior publication is intact, final-stage
    # rows rolled back, and precommitted extraction evidence remains run-scoped.
    async with session_factory() as session:
        pointer = await ProcessingRunRepository(session).find_current_pointer(document_id)
        first_revision = await LearningResourceRepository(session).find_revision_for_run(
            resource_id, first_run_id
        )
        second_revision = await LearningResourceRepository(session).find_revision_for_run(
            resource_id, second_run_id
        )
        second_run = await ProcessingRunRepository(session).find_run(second_run_id)
        second_process = await session.get(DocumentProcessRow, second_process_id)
        snapshot = await session.scalar(
            select(CanonicalSourceSnapshotRow).where(
                CanonicalSourceSnapshotRow.processing_run_id == second_run_id
            )
        )
        artifact = await session.scalar(
            select(DocumentProcessingRunArtifactRow).where(
                DocumentProcessingRunArtifactRow.processing_run_id == second_run_id
            )
        )
        page_rows = list(
            (
                await session.scalars(
                    select(DocumentPageRow).where(
                        DocumentPageRow.process_id == second_process_id
                    )
                )
            ).all()
        )

        assert pointer is not None and pointer.processing_run_id == first_run_id
        assert first_revision is not None
        assert first_revision.canonical_source_snapshot_id == first_snapshot.id
        assert second_revision is None
        assert second_run is not None and second_run.status == "running"
        assert second_process is not None and second_process.status == "pending"
        assert snapshot is None
        assert artifact is None
        assert page_rows, "Previously committed pagewise evidence must remain run-scoped"
        assert all(row.process_id == second_process_id for row in page_rows)

    # Separately prove the caller-owned commit boundary: the coordinator may
    # flush publication state but must not commit it. A deterministic failure
    # before the database commit must roll back pointer, run state and revision.
    monkeypatch.undo()
    async with session_factory() as session:
        retry_snapshot = await ProcessingRunRepository(session).create_source_snapshot(
            second_run_id,
            source=f"synthetic://resource/{document_id}",
            title="Resource source retry",
            source_digest="f" * 64,
            source_archive_id="resource-archive-b5-commit-failure",
            metadata_json={},
            nodes_json=[],
        )
        await ProcessingRunRepository(session).select_artifact(
            second_run_id, retry_snapshot.id, study_plan_version_id=second_plan.id
        )
        assert await ResourceSnapshotPublicationService(session).publish_for_run(
            document_id, second_run_id, retry_snapshot.id
        )

        async def fail_commit():
            raise RuntimeError("injected final publication commit failure")

        monkeypatch.setattr(session, "commit", fail_commit)
        with pytest.raises(RuntimeError, match="injected final publication commit failure"):
            await session.commit()
        await session.rollback()

    async with session_factory() as session:
        pointer = await ProcessingRunRepository(session).find_current_pointer(document_id)
        second_run = await ProcessingRunRepository(session).find_run(second_run_id)
        second_process = await session.get(DocumentProcessRow, second_process_id)
        snapshot = await session.scalar(
            select(CanonicalSourceSnapshotRow).where(
                CanonicalSourceSnapshotRow.processing_run_id == second_run_id
            )
        )
        artifact = await session.scalar(
            select(DocumentProcessingRunArtifactRow).where(
                DocumentProcessingRunArtifactRow.processing_run_id == second_run_id
            )
        )
        revision = await LearningResourceRepository(session).find_revision_for_run(
            resource_id, second_run_id
        )
        assert pointer is not None and pointer.processing_run_id == first_run_id
        assert second_run is not None and second_run.status == "running"
        assert second_process is not None and second_process.status == "pending"
        assert snapshot is None
        assert artifact is None
        assert revision is None
