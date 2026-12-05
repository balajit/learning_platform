"""Automatic publication of a completed Resource-owned canonical snapshot."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.document_process import (
    DocumentProcessRow,
)
from learning_platform.infrastructure.persistence.models.document_units import (
    DocumentPageRow,
    DocumentUnitRow,
    UnitStageStatusRow,
)
from learning_platform.infrastructure.persistence.models.knowledge_graph import (
    GraphNodeRow,
    KnowledgeGraphRow,
)
from learning_platform.infrastructure.persistence.models.learning_unit import LearningUnitRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    CanonicalSourceSnapshotRow,
    DocumentCurrentRunRow,
    DocumentProcessingRunArtifactRow,
    DocumentProcessingRunUnitRow,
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


class ResourceSnapshotPublicationService:
    """Publish a Resource run and its exact ResourceRevision in one transaction.

    The caller owns commit/rollback. No authorization is re-evaluated here:
    queued work was authorized at acceptance, and run provenance is trusted
    only because it was created by the LP application service.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._resources = LearningResourceRepository(session)
        self._runs = ProcessingRunRepository(session)

    async def publish_for_run(
        self,
        document_id: UUID,
        processing_run_id: UUID,
        snapshot_id: UUID,
    ) -> bool:
        run = await self._runs.find_run(processing_run_id)
        if run is None or run.document_id != document_id:
            raise ValueError("Resource publication references a missing or foreign run")

        provenance = run.provenance_json
        if (
            not isinstance(provenance, dict)
            or provenance.get("operation_type") != "learning_resource"
        ):
            raise ValueError("Processing run is not a Resource-owned operation")
        if provenance.get("resource_operation") not in {"initial_process", "reprocess"}:
            raise ValueError("Processing run has an unsupported Resource operation")

        resource_id = self._uuid_provenance(provenance, "resource_id")
        organization_id = self._uuid_provenance(provenance, "organization_id")
        principal_id = self._uuid_provenance(provenance, "initiating_principal_id")
        actor_sub = provenance.get("initiating_subject")
        if not isinstance(actor_sub, str) or not actor_sub.strip():
            raise ValueError("Resource run has no initiating subject provenance")

        resource = await self._resources.find_by_id_for_organization(
            resource_id, organization_id
        )
        if resource is None or resource.document_id != document_id:
            raise ValueError("Resource run no longer matches its organization/document binding")

        try:
            process_id = UUID(str(provenance.get("document_process_id")))
        except (TypeError, ValueError, AttributeError) as exc:
            raise ValueError("Resource run has invalid DocumentProcess correlation") from exc
        process = await self._session.get(DocumentProcessRow, process_id)
        if (
            process is None
            or process.processing_run_id != processing_run_id
            or process.status == "failed"
        ):
            raise ValueError("Resource run has no publishable DocumentProcess row")
        from learning_platform.services.resource_processing_contract import (
            ResourceProcessingContractValidator,
        )

        await ResourceProcessingContractValidator(self._session).validate(
            resource=resource,
            process=process,
            run=run,
            organization_id=organization_id,
        )

        # Do not accept run.detail_json as the sole proof that page processing
        # completed. Verify the durable prescan units, every expected page
        # envelope, required extraction stages, and the exact selected
        # LearningUnit versions produced by this run.
        units = list(
            (
                await self._session.scalars(
                    select(DocumentUnitRow)
                    .where(DocumentUnitRow.process_id == process_id)
                    .order_by(DocumentUnitRow.seq.asc())
                )
            ).all()
        )
        if not units or any(unit.status != "complete" for unit in units):
            raise ValueError("Resource processing has missing or failed document units")

        page_rows = list(
            (
                await self._session.scalars(
                    select(DocumentPageRow).where(DocumentPageRow.process_id == process_id)
                )
            ).all()
        )
        pages_by_unit: dict[UUID, list[DocumentPageRow]] = {}
        for page in page_rows:
            if page.unit_id is None:
                raise ValueError("Resource processing contains a page without unit ownership")
            pages_by_unit.setdefault(page.unit_id, []).append(page)
        required_stages = {"segment", "detect", "resolve", "verify"}
        for unit in units:
            if unit.page_start < 1 or unit.page_end < unit.page_start:
                raise ValueError("Resource processing has an invalid planned page range")
            expected_pages = set(range(unit.page_start, unit.page_end + 1))
            unit_pages = pages_by_unit.get(unit.id, [])
            actual_pages = {page.page_no for page in unit_pages}
            if (
                not expected_pages
                or actual_pages != expected_pages
                or any(
                    page.depth != "full"
                    or not isinstance(page.nodes_json, dict)
                    or not isinstance(page.nodes_json.get("layout"), dict)
                    or not isinstance(page.nodes_json.get("extraction"), dict)
                    for page in unit_pages
                )
            ):
                raise ValueError("Resource processing has missing or incomplete page evidence")
            stage_rows = list(
                (
                    await self._session.scalars(
                        select(UnitStageStatusRow).where(UnitStageStatusRow.unit_id == unit.id)
                    )
                ).all()
            )
            stage_status = {stage.stage: stage.status for stage in stage_rows}
            if any(stage_status.get(stage) != "complete" for stage in required_stages):
                raise ValueError("Resource processing has incomplete required extraction stages")
        if set(pages_by_unit) != {unit.id for unit in units}:
            raise ValueError("Resource processing contains pages outside its planned units")

        selections = list(
            (
                await self._session.scalars(
                    select(DocumentProcessingRunUnitRow).where(
                        DocumentProcessingRunUnitRow.document_id == document_id,
                        DocumentProcessingRunUnitRow.processing_run_id == processing_run_id,
                    )
                )
            ).all()
        )
        versions = list(
            (
                await self._session.scalars(
                    select(LearningUnitRow).where(
                        LearningUnitRow.document_id == document_id,
                        LearningUnitRow.processing_run_id == processing_run_id,
                    )
                )
            ).all()
        )
        selected_versions = {
            (selection.identity_id, selection.learning_unit_version_id)
            for selection in selections
        }
        persisted_versions = {
            (version.identity_id, version.id) for version in versions
        }
        if not selected_versions or selected_versions != persisted_versions:
            raise ValueError("Resource processing has incomplete LearningUnit persistence")
        graph_id = await self._session.scalar(
            select(KnowledgeGraphRow.id).where(
                KnowledgeGraphRow.document_id == document_id,
                KnowledgeGraphRow.processing_run_id == processing_run_id,
            )
        )
        if graph_id is None:
            raise ValueError("Resource processing has no persisted KnowledgeGraph")
        graph_node_count = await self._session.scalar(
            select(func.count()).select_from(GraphNodeRow).where(
                GraphNodeRow.graph_id == graph_id,
                GraphNodeRow.processing_run_id == processing_run_id,
            )
        )
        if not graph_node_count:
            raise ValueError("Resource processing has no persisted KnowledgeGraph nodes")
        graph_unit_ids = set(
            (
                await self._session.scalars(
                    select(GraphNodeRow.unit_id).where(
                        GraphNodeRow.graph_id == graph_id,
                        GraphNodeRow.processing_run_id == processing_run_id,
                        GraphNodeRow.unit_id.is_not(None),
                    )
                )
            ).all()
        )

        artifact = await self._session.scalar(
            select(DocumentProcessingRunArtifactRow).where(
                DocumentProcessingRunArtifactRow.processing_run_id == processing_run_id
            )
        )
        if (
            artifact is None
            or artifact.document_id != document_id
            or artifact.canonical_source_snapshot_id != snapshot_id
            or artifact.book_id is not None
            or artifact.book_revision_id is not None
            or artifact.study_plan_version_id is None
        ):
            raise ValueError(
                "Resource run must select the supplied snapshot and a StudyPlan, without a Book"
            )
        plan = await self._session.get(StudyPlanRow, artifact.study_plan_version_id)
        if plan is None or plan.document_id != document_id:
            raise ValueError("Resource run selects a missing or foreign StudyPlan")
        lessons = list(
            (
                await self._session.scalars(
                    select(LessonRow).where(LessonRow.study_plan_id == plan.id)
                )
            ).all()
        )
        selected_identity_ids = {selection.identity_id for selection in selections}
        if (
            plan.total_lessons <= 0
            or len(lessons) != plan.total_lessons
            or any(lesson.unit_id not in selected_identity_ids for lesson in lessons)
            or any(lesson.unit_id not in graph_unit_ids for lesson in lessons)
        ):
            raise ValueError("Resource processing has an incomplete or foreign StudyPlan/KnowledgeGraph")
        snapshot = await self._session.get(CanonicalSourceSnapshotRow, snapshot_id)
        if (
            snapshot is None
            or snapshot.document_id != document_id
            or snapshot.processing_run_id != processing_run_id
            or not isinstance(snapshot.source_archive_id, str)
            or not snapshot.source_archive_id.strip()
        ):
            raise ValueError(
                "Canonical snapshot does not belong to the Resource run or has no source archive"
            )
        integrity = provenance.get("source_integrity")
        snapshot_metadata = snapshot.metadata_json
        extraction_metadata = (
            snapshot_metadata.get("extraction")
            if isinstance(snapshot_metadata, dict)
            else None
        )
        snapshot_source_sha256 = (
            extraction_metadata.get("source_sha256")
            if isinstance(extraction_metadata, dict)
            else None
        )
        if (
            isinstance(integrity, dict)
            and integrity.get("policy") == "receipt_sha256"
            and snapshot_source_sha256 != integrity.get("expected_sha256")
        ):
            raise ValueError(
                "Resource snapshot source-byte digest does not match its immutable upload receipt"
            )

        details = run.detail_json if isinstance(run.detail_json, dict) else {}
        outcome = details.get("pipeline_stage_outcome")
        if not isinstance(outcome, dict):
            raise ValueError("Resource processing run has no pipeline completion evidence")
        required_values = outcome.get("required_artifacts")
        persisted_values = outcome.get("artifact_outputs_persisted")
        if not isinstance(required_values, (list, tuple, set)) or not isinstance(
            persisted_values, (list, tuple, set)
        ):
            raise ValueError("Resource processing run has malformed artifact completion evidence")
        if any(not isinstance(value, str) for value in required_values) or any(
            not isinstance(value, str) for value in persisted_values
        ):
            raise ValueError("Resource processing run has malformed artifact names")
        required = set(required_values)
        persisted = set(persisted_values)
        resource_required = {
            "source_snapshot",
            "learning_units",
            "annotations",
            "concepts",
            "knowledge_graph",
            "study_plan",
        }
        if (
            details.get("pipeline_complete") is not True
            or not isinstance(outcome, dict)
            or outcome.get("status") != "complete"
            or outcome.get("units_completed") is not True
            or not resource_required.issubset(required)
            or not resource_required.issubset(persisted)
        ):
            raise ValueError("Resource processing run is operationally incomplete")

        if run.status == "superseded":
            return False
        if run.status == "failed":
            raise ValueError("Failed Resource processing runs cannot be published")
        if run.status == "published":
            pointer = await self._runs.find_current_pointer(document_id)
            if pointer is not None and pointer.processing_run_id == processing_run_id:
                await self._resources.create_revision_for_snapshot(
                    resource_id,
                    document_id,
                    processing_run_id,
                    snapshot_id,
                    actor_sub,
                    created_by_principal_id=principal_id,
                )
                return True
            existing = await self._resources.find_revision_for_run(
                resource_id, processing_run_id
            )
            if existing is None or existing.canonical_source_snapshot_id != snapshot_id:
                raise ValueError("Published Resource run has no matching ResourceRevision")
            return False

        if run.status == "queued":
            run = await self._runs.transition_run(processing_run_id, "running")
        if run.status == "running":
            try:
                run = await self._runs.transition_run(processing_run_id, "completed")
            except ValueError as exc:
                # Another publisher may have won the document lock after this
                # session loaded the running row. Re-read the durable state;
                # a published/superseded outcome is an idempotent race result,
                # not an invalid lifecycle transition for this caller.
                refreshed = await self._runs.find_run(processing_run_id)
                if refreshed is None or refreshed.status not in {"published", "superseded"}:
                    raise exc
                run = refreshed
                if run.status == "superseded":
                    return False
                existing = await self._resources.find_revision_for_run(
                    resource_id, processing_run_id
                )
                if existing is None or existing.canonical_source_snapshot_id != snapshot_id:
                    raise ValueError("Published Resource run has no matching ResourceRevision")
                return True
        elif run.status != "completed":
            raise ValueError(f"Cannot publish Resource run in state {run.status}")

        published = await self._runs.publish_run(document_id, processing_run_id)
        pointer: DocumentCurrentRunRow | None = await self._runs.find_current_pointer(
            document_id
        )
        if not published or pointer is None or pointer.processing_run_id != processing_run_id:
            return False

        await self._resources.create_revision_for_snapshot(
            resource_id,
            document_id,
            processing_run_id,
            snapshot_id,
            actor_sub,
            created_by_principal_id=principal_id,
        )
        return True

    @staticmethod
    def _uuid_provenance(provenance: dict[str, object], key: str) -> UUID:
        value = provenance.get(key)
        try:
            return UUID(str(value))
        except (TypeError, ValueError, AttributeError) as exc:
            raise ValueError(f"Resource run has invalid {key} provenance") from exc
