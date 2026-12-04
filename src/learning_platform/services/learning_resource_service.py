"""Organization-scoped Learning Resource application service."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.authorization.service import AuthorizationContext
from learning_platform.infrastructure.persistence.models.learning_resource import LearningResourceRow, ResourceRevisionRow
from learning_platform.infrastructure.persistence.repositories.learning_resource import LearningResourceRepository
from learning_platform.models.learning_resource import LearningResource, ResourceMetadataPatch


def _require(context: AuthorizationContext, permission: str) -> None:
    if permission not in context.permissions:
        raise PermissionError("required organization permission is missing")


class LearningResourceService:
    """Caller supplies a freshly resolved authorization context, not a bare owner ID."""

    def __init__(self, session: AsyncSession) -> None:
        self._resources = LearningResourceRepository(session)

    async def create_resource(
        self, *, context: AuthorizationContext, actor_sub: str,
        title: str, description: str | None = None, subject: str | None = None,
        intended_level: str | None = None, tags: list[str] | None = None,
        owner_notes: str | None = None,
    ) -> LearningResourceRow:
        _require(context, "learning_resource.create")
        contract = LearningResource(
            owner_sub=actor_sub, title=title, description=description,
            subject=subject, intended_level=intended_level, tags=tags or [],
            owner_notes=owner_notes,
        )
        return await self._resources.create(
            organization_id=context.organization_id,
            created_by_principal_id=context.principal_id,
            actor_sub=contract.owner_sub, title=contract.title,
            description=contract.description, subject=contract.subject,
            intended_level=contract.intended_level, tags=contract.tags,
            owner_notes=contract.owner_notes,
        )

    async def update_metadata(
        self, context: AuthorizationContext, resource_id: UUID,
        patch: ResourceMetadataPatch,
    ) -> LearningResourceRow:
        _require(context, "learning_resource.update")
        return await self._resources.update_metadata(
            resource_id, context.organization_id, patch,
            actor_principal_id=context.principal_id
        )

    async def attach_document(
        self, context: AuthorizationContext, resource_id: UUID, document_id: UUID
    ) -> LearningResourceRow:
        _require(context, "document.upload")
        return await self._resources.attach_document(
            resource_id, context.organization_id, document_id
        )

    async def record_published_snapshot(
        self, resource_id: UUID, document_id: UUID, processing_run_id: UUID,
        snapshot_id: UUID, created_by_sub: str,
        created_by_principal_id: UUID | None = None,
    ) -> ResourceRevisionRow:
        # Pipeline publication is a trusted worker operation and remains
        # outside the HTTP authorization boundary until Increment B.
        return await self._resources.create_revision_for_snapshot(
            resource_id, document_id, processing_run_id, snapshot_id,
            created_by_sub, created_by_principal_id,
        )
