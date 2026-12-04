"""Organization-scoped Learning Resource application use cases."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.learning_resource import (
    LearningResourceRow,
    ResourceRevisionRow,
    ResourceSourceUploadRow,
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
        # An existing attachment may have a durable receipt and be an exact replay.
        # The locked receipt lookup, not this preflight, decides that case.
        return resource

    async def begin_source_upload(
        self,
        *,
        issuer: str,
        subject_identity: str,
        organization_id: UUID,
        resource_id: UUID,
    ) -> tuple[LearningResourceRow, UUID, ResourceSourceUploadRow | None]:
        """Re-authorize and lock the Resource before receipt lookup or storage promotion."""
        resource = await self._resources.lock_for_source_upload(
            resource_id, organization_id
        )
        # Re-authorize after acquiring the lock so a long wait behind another
        # upload cannot carry forward a permission check made before the wait.
        principal_id = await self._authorization.require_permissions(
            issuer=issuer,
            subject=subject_identity,
            organization_id=organization_id,
            permissions={"document.upload", "learning_resource.update"},
        )
        receipt = await self._resources.find_source_upload_receipt(resource_id)
        if receipt is not None and (
            receipt.organization_id != organization_id
            or resource.document_id != receipt.document_id
        ):
            raise RuntimeError("Resource source upload receipt is inconsistent")
        return resource, principal_id, receipt

    async def complete_source_upload(
        self,
        *,
        resource: LearningResourceRow,
        principal_id: UUID,
        organization_id: UUID,
        source_path: str,
        upload_id: UUID,
        idempotency_key_sha256: str,
        content_sha256: str,
        filename: str,
        media_type: str,
    ) -> ResourceSourceUploadRow:
        """Attach the canonical document and immutable receipt in one transaction."""
        from pathlib import Path

        from learning_platform.core.source_identity import document_id_for_path
        from learning_platform.infrastructure.persistence.models.document import (
            CanonicalDocumentRow,
        )
        from learning_platform.services.document_persister import DocumentPersister

        if resource.organization_id != organization_id:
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
        document.title = filename
        await self._session.flush()
        await self._resources.attach_document_for_organization(
            resource.id, organization_id, document_id
        )
        return await self._resources.create_source_upload_receipt(
            resource_id=resource.id,
            organization_id=organization_id,
            document_id=document_id,
            upload_id=upload_id,
            idempotency_key_sha256=idempotency_key_sha256,
            content_sha256=content_sha256,
            filename=filename,
            media_type=media_type,
            created_by_principal_id=principal_id,
        )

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
