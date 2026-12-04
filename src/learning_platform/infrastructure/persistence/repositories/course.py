"""Organization-scoped Course repository."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.course import CourseRow
from learning_platform.infrastructure.persistence.repositories.base import BaseRepository


class CourseRepository(BaseRepository[CourseRow]):
    model_class = CourseRow

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def find_by_id(self, course_id: UUID) -> CourseRow | None:
        return await self._session.get(CourseRow, course_id)

    async def find_by_id_for_organization(
        self, course_id: UUID, organization_id: UUID
    ) -> CourseRow | None:
        result = await self._session.execute(select(CourseRow).where(
            CourseRow.id == course_id, CourseRow.organization_id == organization_id
        ))
        return result.scalar_one_or_none()

    async def list_for_organization(
        self, organization_id: UUID, *, subject: str | None = None
    ) -> list[CourseRow]:
        statement = select(CourseRow).where(CourseRow.organization_id == organization_id)
        if subject is not None:
            statement = statement.where(CourseRow.subject == subject)
        result = await self._session.execute(statement.order_by(CourseRow.title))
        return list(result.scalars().all())

    async def list_by_subject(
        self, subject: str | None = None, *, organization_id: UUID
    ) -> list[CourseRow]:
        """Compatibility alias that remains organization-scoped."""
        return await self.list_for_organization(organization_id, subject=subject)
