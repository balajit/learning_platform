"""Organization-scoped Learning Resource application service."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.learning_resource import LearningResourceRow, ResourceRevisionRow
from learning_platform.infrastructure.persistence.repositories.learning_resource import LearningResourceRepository
from learning_platform.models.learning_resource import ResourceMetadataPatch


class LearningResourceService:
    """Caller supplies a verified organization and principal from authorization context."""

    def __init__(self, session: AsyncSession) -> None:
        self._resources = LearningResourceRepository(session)

    async def create_resource(
        self, *, organization_id: UUID, principal_id: UUID, actor_sub: str,
        title: str, description: str | None = None, subject: str | None = None,
        intended_level: str | None = None, tags: list[str] | None = None,
        owner_notes: str | None = None,
    ) -> LearningResourceRow:
        return await self._resources.create(
            organization_id=organization_id, created_by_principal_id=principal_id,
            actor_sub=actor_sub, title=title, description=description, subject=subject,
            intended_level=intended_level, tags=tags, owner_notes=owner_notes,
        )

    async def update_metadata(
        self, resource_id: UUID, organization_id: UUID, patch: ResourceMetadataPatch,
    ) -> LearningResourceRow:
        return await self._resources.update_metadata(resource_id, organization_id, patch)

    async def attach_document(
        self, resource_id: UUID, organization_id: UUID, document_id: UUID
    ) -> LearningResourceRow:
        return await self._resources.attach_document(resource_id, organization_id, document_id)

    async def record_published_snapshot(
        self, resource_id: UUID, document_id: UUID, processing_run_id: UUID,
        snapshot_id: UUID, created_by_sub: str,
        created_by_principal_id: UUID | None = None,
    ) -> ResourceRevisionRow:
        return await self._resources.create_revision_for_snapshot(
            resource_id, document_id, processing_run_id, snapshot_id,
            created_by_sub, created_by_principal_id,
        )
