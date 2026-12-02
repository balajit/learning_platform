"""Internal Learning Resource application service (Phase 1; no HTTP/auth surface)."""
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
from learning_platform.models.learning_resource import LearningResource, ResourceMetadataPatch


class LearningResourceService:
    """Transactional use cases; caller owns commit/rollback and trusted actor identity.

    This service must only be called from trusted internal code in Phase 1.
    Phase 2 supplies authenticated actor resolution and authorization policies.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._resources = LearningResourceRepository(session)

    async def create_resource(
        self, *, owner_sub: str, title: str, description: str | None = None,
        subject: str | None = None, intended_level: str | None = None,
        tags: list[str] | None = None, owner_notes: str | None = None,
    ) -> LearningResourceRow:
        contract = LearningResource(
            owner_sub=owner_sub, title=title, description=description, subject=subject,
            intended_level=intended_level, tags=tags or [], owner_notes=owner_notes,
        )
        return await self._resources.create(
            owner_sub=contract.owner_sub, title=contract.title, description=contract.description,
            subject=contract.subject, intended_level=contract.intended_level,
            tags=contract.tags, owner_notes=contract.owner_notes,
        )

    async def update_metadata(
        self, resource_id: UUID, owner_sub: str, patch: ResourceMetadataPatch,
    ) -> LearningResourceRow:
        return await self._resources.update_metadata(resource_id, owner_sub, patch)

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
