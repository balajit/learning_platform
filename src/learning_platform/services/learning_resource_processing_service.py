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
from learning_platform.infrastructure.persistence.models.processing_run import (
    DocumentProcessingRunRow,
)
from learning_platform.infrastructure.persistence.models.learning_resource import (
    LearningResourceRow,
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

    @staticmethod
    def _digest(value: str) -> bool:
        return len(value) == 64 and all(char in "0123456789abcdef" for char in value)

    async def _validate_resource_operation(
        self,
        *,
        resource: LearningResourceRow,
        process: DocumentProcessRow,
        run: object,
        organization_id: UUID,
    ) -> CanonicalDocumentRow:
        """Fail closed unless typed queue identity, run provenance and receipt agree."""
        if (
            process.resource_id != resource.id
            or process.organization_id != organization_id
            or process.document_id is None
            or process.document_id != resource.document_id
            or process.processing_run_id is None
            or process.resource_operation not in {"initial_process", "reprocess"}
            or not self._digest(process.idempotency_key_sha256 or "")
            or not self._digest(process.request_fingerprint_sha256 or "")
            or getattr(run, "id", None) != process.processing_run_id
            or getattr(run, "document_id", None) != process.document_id
        ):
            raise ValueError("Resource processing typed identity is inconsistent")

        document = await self._session.get(CanonicalDocumentRow, process.document_id)
        if (
            document is None
            or Path(document.source).resolve() != Path(process.abs_path).resolve()
            or resource.owner_sub != document.owner_sub
        ):
            raise ValueError("Resource processing canonical document binding is inconsistent")

        provenance = getattr(run, "provenance_json", None)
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
        receipt = None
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
                await self._session.get(DocumentProcessingRunRow, parent.processing_run_id)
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
                    or root.resource_id != resource.id
                    or root.organization_id != organization_id
                    or root.document_id != process.document_id
                ):
                    raise ValueError("Resource retry root process binding is inconsistent")
        elif process.root_process_id is not None:
            raise ValueError("Initial Resource processing operation cannot have a retry root")

        return document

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

        key_value = normalize_idempotency_key(idempotency_key)
        key_digest = hashlib.sha256(key_value.encode("ascii")).hexdigest()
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
            await self._validate_resource_operation(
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
    ) -> tuple[DocumentProcessRow, object]:
        await self._authorization.require_permission(
            issuer=issuer,
            subject_identity=subject_identity,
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
        await self._validate_resource_operation(
            resource=resource,
            process=process,
            run=run,
            organization_id=organization_id,
        )
        return process, run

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

        processes = DocumentProcessRepository(self._session)
        process = await processes.find_by_id(process_id)
        if (
            process is None
            or process.resource_id != resource_id
            or process.organization_id != organization_id
            or process.document_id != resource.document_id
        ):
            raise LookupError("Resource processing operation not found")
        operation = process.resource_operation
        if operation == "initial_process":
            required = {"document.process", "learning_resource.publish"}
        elif operation == "reprocess":
            required = {"document.reprocess", "learning_resource.publish"}
        else:
            raise ValueError("Resource processing operation is not retryable")
        principal_id = await self._authorization.require_permissions(
            issuer=issuer,
            subject=subject_identity,
            organization_id=organization_id,
            permissions=required,
        )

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
            or process.document_id != document.id
            or process.abs_path != str(Path(document.source).resolve())
        ):
            raise ValueError("Resource retry source/document binding is inconsistent")
        run = await ProcessingRunRepository(self._session).find_run(
            process.processing_run_id
        ) if process.processing_run_id is not None else None
        if run is None:
            raise ValueError("Resource retry references a missing ProcessingRun")
        await self._validate_resource_operation(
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
            await self._validate_resource_operation(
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
