"""Persistence operations for Course-specific Learning Resource associations."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.learning_resource import (
    CourseLearningResourceRow,
)
from learning_platform.infrastructure.persistence.repositories.base import BaseRepository
from learning_platform.models.learning_resource import SourceRole


class CourseLearningResourceRepository(BaseRepository[CourseLearningResourceRow]):
    model_class = CourseLearningResourceRow

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def add(
        self, course_id: UUID, resource_id: UUID, source_role: SourceRole,
        position: int | None, notes: str | None, actor_sub: str,
    ) -> CourseLearningResourceRow:
        if position is not None and position < 0:
            raise ValueError("position must be non-negative")
        existing = await self._session.get(
            CourseLearningResourceRow, (course_id, resource_id)
        )
        if existing is not None:
            raise ValueError("Learning Resource is already associated with this Course")
        row = CourseLearningResourceRow(
            course_id=course_id, learning_resource_id=resource_id,
            source_role=source_role.value, position=position, notes=notes,
            created_by_sub=actor_sub,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def add_for_organization(
        self, course_id: UUID, resource_id: UUID, organization_id: UUID,
        source_role: SourceRole, position: int | None, notes: str | None,
        actor_sub: str, actor_principal_id: UUID,
    ) -> CourseLearningResourceRow:
        if position is not None and position < 0:
            raise ValueError("position must be non-negative")
        existing = await self._session.get(
            CourseLearningResourceRow, (course_id, resource_id)
        )
        if existing is not None:
            raise ValueError("Learning Resource is already associated with this Course")
        row = CourseLearningResourceRow(
            course_id=course_id, learning_resource_id=resource_id,
            organization_id=organization_id, source_role=source_role.value,
            position=position, notes=notes, created_by_sub=actor_sub,
            created_by_principal_id=actor_principal_id,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def find_for_organization(
        self, course_id: UUID, resource_id: UUID, organization_id: UUID
    ) -> CourseLearningResourceRow | None:
        result = await self._session.execute(
            select(CourseLearningResourceRow).where(
                CourseLearningResourceRow.course_id == course_id,
                CourseLearningResourceRow.learning_resource_id == resource_id,
                CourseLearningResourceRow.organization_id == organization_id,
            )
        )
        return result.scalar_one_or_none()

    async def update_for_organization(
        self, course_id: UUID, resource_id: UUID, organization_id: UUID, *,
        source_role: SourceRole | None = None, position: int | None = None,
        notes: str | None = None, actor_sub: str, actor_principal_id: UUID,
    ) -> CourseLearningResourceRow:
        row = await self.find_for_organization(course_id, resource_id, organization_id)
        if row is None:
            raise LookupError("Course Learning Resource association not found")
        if position is not None and position < 0:
            raise ValueError("position must be non-negative")
        if source_role is not None:
            row.source_role = source_role.value
        if position is not None:
            row.position = position
        if notes is not None:
            row.notes = notes
        row.updated_by_sub = actor_sub
        row.updated_by_principal_id = actor_principal_id
        await self._session.flush()
        return row

    async def remove_for_organization(
        self, course_id: UUID, resource_id: UUID, organization_id: UUID
    ) -> bool:
        row = await self.find_for_organization(course_id, resource_id, organization_id)
        if row is None:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True

    async def list_for_course_in_organization(
        self, course_id: UUID, organization_id: UUID
    ) -> list[CourseLearningResourceRow]:
        result = await self._session.execute(
            select(CourseLearningResourceRow).where(
                CourseLearningResourceRow.course_id == course_id,
                CourseLearningResourceRow.organization_id == organization_id,
            ).order_by(CourseLearningResourceRow.position, CourseLearningResourceRow.created_at)
        )
        return list(result.scalars().all())

    async def find(self, course_id: UUID, resource_id: UUID) -> CourseLearningResourceRow | None:
        return await self._session.get(CourseLearningResourceRow, (course_id, resource_id))

    async def update(
        self, course_id: UUID, resource_id: UUID, *, source_role: SourceRole | None = None,
        position: int | None = None, notes: str | None = None, actor_sub: str,
    ) -> CourseLearningResourceRow:
        row = await self.find(course_id, resource_id)
        if row is None:
            raise LookupError("Course Learning Resource association not found")
        if position is not None and position < 0:
            raise ValueError("position must be non-negative")
        if source_role is not None:
            row.source_role = source_role.value
        if position is not None:
            row.position = position
        if notes is not None:
            row.notes = notes
        row.updated_by_sub = actor_sub
        await self._session.flush()
        return row

    async def remove(self, course_id: UUID, resource_id: UUID) -> bool:
        row = await self.find(course_id, resource_id)
        if row is None:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True

    async def list_for_course(self, course_id: UUID) -> list[CourseLearningResourceRow]:
        result = await self._session.execute(select(CourseLearningResourceRow).where(
            CourseLearningResourceRow.course_id == course_id
        ).order_by(CourseLearningResourceRow.position, CourseLearningResourceRow.created_at))
        return list(result.scalars().all())

    async def list_for_resource(self, resource_id: UUID) -> list[CourseLearningResourceRow]:
        result = await self._session.execute(select(CourseLearningResourceRow).where(
            CourseLearningResourceRow.learning_resource_id == resource_id
        ).order_by(CourseLearningResourceRow.course_id))
        return list(result.scalars().all())
