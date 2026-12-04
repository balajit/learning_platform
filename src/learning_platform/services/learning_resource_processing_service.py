"""Organization-authorized Resource processing and reprocessing use cases."""

from __future__ import annotations

import hashlib
import json
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.core.idempotency import normalize_idempotency_key
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.document_process import (
    DocumentProcessRow,
)
from learning_platform.infrastructure.persistence.models.learning_resource import (
    ResourceSourceUploadRow,
)
from learning_platform.infrastructure.persistence.repositories.learning_resource import (
    LearningResourceRepository,
)
from learning_platform.services.organization_authorization_service import (
    OrganizationAuthorizationService,
)


class LearningResourceProcessingService:
    """Accept durable Resource processing operations under current LP authority."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._resources = LearningResourceRepository(session)
        self._authorization = OrganizationAuthorizationService(session)

    async def enqueue_resource_processing(
        self, *, issuer: str, subject_identity: str, organization_id: UUID,
        resource_id: UUID, operation: str, idempotency_key: str | None = None,
    ) -> DocumentProcessRow:
        """Authorize and durably enqueue initial processing or reprocessing.

        Permission is evaluated at acceptance. The server-derived run provenance
        is sufficient for the worker; workers do not re-authorize this actor.
        """
        from pathlib import Path

        from learning_platform.infrastructure.persistence.repositories.document_process import (
            DocumentProcessRepository,
        )

        if operation == "initial_process":
            required = {"document.process", "learning_resource.publish"}
        elif operation == "reprocess":
            required = {"document.reprocess", "learning_resource.publish"}
        else:
            raise ValueError("Unsupported Resource processing operation")

        principal_id = await self._authorization.require_permissions(
            issuer=issuer,
            subject=subject_identity,
            organization_id=organization_id,
            permissions=required,
        )
        resource = await self._resources.find_by_id_for_organization(
            resource_id, organization_id
        )
        if resource is None:
            raise LookupError("Learning Resource not found")
        if resource.document_id is None:
            raise ValueError("Learning Resource has no attached source document")

        from sqlalchemy import select

        document = await self._session.scalar(
            select(CanonicalDocumentRow)
            .where(CanonicalDocumentRow.id == resource.document_id)
            .with_for_update()
        )
        if document is None or document.owner_sub != resource.owner_sub:
            raise ValueError("Resource source document identity is inconsistent")

        resource = await self._session.scalar(
            select(type(resource))
            .where(type(resource).id == resource_id)
            .where(type(resource).organization_id == organization_id)
            .with_for_update()
        )
        if (
            resource is None
            or resource.organization_id != organization_id
            or resource.document_id != document.id
            or resource.owner_sub != document.owner_sub
        ):
            raise ValueError("Resource/document/organization binding is inconsistent")

        key_value = normalize_idempotency_key(idempotency_key)
        key_digest = hashlib.sha256(key_value.encode("ascii")).hexdigest()
        fingerprint = hashlib.sha256(
            json.dumps(
                {"operation": operation, "document_id": str(resource.document_id)},
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()

        source_path = str(Path(document.source).resolve())
        processes = DocumentProcessRepository(self._session)
        existing = await processes.find_resource_by_idempotency(resource_id, key_digest)
        if existing is not None:
            if existing.request_fingerprint_sha256 != fingerprint:
                raise ValueError("Idempotency-Key was already used with a different operation")
            return existing
        if not Path(source_path).is_file():
            raise LookupError("Attached source file is unavailable")

        # Serialize lifecycle decisions only for a new acceptance. Exact replay
        # must remain valid after the Resource lifecycle has advanced.
        current_revision = await self._resources.get_current_revision(resource_id)
        if operation == "initial_process" and current_revision is not None:
            raise ValueError("Resource already has a published revision; use reprocess")
        if operation == "reprocess" and current_revision is None:
            raise ValueError("Resource has no published revision to reprocess")
        if await processes.find_active_by_abs_path(source_path) is not None:
            raise ValueError("Resource source is already pending or processing")

        provenance: dict[str, object] = {
            "operation_type": "learning_resource",
            "resource_operation": operation,
            "resource_id": str(resource.id),
            "organization_id": str(organization_id),
            "initiating_principal_id": str(principal_id),
            "initiating_issuer": issuer,
            "initiating_subject": subject_identity,
        }
        receipt = await self._session.scalar(
            select(ResourceSourceUploadRow).where(
                ResourceSourceUploadRow.resource_id == resource_id,
                ResourceSourceUploadRow.document_id == resource.document_id,
            )
        )
        if receipt is None:
            provenance["source_integrity"] = {"policy": "legacy_unverified"}
        else:
            provenance["source_integrity"] = {
                "policy": "receipt_sha256",
                "receipt_id": str(receipt.id),
                "expected_sha256": receipt.content_sha256,
            }
        return await processes.create_entry(
            source=Path(source_path).name,
            abs_path=source_path,
            run_agents=False,
            provenance_json=provenance,
            document_id=resource.document_id,
            resource_id=resource.id,
            organization_id=organization_id,
            resource_operation=operation,
            idempotency_key_sha256=key_digest,
            request_fingerprint_sha256=fingerprint,
        )

    async def get_resource_processing(
        self,
        *,
        issuer: str,
        subject_identity: str,
        organization_id: UUID,
        resource_id: UUID,
        process_id: UUID,
    ) -> tuple[DocumentProcessRow, object]:
        await self._authorization.require_permission(
            issuer=issuer,
            subject_identity=subject_identity,
            organization_id=organization_id,
            permission="learning_resource.view",
        )
        resource = await self._resources.find_by_id_for_organization(resource_id, organization_id)
        if resource is None:
            raise LookupError("Learning Resource not found")
        from learning_platform.infrastructure.persistence.repositories.document_process import (
            DocumentProcessRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.processing_run import (
            ProcessingRunRepository,
        )

        process = await DocumentProcessRepository(self._session).find_by_id(process_id)
        if (
            process is None
            or process.resource_id != resource_id
            or process.organization_id != organization_id
            or process.document_id != resource.document_id
            or process.processing_run_id is None
        ):
            raise LookupError("Resource processing operation not found")
        run = await ProcessingRunRepository(self._session).find_run(process.processing_run_id)
        if run is None or run.document_id != resource.document_id:
            raise LookupError("Resource processing operation not found")
        provenance = run.provenance_json
        if not isinstance(provenance, dict):
            raise ValueError("Resource processing provenance is malformed")
        if (
            process.organization_id != organization_id
            or process.resource_operation not in {"initial_process", "reprocess"}
            or process.idempotency_key_sha256 is None
            or process.request_fingerprint_sha256 is None
            or provenance.get("operation_type") != "learning_resource"
            or provenance.get("document_process_id") != str(process.id)
            or provenance.get("resource_id") != str(resource_id)
            or provenance.get("organization_id") != str(organization_id)
            or provenance.get("resource_operation") != process.resource_operation
        ):
            raise ValueError("Resource processing provenance is inconsistent")
        integrity = provenance.get("source_integrity")
        if not isinstance(integrity, dict) or integrity.get("policy") not in {
            "receipt_sha256",
            "legacy_unverified",
        }:
            raise ValueError("Resource source integrity provenance is inconsistent")
        return process, run

    async def retry_resource_processing(
        self,
        *,
        issuer: str,
        subject_identity: str,
        organization_id: UUID,
        resource_id: UUID,
        process_id: UUID,
        idempotency_key: str,
    ) -> DocumentProcessRow:
        process, run = await self.get_resource_processing(
            issuer=issuer,
            subject_identity=subject_identity,
            organization_id=organization_id,
            resource_id=resource_id,
            process_id=process_id,
        )
        operation = process.resource_operation
        if operation not in {"initial_process", "reprocess"}:
            raise ValueError("Resource processing operation is not retryable")
        required = {"document.process", "learning_resource.publish"}
        if operation == "reprocess":
            required = {"document.reprocess", "learning_resource.publish"}
        await self._authorization.require_permissions(
            issuer=issuer,
            subject=subject_identity,
            organization_id=organization_id,
            permissions=required,
        )
        if process.status != "failed" or run.status != "failed":
            raise ValueError("Only a terminal failed Resource operation can be retried")
        key_value = normalize_idempotency_key(idempotency_key)
        key_digest = hashlib.sha256(key_value.encode("ascii")).hexdigest()
        fingerprint = hashlib.sha256(
            json.dumps(
                {"operation": operation, "document_id": str(process.document_id), "retry_of": str(process_id)},
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        from learning_platform.infrastructure.persistence.repositories.document_process import (
            DocumentProcessRepository,
        )

        processes = DocumentProcessRepository(self._session)
        existing = await processes.find_resource_by_idempotency(resource_id, key_digest)
        if existing is not None:
            if existing.request_fingerprint_sha256 != fingerprint:
                raise ValueError("Idempotency-Key was already used with a different retry")
            return existing
        resource = await self._resources.find_by_id_for_organization(resource_id, organization_id)
        if resource is None or resource.document_id != process.document_id:
            raise ValueError("Resource source document identity is inconsistent")
        provenance = dict(run.provenance_json)
        provenance["retry_of_process_id"] = str(process.id)
        provenance["resource_operation"] = operation
        return await processes.create_entry(
            source=process.source,
            abs_path=process.abs_path,
            source_type=process.source_type,
            original_process_id=process.id,
            root_process_id=process.root_process_id or process.id,
            provenance_json=provenance,
            document_id=process.document_id,
            resource_id=resource_id,
            organization_id=organization_id,
            resource_operation=operation,
            idempotency_key_sha256=key_digest,
            request_fingerprint_sha256=fingerprint,
        )
