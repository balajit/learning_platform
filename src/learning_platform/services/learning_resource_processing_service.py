"""Organization-authorized Resource processing and reprocessing use cases."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.core.idempotency import normalize_idempotency_key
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
from learning_platform.infrastructure.persistence.repositories.learning_resource import (
    LearningResourceRepository,
)
from learning_platform.services.organization_authorization_service import (
    OrganizationAuthorizationService,
    OrganizationPermissionDenied,
)
from learning_platform.services.resource_processing_contract import (
    ResourceProcessingContractValidator,
)


class LearningResourceProcessingService:
    """Accept durable Resource processing operations under current LP authority."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._resources = LearningResourceRepository(session)
        self._authorization = OrganizationAuthorizationService(session)
        self._contract = ResourceProcessingContractValidator(session)

    async def enqueue_resource_processing(
        self,
        *,
        issuer: str,
        subject_identity: str,
        organization_id: UUID,
        resource_id: UUID,
        operation: str,
        idempotency_key: str | None = None,
    ) -> DocumentProcessRow:
        """Authorize and durably enqueue initial processing or reprocessing.

        Permission is evaluated at acceptance. The server-derived run provenance
        is sufficient for the worker; workers do not re-authorize this actor.
        """
        if operation == "initial_process":
            required = {"document.process", "learning_resource.publish"}
        elif operation == "reprocess":
            required = {"document.reprocess", "learning_resource.publish"}
        else:
            raise ValueError("Unsupported Resource processing operation")

        key_value = normalize_idempotency_key(idempotency_key)
        key_digest = hashlib.sha256(key_value.encode("ascii")).hexdigest()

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

        # Lock order is CanonicalDocument first, Resource second. Publication
        # uses the same order when it advances the document pointer and revision.
        document = await self._session.scalar(
            select(CanonicalDocumentRow)
            .where(CanonicalDocumentRow.id == resource.document_id)
            .with_for_update()
        )
        if document is None or document.owner_sub != resource.owner_sub:
            raise ValueError("Resource source document identity is inconsistent")
        resource = await self._session.scalar(
            select(LearningResourceRow)
            .where(
                LearningResourceRow.id == resource_id,
                LearningResourceRow.organization_id == organization_id,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if (
            resource is None
            or resource.document_id != document.id
            or resource.owner_sub != document.owner_sub
        ):
            raise ValueError("Resource/document/organization binding is inconsistent")

        # Authorization may have changed while this request waited for the
        # document/resource locks. Re-evaluate at the durable acceptance boundary.
        principal_id = await self._authorization.require_permissions(
            issuer=issuer,
            subject=subject_identity,
            organization_id=organization_id,
            permissions=required,
        )

        fingerprint = hashlib.sha256(
            json.dumps(
                {"operation": operation, "document_id": str(resource.document_id)},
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
                raise ValueError("Idempotency-Key was already used with a different operation")
            if existing.document_id != resource.document_id or existing.processing_run_id is None:
                raise ValueError("Resource idempotency record has a foreign document binding")
            from learning_platform.infrastructure.persistence.repositories.processing_run import (
                ProcessingRunRepository,
            )

            existing_run = await ProcessingRunRepository(self._session).find_run(
                existing.processing_run_id
            )
            if existing_run is None:
                raise ValueError("Resource idempotency record references a missing run")
            await self._contract.validate(
                resource=resource,
                process=existing,
                run=existing_run,
                organization_id=organization_id,
            )
            return existing

        source_path = str(Path(document.source).resolve())
        if not Path(source_path).is_file():
            raise LookupError("Attached source file is unavailable")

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
                ResourceSourceUploadRow.organization_id == organization_id,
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
    ) -> tuple[DocumentProcessRow, DocumentProcessingRunRow]:
        await self._authorization.require_permission(
            issuer=issuer,
            subject=subject_identity,
            organization_id=organization_id,
            permission="learning_resource.view",
        )
        resource = await self._resources.find_by_id_for_organization(
            resource_id, organization_id
        )
        if resource is None:
            raise LookupError("Resource processing operation not found")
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
        if run is None:
            raise LookupError("Resource processing operation not found")
        await self._contract.validate(
            resource=resource,
            process=process,
            run=run,
            organization_id=organization_id,
        )
        await self._contract.validate_terminal_outcome(resource=resource, run=run)
        return process, run

    async def is_retryable_resource_processing(
        self,
        *,
        organization_id: UUID,
        resource_id: UUID,
        process: DocumentProcessRow,
        run: DocumentProcessingRunRow,
    ) -> bool:
        """Return whether a terminal failure is currently eligible for retry.

        This is a lifecycle classification, not an authorization grant; the
        retry endpoint independently checks current operation permissions.
        """
        if process.status != "failed" or run.status != "failed":
            return False
        resource = await self._resources.find_by_id_for_organization(
            resource_id, organization_id
        )
        if resource is None or resource.document_id != process.document_id:
            return False

        from learning_platform.infrastructure.persistence.repositories.document_process import (
            DocumentProcessRepository,
        )

        if (
            await DocumentProcessRepository(self._session).find_active_by_abs_path(
                process.abs_path
            )
            is not None
        ):
            return False

        current_revision = await self._resources.get_current_revision(resource_id)
        if process.resource_operation == "initial_process":
            if current_revision is not None:
                return False
        elif process.resource_operation == "reprocess":
            if current_revision is None:
                return False
        else:
            return False
        return Path(process.abs_path).is_file()

    async def retry_resource_processing(
        self,
        *,
        issuer: str,
        subject_identity: str,
        organization_id: UUID,
        resource_id: UUID,
        process_id: UUID,
        idempotency_key: str | None,
    ) -> DocumentProcessRow:
        """Create a new correlated run for an explicitly retried terminal failure."""
        # The operation type is stored on the process row, so it cannot be
        # selected before reading that row. First establish that the caller has
        # at least one complete retry capability. This prevents callers with no
        # retry authority from probing Resource/process existence.
        retry_capabilities = (
            (
                frozenset({"document.process", "learning_resource.publish"}),
                "initial_process",
            ),
            (
                frozenset({"document.reprocess", "learning_resource.publish"}),
                "reprocess",
            ),
        )
        authorized_operations: set[str] = set()
        for capability, operation_name in retry_capabilities:
            try:
                await self._authorization.require_permissions(
                    issuer=issuer,
                    subject=subject_identity,
                    organization_id=organization_id,
                    permissions=capability,
                )
            except OrganizationPermissionDenied:
                continue
            authorized_operations.add(operation_name)
        if not authorized_operations:
            raise OrganizationPermissionDenied("organization permission denied")

        from learning_platform.infrastructure.persistence.repositories.document_process import (
            DocumentProcessRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.processing_run import (
            ProcessingRunRepository,
        )

        # Filter the protected process lookup by the operation classes the
        # caller is authorized to retry. A caller authorized only for initial
        # processing cannot retrieve a reprocess row (or vice versa).
        process = await self._session.scalar(
            select(DocumentProcessRow).where(
                DocumentProcessRow.id == process_id,
                DocumentProcessRow.resource_id == resource_id,
                DocumentProcessRow.organization_id == organization_id,
                DocumentProcessRow.resource_operation.in_(authorized_operations),
            )
        )
        if process is None:
            raise LookupError("Resource processing operation not found")
        operation = process.resource_operation
        required = (
            frozenset({"document.process", "learning_resource.publish"})
            if operation == "initial_process"
            else frozenset({"document.reprocess", "learning_resource.publish"})
        )

        resource = await self._resources.find_by_id_for_organization(
            resource_id, organization_id
        )
        if resource is None or process.document_id != resource.document_id:
            raise LookupError("Resource processing operation not found")

        processes = DocumentProcessRepository(self._session)

        # Match the enqueue/publication lock order before checking replay,
        # lifecycle state, and the active-operation invariant.
        document = await self._session.scalar(
            select(CanonicalDocumentRow)
            .where(CanonicalDocumentRow.id == process.document_id)
            .with_for_update()
        )
        resource = await self._session.scalar(
            select(LearningResourceRow)
            .where(
                LearningResourceRow.id == resource_id,
                LearningResourceRow.organization_id == organization_id,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        process = await processes.find_by_id(process_id)
        if (
            document is None
            or resource is None
            or process is None
            or resource.document_id != document.id
            or process.resource_id != resource_id
            or process.organization_id != organization_id
            or process.resource_operation != operation
            or process.document_id != document.id
            or process.abs_path != str(Path(document.source).resolve())
        ):
            raise ValueError("Resource retry source/document binding is inconsistent")

        # As with enqueue, recheck authority after waiting for the ordered
        # document/resource locks and before replay or new-attempt acceptance.
        principal_id = await self._authorization.require_permissions(
            issuer=issuer,
            subject=subject_identity,
            organization_id=organization_id,
            permissions=required,
        )

        run = (
            await ProcessingRunRepository(self._session).find_run(
                process.processing_run_id
            )
            if process.processing_run_id is not None
            else None
        )
        if run is None:
            raise ValueError("Resource retry references a missing ProcessingRun")
        await self._contract.validate(
            resource=resource,
            process=process,
            run=run,
            organization_id=organization_id,
        )

        key_value = normalize_idempotency_key(idempotency_key)
        key_digest = hashlib.sha256(key_value.encode("ascii")).hexdigest()
        fingerprint = hashlib.sha256(
            json.dumps(
                {
                    "operation": operation,
                    "document_id": str(process.document_id),
                    "retry_of": str(process_id),
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        existing = await processes.find_resource_by_idempotency(resource_id, key_digest)
        if existing is not None:
            if existing.request_fingerprint_sha256 != fingerprint:
                raise ValueError("Idempotency-Key was already used with a different retry")
            if (
                existing.original_process_id != process_id
                or existing.processing_run_id is None
            ):
                raise ValueError("Resource retry idempotency record has a foreign parent")
            existing_run = await ProcessingRunRepository(self._session).find_run(
                existing.processing_run_id
            )
            if existing_run is None:
                raise ValueError("Resource retry idempotency record references a missing run")
            await self._contract.validate(
                resource=resource,
                process=existing,
                run=existing_run,
                organization_id=organization_id,
            )
            return existing

        if process.status != "failed" or run.status != "failed":
            raise ValueError("Only a terminal failed Resource operation can be retried")
        current_revision = await self._resources.get_current_revision(resource_id)
        if operation == "initial_process" and current_revision is not None:
            raise ValueError("Resource already has a published revision; retry as reprocess")
        if operation == "reprocess" and current_revision is None:
            raise ValueError("Resource has no published revision to reprocess")
        source_path = str(Path(document.source).resolve())
        if not Path(source_path).is_file():
            raise LookupError("Attached source file is unavailable")
        if await processes.find_active_by_abs_path(source_path) is not None:
            raise ValueError("Resource source is already pending or processing")

        provenance = dict(run.provenance_json)
        provenance.pop("document_process_id", None)
        provenance["retry_of_process_id"] = str(process.id)
        provenance["initiating_principal_id"] = str(principal_id)
        provenance["initiating_issuer"] = issuer
        provenance["initiating_subject"] = subject_identity
        return await processes.create_entry(
            source=process.source,
            abs_path=source_path,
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
