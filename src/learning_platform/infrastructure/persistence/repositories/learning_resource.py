"""Persistence repositories for Learning Resource lifecycle and provenance."""
from __future__ import annotations

from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.learning_resource import (
    LearningResourceRow,
    ResourceRevisionRow,
    ResourceSourceUploadRow,
)
from learning_platform.infrastructure.persistence.models.processing_run import (
    CanonicalSourceSnapshotRow,
    DocumentCurrentRunRow,
    DocumentProcessingRunArtifactRow,
    DocumentProcessingRunRow,
)
from learning_platform.infrastructure.persistence.repositories.base import BaseRepository
from learning_platform.models.learning_resource import ResourceMetadataPatch


class LearningResourceRepository(BaseRepository[LearningResourceRow]):
    model_class = LearningResourceRow

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def create(
        self, *, owner_sub: str, title: str, description: str | None = None,
        subject: str | None = None, intended_level: str | None = None,
        organization_id: UUID,
        created_by_principal_id: UUID,
        tags: list[str] | None = None, owner_notes: str | None = None,
    ) -> LearningResourceRow:
        row = LearningResourceRow(
            id=uuid4(), owner_sub=owner_sub, organization_id=organization_id,
            created_by_principal_id=created_by_principal_id, title=title.strip(),
            description=description, subject=subject, intended_level=intended_level,
            tags=tags or [], owner_notes=owner_notes,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def find_by_id_for_organization(
        self, resource_id: UUID, organization_id: UUID
    ) -> LearningResourceRow | None:
        result = await self._session.execute(
            select(LearningResourceRow).where(
                LearningResourceRow.id == resource_id,
                LearningResourceRow.organization_id == organization_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_organization(
        self, organization_id: UUID, *, subject: str | None = None,
        search: str | None = None, limit: int = 50, offset: int = 0,
    ) -> list[LearningResourceRow]:
        if not 1 <= limit <= 100 or offset < 0:
            raise ValueError("limit must be 1..100 and offset must be non-negative")
        statement = select(LearningResourceRow).where(
            LearningResourceRow.organization_id == organization_id
        )
        if subject is not None:
            statement = statement.where(LearningResourceRow.subject == subject)
        if search:
            statement = statement.where(LearningResourceRow.title.ilike(f"%{search.strip()}%"))
        result = await self._session.execute(
            statement.order_by(LearningResourceRow.updated_at.desc())
            .limit(limit).offset(offset)
        )
        return list(result.scalars().all())

    async def update_metadata_for_organization(
        self, resource_id: UUID, organization_id: UUID, patch: ResourceMetadataPatch
    ) -> LearningResourceRow:
        row = await self.find_by_id_for_organization(resource_id, organization_id)
        if row is None:
            raise LookupError("Learning Resource not found")
        for key, value in patch.model_dump(exclude_unset=True).items():
            setattr(row, key, value)
        await self._session.flush()
        return row

    async def find_by_document_id(self, document_id: UUID) -> LearningResourceRow | None:
        result = await self._session.execute(select(LearningResourceRow).where(
            LearningResourceRow.document_id == document_id
        ))
        return result.scalar_one_or_none()

    async def attach_document(
        self, resource_id: UUID, owner_sub: str, document_id: UUID
    ) -> LearningResourceRow:
        result = await self._session.execute(select(LearningResourceRow).where(
            LearningResourceRow.id == resource_id, LearningResourceRow.owner_sub == owner_sub
        ).with_for_update())
        row = result.scalar_one_or_none()
        if row is None:
            raise LookupError("Learning Resource not found")
        if row.document_id not in (None, document_id):
            raise ValueError("A Learning Resource cannot replace its attached document in v1")
        document = await self._session.get(CanonicalDocumentRow, document_id)
        if document is None or document.owner_sub != owner_sub:
            raise ValueError("Canonical document is missing or has a different owner")
        row.document_id = document_id
        await self._session.flush()
        return row

    async def find_revision_for_run(
        self, resource_id: UUID, processing_run_id: UUID
    ) -> ResourceRevisionRow | None:
        return await self._session.scalar(
            select(ResourceRevisionRow).where(
                ResourceRevisionRow.resource_id == resource_id,
                ResourceRevisionRow.processing_run_id == processing_run_id,
            )
        )

    async def attach_document_for_organization(
        self, resource_id: UUID, organization_id: UUID, document_id: UUID
    ) -> LearningResourceRow:
        result = await self._session.execute(
            select(LearningResourceRow)
            .where(
                LearningResourceRow.id == resource_id,
                LearningResourceRow.organization_id == organization_id,
            )
            .with_for_update()
        )
        resource = result.scalar_one_or_none()
        if resource is None:
            raise LookupError("Learning Resource not found")
        if resource.document_id not in (None, document_id):
            raise ValueError("A Learning Resource cannot replace its attached document in v1")
        document = await self._session.get(CanonicalDocumentRow, document_id)
        if document is None:
            raise ValueError("Canonical document does not exist")
        # owner_sub is retained solely to satisfy the legacy composite FK.
        # It is not used to authorize this organization-scoped attachment.
        if document.owner_sub != resource.owner_sub:
            raise ValueError("Canonical document compatibility owner does not match Resource")
        resource.document_id = document_id
        await self._session.flush()
        return resource

    async def lock_for_source_upload(
        self, resource_id: UUID, organization_id: UUID
    ) -> LearningResourceRow:
        """Lock the organization-scoped Resource before receipt or document writes."""
        result = await self._session.execute(
            select(LearningResourceRow)
            .where(
                LearningResourceRow.id == resource_id,
                LearningResourceRow.organization_id == organization_id,
            )
            .execution_options(populate_existing=True)
            .with_for_update()
        )
        row = result.scalar_one_or_none()
        if row is None:
            raise LookupError("Learning Resource not found")
        return row

    async def find_source_upload_receipt(
        self, resource_id: UUID
    ) -> ResourceSourceUploadRow | None:
        """Read the single durable receipt while the caller holds the Resource lock."""
        result = await self._session.execute(
            select(ResourceSourceUploadRow).where(
                ResourceSourceUploadRow.resource_id == resource_id
            )
        )
        return result.scalar_one_or_none()

    async def create_source_upload_receipt(
        self,
        *,
        resource_id: UUID,
        organization_id: UUID,
        document_id: UUID,
        upload_id: UUID,
        idempotency_key_sha256: str,
        content_sha256: str,
        filename: str,
        media_type: str,
        created_by_principal_id: UUID,
    ) -> ResourceSourceUploadRow:
        """Insert the immutable receipt in the caller-owned attachment transaction."""
        row = ResourceSourceUploadRow(
            id=uuid4(),
            resource_id=resource_id,
            organization_id=organization_id,
            document_id=document_id,
            upload_id=upload_id,
            idempotency_key_sha256=idempotency_key_sha256,
            content_sha256=content_sha256,
            filename=filename,
            media_type=media_type,
            created_by_principal_id=created_by_principal_id,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def lock_for_revision(self, resource_id: UUID) -> LearningResourceRow:
        result = await self._session.execute(select(LearningResourceRow).where(
            LearningResourceRow.id == resource_id
        ).with_for_update())
        row = result.scalar_one_or_none()
        if row is None:
            raise LookupError("Learning Resource not found")
        return row

    async def get_current_revision(self, resource_id: UUID) -> ResourceRevisionRow | None:
        result = await self._session.execute(select(ResourceRevisionRow).where(
            ResourceRevisionRow.resource_id == resource_id
        ).order_by(ResourceRevisionRow.revision_number.desc()).limit(1))
        return result.scalar_one_or_none()

    async def list_revisions(self, resource_id: UUID) -> list[ResourceRevisionRow]:
        result = await self._session.execute(select(ResourceRevisionRow).where(
            ResourceRevisionRow.resource_id == resource_id
        ).order_by(ResourceRevisionRow.revision_number))
        return list(result.scalars().all())

    async def create_revision_for_snapshot(
        self, resource_id: UUID, document_id: UUID, processing_run_id: UUID,
        snapshot_id: UUID, created_by_sub: str, *,
        created_by_principal_id: UUID | None = None,
    ) -> ResourceRevisionRow:
        resource = await self.lock_for_revision(resource_id)
        if resource.document_id != document_id:
            raise ValueError("Published document does not match the resource attachment")
        run = await self._session.get(DocumentProcessingRunRow, processing_run_id)
        if run is None or run.document_id != document_id or run.status != "published":
            raise ValueError("Resource revisions require a published run for the attached document")
        pointer = await self._session.get(DocumentCurrentRunRow, document_id)
        if pointer is None or pointer.processing_run_id != processing_run_id:
            raise ValueError("Processing run is not the document's current published run")
        artifact = await self._session.scalar(select(DocumentProcessingRunArtifactRow).where(
            DocumentProcessingRunArtifactRow.processing_run_id == processing_run_id
        ))
        if artifact is None or artifact.canonical_source_snapshot_id != snapshot_id:
            raise ValueError("Published run does not select the supplied source snapshot")
        snapshot = await self._session.get(CanonicalSourceSnapshotRow, snapshot_id)
        if snapshot is None or snapshot.document_id != document_id or snapshot.processing_run_id != processing_run_id:
            raise ValueError("Source snapshot does not belong to the supplied run and document")
        existing = await self._session.scalar(select(ResourceRevisionRow).where(
            ResourceRevisionRow.resource_id == resource_id,
            ResourceRevisionRow.processing_run_id == processing_run_id,
        ))
        if existing is not None:
            if existing.canonical_source_snapshot_id != snapshot_id:
                raise ValueError("A published run cannot be rebound to a different snapshot")
            return existing
        number = await self._session.scalar(select(func.max(ResourceRevisionRow.revision_number)).where(
            ResourceRevisionRow.resource_id == resource_id
        ))
        row = ResourceRevisionRow(
            id=uuid4(), resource_id=resource_id, revision_number=(number or 0) + 1,
            document_id=document_id, processing_run_id=processing_run_id,
            canonical_source_snapshot_id=snapshot_id, created_by_sub=created_by_sub,
            created_by_principal_id=created_by_principal_id,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def find_revision(self, revision_id: UUID) -> ResourceRevisionRow | None:
        return await self._session.get(ResourceRevisionRow, revision_id)
