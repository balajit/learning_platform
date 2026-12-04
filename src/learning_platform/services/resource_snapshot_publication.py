"""Automatic publication of a completed Resource-owned canonical snapshot."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.processing_run import (
    CanonicalSourceSnapshotRow,
    DocumentCurrentRunRow,
    DocumentProcessingRunArtifactRow,
)
from learning_platform.infrastructure.persistence.models.sequence import StudyPlanRow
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
        if not isinstance(provenance, dict) or provenance.get("operation_type") != "learning_resource":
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
        snapshot = await self._session.get(CanonicalSourceSnapshotRow, snapshot_id)
        if (
            snapshot is None
            or snapshot.document_id != document_id
            or snapshot.processing_run_id != processing_run_id
        ):
            raise ValueError("Canonical snapshot does not belong to the Resource run")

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
            run = await self._runs.transition_run(processing_run_id, "completed")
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
