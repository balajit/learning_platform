"""Organization-scoped Learning Resource application use cases."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.learning_resource import (
    LearningResourceRow,
    ResourceRevisionRow,
)
from learning_platform.infrastructure.persistence.repositories.learning_resource import (
    LearningResourceRepository,
)
from learning_platform.services.organization_authorization_service import (
    OrganizationAuthorizationService,
)
from learning_platform.models.learning_resource import LearningResource, ResourceMetadataPatch


class LearningResourceService:
    """Organization-scoped use cases; caller owns commit/rollback."""

    def __init__(self, session: AsyncSession) -> None:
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

    async def attach_document(
        self, resource_id: UUID, owner_sub: str, document_id: UUID
    ) -> LearningResourceRow:
        return await self._resources.attach_document(resource_id, owner_sub, document_id)

    async def record_published_snapshot(
        self, resource_id: UUID, document_id: UUID, processing_run_id: UUID,
        snapshot_id: UUID, created_by_sub: str,
    ) -> ResourceRevisionRow:
        return await self._resources.create_revision_for_snapshot(
            resource_id, document_id, processing_run_id, snapshot_id, created_by_sub
        )
