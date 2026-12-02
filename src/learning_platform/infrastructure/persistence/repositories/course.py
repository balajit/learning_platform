"""Read-only Course repository for Learning Resource aggregation."""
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

    async def list_by_subject(self, subject: str | None = None) -> list[CourseRow]:
        statement = select(CourseRow)
        if subject is not None:
            statement = statement.where(CourseRow.subject == subject)
        result = await self._session.execute(statement.order_by(CourseRow.title))
        return list(result.scalars().all())
