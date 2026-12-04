"""Organization-authorized Resource processing and reprocessing use cases."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.document_process import (
    DocumentProcessRow,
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
            resource_id: UUID, operation: str,
        ) -> DocumentProcessRow:
            """Authorize and durably enqueue initial processing or reprocessing.
    
            Permission is evaluated at acceptance. The server-derived run provenance
            is sufficient for the worker; workers do not re-authorize this actor.
            """
            from pathlib import Path
    
            from learning_platform.infrastructure.persistence.models.document import (
                CanonicalDocumentRow,
            )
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
    
            # Serialize lifecycle decisions with all other operations on this
            # canonical document before checking revision history or active work.
            current_revision = await self._resources.get_current_revision(resource_id)
            if operation == "initial_process" and current_revision is not None:
                raise ValueError("Resource already has a published revision; use reprocess")
            if operation == "reprocess" and current_revision is None:
                raise ValueError("Resource has no published revision to reprocess")
    
            source_path = str(Path(document.source).resolve())
            if not Path(source_path).is_file():
                raise LookupError("Attached source file is unavailable")
    
            processes = DocumentProcessRepository(self._session)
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
            return await processes.create_entry(
                source=Path(source_path).name,
                abs_path=source_path,
                run_agents=False,
                provenance_json=provenance,
            )
    