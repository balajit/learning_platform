"""Shared validation for durable Resource processing identities and provenance."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.document_process import (
    DocumentProcessRow,
)
from learning_platform.infrastructure.persistence.models.learning_resource import (
    LearningResourceRow,
    ResourceSourceUploadRow,
)
from learning_platform.infrastructure.persistence.models.processing_run import (
    DocumentProcessingRunRow,
)


class ResourceProcessingContractValidator:
    """Validate a Resource queue row against its run, source and retry lineage."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _digest(value: str) -> bool:
        return len(value) == 64 and all(char in "0123456789abcdef" for char in value)

    async def validate(
        self,
        *,
        resource: LearningResourceRow,
        process: DocumentProcessRow,
        run: DocumentProcessingRunRow,
        organization_id: UUID,
    ) -> CanonicalDocumentRow:
        """Fail closed unless typed queue identity, run provenance and receipt agree."""
        allowed_run_statuses = {
            "pending": {"queued", "running", "completed", "published", "superseded", "failed"},
            "processing": {"running", "completed", "published", "superseded", "failed"},
            # Publication is invoked after the processing run reaches
            # ``completed`` and is responsible for advancing it to
            # ``published``. Recovery may subsequently observe published or
            # superseded states.
            "completed": {"completed", "published", "superseded"},
            "failed": {"failed"},
        }
        if run.status not in allowed_run_statuses.get(process.status, set()):
            raise ValueError("Resource queue and ProcessingRun lifecycle states are inconsistent")

        fingerprint_payload: dict[str, str] = {
            "operation": process.resource_operation or "",
            "document_id": str(process.document_id),
        }
        if process.original_process_id is not None:
            fingerprint_payload["retry_of"] = str(process.original_process_id)
        expected_fingerprint = hashlib.sha256(
            json.dumps(
                fingerprint_payload,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        if process.request_fingerprint_sha256 != expected_fingerprint:
            raise ValueError("Resource request fingerprint does not match its typed identity")

        if (
            process.resource_id != resource.id
            or process.organization_id != organization_id
            or process.document_id is None
            or process.document_id != resource.document_id
            or process.processing_run_id != run.id
            or process.resource_operation not in {"initial_process", "reprocess"}
            or not self._digest(process.idempotency_key_sha256 or "")
            or not self._digest(process.request_fingerprint_sha256 or "")
            or run.document_id != process.document_id
        ):
            raise ValueError("Resource processing typed identity is inconsistent")

        document = await self._session.get(CanonicalDocumentRow, process.document_id)
        if (
            document is None
            or Path(document.source).resolve() != Path(process.abs_path).resolve()
            or resource.owner_sub != document.owner_sub
        ):
            raise ValueError("Resource processing canonical document binding is inconsistent")

        provenance = run.provenance_json
        if not isinstance(provenance, dict):
            raise ValueError("Resource processing provenance is malformed")
        try:
            UUID(str(provenance.get("initiating_principal_id")))
        except (TypeError, ValueError, AttributeError) as exc:
            raise ValueError("Resource initiating principal provenance is malformed") from exc
        if (
            provenance.get("operation_type") != "learning_resource"
            or provenance.get("document_process_id") != str(process.id)
            or provenance.get("resource_id") != str(resource.id)
            or provenance.get("organization_id") != str(organization_id)
            or provenance.get("resource_operation") != process.resource_operation
            or not isinstance(provenance.get("initiating_issuer"), str)
            or not provenance["initiating_issuer"].strip()
            or not isinstance(provenance.get("initiating_subject"), str)
            or not provenance["initiating_subject"].strip()
        ):
            raise ValueError("Resource processing provenance is inconsistent")

        if process.original_process_id is None:
            if provenance.get("retry_of_process_id") is not None:
                raise ValueError("Resource retry provenance has no matching parent process")
        elif provenance.get("retry_of_process_id") != str(process.original_process_id):
            raise ValueError("Resource retry provenance does not match its parent process")

        integrity = provenance.get("source_integrity")
        if not isinstance(integrity, dict):
            raise ValueError("Resource source integrity provenance is malformed")
        policy = integrity.get("policy")
        if policy == "receipt_sha256":
            try:
                receipt_id = UUID(str(integrity.get("receipt_id")))
            except (TypeError, ValueError, AttributeError) as exc:
                raise ValueError("Resource source receipt provenance is malformed") from exc
            expected_sha256 = integrity.get("expected_sha256")
            if not isinstance(expected_sha256, str) or not self._digest(expected_sha256):
                raise ValueError("Resource source digest provenance is malformed")
            receipt = await self._session.get(ResourceSourceUploadRow, receipt_id)
            if (
                receipt is None
                or receipt.resource_id != resource.id
                or receipt.organization_id != organization_id
                or receipt.document_id != process.document_id
                or receipt.content_sha256 != expected_sha256
            ):
                raise ValueError("Resource source receipt does not match the processing operation")
        elif policy == "legacy_unverified":
            receipt = await self._session.scalar(
                select(ResourceSourceUploadRow).where(
                    ResourceSourceUploadRow.resource_id == resource.id,
                    ResourceSourceUploadRow.organization_id == organization_id,
                    ResourceSourceUploadRow.document_id == process.document_id,
                )
            )
            if receipt is not None:
                raise ValueError("Receipt-backed Resource operation cannot claim legacy-unverified")
        else:
            raise ValueError("Resource source integrity policy is unsupported")

        if process.original_process_id is not None:
            parent = await self._session.get(DocumentProcessRow, process.original_process_id)
            if (
                parent is None
                or parent.resource_id != resource.id
                or parent.organization_id != organization_id
                or parent.document_id != process.document_id
                or parent.abs_path != process.abs_path
                or parent.resource_operation != process.resource_operation
                or parent.status != "failed"
            ):
                raise ValueError("Resource retry parent binding is inconsistent")
            parent_run = (
                await self._session.get(
                    DocumentProcessingRunRow, parent.processing_run_id
                )
                if parent.processing_run_id is not None
                else None
            )
            if parent_run is None or parent_run.status != "failed":
                raise ValueError("Resource retry parent is not a terminal failed attempt")
            expected_root = parent.root_process_id or parent.id
            if process.root_process_id != expected_root:
                raise ValueError("Resource retry root lineage is inconsistent")
            if parent.root_process_id is not None:
                root = await self._session.get(DocumentProcessRow, parent.root_process_id)
                if (
                    root is None
                    or root.original_process_id is not None
                    or root.root_process_id is not None
                    or root.resource_id != resource.id
                    or root.organization_id != organization_id
                    or root.document_id != process.document_id
                    or root.abs_path != process.abs_path
                    or root.resource_operation != process.resource_operation
                    or root.status != "failed"
                ):
                    raise ValueError("Resource retry root process binding is inconsistent")
                root_run = (
                    await self._session.get(
                        DocumentProcessingRunRow, root.processing_run_id
                    )
                    if root.processing_run_id is not None
                    else None
                )
                if root_run is None or root_run.status != "failed":
                    raise ValueError("Resource retry root is not a terminal failed attempt")
        elif process.root_process_id is not None:
            raise ValueError("Initial Resource processing operation cannot have a retry root")

        return document

    async def validate_terminal_outcome(
        self,
        *,
        resource: LearningResourceRow,
        run: DocumentProcessingRunRow,
    ) -> None:
        """Verify the ResourceRevision projection for terminal run states."""
        if run.status not in {"published", "superseded", "failed"}:
            return

        from learning_platform.infrastructure.persistence.models.processing_run import (
            CanonicalSourceSnapshotRow,
            DocumentProcessingRunArtifactRow,
        )
        from learning_platform.infrastructure.persistence.repositories.learning_resource import (
            LearningResourceRepository,
        )

        revision = await LearningResourceRepository(self._session).find_revision_for_run(
            resource.id, run.id
        )
        if run.status == "published":
            artifact = await self._session.scalar(
                select(DocumentProcessingRunArtifactRow).where(
                    DocumentProcessingRunArtifactRow.processing_run_id == run.id
                )
            )
            snapshot = (
                await self._session.get(
                    CanonicalSourceSnapshotRow,
                    artifact.canonical_source_snapshot_id,
                )
                if artifact is not None
                and artifact.canonical_source_snapshot_id is not None
                else None
            )
            if (
                revision is None
                or revision.document_id != resource.document_id
                or revision.document_id != run.document_id
                or artifact is None
                or artifact.canonical_source_snapshot_id is None
                or revision.canonical_source_snapshot_id
                != artifact.canonical_source_snapshot_id
                or snapshot is None
                or snapshot.document_id != run.document_id
                or snapshot.processing_run_id != run.id
            ):
                raise ValueError(
                    "Published Resource run has no exact ResourceRevision"
                )
        elif revision is not None:
            raise ValueError(
                f"{run.status.capitalize()} Resource run must not have a ResourceRevision"
            )
