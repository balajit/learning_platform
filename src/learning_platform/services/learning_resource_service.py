"""Organization-scoped Learning Resource application use cases."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.document_process import (
    DocumentProcessRow,
)
from learning_platform.infrastructure.persistence.models.learning_resource import (
    LearningResourceRow,
    ResourceRevisionRow,
)
from learning_platform.infrastructure.persistence.repositories.learning_resource import (
    LearningResourceRepository,
)
from learning_platform.models.learning_resource import LearningResource, ResourceMetadataPatch
from learning_platform.services.organization_authorization_service import (
    OrganizationAuthorizationService,
)


class LearningResourceService:
    """Organization-scoped use cases; caller owns commit/rollback."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._resources = LearningResourceRepository(session)
        self._authorization = OrganizationAuthorizationService(session)

    async def create_resource_for_organization(
        self, *, issuer: str, subject_identity: str, organization_id: UUID,
        title: str, description: str | None = None, subject: str | None = None,
        intended_level: str | None = None, tags: list[str] | None = None,
        owner_notes: str | None = None,
    ) -> LearningResourceRow:
        """Create an organization-owned Resource after current permission check.

        owner_sub is retained only as legacy document-pipeline provenance; it
        is never used to authorize this organization-scoped operation.
        """
        principal_id = await self._authorization.require_permission(
            issuer=issuer, subject=subject_identity, organization_id=organization_id,
            permission="learning_resource.create",
        )
        contract = LearningResource(
            owner_sub=subject_identity, title=title, description=description,
            subject=subject, intended_level=intended_level, tags=tags or [],
            owner_notes=owner_notes,
        )
        return await self._resources.create(
            owner_sub=contract.owner_sub, title=contract.title,
            description=contract.description, subject=contract.subject,
            intended_level=contract.intended_level, tags=contract.tags,
            owner_notes=contract.owner_notes, organization_id=organization_id,
            created_by_principal_id=principal_id,
        )

    async def list_resources_for_organization(
        self, *, issuer: str, subject_identity: str, organization_id: UUID,
        subject: str | None = None, search: str | None = None,
        limit: int = 50, offset: int = 0,
    ) -> list[LearningResourceRow]:
        await self._authorization.require_permission(
            issuer=issuer, subject=subject_identity, organization_id=organization_id,
            permission="learning_resource.view",
        )
        return await self._resources.list_for_organization(
            organization_id, subject=subject, search=search, limit=limit, offset=offset
        )

    async def get_resource_for_organization(
        self, *, issuer: str, subject_identity: str, organization_id: UUID,
        resource_id: UUID,
    ) -> LearningResourceRow:
        await self._authorization.require_permission(
            issuer=issuer, subject=subject_identity, organization_id=organization_id,
            permission="learning_resource.view",
        )
        row = await self._resources.find_by_id_for_organization(resource_id, organization_id)
        if row is None:
            raise LookupError("Learning Resource not found")
        return row

    async def update_metadata_for_organization(
        self, *, issuer: str, subject_identity: str, organization_id: UUID,
        resource_id: UUID, patch: ResourceMetadataPatch,
    ) -> LearningResourceRow:
        await self._authorization.require_permission(
            issuer=issuer, subject=subject_identity, organization_id=organization_id,
            permission="learning_resource.update",
        )
        return await self._resources.update_metadata_for_organization(
            resource_id, organization_id, patch
        )

    async def list_revisions_for_organization(
        self, *, issuer: str, subject_identity: str, organization_id: UUID,
        resource_id: UUID,
    ) -> list[ResourceRevisionRow]:
        await self._authorization.require_permission(
            issuer=issuer, subject=subject_identity, organization_id=organization_id,
            permission="learning_resource.view",
        )
        if await self._resources.find_by_id_for_organization(
            resource_id, organization_id
        ) is None:
            raise LookupError("Learning Resource not found")
        return await self._resources.list_revisions(resource_id)

    async def get_revision_for_organization(
        self, *, issuer: str, subject_identity: str, organization_id: UUID,
        resource_id: UUID, revision_id: UUID,
    ) -> ResourceRevisionRow:
        await self._authorization.require_permission(
            issuer=issuer, subject=subject_identity, organization_id=organization_id,
            permission="learning_resource.view",
        )
        if await self._resources.find_by_id_for_organization(
            resource_id, organization_id
        ) is None:
            raise LookupError("Learning Resource not found")
        revision = await self._resources.find_revision(revision_id)
        if revision is None or revision.resource_id != resource_id:
            raise LookupError("Resource revision not found")
        return revision
 
    async def require_source_upload(
        self, *, issuer: str, subject_identity: str, organization_id: UUID,
        resource_id: UUID,
    ) -> LearningResourceRow:
        """Preflight current upload/update permissions before writing file bytes."""
        await self._authorization.require_permissions(
            issuer=issuer,
            subject=subject_identity,
            organization_id=organization_id,
            permissions={"document.upload", "learning_resource.update"},
        )
        resource = await self._resources.find_by_id_for_organization(
            resource_id, organization_id
        )
        if resource is None:
            raise LookupError("Learning Resource not found")
        if resource.document_id is not None:
            raise ValueError("A Learning Resource already has its immutable source document")
        return resource

    async def attach_uploaded_source(
        self, *, issuer: str, subject_identity: str, organization_id: UUID,
        resource_id: UUID, source_path: str,
    ) -> LearningResourceRow:
        """Attach one uploaded source using organization authority, not owner_sub."""
        from pathlib import Path

        from learning_platform.core.source_identity import document_id_for_path
        from learning_platform.infrastructure.persistence.models.document import (
            CanonicalDocumentRow,
        )
        from learning_platform.services.document_persister import DocumentPersister

        await self._authorization.require_permissions(
            issuer=issuer,
            subject=subject_identity,
            organization_id=organization_id,
            permissions={"document.upload", "learning_resource.update"},
        )
        resource = await self._resources.find_by_id_for_organization(
            resource_id, organization_id
        )
        if resource is None:
            raise LookupError("Learning Resource not found")
        if resource.document_id is not None:
            raise ValueError("A Learning Resource already has its immutable source document")

        resolved_source = str(Path(source_path).resolve())
        if not Path(resolved_source).is_file():
            raise ValueError("Uploaded source file does not exist")
        document_id = document_id_for_path(resolved_source)
        await DocumentPersister.ensure_document_identity(
            self._session,
            document_id,
            resolved_source,
            owner_sub=resource.owner_sub,
            strict_source=True,
        )
        document = await self._session.get(CanonicalDocumentRow, document_id)
        if document is None:
            raise ValueError("Canonical document identity was not persisted")
        document.title = Path(resolved_source).name
        await self._session.flush()
        attached = await self._resources.attach_document_for_organization(
            resource_id, organization_id, document_id
        )
        return attached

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
